#!/usr/bin/env python3
"""Verify and assemble partial SILMA shard checkpoints without regenerating accepted audio."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import wave
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

EXPECTED_WEIGHT_SHA256 = {
    "silma": "f43256d0b78b8803c638aed0875da5a4b372b4a784690a0156e5baff14f7336c",
    "vocos": "97ec976ad1fd67a33ab2682d29c0ac7df85234fae875aefcc5fb215681a91b2a",
}
EXPECTED_REFERENCE_FINGERPRINTS = {
    "pistachio": {
        "sha256": "f5318de003d2a9d41852478cddcf9439be976132f1d420aab72a10c78c97389f",
        "pcmSha256": "724b5f6020aef1f87d0942d15cb2f6aa78a70fbbfbf86d2800cd2b99972a49cb",
        "sizeBytes": 231352,
        "sampleRate": 24000,
        "channels": 1,
        "sampleWidthBytes": 2,
        "samples": 115637,
    },
    "hazelnut": {
        "sha256": "d8bc7d163a0ece3c4b885619473ddf8ac2cd4894672227aaa5d141bd82108e5d",
        "pcmSha256": "225479707276b3947c1e453da4074798b968183a2a969ceae0869ca69e14e9da",
        "sizeBytes": 268820,
        "sampleRate": 24000,
        "channels": 1,
        "sampleWidthBytes": 2,
        "samples": 134371,
    },
}

from evaluate_silma_seed import analyze_candidate  # noqa: E402


class PartialResumeError(RuntimeError):
    pass


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="ascii"))
    if not isinstance(value, dict):
        raise PartialResumeError("JSON_OBJECT_REQUIRED")
    return value


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
        encoding="ascii",
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_file(root: Path, relative: Any) -> Path:
    raw = str(relative or "")
    candidate = PurePosixPath(raw)
    if (
        not raw
        or "\\" in raw
        or candidate.is_absolute()
        or any(part in ("", ".", "..") for part in candidate.parts)
    ):
        raise PartialResumeError("MEDIA_PATH_REJECT")
    path = root.joinpath(*candidate.parts)
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise PartialResumeError("MEDIA_FILE_MISSING_OR_ESCAPED")
    return path


def verify_media(root: Path, chunk: dict[str, Any]) -> None:
    for media_key in ("wav", "mp3"):
        metadata = chunk.get(media_key)
        if not isinstance(metadata, dict):
            raise PartialResumeError("MEDIA_METADATA_MISSING")
        path = safe_file(root, metadata.get("path"))
        size = metadata.get("sizeBytes")
        expected_sha = metadata.get("sha256")
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            raise PartialResumeError("MEDIA_SIZE_INVALID")
        if path.stat().st_size != size:
            raise PartialResumeError("MEDIA_SIZE_MISMATCH")
        if not isinstance(expected_sha, str) or len(expected_sha) != 64:
            raise PartialResumeError("MEDIA_SHA_INVALID")
        if sha256_file(path) != expected_sha:
            raise PartialResumeError("MEDIA_SHA_MISMATCH")


def pcm_sha256_details(path: Path) -> tuple[str, int, int, int, int]:
    with wave.open(str(path), "rb") as stream:
        channels = stream.getnchannels()
        sample_rate = stream.getframerate()
        sample_width = stream.getsampwidth()
        samples = stream.getnframes()
        payload = stream.readframes(samples)
    return hashlib.sha256(payload).hexdigest(), channels, sample_rate, sample_width, samples


def pcm_sha256(path: Path) -> str:
    return pcm_sha256_details(path)[0]


def verify_weights(weights: dict[str, Any]) -> None:
    if set(weights) != set(EXPECTED_WEIGHT_SHA256):
        raise PartialResumeError("MODEL_WEIGHT_SET_INVALID")
    for model, expected_sha in EXPECTED_WEIGHT_SHA256.items():
        record = weights.get(model)
        if (
            not isinstance(record, dict)
            or record.get("sha256") != expected_sha
            or record.get("expectedSha256") != expected_sha
            or record.get("verifiedBeforeInference") is not True
        ):
            raise PartialResumeError("MODEL_WEIGHT_FINGERPRINT_REJECT")


def verify_references(root: Path, details: dict[str, Any]) -> None:
    if not isinstance(details, dict) or set(details) != set(EXPECTED_REFERENCE_FINGERPRINTS):
        raise PartialResumeError("REFERENCE_SET_INVALID")
    for speaker, record in details.items():
        if not isinstance(record, dict):
            raise PartialResumeError("REFERENCE_IDENTITY_INVALID")
        expected = EXPECTED_REFERENCE_FINGERPRINTS[speaker]
        relative = PurePosixPath(str(record.get("path") or ""))
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise PartialResumeError("REFERENCE_PATH_REJECT")
        path = safe_file(root / "references", relative.as_posix())
        if path.stat().st_size != record.get("sizeBytes") or record.get("sizeBytes") != expected["sizeBytes"]:
            raise PartialResumeError("REFERENCE_SIZE_MISMATCH")
        if sha256_file(path) != record.get("sha256") or record.get("sha256") != expected["sha256"]:
            raise PartialResumeError("REFERENCE_SHA_MISMATCH")
        actual_pcm, channels, sample_rate, sample_width, samples = pcm_sha256_details(path)
        if actual_pcm != record.get("pcmSha256") or actual_pcm != expected["pcmSha256"]:
            raise PartialResumeError("REFERENCE_PCM_SHA_MISMATCH")
        measured = {
            "channels": channels,
            "sampleRate": sample_rate,
            "sampleWidthBytes": sample_width,
            "samples": samples,
        }
        for key, value in measured.items():
            if record.get(key) != value or expected.get(key) != value:
                raise PartialResumeError("REFERENCE_FORMAT_MISMATCH")


def validate_chunk_identity(
    item: dict[str, Any],
    expected: dict[str, Any],
) -> None:
    if (
        item.get("chunkId") != expected.get("chunkId")
        or item.get("speakerId") != expected.get("speakerId")
        or item.get("text") != expected.get("text")
    ):
        raise PartialResumeError("CHUNK_CONTENT_MISMATCH")


def validate_candidate(
    source_root: Path,
    chunk_id: str,
    expected_chunk: dict[str, Any],
    seed: int,
) -> dict[str, Any]:
    manifest_relative = Path("auto-seed-trials") / chunk_id / f"seed-{seed}.manifest.json"
    manifest_path = safe_file(source_root, manifest_relative.as_posix())
    candidate_manifest = read_json(manifest_path)
    chunks = candidate_manifest.get("completedChunks", [])
    if (
        candidate_manifest.get("status") != "complete"
        or candidate_manifest.get("dryRun") is not False
        or not isinstance(chunks, list)
        or len(chunks) != 1
    ):
        raise PartialResumeError("CANDIDATE_MANIFEST_INVALID")
    item = chunks[0]
    validate_chunk_identity(item, expected_chunk)
    if item.get("settings", {}).get("seed") != seed:
        raise PartialResumeError("CANDIDATE_SEED_MISMATCH")
    verify_media(source_root, item)
    wav_path = safe_file(source_root, item["wav"]["path"])
    mp3_path = safe_file(source_root, item["mp3"]["path"])
    result = analyze_candidate(
        mp3_path,
        wav_path,
        manifest_path,
        chunk_id,
        expected_duration=None,
        duration_tolerance=0.30,
        maximum_internal_silence=0.45,
        source_text=str(expected_chunk["text"]),
    )
    if (
        result.get("pass") is not True
        or result.get("passesDuration") is not True
        or result.get("passesInternalSilence") is not True
        or result.get("passesPeakAmplitude") is not True
        or result.get("passesRms") is not True
    ):
        raise PartialResumeError("CANDIDATE_QA_REJECT")
    return {
        "seed": seed,
        "manifestPath": manifest_relative.as_posix(),
        "durationSeconds": result["durationSeconds"],
        "expectedDurationSeconds": result["expectedDurationSeconds"],
        "durationMinimumSeconds": result["durationMinimumSeconds"],
        "durationMaximumSeconds": result["durationMaximumSeconds"],
        "longestInternalSilenceSeconds": result["longestInternalSilenceSeconds"],
        "peakAmplitude": result["peakAmplitude"],
        "rmsAmplitude": result["rmsAmplitude"],
        "wavSha256": item["wav"]["sha256"],
        "mp3Sha256": item["mp3"]["sha256"],
        "wavSizeBytes": item["wav"]["sizeBytes"],
        "mp3SizeBytes": item["mp3"]["sizeBytes"],
        "trialEvidence": {
            "attempt": None,
            "seed": seed,
            "durationSeconds": result["durationSeconds"],
            "longestInternalSilenceSeconds": result["longestInternalSilenceSeconds"],
            "peakAmplitude": result["peakAmplitude"],
            "rmsAmplitude": result["rmsAmplitude"],
            "passesDuration": True,
            "passesInternalSilence": True,
            "passesPeakAmplitude": True,
            "passesRms": True,
            "pass": True,
            "cacheHit": None,
            "durationPolicy": result["durationPolicy"],
            "durationMinimumSeconds": result["durationMinimumSeconds"],
            "durationMaximumSeconds": result["durationMaximumSeconds"],
            "expectedDurationSeconds": result["expectedDurationSeconds"],
            "durationToleranceSeconds": result["durationToleranceSeconds"],
            "durationCalibration": result.get("durationCalibration"),
            "candidateWav": item["wav"]["path"],
            "candidateMp3": item["mp3"]["path"],
        },
    }


def build_resume_plan(
    full_manifest: dict[str, Any],
    shard_matrix: list[dict[str, Any]],
    source_roots: dict[str, Path | None],
    candidate_seeds: dict[str, int],
    allowed_new_chunk_ids: list[str],
    *,
    source_run_id: int,
) -> dict[str, Any]:
    full_chunks = full_manifest.get("chunks", [])
    all_ids = [str(item.get("chunkId") or "") for item in full_chunks]
    if (
        not isinstance(source_run_id, int)
        or isinstance(source_run_id, bool)
        or source_run_id <= 0
    ):
        raise PartialResumeError("SOURCE_RUN_ID_INVALID")
    if not full_chunks or len(all_ids) != len(set(all_ids)) or any(not value for value in all_ids):
        raise PartialResumeError("SOURCE_CHUNK_SET_INVALID")
    expected_by_id = {item["chunkId"]: item for item in full_chunks}
    expected_source_sha = full_manifest.get("source", {}).get("inputSha256")
    if not isinstance(expected_source_sha, str) or len(expected_source_sha) != 64:
        raise PartialResumeError("SOURCE_INPUT_SHA_INVALID")

    if len(shard_matrix) != 3 or {item.get("shard") for item in shard_matrix} != {
        "shard-01", "shard-02", "shard-03"
    }:
        raise PartialResumeError("SHARD_MATRIX_INVALID")

    source_manifest_by_shard: dict[str, dict[str, Any]] = {}
    reference_fingerprints: dict[str, Any] | None = None
    weight_fingerprints: dict[str, Any] | None = None
    plan_shards: list[dict[str, Any]] = []
    all_missing: list[str] = []

    for shard_spec in shard_matrix:
        shard = shard_spec["shard"]
        expected_ids = list(shard_spec.get("ids", []))
        if not expected_ids or any(value not in expected_by_id for value in expected_ids):
            raise PartialResumeError("SHARD_EXPECTED_IDS_INVALID")
        source_root = source_roots.get(shard)
        source_manifest: dict[str, Any] = {}
        prior_items: dict[str, dict[str, Any]] = {}

        if source_root is not None:
            manifest_path = safe_file(source_root, "manifest.json")
            source_manifest = read_json(manifest_path)
            if (
                source_manifest.get("episodeId") != full_manifest.get("episodeId")
                or source_manifest.get("sourceProvenance", {}).get("inputSha256") != expected_source_sha
                or source_manifest.get("dryRun") is not False
                or source_manifest.get("status") not in {"complete", "failed", "paused-time-budget"}
            ):
                raise PartialResumeError("SOURCE_SHARD_IDENTITY_REJECT")

            selected = source_manifest.get("selectedChunkIds", [])
            if not isinstance(selected, list) or len(selected) != len(set(selected)):
                raise PartialResumeError("SOURCE_SELECTED_IDS_INVALID")
            if selected != expected_ids:
                raise PartialResumeError("SOURCE_SELECTED_IDS_MISMATCH")

            completed = source_manifest.get("completedChunks", [])
            if not isinstance(completed, list):
                raise PartialResumeError("SOURCE_COMPLETED_LIST_INVALID")
            for item in completed:
                chunk_id = item.get("chunkId")
                if chunk_id not in expected_ids or chunk_id in prior_items:
                    raise PartialResumeError("SOURCE_COMPLETED_IDS_INVALID")
                validate_chunk_identity(item, expected_by_id[chunk_id])
                verify_media(source_root, item)
                prior_items[chunk_id] = item

            refs = source_manifest.get("references", {})
            weights = source_manifest.get("weights", {})
            verify_references(source_root, refs)
            verify_weights(weights)
            if reference_fingerprints is None:
                reference_fingerprints = refs
                weight_fingerprints = weights
            elif refs != reference_fingerprints or weights != weight_fingerprints:
                raise PartialResumeError("SOURCE_FINGERPRINT_DIVERGENCE")
            source_manifest_by_shard[shard] = source_manifest
        else:
            source_manifest_by_shard[shard] = {}

        candidate_rows: dict[str, dict[str, Any]] = {}
        if source_root is not None:
            for chunk_id, seed in candidate_seeds.items():
                if chunk_id not in expected_ids or chunk_id in prior_items:
                    continue
                candidate_rows[chunk_id] = validate_candidate(
                    source_root, chunk_id, expected_by_id[chunk_id], seed
                )

        preserved_ids = sorted(set(prior_items) | set(candidate_rows), key=expected_ids.index)
        missing = [chunk_id for chunk_id in expected_ids if chunk_id not in prior_items and chunk_id not in candidate_rows]
        all_missing.extend(missing)
        mode = "complete" if not missing else "partial" if preserved_ids else "generate"
        plan_shards.append({
            "shard": shard,
            "mode": mode,
            "expectedChunkIds": expected_ids,
            "preservedChunkIds": preserved_ids,
            "existingChunkIds": [chunk_id for chunk_id in expected_ids if chunk_id in prior_items],
            "selectedCandidateChunks": candidate_rows,
            "missingChunkIds": missing,
        })

    if sorted(all_missing) != sorted(allowed_new_chunk_ids):
        raise PartialResumeError("AUTHORIZED_MISSING_CHUNK_SET_MISMATCH")
    if len(set(allowed_new_chunk_ids)) != len(allowed_new_chunk_ids):
        raise PartialResumeError("AUTHORIZED_MISSING_CHUNK_DUPLICATE")

    return {
        "schemaVersion": 1,
        "sourceRunId": source_run_id,
        "episodeId": full_manifest.get("episodeId"),
        "sourceInputSha256": expected_source_sha,
        "modelWeights": weight_fingerprints,
        "references": reference_fingerprints,
        "expectedChunkCount": len(all_ids),
        "preservedChunkCount": len(all_ids) - len(all_missing),
        "missingChunkIds": sorted(all_missing, key=all_ids.index),
        "newInferenceChunkIds": sorted(allowed_new_chunk_ids, key=all_ids.index),
        "shards": plan_shards,
        "allExistingMediaVerified": True,
        "allReferencesVerified": True,
    }


def assemble_partial_shard(
    source_root: Path,
    generated_root: Path,
    full_manifest: dict[str, Any],
    plan: dict[str, Any],
    shard: str,
    output_root: Path,
) -> dict[str, Any]:
    plan_rows = [item for item in plan.get("shards", []) if item.get("shard") == shard]
    if len(plan_rows) != 1:
        raise PartialResumeError("ASSEMBLY_SHARD_PLAN_INVALID")
    row = plan_rows[0]
    expected_ids = row["expectedChunkIds"]
    missing_ids = row["missingChunkIds"]
    candidate_rows = row.get("selectedCandidateChunks", {})
    source_manifest = read_json(safe_file(source_root, "manifest.json"))
    generated_manifest = read_json(safe_file(generated_root, "manifest.json"))
    generated_items = generated_manifest.get("completedChunks", [])
    generated_by_id = {
        item.get("chunkId"): item for item in generated_items if isinstance(item, dict)
    }
    if (
        generated_manifest.get("episodeId") != full_manifest.get("episodeId")
        or generated_manifest.get("sourceProvenance", {}).get("inputSha256")
        != full_manifest.get("source", {}).get("inputSha256")
        or set(generated_by_id) != set(missing_ids)
        or len(generated_by_id) != len(generated_items)
    ):
        raise PartialResumeError("GENERATED_CHUNK_SET_MISMATCH")
    if (
        generated_manifest.get("weights") != source_manifest.get("weights")
        or generated_manifest.get("references") != source_manifest.get("references")
    ):
        raise PartialResumeError("GENERATED_FINGERPRINT_DIVERGENCE")
    if (
        not isinstance(generated_manifest.get("episodeScriptSha256"), str)
        or len(generated_manifest["episodeScriptSha256"]) != 64
    ):
        raise PartialResumeError("GENERATED_SCRIPT_SHA_INVALID")

    full_by_id = {item["chunkId"]: item for item in full_manifest.get("chunks", [])}
    source_by_id = {
        item.get("chunkId"): item
        for item in source_manifest.get("completedChunks", [])
        if isinstance(item, dict)
    }
    for chunk_id, candidate in candidate_rows.items():
        if chunk_id in source_by_id:
            raise PartialResumeError("CANDIDATE_OVERLAPS_COMPLETED_CHUNK")
        candidate_manifest = read_json(safe_file(source_root, candidate["manifestPath"]))
        candidate_chunks = candidate_manifest.get("completedChunks", [])
        if len(candidate_chunks) != 1:
            raise PartialResumeError("CANDIDATE_MANIFEST_INVALID")
        candidate_item = candidate_chunks[0]
        validate_chunk_identity(candidate_item, full_by_id[chunk_id])
        verify_media(source_root, candidate_item)
        if candidate_item.get("settings", {}).get("seed") != candidate.get("seed"):
            raise PartialResumeError("CANDIDATE_SEED_MISMATCH")

    for chunk_id, generated_item in generated_by_id.items():
        validate_chunk_identity(generated_item, full_by_id[chunk_id])
        verify_media(generated_root, generated_item)

    if output_root.exists() and any(output_root.iterdir()):
        raise PartialResumeError("ASSEMBLY_OUTPUT_NOT_EMPTY")
    output_root.mkdir(parents=True, exist_ok=True)
    for directory in ("chunks", "references", "auto-seed-trials", "logs"):
        (output_root / directory).mkdir(parents=True, exist_ok=True)

    common_refs = source_manifest.get("references", {})
    for speaker, details in common_refs.items():
        relative = PurePosixPath(str(details.get("path") or ""))
        source_path = safe_file(source_root / "references", relative.as_posix())
        target = output_root / "references" / relative.name
        shutil.copy2(source_path, target)
        if target.stat().st_size != details.get("sizeBytes") or sha256_file(target) != details.get("sha256"):
            raise PartialResumeError("ASSEMBLY_REFERENCE_COPY_MISMATCH")
        if pcm_sha256(target) != details.get("pcmSha256"):
            raise PartialResumeError("ASSEMBLY_REFERENCE_PCM_MISMATCH")

    completed: list[dict[str, Any]] = []
    for index, chunk_id in enumerate(expected_ids, start=1):
        if chunk_id in source_by_id:
            source_root_for_item, item = source_root, source_by_id[chunk_id]
            source_kind = "preserved"
        elif chunk_id in candidate_rows:
            candidate_manifest = read_json(safe_file(source_root, candidate_rows[chunk_id]["manifestPath"]))
            source_root_for_item, item = source_root, candidate_manifest["completedChunks"][0]
            source_kind = "calibrated-candidate"
        elif chunk_id in generated_by_id:
            source_root_for_item, item = generated_root, generated_by_id[chunk_id]
            source_kind = "new-inference"
        else:
            raise PartialResumeError("ASSEMBLY_CHUNK_MISSING")

        speaker = full_by_id[chunk_id]["speakerId"]
        validate_chunk_identity(item, full_by_id[chunk_id])
        copied = dict(item)
        for kind, suffix in (("wav", ".wav"), ("mp3", ".mp3")):
            metadata = dict(item[kind])
            source_path = safe_file(source_root_for_item, metadata.get("path"))
            expected_size = metadata.get("sizeBytes")
            expected_sha = metadata.get("sha256")
            target_relative = Path("chunks") / f"{index:02d}-{speaker}{suffix}"
            target_path = output_root / target_relative
            shutil.copy2(source_path, target_path)
            if (
                not isinstance(expected_size, int)
                or target_path.stat().st_size != expected_size
                or sha256_file(target_path) != expected_sha
            ):
                raise PartialResumeError("ASSEMBLY_MEDIA_COPY_MISMATCH")
            metadata["path"] = target_relative.as_posix()
            copied[kind] = metadata

        if source_kind == "calibrated-candidate":
            duration = float(item["wav"]["durationSeconds"])
            voice_settings = {
                "pistachio": {
                    "method": "A", "voice": "ar+f3", "referenceSpeed": 160,
                    "referencePitch": 68, "synthesisSpeed": 1.0, "nfeStep": 16,
                },
                "hazelnut": {
                    "method": "A", "voice": "ar+m3", "referenceSpeed": 140,
                    "referencePitch": 43, "synthesisSpeed": 1.0, "nfeStep": 16,
                },
            }
            copied["settings"] = {
                **voice_settings[speaker],
                "seed": int(candidate_rows[chunk_id]["seed"]),
                "seedSelection": "auto-first-passing",
            }
            copied["timing"] = {
                "cpuSeconds": None,
                "wallSeconds": None,
                "audioDurationSeconds": duration,
                "rtf": None,
                "cpuRtf": None,
                "encodeWallSeconds": None,
                "measurementStatus": "not-recorded-in-source-candidate-artifact",
            }
        if source_kind == "calibrated-candidate":
            copied["seedSelectionEvidence"] = candidate_rows[chunk_id]["trialEvidence"]
        copied["resumeSource"] = source_kind
        completed.append(copied)

    source_trials = source_manifest.get("autoSeedTrials", {})
    generated_trials = generated_manifest.get("autoSeedTrials", {})
    if not isinstance(source_trials, dict) or not isinstance(generated_trials, dict):
        raise PartialResumeError("AUTO_SEED_TRIALS_INVALID")
    merged_trials = dict(source_trials)
    for chunk_id, attempts in generated_trials.items():
        if chunk_id in merged_trials:
            raise PartialResumeError("AUTO_SEED_TRIALS_DUPLICATE_CHUNK")
        merged_trials[chunk_id] = attempts
    for chunk_id, candidate in candidate_rows.items():
        evidence = dict(candidate["trialEvidence"])
        prior_attempts = merged_trials.get(chunk_id, [])
        prior = next(
            (row for row in prior_attempts if row.get("seed") == candidate["seed"]),
            None,
        )
        if prior is None:
            raise PartialResumeError("CANDIDATE_TRIAL_HISTORY_MISSING")
        evidence["attempt"] = prior.get("attempt")
        evidence["cacheHit"] = prior.get("cacheHit")
        merged_trials[chunk_id] = [
            evidence if row.get("seed") == candidate["seed"] else row
            for row in prior_attempts
        ]

    if (source_root / "auto-seed-trials").is_dir():
        shutil.copytree(
            source_root / "auto-seed-trials",
            output_root / "auto-seed-trials",
            dirs_exist_ok=True,
        )
    if (generated_root / "auto-seed-trials").is_dir():
        shutil.copytree(
            generated_root / "auto-seed-trials",
            output_root / "auto-seed-trials",
            dirs_exist_ok=True,
        )
    if (generated_root / "logs").is_dir():
        shutil.copytree(generated_root / "logs", output_root / "logs", dirs_exist_ok=True)
    if (generated_root / "weight-preflight.json").is_file():
        shutil.copy2(generated_root / "weight-preflight.json", output_root / "weight-preflight.json")

    result = dict(generated_manifest)
    result.update({
        "status": "complete",
        "dryRun": False,
        "modelInferenceInvoked": True,
        "episodeId": full_manifest.get("episodeId"),
        "episodeScriptSha256": source_manifest.get("episodeScriptSha256"),
        "selectedChunkId": None,
        "selectedChunkIds": expected_ids,
        "chunksPlanned": len(expected_ids),
        "totalChunksInScript": len(full_manifest.get("chunks", [])),
        "completedChunks": completed,
        "autoSeedTrials": merged_trials,
        "weights": source_manifest.get("weights"),
        "references": common_refs,
        "sourceProvenance": source_manifest.get("sourceProvenance"),
        "resumedFromRunId": plan.get("sourceRunId"),
        "resumedChunkIds": row.get("preservedChunkIds", []),
        "generatedChunkIds": missing_ids,
        "partialResume": True,
        "unmeasuredInferenceTimingChunkIds": [
            item["chunkId"] for item in completed
            if item.get("timing", {}).get("measurementStatus") == "not-recorded-in-source-candidate-artifact"
        ],
    })
    write_json(output_root / "manifest.json", result)
    write_json(output_root / "partial-resume-evidence.json", {
        "sourceRunId": plan.get("sourceRunId"),
        "shard": shard,
        "preservedChunkIds": row.get("preservedChunkIds", []),
        "generatedChunkIds": missing_ids,
        "totalCompletedChunks": len(completed),
        "noPreservedChunkRegenerated": True,
        "candidateSelection": candidate_rows,
    })
    return result
