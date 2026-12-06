#!/usr/bin/env python3
"""Request-hash execution history guard for ARNOB workflows."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

IDENTITY_RE = re.compile(r"REQUEST_EXECUTION_IDENTITY request_sha256=([0-9a-f]{64})")
INFERENCE_RE = re.compile(r"^INFERENCE_STARTED request_sha256=([0-9a-f]{64})(?:\s|$)")
CONCURRENCY_RE = re.compile(r"REQUEST_CONCURRENCY_REJECT request_sha256=([0-9a-f]{64})")
RENDER_STARTED_RE = re.compile(r"^RENDER_PIPELINE_STARTED request_sha256=([0-9a-f]{64})(?:\s|$)")
SHARD_MERGE_RE = re.compile(r"^(SHARD_MERGE_PASS)\s")
PUBLISH_PACKAGE_FAIL_RE = re.compile(r"^PUBLISH_PACKAGE_FAIL code=([A-Z0-9_]+)(?:\s|$)")
AUDIO_VIDEO_QA_PASS_RE = re.compile(r"^AUDIO_VIDEO_QA_PASS(?:\s|$)")
FRAME_VISUAL_QA_PASS_RE = re.compile(r"^FRAME_VISUAL_QA_PASS(?:\s|$)")
COMPLETED_CHUNKS_RE = re.compile(r"^COMPLETED_CHUNKS=(\d+)/(\d+)(?:\s|$)")
CHECKPOINT_RECORD_RE = re.compile(r'"checkpoint":\s*(\d+).*?"total":\s*(\d+).*?"chunkId":\s*"([A-Za-z0-9_-]+)"')

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
TIMESTAMP_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T[0-9:.+-]+Z\s+")
ACTIVE_STATUSES = {"queued", "in_progress", "waiting", "requested", "pending"}


def _runtime_output_lines(logs: str) -> list[str]:
    """Return output payloads, excluding echoed shell commands and workflow source text."""
    output: list[str] = []
    for raw_line in logs.splitlines():
        line = ANSI_ESCAPE_RE.sub("", raw_line).strip()
        if "\t" in line:
            line = line.rsplit("\t", 1)[-1].strip()
        line = TIMESTAMP_PREFIX_RE.sub("", line, count=1)
        output.append(line)
    return output


def _runtime_markers(logs: str, pattern: re.Pattern[str]) -> list[str]:
    values: list[str] = []
    for line in _runtime_output_lines(logs):
        match = pattern.match(line)
        if match:
            groups = match.groups()
            values.extend(groups if groups else (match.group(0),))
    return values


def _completed_chunk_count(logs: str) -> int:
    """Count chunks actually completed by the generator, not an inference-start announcement."""
    lines = _runtime_output_lines(logs)
    explicit_counts = [
        int(match.group(1))
        for line in lines
        if (match := COMPLETED_CHUNKS_RE.match(line)) is not None
    ]
    # Older generator versions emitted compact JSON checkpoint records instead
    # of COMPLETED_CHUNKS. Join a short window to support both one-line and
    # pretty-printed records without mistaking echoed shell source for output.
    checkpoint_ids: set[str] = set()
    for index in range(len(lines)):
        window = " ".join(lines[index:index + 6])
        match = CHECKPOINT_RECORD_RE.search(window)
        if match is not None and int(match.group(1)) >= 1:
            checkpoint_ids.add(match.group(3))
    return max(max(explicit_counts, default=0), len(checkpoint_ids))


class HistoryError(RuntimeError):
    pass


def branch_matches_request_id(branch: str, request_id: str) -> bool:
    return branch.rsplit("/", 1)[-1] == request_id


def summarize_history(
    runs: list[dict[str, Any]],
    logs_by_run: dict[str, str],
    *,
    request_sha256: str,
    request_id: str,
    current_run_id: str,
    max_pre_inference_failures: int | None = None,
    single_inference_only: bool = False,
    reuse_shard_artifacts_from_run: str | None = None,
    max_render_failures: int | None = None,
    max_runs: int | None = None,
    max_new_inference_runs: int | None = None,
    prior_request_sha256s: list[str] | None = None,
    count_resume_source_as_inference: bool = False,
) -> dict[str, Any]:
    accepted_request_hashes = {request_sha256, *(prior_request_sha256s or [])}
    failures = 0
    render_failures = 0
    publish_failures = 0
    prior_inference_started = False
    prior_inference_run_ids: list[str] = []
    render_attempt_run_ids: list[str] = []
    render_failure_run_ids: list[str] = []
    publish_failure_run_ids: list[str] = []
    concurrent_ids: list[str] = []
    matched_ids: list[str] = []
    completed_chunk_counts: dict[str, int] = {}

    for run in runs:
        run_id = str(run.get("id", ""))
        if not run_id or run_id == str(current_run_id):
            continue

        branch = str(run.get("head_branch", ""))
        status = str(run.get("status", "")).lower()
        if status in ACTIVE_STATUSES and branch_matches_request_id(branch, request_id):
            concurrent_ids.append(run_id)
            continue

        logs = logs_by_run.get(run_id)
        if logs is None:
            if branch_matches_request_id(branch, request_id):
                raise HistoryError("HISTORY_LOG_UNAVAILABLE")
            continue

        if accepted_request_hashes.intersection(CONCURRENCY_RE.findall(logs)):
            failures += 1
            matched_ids.append(run_id)
            continue

        identities = IDENTITY_RE.findall(logs)
        matched_identities = accepted_request_hashes.intersection(identities)
        if not matched_identities:
            if branch_matches_request_id(branch, request_id) and not identities:
                raise HistoryError("REQUEST_IDENTITY_MISSING")
            continue

        matched_ids.append(run_id)
        # Only count markers emitted as runtime output. The Actions log also
        # contains the shell command text; substring matching used to treat an
        # echoed "INFERENCE_STARTED" command as evidence even when Bash failed
        # while expanding an unset variable before starting the Python process.
        inference_announced = bool(matched_identities.intersection(_runtime_markers(logs, INFERENCE_RE)))
        completed_chunk_count = _completed_chunk_count(logs)
        if _runtime_markers(logs, SHARD_MERGE_RE):
            completed_chunk_count = max(completed_chunk_count, 1)
        completed_chunk_counts[run_id] = completed_chunk_count
        has_inference = inference_announced and completed_chunk_count >= 1
        render_step_seen = (
            bool(matched_identities.intersection(_runtime_markers(logs, RENDER_STARTED_RE)))
            or bool(_runtime_markers(logs, SHARD_MERGE_RE))
            or "Merge shards and render episode" in logs
        )
        conclusion = str(run.get("conclusion", "")).lower()
        if has_inference:
            prior_inference_started = True
            prior_inference_run_ids.append(run_id)
        if render_step_seen:
            render_attempt_run_ids.append(run_id)
        publish_failed_after_passing_qa = (
            conclusion == "failure"
            and render_step_seen
            and bool(_runtime_markers(logs, PUBLISH_PACKAGE_FAIL_RE))
            and bool(_runtime_markers(logs, AUDIO_VIDEO_QA_PASS_RE))
            and bool(_runtime_markers(logs, FRAME_VISUAL_QA_PASS_RE))
        )
        if status != "completed":
            concurrent_ids.append(run_id)
        elif publish_failed_after_passing_qa:
            publish_failures += 1
            publish_failure_run_ids.append(run_id)
        elif conclusion == "failure" and render_step_seen:
            render_failures += 1
            render_failure_run_ids.append(run_id)
        elif has_inference and conclusion == "success":
            raise HistoryError("EXECUTION_HISTORY_INCONSISTENT")
        elif not has_inference and not render_step_seen and conclusion != "success":
            failures += 1

    reasons: list[str] = []
    if concurrent_ids:
        reasons.append("CONCURRENT_REQUEST_RUN")
    if single_inference_only and prior_inference_started:
        allowed_ids = {reuse_shard_artifacts_from_run} if reuse_shard_artifacts_from_run else set()
        if not allowed_ids or set(prior_inference_run_ids) != allowed_ids:
            reasons.append("PRIOR_INFERENCE_ALREADY_STARTED")
        if reuse_shard_artifacts_from_run and reuse_shard_artifacts_from_run not in render_failure_run_ids:
            reasons.append("AUTHORIZED_RESUME_SOURCE_NOT_RENDER_FAILURE")
    if (
        max_pre_inference_failures is not None
        and failures > max_pre_inference_failures
    ):
        reasons.append("PRE_INFERENCE_FAILURE_LIMIT_REACHED")
    if max_render_failures is not None and render_failures > max_render_failures:
        reasons.append("RENDER_FAILURE_LIMIT_REACHED")
    if reuse_shard_artifacts_from_run and reuse_shard_artifacts_from_run not in prior_inference_run_ids:
        reasons.append("AUTHORIZED_RESUME_SOURCE_NOT_FOUND")
    if reuse_shard_artifacts_from_run:
        unexpected_render_runs = set(render_attempt_run_ids) - {reuse_shard_artifacts_from_run}
        if unexpected_render_runs:
            reasons.append("RESUME_EXECUTION_ALREADY_ATTEMPTED")

    unique_matched = sorted(set(matched_ids))
    unique_prior_inference = sorted(set(prior_inference_run_ids))
    allowed_resume_ids = {reuse_shard_artifacts_from_run} if reuse_shard_artifacts_from_run else set()
    new_inference_ids = set(unique_prior_inference) - allowed_resume_ids
    if count_resume_source_as_inference and reuse_shard_artifacts_from_run in unique_prior_inference:
        new_inference_ids.add(reuse_shard_artifacts_from_run)
    new_inference_run_ids = sorted(new_inference_ids)
    new_inference_count = len(new_inference_run_ids)
    if max_runs is not None and len(unique_matched) >= max_runs:
        reasons.append("REQUEST_RUN_LIMIT_REACHED")
    if max_new_inference_runs is not None and new_inference_count > max_new_inference_runs:
        reasons.append("NEW_INFERENCE_RUN_LIMIT_REACHED")
    return {
        "schemaVersion": 1,
        "requestId": request_id,
        "requestSha256": request_sha256,
        "currentRunId": str(current_run_id),
        "preInferenceFailuresBeforeRun": failures,
        "maxPreInferenceFailures": max_pre_inference_failures,
        "priorInferenceStarted": prior_inference_started,
        "priorInferenceRunIds": sorted(set(prior_inference_run_ids)),
        "renderFailuresBeforeRun": render_failures,
        "publishFailuresBeforeRun": publish_failures,
        "publishFailureRunIds": sorted(set(publish_failure_run_ids)),
        "renderFailureRunIds": sorted(set(render_failure_run_ids)),
        "maxRenderFailures": max_render_failures,
        "maxRuns": max_runs,
        "maxNewInferenceRuns": max_new_inference_runs,
        "newInferenceRunCountBeforeRun": new_inference_count,
        "newInferenceRunIds": new_inference_run_ids,
        "countResumeSourceAsInference": count_resume_source_as_inference,
        "renderAttemptRunIds": sorted(set(render_attempt_run_ids)),
        "reuseShardArtifactsFromRun": reuse_shard_artifacts_from_run,
        "concurrentRunIds": sorted(set(concurrent_ids)),
        "matchedRunIds": unique_matched,
        "matchedRunCount": len(unique_matched),
        "completedChunkCounts": {key: completed_chunk_counts[key] for key in sorted(completed_chunk_counts)},
        "reasonCodes": reasons,
        "passed": not reasons,
    }


def _gh_json_pages(repository: str, endpoint: str) -> list[Any]:
    result = subprocess.run(
        ["gh", "api", "--paginate", "--slurp", f"repos/{repository}/{endpoint}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        raise HistoryError("GITHUB_HISTORY_READ_FAILED")

    try:
        pages = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise HistoryError("GITHUB_HISTORY_INVALID_JSON") from exc

    if not isinstance(pages, list):
        raise HistoryError("GITHUB_HISTORY_PAGE_SHAPE")

    rows: list[Any] = []
    for page in pages:
        if isinstance(page, list):
            rows.extend(page)
        elif isinstance(page, dict) and isinstance(page.get("workflow_runs"), list):
            rows.extend(page["workflow_runs"])
        else:
            raise HistoryError("GITHUB_HISTORY_PAGE_SHAPE")
    return rows


def _gh_json_object(repository: str, endpoint: str) -> dict[str, Any]:
    result = subprocess.run(
        ["gh", "api", f"repos/{repository}/{endpoint}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        raise HistoryError("GITHUB_HISTORY_READ_FAILED")

    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise HistoryError("GITHUB_HISTORY_INVALID_JSON") from exc

    if not isinstance(value, dict):
        raise HistoryError("GITHUB_HISTORY_OBJECT_REQUIRED")
    return value


def _run_logs(repository: str, run_id: str) -> str | None:
    result = subprocess.run(
        ["gh", "run", "view", run_id, "--log", "--repo", repository],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout + "\n" + result.stderr


def inspect_history(
    repository: str,
    *,
    request_sha256: str,
    request_id: str,
    current_run_id: str,
    authorization_base_sha: str | None = None,
    max_pre_inference_failures: int | None = None,
    single_inference_only: bool = False,
    reuse_shard_artifacts_from_run: str | None = None,
    max_render_failures: int | None = None,
    max_runs: int | None = None,
    max_new_inference_runs: int | None = None,
    prior_request_sha256s: list[str] | None = None,
    count_resume_source_as_inference: bool = False,
) -> dict[str, Any]:
    if authorization_base_sha:
        base = _gh_json_object(repository, f"commits/{authorization_base_sha}")
        base_date = base.get("commit", {}).get("committer", {}).get("date")
        if not isinstance(base_date, str):
            raise HistoryError("AUTHORIZATION_BASE_DATE_UNAVAILABLE")
        try:
            base_time = datetime.fromisoformat(base_date.replace("Z", "+00:00"))
        except ValueError as exc:
            raise HistoryError("AUTHORIZATION_BASE_DATE_INVALID") from exc
    else:
        base_date = "ALL_HISTORY"
        base_time = datetime.min.replace(tzinfo=timezone.utc)

    raw_runs = _gh_json_pages(
        repository,
        "actions/workflows/run-episode.yml/runs?per_page=100",
    )
    candidates: list[dict[str, Any]] = []
    logs_by_run: dict[str, str] = {}

    for run in raw_runs:
        if not isinstance(run, dict) or not isinstance(run.get("created_at"), str):
            continue
        try:
            created = datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))
        except ValueError:
            continue

        run_id = str(run.get("id", ""))
        if created < base_time or run_id == str(current_run_id) or not run_id:
            continue

        candidates.append(run)
        if str(run.get("status", "")).lower() in ACTIVE_STATUSES:
            continue

        logs = _run_logs(repository, run_id)
        if logs is not None:
            logs_by_run[run_id] = logs
        elif branch_matches_request_id(str(run.get("head_branch", "")), request_id):
            raise HistoryError("HISTORY_LOG_UNAVAILABLE")

    report = summarize_history(
        candidates,
        logs_by_run,
        request_sha256=request_sha256,
        request_id=request_id,
        current_run_id=current_run_id,
        max_pre_inference_failures=max_pre_inference_failures,
        single_inference_only=single_inference_only,
        reuse_shard_artifacts_from_run=reuse_shard_artifacts_from_run,
        max_render_failures=max_render_failures,
        max_runs=max_runs,
        max_new_inference_runs=max_new_inference_runs,
        prior_request_sha256s=prior_request_sha256s,
        count_resume_source_as_inference=count_resume_source_as_inference,
    )
    report["authorizationBaseSha"] = authorization_base_sha
    report["authorizationBaseDate"] = base_date
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--request-sha", required=True)
    parser.add_argument("--request-id", required=True)
    parser.add_argument("--current-run-id", required=True)
    parser.add_argument("--authorization-base-sha")
    parser.add_argument("--max-pre-inference-failures", type=int)
    parser.add_argument("--single-inference-only", action="store_true")
    parser.add_argument("--reuse-shard-artifacts-from-run")
    parser.add_argument("--max-render-failures", type=int)
    parser.add_argument("--max-runs", type=int)
    parser.add_argument("--max-new-inference-runs", type=int)
    parser.add_argument("--prior-request-sha256", action="append", default=[])
    parser.add_argument("--count-resume-source-as-inference", action="store_true")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    try:
        if not re.fullmatch(r"[0-9a-f]{64}", args.request_sha):
            raise HistoryError("REQUEST_SHA_INVALID")
        if args.authorization_base_sha and not re.fullmatch(
            r"[0-9a-f]{40}", args.authorization_base_sha
        ):
            raise HistoryError("AUTHORIZATION_BASE_SHA_INVALID")

        report = inspect_history(
            args.repository,
            request_sha256=args.request_sha,
            request_id=args.request_id,
            current_run_id=args.current_run_id,
            authorization_base_sha=args.authorization_base_sha,
            max_pre_inference_failures=args.max_pre_inference_failures,
            single_inference_only=args.single_inference_only,
            reuse_shard_artifacts_from_run=args.reuse_shard_artifacts_from_run,
            max_render_failures=args.max_render_failures,
            max_runs=args.max_runs,
            max_new_inference_runs=args.max_new_inference_runs,
            prior_request_sha256s=args.prior_request_sha256,
            count_resume_source_as_inference=args.count_resume_source_as_inference,
        )
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n",
            encoding="ascii",
        )

        if report["concurrentRunIds"]:
            print(
                f"REQUEST_CONCURRENCY_REJECT request_sha256={args.request_sha}",
                file=sys.stderr,
            )
        for reason in report["reasonCodes"]:
            print(f"EXECUTION_HISTORY_REJECT code={reason}", file=sys.stderr)

        print(
            f"EXECUTION_HISTORY_SUMMARY request_sha256={args.request_sha} "
            f"failed_pre_inference={report['preInferenceFailuresBeforeRun']} "
            f"request_runs={report['matchedRunCount']} "
            f"max_pre_inference={args.max_pre_inference_failures} "
            f"render_failures={report['renderFailuresBeforeRun']} "
            f"publish_failures={report['publishFailuresBeforeRun']} "
            f"max_render_failures={args.max_render_failures} "
            f"request_run_count={report['matchedRunCount']} max_runs={args.max_runs} "
            f"new_inference_runs={report['newInferenceRunCountBeforeRun']} "
            f"max_new_inference_runs={args.max_new_inference_runs} "
            f"concurrent={len(report['concurrentRunIds'])} "
            f"prior_inference={str(report['priorInferenceStarted']).lower()}"
        )
        return 0 if report["passed"] else 2
    except (HistoryError, OSError, ValueError, TypeError) as exc:
        code = str(exc) or "HISTORY_INPUT_INVALID"
        print(f"EXECUTION_HISTORY_REJECT code={code}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
