#!/usr/bin/env python3
"""Fail-closed verification of immutable Run 8 render inputs before frame rendering."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import wave
from pathlib import Path
from typing import Any

EXPECTED_FRAMES = 535
EXPECTED_CHUNKS = 8
EXPECTED_WEIGHTS = {
    "silma": "f43256d0b78b8803c638aed0875da5a4b372b4a784690a0156e5baff14f7336c",
    "vocos": "97ec976ad1fd67a33ab2682d29c0ac7df85234fae875aefcc5fb215681a91b2a",
}
LEGACY_PISTACHIO_SHA = "31bcd745b476ea64d5a03ee6b8bf285de5ae822537f27c14902f2043f5ce0836"
PISTACHIO_SHA = "f5318de003d2a9d41852478cddcf9439be976132f1d420aab72a10c78c97389f"
PISTACHIO_PCM_SHA = "724b5f6020aef1f87d0942d15cb2f6aa78a70fbbfbf86d2800cd2b99972a49cb"
HAZELNUT_SHA = "d8bc7d163a0ece3c4b885619473ddf8ac2cd4894672227aaa5d141bd82108e5d"
HAZELNUT_PCM_SHA = "225479707276b3947c1e453da4074798b968183a2a969ceae0869ca69e14e9da"
APPROVAL_ID = "pistachio-ar-f3-method-a-v2"
EXPECTED_SPEAKERS = {
    "chunk-01": "pistachio",
    "chunk-02": "hazelnut",
    "chunk-03": "pistachio",
    "chunk-04": "hazelnut",
    "chunk-05": "pistachio",
    "chunk-06": "hazelnut",
    "chunk-07": "pistachio",
    "chunk-08": "hazelnut",
}


def require(condition: bool, code: str) -> None:
    if not condition:
        raise ValueError(code)


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), "json_root_invalid")
    return value


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def wav_fingerprint(path: Path) -> dict[str, Any]:
    with wave.open(str(path), "rb") as audio:
        require(audio.getcomptype() == "NONE", "reference_audio_compression_invalid")
        frames = audio.readframes(audio.getnframes())
        return {
            "fileSha256": sha256_file(path),
            "pcmSha256": hashlib.sha256(frames).hexdigest(),
            "sampleRate": audio.getframerate(),
            "channels": audio.getnchannels(),
            "sampleWidthBytes": audio.getsampwidth(),
            "samples": audio.getnframes(),
            "sizeBytes": path.stat().st_size,
        }


def validate_metadata(
    manifest: dict[str, Any],
    weight_preflight: dict[str, Any],
    reference_manifest: dict[str, Any],
    approval: dict[str, Any],
    baseline: dict[str, Any],
) -> dict[str, int]:
    require(manifest.get("schemaVersion") == 1, "manifest_schema_invalid")
    require(manifest.get("status") == "complete", "run8_not_complete")
    require(manifest.get("episodeId") == "letter-alif", "episode_identity_invalid")
    require(manifest.get("dryRun") is False, "run8_must_be_fixed_inference")
    require(manifest.get("modelInferenceInvoked") is True, "run8_inference_not_recorded")
    require(manifest.get("nfeStep") == 16, "run8_nfe_step_mismatch")
    require(manifest.get("method") == "A", "voice_method_mismatch")
    require(manifest.get("chunksPlanned") == EXPECTED_CHUNKS, "planned_chunk_count_mismatch")

    manifest_weights = manifest.get("weights", {})
    preflight_weights = weight_preflight.get("weights", {})
    require(weight_preflight.get("status") == "PASS", "weight_preflight_not_pass")
    for name, expected_sha in EXPECTED_WEIGHTS.items():
        recorded = manifest_weights.get(name, {})
        checked = preflight_weights.get(name, {})
        for row in (recorded, checked):
            require(row.get("sha256") == expected_sha, "weight_sha_mismatch")
            require(row.get("expectedSha256") == expected_sha, "weight_expected_sha_mismatch")
            require(row.get("verifiedBeforeInference") is True, "weight_not_verified_before_inference")

    require(reference_manifest.get("method") == "A", "reference_method_mismatch")
    require(reference_manifest.get("engine") == "eSpeak NG", "reference_engine_mismatch")
    require(reference_manifest.get("license") == "GPL-3.0-or-later", "reference_license_mismatch")
    files = reference_manifest.get("files", {})
    manifest_refs = manifest.get("references", {})
    require(files.keys() == {"pistachio", "hazelnut"}, "reference_manifest_personas_invalid")
    require(manifest_refs.keys() == {"pistachio", "hazelnut"}, "manifest_reference_personas_invalid")
    for persona in ("pistachio", "hazelnut"):
        for key in ("path", "sha256", "sizeBytes", "sampleRate", "channels"):
            require(
                files[persona].get(key) == manifest_refs[persona].get(key),
                "reference_manifest_snapshot_mismatch",
            )

    legacy = approval.get("supersedes", {})
    require(approval.get("approvalId") == APPROVAL_ID, "current_reference_approval_mismatch")
    require(approval.get("fileSha256") == PISTACHIO_SHA, "current_reference_file_sha_mismatch")
    require(approval.get("sha256") == PISTACHIO_SHA, "current_reference_sha_mismatch")
    require(approval.get("pcmSha256") == PISTACHIO_PCM_SHA, "current_reference_pcm_sha_mismatch")
    require(legacy.get("sha256") == LEGACY_PISTACHIO_SHA, "legacy_reference_identity_mismatch")
    require(legacy.get("reproducible") is False, "legacy_reference_reproducibility_changed")
    require(approval.get("sampleRate") == 24000 and approval.get("channels") == 1, "current_reference_format_mismatch")
    require(approval.get("samples") == 115637 and approval.get("sizeBytes") == 231352, "current_reference_dimensions_mismatch")

    approved_refs = approval.get("references", {})
    pistachio = approved_refs.get("pistachio", {})
    hazelnut = approved_refs.get("hazelnut", {})
    require(pistachio.get("fileSha256") == PISTACHIO_SHA, "approved_pistachio_file_sha_mismatch")
    require(pistachio.get("pcmSha256") == PISTACHIO_PCM_SHA, "approved_pistachio_pcm_sha_mismatch")
    require(hazelnut.get("fileSha256") == HAZELNUT_SHA, "approved_hazelnut_file_sha_mismatch")
    require(hazelnut.get("pcmSha256") == HAZELNUT_PCM_SHA, "approved_hazelnut_pcm_sha_mismatch")
    require(hazelnut.get("sampleRate") == 24000 and hazelnut.get("channels") == 1, "approved_hazelnut_format_mismatch")
    require(hazelnut.get("samples") == 134371 and hazelnut.get("file") == "hazelnut-reference.wav", "approved_hazelnut_dimensions_mismatch")

    for persona, expected in (
        ("pistachio", {"voice": "ar+f3", "speed": 160, "pitch": 68, "file": "pistachio-reference.wav"}),
        ("hazelnut", {"voice": "ar+m3", "speed": 140, "pitch": 43, "file": "hazelnut-reference.wav"}),
    ):
        actual = reference_manifest.get("personas", {}).get(persona, {})
        for key, value in expected.items():
            require(actual.get(key) == value, "reference_persona_setting_mismatch")

    chunks = manifest.get("completedChunks", [])
    require(len(chunks) == EXPECTED_CHUNKS, "completed_chunk_count_mismatch")
    seen: set[str] = set()
    for item in chunks:
        chunk_id = item.get("chunkId")
        require(chunk_id in EXPECTED_SPEAKERS and chunk_id not in seen, "chunk_identity_invalid")
        seen.add(chunk_id)
        speaker = EXPECTED_SPEAKERS[chunk_id]
        require(item.get("speakerId") == speaker, "chunk_speaker_mismatch")
        reference = item.get("reference", {})
        expected_path = speaker + "-reference.wav"
        require(reference.get("path") == expected_path, "chunk_reference_path_mismatch")
        require(reference.get("sampleRate") == 24000 and reference.get("channels") == 1, "chunk_reference_format_mismatch")
        if speaker == "hazelnut":
            require(reference.get("sha256") == HAZELNUT_SHA, "hazelnut_chunk_reference_mismatch")
            require(reference.get("sizeBytes") == 268820, "hazelnut_chunk_reference_size_mismatch")
        elif chunk_id == "chunk-03":
            require(reference.get("sha256") == PISTACHIO_SHA, "replacement_chunk_reference_mismatch")
            require(reference.get("canonicalSha256") == PISTACHIO_SHA, "replacement_chunk_canonical_sha_mismatch")
            require(reference.get("pcmSha256") == PISTACHIO_PCM_SHA, "replacement_chunk_pcm_sha_mismatch")
            require(reference.get("approvalId") == APPROVAL_ID, "replacement_chunk_approval_mismatch")
            require(reference.get("legacyReferenceSha256") == LEGACY_PISTACHIO_SHA, "replacement_legacy_sha_mismatch")
            require(reference.get("legacyReferenceReproducible") is False, "replacement_legacy_status_mismatch")
            require(reference.get("sizeBytes") == 231352, "replacement_chunk_size_mismatch")
        else:
            require(reference.get("sha256") == LEGACY_PISTACHIO_SHA, "legacy_pistachio_chunk_reference_mismatch")
            require(reference.get("sizeBytes") == 231352, "legacy_pistachio_chunk_size_mismatch")
    require(seen == set(EXPECTED_SPEAKERS), "chunk_set_incomplete")

    history = manifest.get("replacementHistory", [])
    require(len(history) == 1 and history[0].get("chunkId") == "chunk-03", "reference_transition_history_invalid")
    transition = history[0].get("referenceTransition", {})
    require(history[0].get("referenceSha256") == PISTACHIO_SHA, "replacement_history_sha_mismatch")
    require(transition.get("approvalId") == APPROVAL_ID, "reference_transition_approval_mismatch")
    require(transition.get("fromSha256") == LEGACY_PISTACHIO_SHA, "reference_transition_source_mismatch")
    require(transition.get("toSha256") == PISTACHIO_SHA, "reference_transition_target_mismatch")
    require(transition.get("pcmSha256") == PISTACHIO_PCM_SHA, "reference_transition_pcm_mismatch")

    require(baseline.get("frameCount") == EXPECTED_FRAMES, "baseline_frame_count_mismatch")
    frames = baseline.get("frames", [])
    require(len(frames) == EXPECTED_FRAMES, "baseline_frame_records_mismatch")
    for index, row in enumerate(frames, start=1):
        expected_path = f"frames/frame_{index:06d}.png"
        require(row.get("path") == expected_path, "baseline_frame_order_or_path_mismatch")
        require(re.fullmatch(r"[0-9a-f]{64}", str(row.get("sha256", ""))) is not None, "baseline_frame_sha_invalid")
        require(isinstance(row.get("sizeBytes"), int) and row["sizeBytes"] > 0, "baseline_frame_size_invalid")
    return {"chunks": len(chunks), "frames": len(frames), "weights": len(EXPECTED_WEIGHTS), "references": 2}


def verify_reference_files(reference_dir: Path, approval: dict[str, Any]) -> None:
    refs = approval["references"]
    for persona in ("pistachio", "hazelnut"):
        row = refs[persona]
        path = reference_dir / row["file"]
        require(path.is_file(), "approved_reference_file_missing")
        observed = wav_fingerprint(path)
        require(observed["fileSha256"] == row["fileSha256"], "approved_reference_file_sha_mismatch")
        require(observed["pcmSha256"] == row["pcmSha256"], "approved_reference_pcm_sha_mismatch")
        require(observed["sampleRate"] == row["sampleRate"], "approved_reference_sample_rate_mismatch")
        require(observed["channels"] == row["channels"], "approved_reference_channel_mismatch")
        require(observed["samples"] == row["samples"], "approved_reference_sample_count_mismatch")
        require(observed["sampleWidthBytes"] == 2, "approved_reference_sample_width_mismatch")
        require(observed["sizeBytes"] == path.stat().st_size, "approved_reference_size_mismatch")


def verify_baseline_files(baseline_dir: Path, baseline: dict[str, Any]) -> None:
    root = baseline_dir.resolve()
    for row in baseline["frames"]:
        relative = Path(row["path"])
        require(not relative.is_absolute() and ".." not in relative.parts, "baseline_frame_path_unsafe")
        path = (root / relative).resolve()
        require(path.is_relative_to(root) and path.is_file(), "baseline_frame_file_missing")
        require(path.stat().st_size == row["sizeBytes"], "baseline_frame_file_size_mismatch")
        require(sha256_file(path) == row["sha256"], "baseline_frame_file_sha_mismatch")


def verify_run8_inputs(
    input_dir: Path,
    baseline_dir: Path,
    reference_dir: Path,
    approval_file: Path,
) -> dict[str, int]:
    manifest = read_json(input_dir / "manifest.json")
    weight_preflight = read_json(input_dir / "weight-preflight.json")
    reference_manifest = read_json(input_dir / "references" / "reference-manifest.json")
    approval = read_json(approval_file)
    baseline = read_json(baseline_dir / "frame-hashes.json")
    summary = validate_metadata(manifest, weight_preflight, reference_manifest, approval, baseline)
    verify_reference_files(reference_dir, approval)
    verify_baseline_files(baseline_dir, baseline)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--baseline-dir", type=Path, required=True)
    parser.add_argument("--references-dir", type=Path, required=True)
    parser.add_argument("--approval-file", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = verify_run8_inputs(args.input_dir, args.baseline_dir, args.references_dir, args.approval_file)
    except (OSError, ValueError, KeyError, TypeError, wave.Error, json.JSONDecodeError):
        print("RUN8_INPUT_FINGERPRINT_RESULT status=FAIL code=INPUT_FINGERPRINT_CHECK_FAILED")
        return 2
    print(
        "RUN8_INPUT_FINGERPRINT_RESULT status=PASS "
        f"chunks={result['chunks']} frames={result['frames']} "
        f"weights={result['weights']} references={result['references']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
