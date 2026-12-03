#!/usr/bin/env python3
"""Count independent finalize-from-evidence executions without touching render history."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

FINALIZE_MARKER = re.compile(
    r"^FINALIZE_EXECUTION_IDENTITY request_sha256=([0-9a-f]{64}) "
    r"source_run_id=([0-9]{6,}) artifact_id=([0-9]+)$"
)
ACTIVE_STATUSES = {"queued", "in_progress", "waiting", "requested", "pending"}


class FinalizeHistoryError(RuntimeError):
    pass


def runtime_markers(logs: str) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []
    for raw in logs.splitlines():
        line = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw).strip()
        if "\t" in line:
            line = line.rsplit("\t", 1)[-1].strip()
        line = re.sub(r"^\d{4}-\d{2}-\d{2}T[0-9:.+-]+Z\s+", "", line, count=1)
        match = FINALIZE_MARKER.match(line)
        if match:
            rows.append(match.groups())
    return rows


def summarize_finalize_history(
    runs: list[dict[str, Any]],
    logs_by_run: dict[str, str],
    *,
    request_sha256: str,
    source_run_id: str,
    artifact_id: str,
    current_run_id: str,
    max_finalize_runs: int,
) -> dict[str, Any]:
    matched: list[str] = []
    concurrent: list[str] = []
    for run in runs:
        run_id = str(run.get("id", ""))
        if not run_id or run_id == str(current_run_id):
            continue
        status = str(run.get("status", "")).lower()
        if status in ACTIVE_STATUSES:
            concurrent.append(run_id)
            continue
        status = str(run.get("status", "")).lower()
        if status in ACTIVE_STATUSES:
            concurrent.append(run_id)
            continue
        logs = logs_by_run.get(run_id)
        if logs is None:
            continue
        markers = runtime_markers(logs)
        exact = any(
            sha == request_sha256 and source == source_run_id and artifact == str(artifact_id)
            for sha, source, artifact in markers
        )
        if exact:
            matched.append(run_id)
    matched = sorted(set(matched))
    concurrent = sorted(set(concurrent))
    reasons = []
    if concurrent:
        reasons.append("FINALIZE_ALREADY_RUNNING")
    if len(matched) >= max_finalize_runs:
        reasons.append("FINALIZE_RUN_LIMIT_REACHED")
    return {
        "schemaVersion": 1,
        "requestSha256": request_sha256,
        "sourceRunId": source_run_id,
        "artifactId": artifact_id,
        "finalizeRunsBeforeRun": len(matched),
        "maxFinalizeRuns": max_finalize_runs,
        "matchedFinalizeRunIds": matched,
        "concurrentFinalizeRunIds": concurrent,
        "reasonCodes": reasons,
        "passed": not reasons,
    }


def gh_json_pages(repository: str) -> list[dict[str, Any]]:
    result = subprocess.run(
        [
            "gh", "api", "--paginate", "--slurp",
            f"repos/{repository}/actions/workflows/finalize-from-evidence.yml/runs?per_page=100",
        ],
        check=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise FinalizeHistoryError("GITHUB_FINALIZE_HISTORY_READ_FAILED")
    try:
        pages = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise FinalizeHistoryError("GITHUB_FINALIZE_HISTORY_INVALID_JSON") from exc
    runs: list[dict[str, Any]] = []
    for page in pages:
        if isinstance(page, dict) and isinstance(page.get("workflow_runs"), list):
            runs.extend(item for item in page["workflow_runs"] if isinstance(item, dict))
        elif isinstance(page, list):
            runs.extend(item for item in page if isinstance(item, dict))
        else:
            raise FinalizeHistoryError("GITHUB_FINALIZE_HISTORY_PAGE_SHAPE")
    return runs


def gh_run_logs(repository: str, run_id: str) -> str | None:
    result = subprocess.run(
        ["gh", "run", "view", run_id, "--log", "--repo", repository],
        check=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        return None
    return result.stdout + "\n" + result.stderr


def inspect_finalize_history(
    repository: str,
    *,
    request_sha256: str,
    source_run_id: str,
    artifact_id: str,
    current_run_id: str,
    max_finalize_runs: int,
) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-f]{64}", request_sha256):
        raise FinalizeHistoryError("FINALIZE_REQUEST_SHA_INVALID")
    if not re.fullmatch(r"[0-9]{6,}", source_run_id):
        raise FinalizeHistoryError("FINALIZE_SOURCE_RUN_ID_INVALID")
    if artifact_id < 1 or max_finalize_runs not in (1, 2):
        raise FinalizeHistoryError("FINALIZE_LIMIT_CONFIG_INVALID")
    runs = gh_json_pages(repository)
    logs: dict[str, str] = {}
    for run in runs:
        run_id = str(run.get("id", ""))
        if not run_id or run_id == str(current_run_id):
            continue
        status = str(run.get("status", "")).lower()
        if status in ACTIVE_STATUSES:
            logs[run_id] = ""
            continue
        value = gh_run_logs(repository, run_id)
        if value is None:
            raise FinalizeHistoryError("FINALIZE_HISTORY_LOG_UNAVAILABLE")
        logs[run_id] = value
    return summarize_finalize_history(
        runs, logs,
        request_sha256=request_sha256,
        source_run_id=source_run_id,
        artifact_id=str(artifact_id),
        current_run_id=current_run_id,
        max_finalize_runs=max_finalize_runs,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--request-sha", required=True)
    parser.add_argument("--source-run-id", required=True)
    parser.add_argument("--artifact-id", required=True, type=int)
    parser.add_argument("--current-run-id", required=True)
    parser.add_argument("--max-finalize-runs", required=True, type=int)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = inspect_finalize_history(
            args.repository,
            request_sha256=args.request_sha,
            source_run_id=args.source_run_id,
            artifact_id=args.artifact_id,
            current_run_id=args.current_run_id,
            max_finalize_runs=args.max_finalize_runs,
        )
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="ascii")
        print(
            f"FINALIZE_HISTORY_SUMMARY source_run_id={args.source_run_id} artifact_id={args.artifact_id} "
            f"finalize_runs={report['finalizeRunsBeforeRun']}/{args.max_finalize_runs} "
            f"concurrent={len(report['concurrentFinalizeRunIds'])}"
        )
        for code in report["reasonCodes"]:
            print(f"FINALIZE_HISTORY_REJECT code={code}", file=sys.stderr)
        return 0 if report["passed"] else 2
    except (FinalizeHistoryError, OSError, ValueError, TypeError):
        print("FINALIZE_HISTORY_REJECT code=FINALIZE_HISTORY_INPUT_INVALID", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
