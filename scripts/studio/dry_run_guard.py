#!/usr/bin/env python3
"""Select a prior successful dry-run by commit SHA, then verify its exact branch locally."""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any


def workflow_runs(payload: Any) -> list[dict[str, Any]]:
    pages = payload if isinstance(payload, list) else [payload]
    rows: list[dict[str, Any]] = []
    for page in pages:
        if isinstance(page, dict) and isinstance(page.get("workflow_runs"), list):
            rows.extend(run for run in page["workflow_runs"] if isinstance(run, dict))
        elif isinstance(page, list):
            rows.extend(run for run in page if isinstance(run, dict))
        elif isinstance(page, dict) and "id" in page:
            rows.append(page)
        else:
            raise ValueError("WORKFLOW_RUN_PAGE_INVALID")
    return rows


def _created_at(run: dict[str, Any]) -> datetime:
    value = run.get("created_at")
    if not isinstance(value, str):
        raise ValueError("WORKFLOW_RUN_CREATED_AT_INVALID")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def select_prior_dry_run(
    payload: Any, *, commit_sha: str, branch: str
) -> dict[str, Any] | None:
    request_id = branch.rsplit("/", 1)[-1]
    candidates = [
        run
        for run in workflow_runs(payload)
        if run.get("head_sha") == commit_sha
        and isinstance(run.get("head_branch"), str)
        and (
            run["head_branch"] == branch
            or (
                run["head_branch"].startswith("preflight/dry-run/")
                and run["head_branch"].rsplit("/", 1)[-1] == request_id
            )
        )
        and run.get("event") == "push"
        and run.get("status") == "completed"
        and run.get("conclusion") == "success"
        and isinstance(run.get("id"), int)
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda run: (_created_at(run), run["id"]))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs-json", type=Path, required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--branch", required=True)
    args = parser.parse_args()
    try:
        payload = json.loads(args.runs_json.read_text(encoding="utf-8"))
        match = select_prior_dry_run(payload, commit_sha=args.sha, branch=args.branch)
    except (OSError, ValueError, json.JSONDecodeError):
        print("DRY_RUN_HISTORY_INVALID", file=__import__("sys").stderr)
        return 2
    if match is None:
        return 0
    print(match["id"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
