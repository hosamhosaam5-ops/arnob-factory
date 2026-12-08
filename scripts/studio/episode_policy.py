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
    request = read_json(path)
    identity = dict(request)
    identity.pop("run_authorization", None)
    payload = json.dumps(identity, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")
    return sha256_bytes(payload)


def validate_request(
    request_path: Path,
    script_path: Path,
    *,
    actor: str,
    branch: str,
    expected_sha: str,
    pre_inference_failures: int = 0,
    prior_inference_started: bool = False,
    main_head_sha: str | None = None,
    request_run_count: int = 0,
    new_inference_runs: int = 0,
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
    if not isinstance(auth, dict):
        auth = {}
    request_sha = request_digest(request_path)
    if not isinstance(auth, dict) or auth.get("authorized") is not True:
        reasons.append("RUN_AUTHORIZATION_MISSING")
    if (
        not isinstance(auth, dict)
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
    if main_head_sha is not None and (
        not re.fullmatch(r"[0-9a-f]{40}", main_head_sha) or main_head_sha != expected_sha
    ):
        reasons.append("MAIN_SHA_REJECT")

    cap = request.get("maxRuns")
    if request.get("episodeId") == "letter-b-mini-20261130":
        legacy_fields = {"expectedRunNumber", "oneTimePreviousExecuteRuns", "oneTimeRunCap", "prNumber", "supersededFailedRunId"}
        if any(field in auth for field in legacy_fields):
            reasons.append("RUN_AUTHORIZATION_LEGACY_FIELDS_REJECT")
        if request.get("id") != "b-mini-request-01" or cap != 3:
            reasons.append("RUN_CAP_ONE_TIME_AUTHORIZATION_INVALID")
        if auth.get("authorizationRef") != "explicit-owner-instruction-2026-12-02-b-mini-run-once":
            reasons.append("RUN_AUTHORIZATION_REFERENCE_INVALID")
        if auth.get("requestSha256") != request_sha:
            reasons.append("REQUEST_SHA256_MISMATCH")
        if not re.fullmatch(r"[0-9a-f]{40}", str(auth.get("authorizationBaseSha", ""))):
            reasons.append("AUTHORIZATION_BASE_SHA_INVALID")
        if auth.get("maxPreInferenceFailures") != 5:
            reasons.append("MAX_PRE_INFERENCE_FAILURES_INVALID")
        if auth.get("maxRuns") != 7:
            reasons.append("MAX_RUNS_INVALID")
        if auth.get("maxNewInferenceRuns") != 0:
            reasons.append("MAX_NEW_INFERENCE_RUNS_INVALID")
        if not re.fullmatch(r"[0-9]{6,}", str(auth.get("reuseShardArtifactsFromRun", ""))):
            reasons.append("REUSE_SHARD_ARTIFACT_RUN_INVALID")
        if auth.get("maxRenderFailures") != 1:
            reasons.append("MAX_RENDER_FAILURES_INVALID")
        if auth.get("maxFinalizeRuns") != 2:
            reasons.append("MAX_FINALIZE_RUNS_INVALID")
        if request.get("episodeType") != "mini":
            reasons.append("EPISODE_TYPE_INVALID")
        duration_source = request.get("durationSource", {})
        if (
            not isinstance(duration_source, dict)
            or duration_source.get("kind") != "rendered-video"
            or duration_source.get("runId") != 47043375547
            or duration_source.get("artifactId") != 15689042617
            or duration_source.get("artifactZipSha256") != "b2d0fcc47d5e82f608555576c19c5ec5620f7dc64620f3941747036b6f1d8ce9"
            or duration_source.get("videoSha256") != "0504fb8943676bd08ccd3bb076b9c6525ed43bcbb922ef31ff41a91bc32fa75a"
        ):
            reasons.append("DURATION_EVIDENCE_INVALID")
        if not isinstance(pre_inference_failures, int) or isinstance(pre_inference_failures, bool) or pre_inference_failures < 0:
            reasons.append("PRE_INFERENCE_FAILURE_COUNT_INVALID")
        elif pre_inference_failures > auth.get("maxPreInferenceFailures", 5):
            reasons.append("PRE_INFERENCE_FAILURE_LIMIT_REACHED")
        if (
            not isinstance(request_run_count, int)
            or isinstance(request_run_count, bool)
            or request_run_count < 0
        ):
            reasons.append("REQUEST_RUN_COUNT_INVALID")
        elif request_run_count >= auth.get("maxRuns", 7):
            reasons.append("REQUEST_RUN_LIMIT_REACHED")
        if (
            not isinstance(new_inference_runs, int)
            or isinstance(new_inference_runs, bool)
            or new_inference_runs < 0
        ):
            reasons.append("NEW_INFERENCE_RUN_COUNT_INVALID")
        elif new_inference_runs > auth.get("maxNewInferenceRuns", 0):
            reasons.append("NEW_INFERENCE_RUN_LIMIT_REACHED")
        if prior_inference_started and (
            new_inference_runs != 0
            or not auth.get("reuseShardArtifactsFromRun")
        ):
            reasons.append("PRIOR_INFERENCE_ALREADY_STARTED")
    elif request.get("id") == "letter-b-lesson-20261204":
        expected_ref = "owner-instruction-2026-12-08-letter-b-lesson-20261204"
        expected_new_chunks = [f"chunk-{number:02d}" for number in range(9, 15)]
        if request.get("episodeId") != "letter-b-lesson-20261204" or cap != 6:
            reasons.append("RUN_CAP_ONE_TIME_AUTHORIZATION_INVALID")
        if auth.get("authorizationRef") != expected_ref:
            reasons.append("RUN_AUTHORIZATION_REFERENCE_INVALID")
        if auth.get("requestSha256") != request_sha:
            reasons.append("REQUEST_SHA256_MISMATCH")
        if auth.get("authorizationBaseSha") != "b837e05bae77c63fadbff436d636433c73dfbd3a":
            reasons.append("AUTHORIZATION_BASE_SHA_INVALID")
        limits = {
            "maxPreInferenceFailures": 8,
            "maxRuns": 10,
            "maxNewInferenceRuns": 3,
            "maxRenderFailures": 2,
            "maxFinalizeRuns": 3,
        }
        for field, expected_value in limits.items():
            if auth.get(field) != expected_value:
                reasons.append(field.upper() + "_INVALID")
        if (
            auth.get("reuseShardArtifactsFromRun") != "47314717547"
            or auth.get("previousRequestSha256") != "5e826847862a54c3cfd723acfeccae651b88f5c9f7eed110aed0605257947508"
            or auth.get("countResumeSourceAsInference") is not True
            or auth.get("allowedNewInferenceChunkIds") != expected_new_chunks
            or auth.get("resumeCandidateSeeds") != {"chunk-08": 4245}
        ):
            reasons.append("PARTIAL_RESUME_AUTHORIZATION_INVALID")
        if request.get("episodeType") != "mini":
            reasons.append("EPISODE_TYPE_INVALID")
        for field in ("targetDurationSeconds", "planningTargetDurationSeconds"):
            value = request.get(field)
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not 30 <= value <= 120:
                reasons.append("MINI_DURATION_INVALID")
                break
        if not isinstance(pre_inference_failures, int) or isinstance(pre_inference_failures, bool) or pre_inference_failures < 0:
            reasons.append("PRE_INFERENCE_FAILURE_COUNT_INVALID")
        elif pre_inference_failures > auth.get("maxPreInferenceFailures", 6):
            reasons.append("PRE_INFERENCE_FAILURE_LIMIT_REACHED")
        if not isinstance(request_run_count, int) or isinstance(request_run_count, bool) or request_run_count < 0:
            reasons.append("REQUEST_RUN_COUNT_INVALID")
        elif request_run_count >= auth.get("maxRuns", 8):
            reasons.append("REQUEST_RUN_LIMIT_REACHED")
        if not isinstance(new_inference_runs, int) or isinstance(new_inference_runs, bool) or new_inference_runs < 0:
            reasons.append("NEW_INFERENCE_RUN_COUNT_INVALID")
        elif new_inference_runs >= auth.get("maxNewInferenceRuns", 2):
            reasons.append("NEW_INFERENCE_RUN_LIMIT_REACHED")
        if not prior_inference_started:
            reasons.append("AUTHORIZED_RESUME_SOURCE_NOT_COUNTED")
    else:
        if cap != 9:
            reasons.append("RUN_CAP_ONE_TIME_AUTHORIZATION_INVALID")
        if (
            not isinstance(request_run_count, int)
            or isinstance(request_run_count, bool)
            or request_run_count < 0
        ):
            reasons.append("REQUEST_RUN_COUNT_INVALID")
        elif isinstance(cap, int) and request_run_count >= cap:
            reasons.append("RUN_CAP_REACHED")

    if not isinstance(cap, int) or isinstance(cap, bool) or cap < 1:
        reasons.append("RUN_CAP_INVALID")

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
        planned_duration = float(request.get("planningTargetDurationSeconds", request.get("targetDurationSeconds")))
        delta = abs(float(script.get("targetDurationSeconds")) - planned_duration)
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
    if proof.get("inferenceStarted") is not False:
        reasons.append("DRY_RUN_INFERENCE_STARTED")
    if proof.get("modelInferenceInvoked") is not False:
        reasons.append("DRY_RUN_MODEL_INFERENCE_INVOKED")
    if proof.get("rendererInvoked") is not False:
        reasons.append("DRY_RUN_RENDERER_INVOKED")
    if proof.get("spendUsd") != 0:
        reasons.append("DRY_RUN_SPEND_NOT_ZERO")
    if proof.get("externalUpload") is not False:
        reasons.append("DRY_RUN_EXTERNAL_UPLOAD_ENABLED")
    return reasons


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--pre-inference-failures", type=int, default=0)
    parser.add_argument("--request-run-count", type=int, default=0)
    parser.add_argument("--new-inference-runs", type=int, default=0)
    parser.add_argument("--prior-inference-started", action="store_true")
    parser.add_argument("--main-head-sha", required=True)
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
            pre_inference_failures=args.pre_inference_failures,
            prior_inference_started=args.prior_inference_started,
            main_head_sha=args.main_head_sha,
            request_run_count=args.request_run_count,
            new_inference_runs=args.new_inference_runs,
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
            "mainHeadSha": args.main_head_sha,
            "authorizationBaseSha": request.get("run_authorization", {}).get("authorizationBaseSha"),
            "actorAllowed": args.actor in OWNER_ALLOWLIST,
            "preInferenceFailuresBeforeRun": args.pre_inference_failures,
            "requestRunCountBeforeRun": args.request_run_count,
            "maxPreInferenceFailures": request.get("run_authorization", {}).get("maxPreInferenceFailures"),
            "maxRuns": request.get("run_authorization", {}).get("maxRuns", request.get("maxRuns")),
            "maxNewInferenceRuns": request.get("run_authorization", {}).get("maxNewInferenceRuns"),
            "newInferenceRunsBeforeRun": args.new_inference_runs,
            "reuseShardArtifactsFromRun": request.get("run_authorization", {}).get("reuseShardArtifactsFromRun"),
            "maxRenderFailures": request.get("run_authorization", {}).get("maxRenderFailures"),
            "priorInferenceStarted": args.prior_inference_started,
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
