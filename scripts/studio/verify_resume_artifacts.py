#!/usr/bin/env python3
"""Verify a complete prior shard set without editing it; any rejection forces full regeneration."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_NAMES = {
    "shard-01": "episode-shard-shard-01-46733165509",
    "shard-02": "episode-shard-shard-02-46733165509",
    "shard-03": "episode-shard-shard-03-46733165509",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def gh_json(args: list[str]) -> dict[str, Any]:
    result = subprocess.run(["gh", "api", *args], cwd=ROOT, capture_output=True,
                            text=True, encoding="utf-8", errors="backslashreplace", timeout=60)
    output = result.stdout + result.stderr
    if any("\u0600" <= char <= "\u06ff" for char in output):
        raise RuntimeError("GITHUB_API_LOG_NOT_ASCII")
    if result.returncode != 0:
        raise RuntimeError("GITHUB_API_UNAVAILABLE")
    value = json.loads(result.stdout)
    if not isinstance(value, dict):
        raise RuntimeError("GITHUB_API_RESPONSE_INVALID")
    return value


def gh_download(run_id: str, repository: str, artifact_name: str, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["gh", "run", "download", run_id, "--repo", repository, "--name", artifact_name,
         "--dir", str(destination)],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="backslashreplace",
        timeout=180,
    )
    output = result.stdout + result.stderr
    if any("\u0600" <= char <= "\u06ff" for char in output):
        raise RuntimeError("ARTIFACT_DOWNLOAD_LOG_NOT_ASCII")
    if result.returncode != 0:
        raise RuntimeError("ARTIFACT_DOWNLOAD_FAILED")


def write_github_output(path: Path, values: dict[str, str]) -> None:
    with path.open("a", encoding="ascii") as stream:
        for key, value in values.items():
            if "\n" in value or "\r" in value:
                raise RuntimeError("GITHUB_OUTPUT_VALUE_INVALID")
            stream.write(f"{key}={value}\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--source-script", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--github-output", type=Path, required=True)
    args = parser.parse_args()

    reasons: list[str] = []
    report: dict[str, Any] = {
        "schemaVersion": 1,
        "sourceRunId": "46733165509",
        "decision": "reject",
        "reasonCodes": reasons,
        "artifactChecks": [],
        "manifestValidation": [],
        "allMediaHashesMatched": False,
        "allSeedsMatched": False,
    }
    request = json.loads(args.request.read_text(encoding="utf-8"))
    checkpoint = request.get("resumeCheckpoint", {})
    evidence_dir = ROOT / "docs/studio/evidence"
    csv_path = ROOT / checkpoint.get("chunksCsv", "")
    metrics_path = ROOT / checkpoint.get("metricsJson", "")
    download_root = args.output_dir / "downloaded"
    accepted_root = args.output_dir / "accepted-shards"
    if args.output_dir.exists():
        shutil.rmtree(args.output_dir)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    try:
        if checkpoint.get("runId") != "46733165509":
            raise RuntimeError("CHECKPOINT_RUN_ID_MISMATCH")
        if checkpoint.get("sourceSha") != "cdf6af2e02b3a6d7b89d135c6c8150bea0b60167":
            raise RuntimeError("CHECKPOINT_SOURCE_SHA_MISMATCH")
        if not csv_path.is_file() or not metrics_path.is_file():
            raise RuntimeError("PUBLISHED_RESUME_EVIDENCE_MISSING")
        metrics = json.loads(metrics_path.read_text(encoding="ascii"))
        if (str(metrics.get("runId")) != "46733165509" or metrics.get("runNumber") != 14
                or metrics.get("runAttempt") != 1 or metrics.get("runConclusion") != "failure"
                or metrics.get("headSha") != checkpoint["sourceSha"]):
            raise RuntimeError("PUBLISHED_METRICS_IDENTITY_MISMATCH")
        run = gh_json([f"repos/{args.repository}/actions/runs/46733165509"])
        if (run.get("head_sha") != checkpoint["sourceSha"] or run.get("run_number") != 14
                or run.get("run_attempt") != 1 or run.get("conclusion") != "failure"
                or run.get("head_branch") != "run/execute/b-mini"):
            raise RuntimeError("SOURCE_RUN_IDENTITY_MISMATCH")

        artifact_ids = checkpoint.get("artifactIds", {})
        expected_ids = {
            "shard-01": "15534252682",
            "shard-02": "15533538548",
            "shard-03": "15534921855",
        }
        if artifact_ids != expected_ids or metrics.get("runConclusion") != "failure":
            raise RuntimeError("ARTIFACT_ID_SET_MISMATCH")

        with csv_path.open(newline="", encoding="ascii") as stream:
            csv_rows = list(csv.DictReader(stream))
        csv_by_id = {row["chunkId"]: row for row in csv_rows}
        metrics_by_id = {row["chunkId"]: row for row in metrics.get("chunks", [])}
        if len(csv_rows) != 24 or set(csv_by_id) != set(metrics_by_id):
            raise RuntimeError("PUBLISHED_CHUNK_SET_MISMATCH")
        if len(metrics.get("shards", [])) != 3:
            raise RuntimeError("PUBLISHED_SHARD_COUNT_MISMATCH")

        all_hashes_match = True
        all_seeds_match = True
        downloaded_dirs: dict[str, Path] = {}
        for shard, artifact_id in expected_ids.items():
            artifact = gh_json([f"repos/{args.repository}/actions/artifacts/{artifact_id}"])
            expected_name = ARTIFACT_NAMES[shard]
            workflow_run = artifact.get("workflow_run", {})
            if (artifact.get("expired") is not False or artifact.get("name") != expected_name
                    or str(workflow_run.get("id")) != "46733165509"):
                raise RuntimeError(f"{shard.upper()}_ARTIFACT_METADATA_MISMATCH")
            target = download_root / shard
            gh_download("46733165509", args.repository, expected_name, target)
            manifest_path = target / "manifest.json"
            if not manifest_path.is_file():
                raise RuntimeError(f"{shard.upper()}_MANIFEST_MISSING")
            manifest = json.loads(manifest_path.read_text(encoding="ascii"))
            chunks = manifest.get("completedChunks", [])
            if manifest.get("status") != "complete" or manifest.get("dryRun") is not False or len(chunks) != 8:
                raise RuntimeError(f"{shard.upper()}_MANIFEST_STATE_INVALID")
            downloaded_dirs[shard] = target
            for chunk in chunks:
                chunk_id = chunk.get("chunkId")
                csv_row = csv_by_id.get(chunk_id)
                metrics_row = metrics_by_id.get(chunk_id)
                if csv_row is None or metrics_row is None or csv_row.get("shard") != shard[-2:]:
                    raise RuntimeError(f"{shard.upper()}_CHUNK_NOT_IN_PUBLISHED_REPORT")
                chosen_seed = chunk.get("settings", {}).get("seed")
                if (str(chosen_seed) != csv_row.get("chosenSeed")
                        or chosen_seed != metrics_row.get("chosenSeed")):
                    all_seeds_match = False
                    raise RuntimeError(f"{chunk_id.upper()}_SEED_MISMATCH")
                for media_key, csv_key in (("wav", "wavSha256"), ("mp3", "mp3Sha256")):
                    metadata = chunk.get(media_key, {})
                    relative = Path(metadata.get("path", ""))
                    if relative.is_absolute() or ".." in relative.parts:
                        raise RuntimeError(f"{chunk_id.upper()}_UNSAFE_MEDIA_PATH")
                    media_path = target / relative
                    actual_hash = sha256(media_path) if media_path.is_file() else ""
                    expected_hash = csv_row[csv_key]
                    if (actual_hash != expected_hash or actual_hash != metadata.get("sha256")
                            or actual_hash != metrics_row.get(csv_key)):
                        all_hashes_match = False
                        raise RuntimeError(f"{chunk_id.upper()}_{media_key.upper()}_SHA_MISMATCH")
            report["artifactChecks"].append({
                "shard": shard,
                "artifactId": artifact_id,
                "artifactName": expected_name,
                "chunkCount": len(chunks),
                "mediaHashesMatched": True,
                "seedsMatched": True,
            })

        report["allMediaHashesMatched"] = all_hashes_match
        report["allSeedsMatched"] = all_seeds_match
        full_path = args.output_dir / "full.json"
        adapter = subprocess.run(
            [sys.executable, str(ROOT / "scripts/studio/script_to_chunks.py"),
             "--script", str(args.source_script), "--output", str(full_path)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
            errors="backslashreplace", timeout=60,
        )
        adapter_output = adapter.stdout + adapter.stderr
        if adapter.returncode != 0 or any("\u0600" <= char <= "\u06ff" for char in adapter_output):
            raise RuntimeError("SOURCE_ADAPTER_FAILED")
        full = json.loads(full_path.read_text(encoding="ascii"))
        shard_ids = {
            "shard-01": [f"chunk-{n:02d}" for n in range(1, 9)],
            "shard-02": [f"chunk-{n:02d}" for n in range(9, 17)],
            "shard-03": [f"chunk-{n:02d}" for n in range(17, 25)],
        }
        for shard, target in downloaded_dirs.items():
            shard_data = dict(full)
            selected = [chunk for chunk in full["chunks"] if chunk["chunkId"] in shard_ids[shard]]
            if [chunk["chunkId"] for chunk in selected] != shard_ids[shard] or len(selected) != 8:
                raise RuntimeError(f"{shard.upper()}_SOURCE_SELECTION_MISMATCH")
            shard_data["chunks"] = selected
            shard_json = args.output_dir / f"{shard}.json"
            shard_json.write_text(json.dumps(shard_data, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
            validation = subprocess.run(
                [sys.executable, str(ROOT / "scripts/validate_silma_episode.py"), str(target), str(shard_json)],
                cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                errors="backslashreplace", timeout=300,
            )
            validation_output = validation.stdout + validation.stderr
            if any("\u0600" <= char <= "\u06ff" for char in validation_output):
                raise RuntimeError("REFERENCE_VALIDATOR_LOG_NOT_ASCII")
            mismatch = "Reference verification mode mismatch:" in validation_output
            report["manifestValidation"].append({
                "shard": shard,
                "exitCode": validation.returncode,
                "accepted": validation.returncode == 0,
                "reasonCode": (
                    "REFERENCE_VERIFICATION_MODE_MISMATCH"
                    if mismatch
                    else "REFERENCE_MANIFEST_REJECTED"
                    if validation.returncode != 0
                    else "ACCEPTED"
                ),
            })

        rejected = [row["shard"] for row in report["manifestValidation"] if not row["accepted"]]
        if rejected:
            report["decision"] = "reject"
            report["reasonCodes"].extend(
                f"ORIGINAL_MANIFEST_REJECTED_{shard.upper()}" for shard in rejected
            )
            report["decisionDetails"] = report["manifestValidation"]
            write_github_output(args.github_output, {"reuse_approved": "false"})
            print(
                "RESUME_DECISION=REJECT "
                f"validator_rejected={len(rejected)} of 3 regenerate_all_shards=true"
            )
            report["allMediaHashesMatched"] = all_hashes_match
            report["allSeedsMatched"] = all_seeds_match
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(
                json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
                encoding="ascii",
            )
            return 0

        accepted_root.mkdir(parents=True, exist_ok=True)
        for shard, source in downloaded_dirs.items():
            shutil.copytree(source, accepted_root / shard)
        report["decision"] = "reuse"
        report["reasonCodes"] = []
        report["allMediaHashesMatched"] = True
        report["allSeedsMatched"] = True
        write_github_output(args.github_output, {"reuse_approved": "true"})
        print("RESUME_DECISION=ACCEPT artifacts=3 chunks=24 media_sha=PASS seeds=PASS validators=PASS")
    except Exception as exc:
        reason = str(exc)
        if not reason or any(char.isspace() for char in reason):
            reason = "RESUME_REUSE_REJECTED"
        report["decision"] = "reject"
        report["reasonCodes"].append(reason)
        report["allMediaHashesMatched"] = all_hashes_match if "all_hashes_match" in locals() else False
        report["allSeedsMatched"] = all_seeds_match if "all_seeds_match" in locals() else False
        report["decisionDetails"] = [
            row for row in report["manifestValidation"] if row.get("accepted") is False
        ]
        if accepted_root.exists():
            shutil.rmtree(accepted_root)
        write_github_output(args.github_output, {"reuse_approved": "false"})
        print(f"RESUME_DECISION=REJECT reason={reason} regenerate_all_shards=true")

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
