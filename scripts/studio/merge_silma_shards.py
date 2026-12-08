#!/usr/bin/env python3
"""Merge validated SILMA shards with globally unique, content-verified media paths."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import wave
from pathlib import Path
from typing import Any


class MergeRejected(ValueError):
    def __init__(self, code: str, actual: int, expected: int, detail: str = "") -> None:
        self.code, self.actual, self.expected = code, actual, expected
        self.detail = detail
        super().__init__(f"{code} actual={actual} expected={expected}")


def reject(code: str, actual: int, expected: int, detail: str = "") -> None:
    raise MergeRejected(code, actual, expected, detail)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        reject("M001", 0, 1, "manifest_object")
    return value


def media_inventory(shard_dir: Path) -> tuple[list[Path], list[Path]]:
    wavs: list[Path] = []
    mp3s: list[Path] = []
    for directory_name in ("chunks", "mp3"):
        directory = shard_dir / directory_name
        if directory.exists():
            for path in directory.rglob("*"):
                if path.is_file() and path.suffix.lower() == ".wav":
                    wavs.append(path)
                elif path.is_file() and path.suffix.lower() == ".mp3":
                    mp3s.append(path)
    return wavs, mp3s


def safe_relative(value: Any) -> Path:
    raw = str(value or "")
    relative = Path(raw)
    if not raw or "\\" in raw or relative.is_absolute() or ".." in relative.parts:
        reject("M110", 1, 0, "unsafe_media_path")
    return relative


def target_stem(item: dict[str, Any]) -> str:
    chunk_id, speaker = str(item.get("chunkId") or ""), str(item.get("speakerId") or "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", chunk_id):
        reject("M111", 0, 1, "chunk_id_invalid")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", speaker):
        reject("M112", 0, 1, "speaker_id_invalid")
    return f"{chunk_id}-{speaker}"


def balanced_shard_sizes(total_chunks: int, shard_count: int = 3) -> list[int]:
    if (
        not isinstance(total_chunks, int) or isinstance(total_chunks, bool)
        or total_chunks < shard_count or shard_count != 3
    ):
        raise ValueError("M100")
    base, remainder = divmod(total_chunks, shard_count)
    return [base + (1 if index < remainder else 0) for index in range(shard_count)]


def restore_approved_speaker_metadata(
    chunk: dict[str, Any], source_chunk: dict[str, Any]
) -> dict[str, Any]:
    """Hydrate display-only speaker metadata from the approved full-script manifest.

    Resumed media remains untouched. A missing label is restored from the
    canonical script adapter; a conflicting label or speaker identity rejects
    the merge instead of silently rewriting candidate metadata.
    """
    chunk_id = str(chunk.get("chunkId") or "")
    source_speaker = source_chunk.get("speakerId")
    source_label = source_chunk.get("speakerArabic")
    if chunk.get("speakerId") != source_speaker:
        reject("M113", 0, 1, f"{chunk_id}_speaker_id_mismatch")
    if not isinstance(source_label, str) or not source_label.strip():
        reject("M114", 0, 1, f"{chunk_id}_source_speaker_label_missing")
    existing_label = chunk.get("speakerArabic")
    if existing_label is not None and existing_label != source_label:
        reject("M115", 0, 1, f"{chunk_id}_speaker_arabic_mismatch")
    restored = dict(chunk)
    restored["speakerArabic"] = source_label
    return restored


def merge_shards(
    shard_dirs: list[Path], full_manifest_path: Path, output_dir: Path, run_id: str,
    *, expected_chunk_count: int = 24, expected_chunks_per_shard: int = 8,
    expected_shard_sizes: list[int] | None = None,
    model_inference_invoked: bool = True,
) -> dict[str, Any]:
    if len(shard_dirs) != 3:
        reject("M100", len(shard_dirs), 3, "shard_or_chunk_contract")
    if expected_shard_sizes is None:
        if (
            not isinstance(expected_chunks_per_shard, int) or isinstance(expected_chunks_per_shard, bool)
            or expected_chunks_per_shard < 1
            or expected_chunk_count != len(shard_dirs) * expected_chunks_per_shard
        ):
            reject("M100", len(shard_dirs), 3, "shard_or_chunk_contract")
        shard_sizes = [expected_chunks_per_shard] * len(shard_dirs)
    else:
        shard_sizes = list(expected_shard_sizes)
        if (
            len(shard_sizes) != len(shard_dirs)
            or any(not isinstance(value, int) or isinstance(value, bool) or value < 1 for value in shard_sizes)
            or sum(shard_sizes) != expected_chunk_count
            or shard_sizes != balanced_shard_sizes(expected_chunk_count, len(shard_dirs))
        ):
            reject("M100", sum(shard_sizes), expected_chunk_count, "shard_or_chunk_contract")

    source = read_json(full_manifest_path)
    expected = source.get("chunks", [])
    if not isinstance(expected, list) or len(expected) != expected_chunk_count:
        reject("M101", len(expected) if isinstance(expected, list) else 0, expected_chunk_count, "full_script_chunks")
    order = [str(item.get("chunkId") or "") for item in expected]
    if len(set(order)) != expected_chunk_count or any(not value for value in order):
        reject("M102", len(set(order)), expected_chunk_count, "full_script_duplicate_ids")
    expected_by_id = {str(item.get("chunkId") or ""): item for item in expected}
    for source_item in expected:
        if source_item.get("speakerId") not in {"pistachio", "hazelnut"}:
            reject("M113", 0, 1, "full_script_speaker_id_invalid")
        label = source_item.get("speakerArabic")
        if not isinstance(label, str) or not label.strip():
            reject("M114", 0, 1, "full_script_speaker_label_missing")

    output_dir.mkdir(parents=True, exist_ok=True)
    target_chunks, target_mp3, target_references = (
        output_dir / "chunks", output_dir / "mp3", output_dir / "references"
    )
    target_chunks.mkdir(parents=True, exist_ok=True)
    target_mp3.mkdir(parents=True, exist_ok=True)
    target_references.mkdir(parents=True, exist_ok=True)

    base: dict[str, Any] | None = None
    completed_by_id: dict[str, dict[str, Any]] = {}
    trial_by_id: dict[str, Any] = {}
    shard_wall: list[float] = []
    planned_media: list[tuple[Path, Path, dict[str, Any], str]] = []
    reference_sources: dict[str, tuple[Path, dict[str, Any]]] = {}
    planned_names: set[str] = set()

    for shard_index, shard_dir in enumerate(shard_dirs, start=1):
        manifest = read_json(shard_dir / "manifest.json")
        if manifest.get("status") != "complete" or manifest.get("dryRun") is not False:
            reject("M103", shard_index, len(shard_dirs), "shard_not_complete")
        if manifest.get("episodeId") != source.get("episodeId"):
            reject("M104", shard_index, len(shard_dirs), "episode_id_mismatch")
        if manifest.get("sourceProvenance", {}).get("inputSha256") != source.get("source", {}).get("inputSha256"):
            reject("M105", shard_index, len(shard_dirs), "source_sha_mismatch")
        if base is None:
            base = manifest
        else:
            for key in ("weights", "references"):
                if manifest.get(key) != base.get(key):
                    reject("M106", shard_index, len(shard_dirs), f"{key}_fingerprints_diverge")

        chunks = manifest.get("completedChunks", [])
        expected_for_shard = shard_sizes[shard_index - 1]
        if not isinstance(chunks, list) or len(chunks) != expected_for_shard:
            reject("M107", len(chunks) if isinstance(chunks, list) else 0, expected_for_shard, "completed_chunk_count")
        selected = manifest.get("selectedChunkIds", [])
        chunk_ids = [str(item.get("chunkId") or "") for item in chunks]
        if (
            not isinstance(selected, list) or len(selected) != expected_for_shard
            or len(set(selected)) != expected_for_shard or set(selected) != set(chunk_ids)
        ):
            reject("M108", len(set(selected)) if isinstance(selected, list) else 0, expected_for_shard, "selected_chunk_ids")

        actual_wavs, actual_mp3s = media_inventory(shard_dir)
        if len(actual_wavs) != len(chunks):
            reject("M121", len(actual_wavs), len(chunks), f"shard_{shard_index}_wav_files")
        if len(actual_mp3s) != len(chunks):
            reject("M124", len(actual_mp3s), len(chunks), f"shard_{shard_index}_mp3_files")

        for details in manifest.get("references", {}).values():
            relative = safe_relative(details.get("path"))
            source_reference = shard_dir / "references" / relative
            if not source_reference.is_file():
                reject("M130", 0, 1, "reference_file_missing")
            expected_size = details.get("sizeBytes")
            if isinstance(expected_size, int) and source_reference.stat().st_size != expected_size:
                reject("M131", source_reference.stat().st_size, expected_size, "reference_size")
            if sha256(source_reference) != details.get("sha256"):
                reject("M132", 0, 1, "reference_sha256")
            reference_sources[relative.name] = (source_reference, details)

        for item in chunks:
            chunk_id = str(item.get("chunkId") or "")
            if chunk_id in completed_by_id:
                reject("M109", len(completed_by_id) + 1, expected_chunk_count, "duplicate_chunk_id")
            source_item = expected_by_id.get(chunk_id)
            if source_item is None:
                reject("M116", 0, 1, f"{chunk_id}_source_chunk_missing")
            copied = restore_approved_speaker_metadata(item, source_item)
            stem = target_stem(copied)
            for media_key, extension, destination_dir in (
                ("wav", ".wav", target_chunks), ("mp3", ".mp3", target_mp3)
            ):
                metadata = copied.get(media_key, {})
                relative = safe_relative(metadata.get("path"))
                source_file = shard_dir / relative
                if not source_file.is_file():
                    reject("M122", 0, 1, f"{chunk_id}_{media_key}_missing")
                recorded_size = metadata.get("sizeBytes")
                actual_size = source_file.stat().st_size
                if not isinstance(recorded_size, int) or isinstance(recorded_size, bool) or actual_size != recorded_size:
                    reject("M123", actual_size, recorded_size if isinstance(recorded_size, int) else -1, f"{chunk_id}_{media_key}_source_size")
                expected_sha = metadata.get("sha256")
                if not isinstance(expected_sha, str) or sha256(source_file) != expected_sha:
                    reject("M125", 0, 1, f"{chunk_id}_{media_key}_source_sha256")
                destination_name = f"{stem}{extension}"
                uniqueness_key = f"{destination_dir.name}/{destination_name}"
                if uniqueness_key in planned_names:
                    reject("M126", len(planned_names) + 1, len(planned_names), f"{uniqueness_key}_collision")
                planned_names.add(uniqueness_key)
                destination = destination_dir / destination_name
                if destination.exists():
                    reject("M127", 1, 0, f"{uniqueness_key}_already_exists")
                planned_media.append((source_file, destination, metadata, f"{chunk_id}_{media_key}"))
                copied[media_key] = {**metadata, "path": f"{destination_dir.name}/{destination_name}"}
            completed_by_id[chunk_id] = copied

        trials = manifest.get("autoSeedTrials", {})
        if isinstance(trials, dict):
            trial_by_id.update(trials)
        shard_wall.append(float(manifest.get("jobElapsedSeconds") or 0))

    if set(order) != set(completed_by_id) or len(order) != len(completed_by_id):
        reject("M140", len(completed_by_id), expected_chunk_count, "full_episode_chunk_set")

    for _, destination, _, label in planned_media:
        if destination.exists():
            reject("M127", 1, 0, f"{label}_destination_exists")
    for source_file, destination, metadata, label in planned_media:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_file, destination)
        actual_size = destination.stat().st_size
        if actual_size != metadata["sizeBytes"]:
            reject("M150", actual_size, metadata["sizeBytes"], f"{label}_copied_size")
        if sha256(destination) != metadata["sha256"]:
            reject("M151", 0, 1, f"{label}_copied_sha256")

    wav_count = sum(1 for path in target_chunks.rglob("*.wav") if path.is_file())
    mp3_count = sum(1 for path in target_mp3.rglob("*.mp3") if path.is_file())
    if wav_count != expected_chunk_count:
        reject("M160", wav_count, expected_chunk_count, "merged_wav_count")
    if mp3_count != expected_chunk_count:
        reject("M161", mp3_count, expected_chunk_count, "merged_mp3_count")
    if len(planned_media) != expected_chunk_count * 2:
        reject("M162", len(planned_media), expected_chunk_count * 2, "verified_media_count")

    for name, (source_reference, details) in reference_sources.items():
        destination = target_references / name
        if destination.exists():
            if sha256(destination) != details.get("sha256"):
                reject("M170", 0, 1, "reference_destination_collision")
        else:
            shutil.copy2(source_reference, destination)
        if sha256(destination) != details.get("sha256"):
            reject("M171", 0, 1, "copied_reference_sha256")
        with wave.open(str(destination), "rb") as stream:
            pcm = stream.readframes(stream.getnframes())
        if hashlib.sha256(pcm).hexdigest() != details.get("pcmSha256"):
            reject("M172", 0, 1, "copied_reference_pcm_sha256")

    completed = [completed_by_id[chunk_id] for chunk_id in order]
    timing = [item["timing"] for item in completed]
    unmeasured_timing_ids = [
        item["chunkId"] for item in completed
        if item["timing"].get("measurementStatus") == "not-recorded-in-source-candidate-artifact"
    ]
    measured_cpu = round(sum(float(item.get("cpuSeconds") or 0) for item in timing), 6)
    measured_wall = round(sum(float(item.get("wallSeconds") or 0) for item in timing), 6)
    total_audio = round(sum(float(item["audioDurationSeconds"]) for item in timing), 6)
    total_cpu = None if unmeasured_timing_ids else measured_cpu
    total_wall = None if unmeasured_timing_ids else measured_wall
    if total_audio <= 0:
        reject("M180", 0, 1, "audio_duration")

    for item in completed:
        for media_key in ("wav", "mp3"):
            metadata = item[media_key]
            path = output_dir / metadata["path"]
            if not path.is_file() or path.stat().st_size != metadata["sizeBytes"]:
                reject("M181", path.stat().st_size if path.exists() else 0, metadata["sizeBytes"], f"{item['chunkId']}_{media_key}_final_size")
            if sha256(path) != metadata["sha256"]:
                reject("M182", 0, 1, f"{item['chunkId']}_{media_key}_final_sha256")

    merged = dict(base or {})
    merged.update({
        "status": "complete", "dryRun": False,
        "modelInferenceInvoked": bool(model_inference_invoked),
        "episodeId": source["episodeId"],
        "episodeScriptSha256": source["source"]["inputSha256"],
        "selectedChunkId": None, "selectedChunkIds": None,
        "chunksPlanned": len(order), "totalChunksInScript": len(order),
        "completedChunks": completed, "autoSeedTrials": trial_by_id,
        "sourceManifest": source, "sourceRunId": run_id,
        "mergedShardCount": len(shard_dirs), "shardWallSeconds": shard_wall,
        "references": base.get("references", {}) if base else {},
        "measurementSummary": {
            "scope": "full-episode", "totalInferenceCpuSeconds": total_cpu,
            "totalInferenceWallSeconds": total_wall, "totalSpeechAudioSeconds": total_audio,
            "aggregateWallRtf": None if unmeasured_timing_ids else round(total_wall / total_audio, 6),
            "aggregateCpuRtf": None if unmeasured_timing_ids else round(total_cpu / total_audio, 6),
            "measuredInferenceCpuSecondsSubtotal": measured_cpu,
            "measuredInferenceWallSecondsSubtotal": measured_wall,
            "unmeasuredInferenceTimingChunkIds": unmeasured_timing_ids,
        },
    })
    (output_dir / "manifest.json").write_text(
        json.dumps(merged, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii"
    )
    print(
        f"SHARD_MERGE_PASS episode={source['episodeId']} segments={len(completed)} "
        f"shards={len(shard_dirs)} wav={wav_count} mp3={mp3_count} "
        f"sha256_verified={len(planned_media)} sizes_verified={len(planned_media)} "
        f"measured_inference_wall_seconds_subtotal={measured_wall:.6f} "
        f"full_inference_timing={'complete' if not unmeasured_timing_ids else 'partial'}"
    )
    return merged


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full-manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--shards", type=Path, nargs=3, required=True)
    parser.add_argument("--expected-chunk-count", type=int, default=24)
    parser.add_argument("--expected-shard-sizes", type=str)
    args = parser.parse_args()
    try:
        sizes = [int(value) for value in args.expected_shard_sizes.split(",")] if args.expected_shard_sizes else None
        merge_shards(
            args.shards, args.full_manifest, args.output_dir, args.run_id,
            expected_chunk_count=args.expected_chunk_count,
            expected_chunks_per_shard=8,
            expected_shard_sizes=sizes,
        )
        return 0
    except MergeRejected as exc:
        print(f"SHARD_MERGE_FAIL code={exc.code} actual={exc.actual} expected={exc.expected}")
        return 2
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, shutil.Error, wave.Error):
        print("SHARD_MERGE_FAIL code=M900 actual=1 expected=0")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
