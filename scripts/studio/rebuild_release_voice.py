#!/usr/bin/env python3
"""Rebuild a diagnostic voice-only PCM track from pinned release MP3s and timeline."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path
from typing import Any

CURRENT_STAGE = "startup"


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("JSON_OBJECT_REQUIRED")
    return value


def build_filtergraph(segments: list[dict[str, Any]], total_duration: float) -> str:
    if len(segments) != 8 or not math.isfinite(total_duration) or total_duration <= 0:
        raise ValueError("TIMELINE_SHAPE_REJECT")
    chains: list[str] = []
    labels: list[str] = []
    for index, item in enumerate(segments):
        start = float(item["startSeconds"])
        if not math.isfinite(start) or start < 0:
            raise ValueError("TIMELINE_START_REJECT")
        delay_ms = round(start * 1000)
        label = f"seg{index}"
        chains.append(
            f"[{index}:a]aresample=24000,aformat=sample_fmts=fltp:channel_layouts=mono,"
            f"adelay=delays={delay_ms}:all=1[{label}]"
        )
        labels.append(f"[{label}]")
    chains.append(
        "".join(labels)
        + "amix=inputs=8:duration=longest:dropout_transition=0:normalize=0,"
        + f"atrim=duration={total_duration:.6f},asetpts=PTS-STARTPTS[out]"
    )
    return ";".join(chains)


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        check=True, capture_output=True, text=True, timeout=60,
    )
    duration = float(result.stdout.strip())
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("MEDIA_DURATION_INVALID")
    return duration


def rebuild(release_dir: Path, output: Path) -> dict[str, Any]:
    global CURRENT_STAGE
    CURRENT_STAGE = "manifest_and_timeline"
    manifest = load(release_dir / "manifest.json")
    timeline = load(release_dir / "timeline.json")
    chunks = manifest.get("completedChunks", [])
    segments = timeline.get("segments", [])
    expected_ids = [f"chunk-{index:02d}" for index in range(1, 9)]
    if (
        [item.get("chunkId") for item in chunks] != expected_ids
        or [row.get("chunkId") for row in segments] != expected_ids
    ):
        raise ValueError("RELEASE_TRACK_ORDER_REJECT")
    pause = float(timeline.get("interChunkPauseSeconds", -1))
    if not math.isfinite(pause) or pause < 0:
        raise ValueError("TIMELINE_PAUSE_INVALID")

    for index, row in enumerate(segments):
        start = float(row["startSeconds"])
        duration = float(row["durationSeconds"])
        if not math.isfinite(start) or not math.isfinite(duration) or duration <= 0:
            raise ValueError("TIMELINE_SEGMENT_INVALID")
        if index == 0:
            if abs(start) > 0.002:
                raise ValueError("TIMELINE_FIRST_SEGMENT_OFFSET_REJECT")
        else:
            prior = segments[index - 1]
            gap = start - float(prior["startSeconds"]) - float(prior["durationSeconds"])
            if abs(gap - pause) > 0.01:
                raise ValueError("TIMELINE_INTER_CHUNK_PAUSE_REJECT")

    mp3_paths: list[Path] = []
    input_durations: list[float] = []
    CURRENT_STAGE = "mp3_fingerprint_and_duration"
    for row, chunk in zip(segments, chunks):
        path = release_dir / "audio" / (row["chunkId"] + ".mp3")
        metadata = chunk.get("mp3", {})
        payload = path.read_bytes()
        if (
            len(payload) != metadata.get("sizeBytes")
            or hashlib.sha256(payload).hexdigest() != metadata.get("sha256")
        ):
            raise ValueError("RELEASE_MP3_FINGERPRINT_REJECT")
        duration = probe_duration(path)
        if abs(duration - float(row["durationSeconds"])) > 0.05:
            raise ValueError("TIMELINE_MP3_DURATION_REJECT")
        mp3_paths.append(path)
        input_durations.append(duration)

    CURRENT_STAGE = "video_duration_sync"
    video = release_dir / "alif-episode-v1.mp4"
    video_duration = probe_duration(video)
    total_duration = float(timeline["durationSeconds"])
    if abs(video_duration - total_duration) > 0.15:
        raise ValueError("TIMELINE_VIDEO_DURATION_REJECT")

    output.parent.mkdir(parents=True, exist_ok=True)
    CURRENT_STAGE = "ffmpeg_voice_rebuild"
    graph = build_filtergraph(segments, total_duration)
    command = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y"]
    for path in mp3_paths:
        command.extend(["-i", str(path)])
    command.extend([
        "-filter_complex", graph, "-map", "[out]", "-vn",
        "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", str(output),
    ])
    subprocess.run(command, check=True, capture_output=True, timeout=180)
    CURRENT_STAGE = "rebuilt_voice_duration"
    measured = probe_duration(output)
    if abs(measured - total_duration) > 0.02:
        raise ValueError("REBUILT_VOICE_DURATION_REJECT")
    return {
        "schemaVersion": 1,
        "source": "owner-approved alif-episode-v1 Release MP3 segments",
        "timelineDurationSeconds": total_duration,
        "videoDurationSeconds": video_duration,
        "avDurationDifferenceSeconds": round(abs(video_duration - total_duration), 6),
        "interChunkPauseSeconds": pause,
        "segmentCount": len(mp3_paths),
        "segmentIds": expected_ids,
        "mp3DurationsSeconds": [round(value, 6) for value in input_durations],
        "rebuiltVoiceDurationSeconds": measured,
        "outputSha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "outputSizeBytes": output.stat().st_size,
        "internalSilenceTrimmed": False,
        "normalizationApplied": False,
        "limiterApplied": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--release-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        report = rebuild(args.release_dir.resolve(), args.output.resolve())
        destination = args.report or args.output.with_suffix(".report.json")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
            encoding="ascii",
        )
        print(
            "RELEASE_VOICE_TRACK_READY "
            f"segments={report['segmentCount']} duration={report['rebuiltVoiceDurationSeconds']:.6f} "
            f"av_delta={report['avDurationDifferenceSeconds']:.6f} sha256={report['outputSha256']}"
        )
        return 0
    except Exception as exc:
        print(f"RELEASE_VOICE_TRACK_FAIL stage={CURRENT_STAGE} error_type={type(exc).__name__}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
