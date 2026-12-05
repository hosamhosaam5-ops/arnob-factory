#!/usr/bin/env python3
"""Download, verify and plan reuse of complete or partial source shards."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))



def run_ascii(args: list[str]) -> str:
    from studio.partial_resume import PartialResumeError
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "ascii:backslashreplace"
    result = subprocess.run(
        args,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="backslashreplace",
        timeout=240,
    )
    output = result.stdout + result.stderr
    if any("\u0600" <= char <= "\u06ff" for char in output):
        raise PartialResumeError("RESUME_LOG_PRIVACY_REJECT")
    if result.returncode != 0:
        raise PartialResumeError("RESUME_SOURCE_ARTIFACT_DOWNLOAD_REJECT")
    return output


def main() -> int:
    from studio.partial_resume import PartialResumeError, build_resume_plan, write_json
    from studio.shard_matrix import build_shard_matrix
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--source-script", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--github-output", type=Path, required=True)
    args = parser.parse_args()

    report = {
        "schemaVersion": 1,
        "decision": "reject",
        "reasonCodes": [],
        "sourceRunId": None,
        "shards": [],
        "allExistingMediaVerified": False,
        "allReferencesVerified": False,
        "newInferenceChunkIds": [],
    }
    try:
        request = json.loads(args.request.read_text(encoding="utf-8"))
        auth = request.get("run_authorization", {})
        source_run_id = str(auth.get("reuseShardArtifactsFromRun", ""))
        if not source_run_id.isdigit() or len(source_run_id) < 6:
            raise PartialResumeError("SOURCE_RUN_ID_INVALID")
        allowed = auth.get("allowedNewInferenceChunkIds")
        candidates = auth.get("resumeCandidateSeeds")
        if not isinstance(allowed, list) or not isinstance(candidates, dict):
            raise PartialResumeError("PARTIAL_RESUME_AUTHORIZATION_MISSING")
        if args.output_dir.exists() and any(args.output_dir.iterdir()):
            raise PartialResumeError("RESUME_OUTPUT_NOT_EMPTY")
        args.output_dir.mkdir(parents=True, exist_ok=True)

        full_path = args.output_dir / "full.json"
        run_ascii([
            sys.executable,
            str(ROOT / "scripts/studio/script_to_chunks.py"),
            "--script",
            str(args.source_script),
            "--output",
            str(full_path),
        ])
        full = json.loads(full_path.read_text(encoding="ascii"))
        ids = [str(item.get("chunkId") or "") for item in full.get("chunks", [])]
        matrix = build_shard_matrix(ids)

        downloaded_root = args.output_dir / "downloaded"
        accepted_root = args.output_dir / "accepted-shards"
        source_roots: dict[str, Path | None] = {}
        artifact_evidence = []
        for shard in ("shard-01", "shard-02", "shard-03"):
            target = downloaded_root / shard
            output = run_ascii([
                sys.executable,
                str(ROOT / "scripts/studio/download_shard_artifact.py"),
                "--repository",
                args.repository,
                "--run-id",
                source_run_id,
                "--request-id",
                request["id"],
                "--shard",
                shard,
                "--destination",
                str(target),
            ])
            source_roots[shard] = target
            artifact_evidence.append({
                "shard": shard,
                "verified": True,
                "downloadEvidence": output.splitlines()[-1] if output.splitlines() else "VERIFIED",
            })

        plan = build_resume_plan(
            full,
            matrix,
            source_roots,
            {str(key): int(value) for key, value in candidates.items()},
            [str(value) for value in allowed],
            source_run_id=int(source_run_id),
        )
        for shard in plan["shards"]:
            source = source_roots[shard["shard"]]
            if source is None:
                raise PartialResumeError("SOURCE_SHARD_UNAVAILABLE")
            destination = accepted_root / shard["shard"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, destination)
        plan["sourceArtifactEvidence"] = artifact_evidence
        plan["sourceRequestId"] = request["id"]
        write_json(args.output_dir / "resume-plan.json", plan)

        report.update({
            "decision": "reuse_partial" if plan["missingChunkIds"] else "reuse_complete",
            "sourceRunId": int(source_run_id),
            "shards": [
                {
                    "shard": item["shard"],
                    "mode": item["mode"],
                    "expectedChunkCount": len(item["expectedChunkIds"]),
                    "preservedChunkIds": item["preservedChunkIds"],
                    "missingChunkIds": item["missingChunkIds"],
                    "selectedCandidateChunks": item["selectedCandidateChunks"],
                }
                for item in plan["shards"]
            ],
            "allExistingMediaVerified": plan["allExistingMediaVerified"],
            "allReferencesVerified": plan["allReferencesVerified"],
            "newInferenceChunkIds": plan["newInferenceChunkIds"],
            "candidateChunkIds": sorted(
                key for shard in plan["shards"] for key in shard["selectedCandidateChunks"]
            ),
            "expectedChunkCount": plan["expectedChunkCount"],
            "preservedChunkCount": plan["preservedChunkCount"],
        })
        write_json(args.report, report)
        with args.github_output.open("a", encoding="ascii") as stream:
            stream.write("reuse_approved=true\n")
            stream.write(f"partial_resume={'true' if plan['missingChunkIds'] else 'false'}\n")
        print(
            f"RESUME_PLAN_PASS source_run_id={source_run_id} "
            f"preserved={plan['preservedChunkCount']} missing={len(plan['missingChunkIds'])} "
            f"new_inference_chunks={len(plan['newInferenceChunkIds'])} "
            f"candidate_chunks={len(report['candidateChunkIds'])}"
        )
        return 0
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        json.JSONDecodeError,
        PartialResumeError,
        subprocess.SubprocessError,
    ) as exc:
        code = str(exc) or type(exc).__name__
        if any(char.isspace() for char in code):
            code = type(exc).__name__
        report["reasonCodes"] = [code]
        args.report.parent.mkdir(parents=True, exist_ok=True)
        write_json(args.report, report)
        with args.github_output.open("a", encoding="ascii") as stream:
            stream.write("reuse_approved=false\n")
            stream.write("partial_resume=false\n")
        print(f"RESUME_PLAN_REJECT code={code}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
