from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_ROOT = ROOT / "scripts"
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

OWNER_ALLOWLIST = {"hosamhosaam5-ops"}


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("JSON_OBJECT_REQUIRED")
    return value


def request_digest(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def validate_request(
    request_path: Path,
    script_path: Path,
    *,
    actor: str,
    branch: str,
    expected_sha: str,
    run_count: int,
) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    from studio.validate_contracts import validate_document
    from studio.validate_script import validate_script_document

    request = read_json(request_path)
    script = read_json(script_path)
    reasons: list[str] = []

    schema_errors = validate_document("episode-request", request)
    if schema_errors:
        reasons.append("REQUEST_SCHEMA_INVALID")
    if actor not in OWNER_ALLOWLIST:
        reasons.append("ACTOR_NOT_ALLOWLISTED")
    if not (branch.startswith("run/") or branch.startswith("preflight/dry-run/")):
        reasons.append("BRANCH_NOT_RUN_PREFIX")
    if not re.fullmatch(r"[0-9a-f]{40}", expected_sha):
        reasons.append("COMMIT_SHA_INVALID")
    auth = request.get("run_authorization", {})
    if not isinstance(auth, dict) or auth.get("authorized") is not True:
        reasons.append("RUN_AUTHORIZATION_MISSING")
    if (
        not isinstance(auth, dict)
        or not isinstance(auth.get("prNumber"), int)
        or auth.get("prNumber", 0) < 1
        or not isinstance(auth.get("authorizationRef"), str)
        or not auth.get("authorizationRef", "").strip()
        or auth.get("scope") != "one-time-run"
    ):
        reasons.append("RUN_AUTHORIZATION_REFERENCE_INVALID")
    if request.get("approved_by_owner") is not False:
        reasons.append("OWNER_APPROVAL_MUST_REMAIN_FALSE")
    if request.get("spendLimitUsd") != 0 or request.get("externalUpload") is not False:
        reasons.append("COST_OR_UPLOAD_POLICY_INVALID")
    if request.get("deliveryMode") != "local-only":
        reasons.append("DELIVERY_MODE_INVALID")
    cap = request.get("maxRuns")
    one_time_auth = (
        request.get("episodeId") == "letter-b-mini-20261130"
        and request.get("id") == "b-mini-request-01"
        and cap == 15
        and isinstance(auth, dict)
        and auth.get("authorizationRef") == "explicit-owner-instruction-2026-12-01-b-mini-run-15"
        and auth.get("oneTimeRunCap") == 15
        and auth.get("oneTimePreviousExecuteRuns") == 3
        and auth.get("expectedRunNumber") == 15
        and auth.get("supersededFailedRunId") == 46733165509
        and auth.get("prNumber") == 42
    )
    if cap == 9:
        pass
    elif not one_time_auth:
        reasons.append("RUN_CAP_ONE_TIME_AUTHORIZATION_INVALID")
    elif run_count != 3:
        reasons.append("RUN_CAP_ONE_TIME_AUTHORIZATION_STALE")
    if not isinstance(cap, int) or cap < 1:
        reasons.append("RUN_CAP_INVALID")
    elif run_count >= cap:
        reasons.append("RUN_CAP_REACHED")

    if script.get("episodeId") != request.get("episodeId"):
        reasons.append("SCRIPT_EPISODE_ID_MISMATCH")
    script_errors = validate_script_document(script, root=ROOT)
    if script_errors:
        reasons.append("SCRIPT_SEMANTIC_INVALID")
    if script.get("ageGroup") != request.get("ageGroup"):
        reasons.append("SCRIPT_AGE_GROUP_MISMATCH")
    if script.get("format") != request.get("format"):
        reasons.append("SCRIPT_FORMAT_MISMATCH")
    try:
        delta = abs(float(script.get("targetDurationSeconds")) - float(request.get("targetDurationSeconds")))
        if delta > 0.25:
            reasons.append("SCRIPT_DURATION_MISMATCH")
    except (TypeError, ValueError):
        reasons.append("SCRIPT_DURATION_INVALID")

    return request, script, sorted(set(reasons))


def validate_dry_run_proof(
    proof_path: Path,
    *,
    request_sha256: str,
    commit_sha: str,
) -> list[str]:
    try:
        proof = read_json(proof_path)
    except (OSError, ValueError, json.JSONDecodeError):
        return ["DRY_RUN_PROOF_UNREADABLE"]
    reasons = []
    if proof.get("status") != "pass" or proof.get("passed") is not True:
        reasons.append("DRY_RUN_PROOF_NOT_PASSING")
    if proof.get("requestSha256") != request_sha256:
        reasons.append("DRY_RUN_REQUEST_HASH_MISMATCH")
    if proof.get("commitSha") != commit_sha:
        reasons.append("DRY_RUN_COMMIT_SHA_MISMATCH")
    return reasons


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--run-count", type=int, required=True)
    parser.add_argument("--proof", type=Path)
    parser.add_argument("--mode", choices=("dry-run", "execute"), default="dry-run")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    try:
        request, script, reasons = validate_request(
            args.request,
            args.script,
            actor=args.actor,
            branch=args.branch,
            expected_sha=args.sha,
            run_count=args.run_count,
        )
        digest = request_digest(args.request)
        if args.mode == "execute":
            if args.proof is None:
                reasons.append("DRY_RUN_PROOF_REQUIRED")
            else:
                reasons.extend(validate_dry_run_proof(
                    args.proof, request_sha256=digest, commit_sha=args.sha
                ))
        report = {
            "schemaVersion": 1,
            "episodeId": request.get("episodeId"),
            "mode": args.mode,
            "requestSha256": digest,
            "commitSha": args.sha,
            "actorAllowed": args.actor in OWNER_ALLOWLIST,
            "runCountBeforeThisRun": args.run_count,
            "runCap": request.get("maxRuns"),
            "scriptSegmentCount": len(script.get("segments", [])),
            "scriptFormat": script.get("format"),
            "requestFormat": request.get("format"),
            "scriptTargetDurationSeconds": script.get("targetDurationSeconds"),
            "requestTargetDurationSeconds": request.get("targetDurationSeconds"),
            "ownerApproval": request.get("approved_by_owner"),
            "externalUpload": request.get("externalUpload"),
            "passed": not reasons,
            "status": "pass" if not reasons else "fail",
            "reasonCodes": sorted(set(reasons)),
        }
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
            encoding="ascii",
        )
        print(
            f"EPISODE_POLICY_{report['status'].upper()} "
            f"episode={request.get('episodeId', 'unknown')} "
            f"mode={args.mode} segments={report['scriptSegmentCount']} "
            f"reasons={len(report['reasonCodes'])} request_sha256={digest}"
        )
        for code in report["reasonCodes"]:
            print(f"EPISODE_POLICY_REASON code={code}")
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            '{"schemaVersion":1,"passed":false,"status":"fail","reasonCodes":["POLICY_INPUT_INVALID"]}\n',
            encoding="ascii",
        )
        print("EPISODE_POLICY_FAIL reason=POLICY_INPUT_INVALID")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
