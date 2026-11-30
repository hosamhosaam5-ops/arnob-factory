#!/usr/bin/env python3
"""Voice-first audio QA and a gain-only, sidechain-ducked reference mix."""
from __future__ import annotations
import argparse
import array
import hashlib
import json
import math
import re
import subprocess
import wave
from pathlib import Path

SILENCE_LIMIT = 0.5
SILENCE_NOISE = "-50dB"
PEAK_LIMIT = 0.95
LUFS_ACCEPTANCE_MIN = -23.0
LUFS_ACCEPTANCE_MAX = -14.0
MUSIC_GAIN_DB = -26.0
RATE = 48000

PEAK_EXCEPTION_FILE = Path(__file__).resolve().parents[2] / "studio" / "audio-peak-exceptions.json"


def peak_exception_for_episode(episode_id, exceptions_path=PEAK_EXCEPTION_FILE):
    if not episode_id:
        return None
    data = json.loads(Path(exceptions_path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schemaVersion") != 1 or not isinstance(data.get("exceptions"), list):
        raise ValueError("invalid_peak_exception_registry")
    for entry in data["exceptions"]:
        if not isinstance(entry, dict) or set(entry) != {"episodeId", "date", "name", "ownerAcknowledgment"}:
            raise ValueError("invalid_peak_exception_entry")
        if any(not isinstance(entry.get(k), str) or not entry[k].strip() for k in ("episodeId", "date", "name", "ownerAcknowledgment")):
            raise ValueError("invalid_peak_exception_entry")
        if entry["episodeId"] == episode_id:
            return {"episodeId": entry["episodeId"], "date": entry["date"], "name": entry["name"]}
    return None


def run(args, timeout=300):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=True)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=noprint_wrappers=1:nokey=1", str(path)], 60)
    value = float(out.stdout.strip())
    if not math.isfinite(value) or value <= 0:
        raise ValueError("invalid_duration")
    return value


def peak_pcm(path):
    with wave.open(str(path), "rb") as w:
        channels, rate, width, frames = w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getnframes()
        if width != 2:
            raise ValueError("unsupported_pcm_width")
        samples = array.array("h")
        samples.frombytes(w.readframes(frames))
        if __import__("sys").byteorder != "little":
            samples.byteswap()
    return {
        "peakAmplitude": round(max((abs(x) for x in samples), default=0) / 32768, 8),
        "sampleRate": rate, "channels": channels, "sampleWidthBytes": width,
        "samplesPerChannel": frames, "durationSeconds": round(frames / rate, 6),
    }


def silence_segments(log, total):
    output, pending = [], None
    for line in log.splitlines():
        start = re.search(r"silence_start:\s*(-?[0-9]+(?:\.[0-9]+)?)", line)
        end = re.search(r"silence_end:\s*(-?[0-9]+(?:\.[0-9]+)?)", line)
        if start:
            pending = float(start.group(1))
        if end and pending is not None:
            finish = float(end.group(1))
            match = re.search(r"silence_duration:\s*([0-9]+(?:\.[0-9]+)?)", line)
            length = float(match.group(1)) if match else max(0, finish - pending)
            output.append({"startSeconds": round(pending, 6), "endSeconds": round(finish, 6),
                           "durationSeconds": round(length, 6)})
            pending = None
    if pending is not None:
        output.append({"startSeconds": round(pending, 6), "endSeconds": round(total, 6),
                       "durationSeconds": round(max(0, total - pending), 6)})
    return output


def loudness(path):
    result = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
                  "-filter_complex", "ebur128=peak=true", "-f", "null", "-"], 120)
    integrated = re.search(r"Integrated loudness:\s*I:\s*(-?[0-9]+(?:\.[0-9]+)?)\s*LUFS", result.stderr)
    true_peak = re.search(r"True peak:\s*Peak:\s*(-?[0-9]+(?:\.[0-9]+)?)\s*dBFS", result.stderr)
    return {
        "integratedLufs": float(integrated.group(1)) if integrated else None,
        "truePeakDbfs": float(true_peak.group(1)) if true_peak else None,
    }


def inspect_voice(path):
    total = duration(path)
    silence = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
                   "-af", f"silencedetect=noise={SILENCE_NOISE}:d=0.02",
                   "-f", "null", "-"], 120)
    rows = silence_segments(silence.stderr, total)
    internal = [x for x in rows if x["startSeconds"] > .02 and x["endSeconds"] < total - .02]
    longest = max((x["durationSeconds"] for x in internal), default=0.0)
    return {
        **peak_pcm(path), **loudness(path),
        "longestInternalSilenceSeconds": round(longest, 6),
        "internalSilenceCount": len(internal), "internalSilences": internal,
        "voiceOnlySilencePass": longest < SILENCE_LIMIT,
        "silenceLimitSecondsExclusive": SILENCE_LIMIT, "silenceNoiseDb": SILENCE_NOISE,
    }


def choose_gain(integrated_lufs, sample_peak):
    """Advisory LUFS range; only a below-range gain may be applied, peak-guarded."""
    common = {
        "lufsAcceptanceRange": {
            "minimumInclusive": LUFS_ACCEPTANCE_MIN,
            "maximumInclusive": LUFS_ACCEPTANCE_MAX,
            "unit": "LUFS-I",
            "blockingGate": False,
            "isYouTubeSpecification": False,
        },
    }
    if (
        integrated_lufs is None
        or not isinstance(integrated_lufs, (int, float))
        or not math.isfinite(float(integrated_lufs))
    ):
        return {
            **common,
            "requestedGainDb": None,
            "appliedGainDb": 0.0,
            "predictedPeakAfterGain": None,
            "lufsRangeStatus": "unavailable",
            "lufsWarning": "lufs_unavailable",
        }

    measured = float(integrated_lufs)
    if LUFS_ACCEPTANCE_MIN <= measured <= LUFS_ACCEPTANCE_MAX:
        return {
            **common,
            "requestedGainDb": 0.0,
            "appliedGainDb": 0.0,
            "predictedPeakAfterGain": round(float(sample_peak), 8),
            "lufsRangeStatus": "in_range",
            "lufsWarning": None,
        }

    if measured > LUFS_ACCEPTANCE_MAX:
        return {
            **common,
            "requestedGainDb": 0.0,
            "appliedGainDb": 0.0,
            "predictedPeakAfterGain": round(float(sample_peak), 8),
            "lufsRangeStatus": "above_range",
            "lufsWarning": "lufs_above_acceptance_range_no_gain",
        }

    requested = LUFS_ACCEPTANCE_MIN - measured
    predicted = float(sample_peak) * (10 ** (requested / 20))
    allowed = math.isfinite(predicted) and predicted < PEAK_LIMIT
    return {
        **common,
        "requestedGainDb": round(requested, 6),
        "predictedPeakAfterGain": round(predicted, 8),
        "appliedGainDb": round(requested, 6) if allowed else 0.0,
        "lufsRangeStatus": "below_range",
        "lufsWarning": (
            "lufs_below_range_gain_applied"
            if allowed else "requested_gain_would_violate_peak_gate"
        ),
    }


def mix_audio(voice, music, output, total, voice_gain_db=0.0):
    graph = (
        f"[0:a]aresample={RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"volume={voice_gain_db:.6f}dB,apad,atrim=duration={total:.6f},asetpts=PTS-STARTPTS[vsrc];"
        "[vsrc]asplit=2[v][side];"
        f"[1:a]aresample={RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"volume={MUSIC_GAIN_DB:.6f}dB,apad,atrim=duration={total:.6f},asetpts=PTS-STARTPTS[m];"
        "[m][side]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=300:makeup=1:mix=1[d];"
        f"[v][d]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
        f"atrim=duration={total:.6f},asetpts=PTS-STARTPTS[o]"
    )
    if Path(output).exists():
        Path(output).unlink()
    run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
         "-i", str(voice), "-stream_loop", "-1", "-i", str(music),
         "-filter_complex", graph, "-map", "[o]", "-map_metadata", "-1",
         "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_s16le",
         "-t", f"{total:.6f}", str(output)], 300)


def build_reference_mix(voice, music, video, output_dir,
                        expected_music_sha256=None, episode_id=None):
    voice, music, video = Path(voice), Path(music), Path(video)
    for item in (voice, music, video):
        if not item.is_file() or item.stat().st_size == 0:
            raise FileNotFoundError("input_missing")
    music_sha = sha(music)
    if expected_music_sha256 and music_sha != expected_music_sha256:
        raise ValueError("music_sha_mismatch")
    before = inspect_voice(voice)
    gain = choose_gain(before["integratedLufs"], before["peakAmplitude"])
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    mixed = output_dir / "alif-reference-mix.wav"
    video_duration = duration(video)
    mix_audio(voice, music, mixed, video_duration, gain["appliedGainDb"])
    after = inspect_voice(mixed)
    delta = abs(video_duration - after["durationSeconds"])
    voice_peak_pass = before["peakAmplitude"] < PEAK_LIMIT
    peak_exception = peak_exception_for_episode(episode_id)
    report = {
        "schemaVersion": 1, "measurementOnly": True,
        "sourceVoiceSha256": sha(voice), "sourceMusicSha256": music_sha,
        "sourceVideoSha256": sha(video), "musicLicense": "CC0-1.0",
        "musicGainDb": MUSIC_GAIN_DB, "sidechainFilter": "sidechaincompress",
        "voiceOnlyBeforeMix": before, "gainDecision": gain, "mixedAudio": after,
        "lufsAcceptanceRange": gain["lufsAcceptanceRange"],
        "lufsRangeStatus": gain["lufsRangeStatus"],
        "lufsWarning": gain["lufsWarning"],
        "videoDurationSeconds": round(video_duration, 6),
        "avDurationDifferenceSeconds": round(delta, 6), "avDurationLimitSeconds": .15,
        "avDurationPass": delta <= .15,
        "peakLimitAmplitudeExclusive": PEAK_LIMIT,
        "voicePeakPass": voice_peak_pass,
        "voicePeakExceptionApplied": peak_exception,
        "voicePeakAcceptedForEpisode": voice_peak_pass or peak_exception is not None,
        "mixedPeakPass": after["peakAmplitude"] < PEAK_LIMIT,
        "overallPeakPass": (
            (voice_peak_pass or peak_exception is not None)
            and after["peakAmplitude"] < PEAK_LIMIT
        ),
        "voiceOnlySilencePass": before["voiceOnlySilencePass"],
        "mixedAudioSilenceIsNotUsedForVoiceGate": True,
        "output": {"fileName": mixed.name, "sha256": sha(mixed), "sizeBytes": mixed.stat().st_size},
    }
    (output_dir / "audio-engineer-report.json").write_text(
        json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice", type=Path, required=True)
    parser.add_argument("--music", type=Path, required=True)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-music-sha256")
    parser.add_argument("--episode-id")
    args = parser.parse_args()
    try:
        data = build_reference_mix(args.voice, args.music, args.video, args.output_dir,
                                   args.expected_music_sha256, args.episode_id)
        summary = {
            "voice_lufs_before": data["voiceOnlyBeforeMix"]["integratedLufs"],
            "requested_gain_db": data["gainDecision"]["requestedGainDb"],
            "lufs_min": LUFS_ACCEPTANCE_MIN, "lufs_max": LUFS_ACCEPTANCE_MAX,
            "lufs_range_status": data["lufsRangeStatus"],
            "lufs_warning": data["lufsWarning"],
            "applied_gain_db": data["gainDecision"]["appliedGainDb"],
            "voice_peak_before": data["voiceOnlyBeforeMix"]["peakAmplitude"],
            "mix_peak": data["mixedAudio"]["peakAmplitude"], "peak_limit": PEAK_LIMIT,
            "voice_peak_pass": data["voicePeakPass"],
            "mix_peak_pass": data["mixedPeakPass"],
            "overall_peak_pass": data["overallPeakPass"],
            "voice_longest_silence": data["voiceOnlyBeforeMix"]["longestInternalSilenceSeconds"],
            "silence_limit": SILENCE_LIMIT, "voice_silence_pass": data["voiceOnlySilencePass"],
            "av_delta": data["avDurationDifferenceSeconds"], "av_limit": .15,
            "av_pass": data["avDurationPass"],
        }
        print("AUDIO_ENGINEER_RESULT " + json.dumps(summary, ensure_ascii=True, sort_keys=True))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError, wave.Error):
        print("AUDIO_ENGINEER_FAIL code=INPUT_OR_MEDIA_ERROR")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
