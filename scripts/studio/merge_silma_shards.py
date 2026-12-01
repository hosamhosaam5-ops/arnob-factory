#!/usr/bin/env python3
"""Merge three independently validated SILMA shard manifests without altering media."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("MANIFEST_OBJECT_REQUIRED")
    return value


def merge_shards(
    shard_dirs: list[Path], full_manifest_path: Path, output_dir: Path, run_id: str,
    *, expected_chunk_count: int = 24, expected_chunks_per_shard: int = 8,
    model_inference_invoked: bool = True,
) -> dict[str, Any]:
    if (
        not isinstance(expected_chunk_count, int) or expected_chunk_count < 1
        or not isinstance(expected_chunks_per_shard, int) or expected_chunks_per_shard < 1
        or expected_chunk_count != len(shard_dirs) * expected_chunks_per_shard
    ):
        raise ValueError("MERGE_EXPECTED_COUNTS_INVALID")
    source = read_json(full_manifest_path)
    expected = source.get("chunks", [])
    if len(expected) != expected_chunk_count:
        raise ValueError("FULL_SCRIPT_CHUNK_COUNT_MISMATCH")
    output_dir.mkdir(parents=True, exist_ok=True)
    target_chunks = output_dir / "chunks"
    target_mp3 = output_dir / "mp3"
    target_references = output_dir / "references"
    target_chunks.mkdir(parents=True, exist_ok=True)
    target_mp3.mkdir(parents=True, exist_ok=True)
    target_references.mkdir(parents=True, exist_ok=True)

    base = None
    completed_by_id: dict[str, dict[str, Any]] = {}
    trial_by_id: dict[str, list[dict[str, Any]]] = {}
    shard_wall = []
    for shard_dir in shard_dirs:
        manifest_path = shard_dir / "manifest.json"
        manifest = read_json(manifest_path)
        if manifest.get("status") != "complete" or manifest.get("dryRun") is not False:
            raise ValueError("SHARD_MANIFEST_NOT_COMPLETE")
        if manifest.get("episodeId") != source.get("episodeId"):
            raise ValueError("SHARD_EPISODE_ID_MISMATCH")
        if manifest.get("sourceProvenance", {}).get("inputSha256") != source.get("source", {}).get("inputSha256"):
            raise ValueError("SHARD_SOURCE_SHA_MISMATCH")
        if base is None:
            base = manifest
        else:
            for key in ("weights", "references"):
                if manifest.get(key) != base.get(key):
                    raise ValueError("SHARD_FINGERPRINTS_DIVERGE")
        references = manifest.get("references", {})
        for persona, details in references.items():
            relative = Path(details["path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("UNSAFE_REFERENCE_PATH")
            source_reference = shard_dir / "references" / relative
            if not source_reference.is_file() or sha256(source_reference) != details.get("sha256"):
                raise ValueError("REFERENCE_FILE_SHA_MISMATCH")
            reference_destination = target_references / relative
            reference_destination.parent.mkdir(parents=True, exist_ok=True)
            if not reference_destination.exists():
                shutil.copy2(source_reference, reference_destination)
            if sha256(reference_destination) != details.get("sha256"):
                raise ValueError("COPIED_REFERENCE_FILE_SHA_MISMATCH")
            with __import__("wave").open(str(reference_destination), "rb") as stream:
                pcm = stream.readframes(stream.getnframes())
            if hashlib.sha256(pcm).hexdigest() != details.get("pcmSha256"):
                raise ValueError("COPIED_REFERENCE_PCM_SHA_MISMATCH")
        selected = set(manifest.get("selectedChunkIds", []))
        if len(selected) != expected_chunks_per_shard:
            raise ValueError("SHARD_SELECTED_COUNT_INVALID")
        if len(manifest.get("completedChunks", [])) != expected_chunks_per_shard:
            raise ValueError("SHARD_COMPLETED_COUNT_INVALID")
        for item in manifest["completedChunks"]:
            chunk_id = item.get("chunkId")
            if chunk_id in completed_by_id:
                raise ValueError("DUPLICATE_CHUNK_ACROSS_SHARDS")
            copied = dict(item)
            for media_key in ("wav", "mp3"):
                relative = Path(copied[media_key]["path"])
                if relative.is_absolute() or ".." in relative.parts:
                    raise ValueError("UNSAFE_SHARD_MEDIA_PATH")
                source_file = shard_dir / relative
                if not source_file.is_file() or sha256(source_file) != copied[media_key]["sha256"]:
                    raise ValueError("SHARD_MEDIA_FINGERPRINT_MISMATCH")
                destination_dir = target_chunks if media_key == "wav" else target_mp3
                destination = destination_dir / source_file.name
                shutil.copy2(source_file, destination)
                if sha256(destination) != copied[media_key]["sha256"]:
                    raise ValueError("COPIED_MEDIA_FINGERPRINT_MISMATCH")
                copied[media_key] = {
                    **copied[media_key],
                    "path": f"{destination_dir.name}/{destination.name}",
                    "sizeBytes": destination.stat().st_size,
                }
            completed_by_id[chunk_id] = copied
        trial_by_id.update(manifest.get("autoSeedTrials", {}))
        shard_wall.append(float(manifest.get("jobElapsedSeconds") or 0))

    order = [item["chunkId"] for item in expected]
    if set(order) != set(completed_by_id) or len(order) != len(completed_by_id):
        raise ValueError("FULL_EPISODE_CHUNK_SET_MISMATCH")
    completed = [completed_by_id[chunk_id] for chunk_id in order]
    timing = [item["timing"] for item in completed]
    total_cpu = round(sum(float(item["cpuSeconds"]) for item in timing), 6)
    total_wall = round(sum(float(item["wallSeconds"]) for item in timing), 6)
    total_audio = round(sum(float(item["audioDurationSeconds"]) for item in timing), 6)

    merged = dict(base or {})
    merged.update({
        "status": "complete",
        "dryRun": False,
        "modelInferenceInvoked": bool(model_inference_invoked),
        "episodeId": source["episodeId"],
        "episodeScriptSha256": source["source"]["inputSha256"],
        "selectedChunkId": None,
        "selectedChunkIds": None,
        "chunksPlanned": len(order),
        "totalChunksInScript": len(order),
        "completedChunks": completed,
        "autoSeedTrials": trial_by_id,
        "sourceManifest": source,
        "sourceRunId": run_id,
        "mergedShardCount": len(shard_dirs),
        "shardWallSeconds": shard_wall,
        "references": base.get("references", {}) if base else {},
        "measurementSummary": {
            "scope": "full-episode",
            "totalInferenceCpuSeconds": total_cpu,
            "totalInferenceWallSeconds": total_wall,
            "totalSpeechAudioSeconds": total_audio,
            "aggregateWallRtf": round(total_wall / total_audio, 6),
            "aggregateCpuRtf": round(total_cpu / total_audio, 6),
        },
    })
    (output_dir / "manifest.json").write_text(
        json.dumps(merged, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
        encoding="ascii",
    )
    print(
        f"SHARD_MERGE_PASS episode={source['episodeId']} "
        f"segments={len(completed)} shards={len(shard_dirs)} "
        f"inference_wall_seconds={total_wall:.6f}"
    )
    return merged


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full-manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--shards", type=Path, nargs=3, required=True)
    args = parser.parse_args()
    try:
        merge_shards(args.shards, args.full_manifest, args.output_dir, args.run_id)
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, shutil.Error):
        print("SHARD_MERGE_FAIL code=M900")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
