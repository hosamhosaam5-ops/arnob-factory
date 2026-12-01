#!/usr/bin/env node
import { promises as fs } from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";
import { promisify } from "node:util";
import { execFile } from "node:child_process";
import { mixAudioForVideo } from "../../src/production/audio-mixer.js";
import { inspectVideoQuality, parseSilenceSegments } from "../../src/production/video-qa.js";

const execFileAsync = promisify(execFile);

function sha256(filePath) {
  return fs.readFile(filePath).then(value => createHash("sha256").update(value).digest("hex"));
}

async function measureLufs(filePath) {
  const result = await execFileAsync("ffmpeg", [
    "-hide_banner", "-nostdin", "-i", filePath,
    "-af", "ebur128=framelog=verbose", "-f", "null", "-"
  ], { timeout: 180000, maxBuffer: 16 * 1024 * 1024 });
  const matches = [...result.stderr.matchAll(/\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS/g)];
  if (!matches.length) throw new Error("LUFS_MEASUREMENT_UNAVAILABLE");
  return Number(matches[matches.length - 1][1]);
}

async function measureSilence(filePath) {
  const result = await execFileAsync("ffmpeg", [
    "-hide_banner", "-nostdin", "-nostats", "-i", filePath,
    "-map", "0:a:0", "-af", "silencedetect=noise=-50dB:d=0.02",
    "-vn", "-f", "null", "-"
  ], { timeout: 180000, maxBuffer: 16 * 1024 * 1024 });
  const probe = await execFileAsync("ffprobe", [
    "-v", "error", "-show_entries", "format=duration",
    "-of", "default=noprint_wrappers=1:nokey=1", filePath
  ], { timeout: 30000 });
  const duration = Number(probe.stdout.trim());
  const segments = parseSilenceSegments(result.stderr, duration);
  return {
    maxSilenceSegmentSeconds: segments.reduce((maximum, row) => Math.max(maximum, row.durationSeconds), 0),
    segments
  };
}

async function measurePeakAmplitude(filePath) {
  const result = await execFileAsync("ffmpeg", [
    "-hide_banner", "-nostdin", "-i", filePath,
    "-af", "astats=metadata=1:reset=0", "-f", "null", "-"
  ], { timeout: 180000, maxBuffer: 16 * 1024 * 1024 });
  const matches = [...result.stderr.matchAll(/Peak level dB:\s*(-?(?:\d+(?:\.\d+)?|inf))/g)];
  if (!matches.length) throw new Error("PEAK_MEASUREMENT_UNAVAILABLE");
  const db = Number(matches[matches.length - 1][1]);
  return Number.isFinite(db) ? Number((10 ** (db / 20)).toFixed(8)) : 0;
}

async function run() {
  const [renderDir, inputDir, outDir, manifestPath] = process.argv.slice(2);
  if (!renderDir || !inputDir || !outDir || !manifestPath) {
    process.stdout.write("AUDIO_VIDEO_QA_FAIL code=Q001\n");
    return 2;
  }
  const render = path.resolve(renderDir);
  const source = path.resolve(inputDir);
  const output = path.resolve(outDir);
  const manifest = JSON.parse(await fs.readFile(manifestPath, "utf8"));
  const renderReport = JSON.parse(await fs.readFile(path.join(render, "render-report.json"), "utf8"));
  await fs.mkdir(output, { recursive: true });
  const voiceTrackName = renderReport.audioProcessing?.voiceTrackPath;
  if (
    typeof voiceTrackName !== "string" || !voiceTrackName ||
    path.basename(voiceTrackName) !== voiceTrackName || voiceTrackName.includes("..")
  ) throw new Error("RENDER_VOICE_TRACK_PATH_REJECT");
  const voiceTrack = path.resolve(render, voiceTrackName);
  if (path.dirname(voiceTrack) !== render) throw new Error("RENDER_VOICE_TRACK_ESCAPE_REJECT");
  await fs.access(voiceTrack);
  const silentBed = path.join(output, "silent-bed.wav");
  const mixedAudio = path.join(output, "audio-mix.wav");
  const finalMixedAudioMp3 = path.join(output, "episode-audio-mix.mp3");
  const finalVideo = path.join(output, "episode.mp4");
  const rawVideo = path.join(render, "characters-video-raw.mp4");
  const mixReportPath = path.join(output, "audio-mix-qa.json");
  const videoReportPath = path.join(output, "video-qa.json");
  const reportPath = path.join(output, "audio-video-qa.json");

  await execFileAsync("ffmpeg", [
    "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
    "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
    "-t", "1", "-c:a", "pcm_s16le", silentBed
  ], { timeout: 30000 });

  const lufsBefore = await measureLufs(voiceTrack);
  const rawVoiceSilence = await measureSilence(voiceTrack);
  const rawVoicePeak = await measurePeakAmplitude(voiceTrack);
  const mix = await mixAudioForVideo({
    videoPath: rawVideo,
    voiceoverPath: voiceTrack,
    musicPath: silentBed,
    soundEffects: [],
    outputPath: mixedAudio
  });
  await fs.writeFile(mixReportPath, JSON.stringify(mix, null, 2) + "\n", "utf8");
  const lufsAfter = await measureLufs(mixedAudio);
  const mixedAudioSilence = await measureSilence(mixedAudio);
  const mixedAudioPeak = await measurePeakAmplitude(mixedAudio);
  await execFileAsync("ffmpeg", [
    "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
    "-i", mixedAudio, "-map", "0:a:0", "-codec:a", "libmp3lame",
    "-b:a", "192k", "-ar", "48000", "-ac", "2", finalMixedAudioMp3
  ], { timeout: 180000 });
  const finalMixedAudioMp3Sha256 = await sha256(finalMixedAudioMp3);

  await execFileAsync("ffmpeg", [
    "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
    "-i", rawVideo, "-i", mixedAudio,
    "-map", "0:v:0", "-map", "1:a:0",
    "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
    "-ar", "48000", "-ac", "2", "-shortest",
    "-movflags", "+faststart", finalVideo
  ], { timeout: 180000 });

  const videoQa = await inspectVideoQuality({ inputPath: finalVideo });
  await fs.writeFile(videoReportPath, JSON.stringify(videoQa, null, 2) + "\n", "utf8");
  const avDifference = Number(videoQa.measurements.avDurationDifferenceSeconds);
  const chunkHashes = [];
  for (const chunk of manifest.completedChunks ?? []) {
    const wavPath = path.resolve(source, chunk.wav.path);
    const mp3Path = path.resolve(source, chunk.mp3.path);
    chunkHashes.push({
      chunkId: chunk.chunkId,
      wavSha256: await sha256(wavPath),
      mp3Sha256: await sha256(mp3Path)
    });
  }
  const frameDir = path.join(render, "frames");
  const frames = (await fs.readdir(frameDir)).filter(name => /^frame_\d+\.png$/.test(name)).sort();
  const frameHashes = [];
  for (const name of frames) {
    frameHashes.push({ file: name, sha256: await sha256(path.join(frameDir, name)) });
  }
  const rawSilencePass = rawVoiceSilence.maxSilenceSegmentSeconds <= 0.45;
  const peakPass = rawVoicePeak < 0.95 && mixedAudioPeak < 0.95;
  const lufsRange = value => value >= -23 && value <= -14;
  const lufsWarnings = [];
  if (!lufsRange(lufsBefore)) lufsWarnings.push("LUFS_BEFORE_OUTSIDE_ADVISORY_RANGE");
  if (!lufsRange(lufsAfter)) lufsWarnings.push("LUFS_AFTER_OUTSIDE_ADVISORY_RANGE");
  const captionSafeArea = renderReport.captionSafeArea ?? null;
  const report = {
    schemaVersion: 1,
    episodeId: manifest.episodeId,
    status: mix.passed && videoQa.passed && rawSilencePass && peakPass ? "pass" : "fail",
    passed: Boolean(mix.passed && videoQa.passed && rawSilencePass && peakPass),
    video: { path: finalVideo, sha256: await sha256(finalVideo) },
    finalMixedAudioMp3: { path: finalMixedAudioMp3, sha256: finalMixedAudioMp3Sha256 },
    voiceTrack: { path: voiceTrack, sha256: await sha256(voiceTrack) },
    audioMix: mix,
    videoQa,
    audioMeasurements: {
      rawVoiceTrack: {
        maxSilenceSegmentSeconds: rawVoiceSilence.maxSilenceSegmentSeconds,
        silenceSegments: rawVoiceSilence.segments,
        peakAmplitude: rawVoicePeak,
        peakPass: rawVoicePeak < 0.95,
        maxSilenceLimitSeconds: 0.45
      },
      finalMixedTrack: {
        maxSilenceSegmentSeconds: mixedAudioSilence.maxSilenceSegmentSeconds,
        silenceSegments: mixedAudioSilence.segments,
        peakAmplitude: mixedAudioPeak,
        peakPass: mixedAudioPeak < 0.95,
        maxSilenceLimitSeconds: mix.limits.maxSilenceSegmentSeconds
      }
    },
    lufs: {
      before: lufsBefore,
      after: lufsAfter,
      delta: Number((lufsAfter - lufsBefore).toFixed(3)),
      advisoryRange: { minimum: -23, maximum: -14 },
      withinAdvisoryRange: { before: lufsRange(lufsBefore), after: lufsRange(lufsAfter) },
      warnings: lufsWarnings
    },
    captionSafeArea,
    avDurationDifferenceSeconds: avDifference,
    audioQaMaximumSilenceSeconds: mix.limits.maxSilenceSegmentSeconds,
    videoQaMaximumSilenceSeconds: videoQa.limits.maxSilenceSegmentSeconds,
    chunkFingerprints: chunkHashes,
    frameFingerprints: frameHashes,
    frameCount: frames.length,
    inferenceWallSeconds: manifest.measurementSummary.totalInferenceWallSeconds
  };
  await fs.writeFile(reportPath, JSON.stringify(report, null, 2) + "\n", "utf8");
  process.stdout.write(
    "AUDIO_VIDEO_QA_" + report.status.toUpperCase() +
    " episode=" + manifest.episodeId +
    " segments=" + chunkHashes.length +
    " frames=" + frames.length +
    " av_diff_s=" + avDifference.toFixed(6) +
    " lufs_before=" + lufsBefore.toFixed(2) +
    " lufs_after=" + lufsAfter.toFixed(2) +
    " raw_silence_s=" + rawVoiceSilence.maxSilenceSegmentSeconds.toFixed(6) +
    " mixed_silence_s=" + mixedAudioSilence.maxSilenceSegmentSeconds.toFixed(6) +
    " raw_peak=" + rawVoicePeak.toFixed(6) +
    " mixed_peak=" + mixedAudioPeak.toFixed(6) +
    " video_sha256=" + report.video.sha256 + "\n"
  );
  return report.passed ? 0 : 2;
}

run().then(code => { process.exitCode = code; }).catch(error => {
  const detail = String(error?.message ?? error ?? "UNKNOWN")
    .replace(/[^\x20-\x7E]/g, " ")
    .replace(/\s+/g, " ")
    .slice(0, 480);
  const errorType = String(error?.name ?? "Error").replace(/[^A-Za-z0-9_-]/g, "").slice(0, 40);
  process.stdout.write("AUDIO_VIDEO_QA_FAIL code=Q900 type=" + errorType + " detail=" + detail + "\n");
  process.exitCode = 2;
});
