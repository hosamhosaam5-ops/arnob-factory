#!/usr/bin/env node
// Assemble a Proof 1.5 clip from rendered frames and run the existing
// Video QA (inspectVideoQuality) and Audio Mix QA (mixAudioForVideo).
import { promises as fs } from "node:fs";
import path from "node:path";
import { promisify } from "node:util";
import { execFile } from "node:child_process";
import { mixAudioForVideo } from "../../../src/production/audio-mixer.js";
import { inspectVideoQuality } from "../../../src/production/video-qa.js";

const execFileAsync = promisify(execFile);

function arg(name) {
  const index = process.argv.indexOf(name);
  if (index < 0 || !process.argv[index + 1]) throw new Error(`missing ${name}`);
  return process.argv[index + 1];
}

async function run() {
  const framesDir = path.resolve(arg("--frames"));
  const voice = path.resolve(arg("--voice"));
  const music = path.resolve(arg("--music"));
  const outDir = path.resolve(arg("--out"));
  const label = arg("--label");
  await fs.mkdir(outDir, { recursive: true });
  const frameEntries = (await fs.readdir(framesDir).catch(() => []))
    .filter(entry => /^frame_\d{4}\.png$/.test(entry)).sort();
  if (frameEntries.length === 0) {
    const all = await fs.readdir(framesDir).catch(() => ["<unreadable>"]);
    throw new Error(
      `no frame_####.png sequence in ${framesDir}; entries=[${all.join(",")}] ` +
      "(render step wrote no frames; check its log for a swallowed Blender error)");
  }
  process.stdout.write(
    `PROOF15_FRAMES count=${frameEntries.length} first=${frameEntries[0]} ` +
    `last=${frameEntries[frameEntries.length - 1]}\n`);
  const rawVideo = path.join(outDir, `${label}-raw.mp4`);
  const mixedAudio = path.join(outDir, `${label}-mix.wav`);
  const finalVideo = path.join(outDir, `${label}.mp4`);

  await execFileAsync("ffmpeg", [
    "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
    "-framerate", "24",
    "-i", path.join(framesDir, "frame_%04d.png"),
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24",
    "-movflags", "+faststart", rawVideo
  ], { timeout: 300000 });

  const mix = await mixAudioForVideo({
    videoPath: rawVideo,
    voiceoverPath: voice,
    musicPath: music,
    soundEffects: [],
    outputPath: mixedAudio
  });

  await execFileAsync("ffmpeg", [
    "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
    "-i", rawVideo, "-i", mixedAudio,
    "-map", "0:v:0", "-map", "1:a:0",
    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
    "-ar", "48000", "-ac", "2", "-shortest",
    "-movflags", "+faststart", finalVideo
  ], { timeout: 300000 });

  const videoQa = await inspectVideoQuality({ inputPath: finalVideo });
  const timings = JSON.parse(
    await fs.readFile(path.join(framesDir, "render-timings.json"), "utf8")
  );
  const report = {
    schemaVersion: 1,
    proof: "arnob-3d-proof15",
    label,
    passed: Boolean(mix.passed && videoQa.passed),
    audioMixQa: mix,
    videoQa,
    render: timings
  };
  await fs.writeFile(
    path.join(outDir, `${label}-qa.json`), JSON.stringify(report, null, 2) + "\n", "utf8"
  );
  process.stdout.write(
    `PROOF15_QA_${report.passed ? "PASS" : "FAIL"} label=${label}` +
    ` mean_s_per_frame=${timings.meanSecondsPerFrame}` +
    ` av_diff_s=${videoQa.measurements.avDurationDifferenceSeconds}\n`
  );
  return report.passed ? 0 : 2;
}

run().then(
  code => { process.exitCode = code; },
  error => {
    const detail = [error.message, error.stderr, error.stdout]
      .filter(Boolean).join(" | ").replace(/\s+/g, " ").slice(-600);
    process.stdout.write(
      `PROOF15_QA_FAIL code=${error.code ?? "ERROR"} reason=${detail}\n`);
    process.exitCode = 2;
  }
);
