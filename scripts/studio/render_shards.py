#!/usr/bin/env python3
"""Deterministic, resumable 3-shard frame rendering benchmark for fixed ALIF media."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import render_character_episode as engine  # noqa: E402

FPS = engine.FPS
EXPECTED_FRAMES = 535
PRODUCTION_FRAMES = 7200


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".pending")
    temporary.write_text(json.dumps(data, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
    temporary.replace(path)


def stage_wav_only_input(input_dir: Path, work_dir: Path) -> Path:
    """Expose only manifest-approved WAVs to the existing strict renderer."""
    manifest_path = input_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    chunks = manifest.get("completedChunks", [])
    if not isinstance(chunks, list) or not chunks:
        raise RuntimeError("source_chunks_missing")

    staged = work_dir / "wav-only-input"
    staged_chunks = staged / "chunks"
    staged_chunks.mkdir(parents=True, exist_ok=True)
    shutil.copy2(manifest_path, staged / "manifest.json")

    for item in chunks:
        relative = Path(str(item.get("wav", {}).get("path", "")))
        if relative.is_absolute() or relative.parent != Path("chunks") or relative.name in ("", ".", ".."):
            raise RuntimeError("source_wav_path_invalid")
        source = input_dir / relative
        if not source.is_file():
            raise FileNotFoundError("source_wav_missing")
        target = staged / relative
        if target.exists() or target.is_symlink():
            raise RuntimeError("staged_source_path_collision")
        target.symlink_to(source.resolve())

    return staged


def source_timeline(input_dir: Path, work_dir: Path):
    staged_input = stage_wav_only_input(input_dir, work_dir)
    manifest, chunks, sources = engine.load_sources(staged_input)
    before = [sha256(item) for item in sources]
    _, clip_rows, audio_duration, envelopes = engine.make_audio_timeline(
        staged_input, work_dir, manifest, chunks, sources
    )
    after = [sha256(item) for item in sources]
    if before != after:
        raise RuntimeError("source_pcm_fingerprint_changed")
    scenes = []
    cursor = 0.0
    for index, (item, clip, envelope) in enumerate(zip(chunks, clip_rows, envelopes)):
        duration = float(clip["processedDurationSeconds"])
        scenes.append({
            "index": index + 1,
            "chunkId": item["chunkId"],
            "speakerId": item["speakerId"],
            "text": item["text"],
            "startSeconds": round(cursor, 6),
            "durationSeconds": duration,
            "endSeconds": round(cursor + duration, 6),
            "envelope": envelope["values"],
        })
        cursor += duration
        if index < len(chunks) - 1:
            cursor += engine.PAUSE_SECONDS
    if abs(cursor - audio_duration) > 0.03:
        raise RuntimeError("scene_timeline_duration_mismatch")
    return scenes, clip_rows, audio_duration, sha256(input_dir / "manifest.json")


def build_tasks(
    scenes: list[dict],
    duration: float,
    renderer_sha: str,
    frame_count: int | None = None,
) -> list[dict]:
    boundaries = [scene["startSeconds"] for scene in scenes]
    natural_frame_count = math.ceil(duration * FPS)
    requested_frame_count = natural_frame_count if frame_count is None else frame_count
    if requested_frame_count < natural_frame_count or requested_frame_count < 1:
        raise RuntimeError("requested_frame_window_shorter_than_audio")
    if abs(requested_frame_count / FPS - duration) > 0.15:
        raise RuntimeError("audio_video_duration_delta_exceeds_limit")
    tasks = []
    for frame in range(1, requested_frame_count + 1):
        global_time = (frame - 1) / FPS
        scene_index = max(i for i, start in enumerate(boundaries) if start <= global_time)
        scene = scenes[scene_index]
        local_time = global_time - scene["startSeconds"]
        values = scene["envelope"]
        if local_time < 0 or local_time >= scene["durationSeconds"]:
            level = 0.0
        else:
            env_index = min(len(values) - 1, max(0, int(local_time * FPS)))
            level = values[env_index]
        identity = {
            "frame": frame,
            "sceneIndex": scene_index,
            "speakerId": scene["speakerId"],
            "textSha256": hashlib.sha256(scene["text"].encode("utf-8")).hexdigest(),
            "globalTime": round(global_time, 12),
            "localTime": round(local_time, 12),
            "duration": round(scene["durationSeconds"], 12),
            "level": round(level, 12),
            "rendererSha256": renderer_sha,
        }
        key = hashlib.sha256(
            json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("ascii")
        ).hexdigest()
        tasks.append({
            "frame": frame,
            "sceneIndex": scene_index,
            "scene": {"speakerId": scene["speakerId"], "text": scene["text"]},
            "globalTime": global_time,
            "localTime": local_time,
            "duration": scene["durationSeconds"],
            "level": level,
            "taskKey": key,
        })
    return tasks


def render_one(task: dict, output: Path) -> dict:
    started = time.perf_counter()
    output.parent.mkdir(parents=True, exist_ok=True)
    svg = engine.svg_frame(
        task["scene"],
        task["sceneIndex"],
        task["globalTime"],
        task["level"],
        include_text=False,
        local_time=task["localTime"],
        scene_duration=task["duration"],
    )
    svg_path = output.with_suffix(".svg")
    svg_path.write_text(svg, encoding="utf-8")
    engine.rasterize(svg_path, output)
    engine.draw_arabic_overlay(task["scene"], output)
    return {
        "frame": task["frame"],
        "taskKey": task["taskKey"],
        "sha256": sha256(output),
        "sizeBytes": output.stat().st_size,
        "wallSeconds": round(time.perf_counter() - started, 6),
    }


def render_shard(payload: tuple[list[dict], str]) -> list[dict]:
    tasks, directory = payload
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    records = []
    for task in tasks:
        records.append(render_one(task, root / f"frame_{task['frame']:06d}.png"))
    return records


def hashes(directory: Path) -> dict[str, dict]:
    return {
        path.name: {"sha256": sha256(path), "sizeBytes": path.stat().st_size}
        for path in sorted(directory.glob("frame_*.png"))
    }


def compare(first: dict[str, dict], second: dict[str, dict]) -> dict[str, Any]:
    common = set(first) & set(second)
    mismatches = sum(first[name]["sha256"] != second[name]["sha256"] for name in common)
    return {
        "firstCount": len(first),
        "secondCount": len(second),
        "compared": len(common),
        "mismatched": mismatches,
        "missing": abs(len(first) - len(second)),
        "equal": len(first) == len(second) == len(common) and mismatches == 0,
    }


def read_baseline(directory: Path) -> dict[str, dict]:
    report = json.loads((directory / "frame-hashes.json").read_text(encoding="utf-8"))
    rows = {
        Path(item["path"]).name: {"sha256": item["sha256"], "sizeBytes": item["sizeBytes"]}
        for item in report["frames"]
    }
    if report.get("frameCount") != EXPECTED_FRAMES or len(rows) != EXPECTED_FRAMES:
        raise RuntimeError("baseline_frame_manifest_count_mismatch")
    return rows


def save_checkpoint(path: Path, records: list[dict]) -> None:
    write_json(path, {
        "schemaVersion": 1,
        "frameCount": len(records),
        "frames": [
            {key: row[key] for key in ("frame", "taskKey", "sha256", "sizeBytes")}
            for row in sorted(records, key=lambda item: item["frame"])
        ],
    })


def restore_checkpoint(tasks: list[dict], source_dir: Path, destination_frames: Path) -> dict[str, int]:
    checkpoint_path = source_dir / "checkpoint.json"
    if not checkpoint_path.is_file():
        return {"restored": 0, "rendered": len(tasks)}
    checkpoint = json.loads(checkpoint_path.read_text(encoding="ascii"))
    saved = {item["frame"]: item for item in checkpoint.get("frames", [])}
    restored = 0
    destination_frames.mkdir(parents=True, exist_ok=True)
    for task in tasks:
        row = saved.get(task["frame"])
        source = source_dir / "frames" / f"frame_{task['frame']:06d}.png"
        if (
            row is None
            or row.get("taskKey") != task["taskKey"]
            or not source.is_file()
            or sha256(source) != row.get("sha256")
        ):
            continue
        shutil.copy2(source, destination_frames / source.name)
        restored += 1
    return {"restored": restored, "rendered": len(tasks) - restored}


def fill_cache(tasks: list[dict], source_frames: Path, cache_dir: Path) -> dict[str, int]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    hits = misses = 0
    for task in tasks:
        source = source_frames / f"frame_{task['frame']:06d}.png"
        cached = cache_dir / f"{task['taskKey']}.png"
        metadata = cache_dir / f"{task['taskKey']}.json"
        valid = False
        if cached.is_file() and metadata.is_file():
            record = json.loads(metadata.read_text(encoding="ascii"))
            valid = record.get("taskKey") == task["taskKey"] and record.get("frameSha256") == sha256(cached)
        if valid:
            hits += 1
            continue
        if not source.is_file():
            raise FileNotFoundError("cache_source_missing")
        shutil.copy2(source, cached)
        write_json(metadata, {"taskKey": task["taskKey"], "frameSha256": sha256(cached)})
        misses += 1
    return {"hits": hits, "misses": misses}


def replay_cache(tasks: list[dict], cache_dir: Path, output_frames: Path) -> dict[str, int]:
    output_frames.mkdir(parents=True, exist_ok=True)
    hits = misses = 0
    for task in tasks:
        cached = cache_dir / f"{task['taskKey']}.png"
        metadata = cache_dir / f"{task['taskKey']}.json"
        if not cached.is_file() or not metadata.is_file():
            misses += 1
            continue
        row = json.loads(metadata.read_text(encoding="ascii"))
        if row.get("taskKey") != task["taskKey"] or row.get("frameSha256") != sha256(cached):
            misses += 1
            continue
        shutil.copy2(cached, output_frames / f"frame_{task['frame']:06d}.png")
        hits += 1
    return {"hits": hits, "misses": misses}


def preview_set(frames_dir: Path, output_dir: Path, frame_count: int) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)
    indexes = sorted(set((1, max(1, round(frame_count / 3)), max(1, round(2 * frame_count / 3)), frame_count)))
    for index in indexes:
        shutil.copy2(
            frames_dir / f"frame_{index:06d}.png",
            output_dir / f"storyboard-{index:06d}.png",
        )
    return len(indexes)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--baseline-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    stage = "input_validation"
    try:
        if not 1 <= args.workers <= 3:
            raise ValueError("workers_out_of_range")
        output = args.output_dir.resolve()
        output.mkdir(parents=True, exist_ok=True)
        baseline = read_baseline(args.baseline_dir.resolve())
        if len(baseline) != EXPECTED_FRAMES:
            raise RuntimeError("unexpected_baseline_frame_count")
        renderer_inputs = (
            sha256(Path(__file__)) + sha256(ROOT / "scripts" / "render_character_episode.py")
        ).encode("ascii")
        engine_sha = hashlib.sha256(renderer_inputs).hexdigest()
        stage = "source_timeline"
        scenes, clips, audio_duration, manifest_sha = source_timeline(
            args.input_dir.resolve(), output / "audio-work"
        )
        stage = "frame_tasks"
        video_duration = len(baseline) / FPS
        av_duration_difference = abs(video_duration - audio_duration)
        if av_duration_difference > 0.15:
            raise RuntimeError("audio_video_duration_delta_exceeds_limit")
        tasks = build_tasks(scenes, audio_duration, engine_sha, frame_count=len(baseline))
        print(
            "RENDER_WINDOW_GATE status=PASS "
            f"baseline_frames={len(baseline)} natural_frames={math.ceil(audio_duration * FPS)} "
            f"audio_video_delta_ms={round(av_duration_difference * 1000)} max_delta_ms=150"
        )
        if len(tasks) != EXPECTED_FRAMES:
            raise RuntimeError("unexpected_run8_task_count")

        stage = "serial_render"
        serial_dir = output / "serial"
        serial_frames = serial_dir / "frames"
        serial_started = time.perf_counter()
        serial_records = render_shard((tasks, str(serial_frames)))
        serial_wall = time.perf_counter() - serial_started
        save_checkpoint(serial_dir / "checkpoint.json", serial_records)
        serial_hashes = hashes(serial_frames)

        stage = "parallel_render"
        parallel_dir = output / "parallel"
        parallel_frames = parallel_dir / "frames"
        shard_root = parallel_dir / "shards"
        payloads = [
            (tasks[index::args.workers], str(shard_root / f"shard-{index:02d}"))
            for index in range(args.workers)
        ]
        parallel_started = time.perf_counter()
        with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers) as executor:
            groups = list(executor.map(render_shard, payloads))
        parallel_wall = time.perf_counter() - parallel_started
        parallel_records = [row for group in groups for row in group]
        parallel_frames.mkdir(parents=True, exist_ok=True)
        for index in range(args.workers):
            for source in sorted((shard_root / f"shard-{index:02d}").glob("frame_*.png")):
                shutil.copy2(source, parallel_frames / source.name)
        save_checkpoint(parallel_dir / "checkpoint.json", parallel_records)
        parallel_hashes = hashes(parallel_frames)

        serial_parallel = compare(serial_hashes, parallel_hashes)
        serial_baseline = compare(serial_hashes, baseline)
        parallel_baseline = compare(parallel_hashes, baseline)

        stage = "cache_fill"
        cache_dir = output / "frame-cache"
        cache_started = time.perf_counter()
        cache_fill = fill_cache(tasks, parallel_frames, cache_dir)
        cache_fill_wall = time.perf_counter() - cache_started
        stage = "cache_replay"
        replay_dir = output / "cache-replay" / "frames"
        replay_started = time.perf_counter()
        cache_replay = replay_cache(tasks, cache_dir, replay_dir)
        cache_replay_wall = time.perf_counter() - replay_started
        cache_equal = compare(parallel_hashes, hashes(replay_dir))

        stage = "partial_checkpoint_resume"
        resume_started = time.perf_counter()
        resume_seed_dir = output / "resume-seed"
        resume_seed_frames = resume_seed_dir / "frames"
        resume_seed_frames.mkdir(parents=True, exist_ok=True)
        seeded_count = max(1, len(tasks) // 2)
        seeded_records = sorted(parallel_records, key=lambda row: row["frame"])[:seeded_count]
        for row in seeded_records:
            name = f"frame_{row['frame']:06d}.png"
            shutil.copy2(parallel_frames / name, resume_seed_frames / name)
        save_checkpoint(resume_seed_dir / "checkpoint.json", seeded_records)

        resume_frames = output / "resume-check" / "frames"
        resume = restore_checkpoint(tasks, resume_seed_dir, resume_frames)
        missing_tasks = [
            task for task in tasks
            if not (resume_frames / f"frame_{task['frame']:06d}.png").is_file()
        ]
        resumed_records = seeded_records + (
            render_shard((missing_tasks, str(resume_frames))) if missing_tasks else []
        )
        save_checkpoint(output / "resume-check" / "checkpoint.json", resumed_records)
        resume_wall = time.perf_counter() - resume_started
        resume_equal = compare(parallel_hashes, hashes(resume_frames))

        stage = "report"
        previews = preview_set(parallel_frames, output / "storyboard", len(tasks))
        cpu_count = os.cpu_count() or 1
        resource = __import__("resource")
        parent_peak_rss = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        worker_peak_rss = int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
        peak_rss = max(parent_peak_rss, worker_peak_rss)
        disk = shutil.disk_usage(output)
        serial_estimate = serial_wall / len(tasks) * PRODUCTION_FRAMES / 60
        parallel_estimate = parallel_wall / len(tasks) * PRODUCTION_FRAMES / 60
        status = "PASS" if (
            serial_parallel["equal"] and serial_baseline["equal"] and parallel_baseline["equal"]
            and cache_equal["equal"] and resume_equal["equal"]
            and cache_replay["hits"] == len(tasks) and cache_fill["misses"] == len(tasks)
            and resume["restored"] > 0 and resume["rendered"] > 0
            and resume["restored"] + resume["rendered"] == len(tasks)
            and len(resumed_records) == len(tasks)
        ) else "FAIL"
        report = {
            "schemaVersion": 1,
            "status": status,
            "manifestSha256": manifest_sha,
            "sourceChunkCount": len(clips),
            "frames": len(tasks),
            "audioDurationSeconds": round(audio_duration, 6),
            "videoDurationSeconds": round(video_duration, 6),
            "avDurationDifferenceSeconds": round(av_duration_difference, 6),
            "maxAvDurationDifferenceSeconds": 0.15,
            "workers": args.workers,
            "cpuCount": cpu_count,
            "serialWallSeconds": round(serial_wall, 3),
            "parallelWallSeconds": round(parallel_wall, 3),
            "serialSecondsPerFrame": round(serial_wall / len(tasks), 6),
            "parallelSecondsPerFrame": round(parallel_wall / len(tasks), 6),
            "fiveMinute7200FrameEstimate": {
                "serialMinutes": round(serial_estimate, 3),
                "parallelMinutes": round(parallel_estimate, 3),
                "measured": False,
                "method": "linear extrapolation from 535 Run 8 frames; excludes encoding, QA and TTS",
            },
            "comparisons": {
                "serialVsParallel": serial_parallel,
                "serialVsRun8": serial_baseline,
                "parallelVsRun8": parallel_baseline,
                "cacheReplay": cache_equal,
                "checkpointResume": resume_equal,
            },
            "frameCache": {
                "fill": cache_fill,
                "replay": cache_replay,
                "fillWallSeconds": round(cache_fill_wall, 3),
                "replayWallSeconds": round(cache_replay_wall, 3),
                "cachedBytes": sum(p.stat().st_size for p in cache_dir.glob("*.png")),
            },
            "resume": {
                **resume,
                "seededCheckpointFrames": seeded_count,
                "finalCheckpointFrames": len(resumed_records),
                "resumeWallSeconds": round(resume_wall, 3),
            },
            "memoryAndDisk": {
                "parentPeakRssKiB": parent_peak_rss,
                "workerMaxPeakRssKiB": worker_peak_rss,
                "observedMaxProcessRssKiB": peak_rss,
                "diskFreeBytesAfter": disk.free,
                "diskTotalBytes": disk.total,
            },
            "storyboardFrames": previews,
            "sourcePcmUnmodified": True,
        }
        write_json(output / "render-shards-report.json", report)
        write_json(serial_dir / "frame-hashes.json", {"frames": serial_hashes})
        write_json(parallel_dir / "frame-hashes.json", {"frames": parallel_hashes})
        summary = {
            "status": status,
            "frames": len(tasks),
            "audio_duration_seconds": round(audio_duration, 6),
            "video_duration_seconds": round(video_duration, 6),
            "av_duration_difference_seconds": round(av_duration_difference, 6),
            "workers": args.workers,
            "serial_seconds": report["serialWallSeconds"],
            "parallel_seconds": report["parallelWallSeconds"],
            "serial_parallel_mismatches": serial_parallel["mismatched"],
            "serial_run8_mismatches": serial_baseline["mismatched"],
            "parallel_run8_mismatches": parallel_baseline["mismatched"],
            "cache_hits": cache_replay["hits"],
            "resume_restored": resume["restored"],
            "resume_rendered": resume["rendered"],
            "storyboard_frames": previews,
            "peak_rss_kib": peak_rss,
            "parent_peak_rss_kib": parent_peak_rss,
            "worker_max_peak_rss_kib": worker_peak_rss,
            "disk_free_bytes": disk.free,
            "serial_7200_frame_minutes_estimate": round(serial_estimate, 3),
            "parallel_7200_frame_minutes_estimate": round(parallel_estimate, 3),
        }
        print("RENDER_SHARDS_RESULT " + json.dumps(summary, ensure_ascii=True, sort_keys=True))
        return 0 if status == "PASS" else 1
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"RENDER_SHARDS_FAIL code=RENDER_OR_INPUT_ERROR stage={stage} error_type={type(exc).__name__}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
