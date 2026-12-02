#!/usr/bin/env python3
"""Delete only tmp/** and run/** branches created over one hour ago without an open PR."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any

MINIMUM_AGE_SECONDS = 3600
TARGET_PREFIXES = ("tmp/", "run/")


class CleanupError(RuntimeError):
    pass


def _parse_time(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("invalid_branch_creation_time")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("naive_branch_creation_time")
    return parsed.astimezone(timezone.utc)


def branch_creation_times(events: list[dict[str, Any]]) -> dict[str, str]:
    created: dict[str, str] = {}
    for event in events:
        if not isinstance(event, dict) or event.get("type") != "CreateEvent":
            continue
        payload = event.get("payload")
        if not isinstance(payload, dict) or payload.get("ref_type") != "branch":
            continue
        name, timestamp = payload.get("ref"), event.get("created_at")
        if not isinstance(name, str) or not name.startswith(TARGET_PREFIXES):
            continue
        if not isinstance(timestamp, str):
            continue
        try:
            current = _parse_time(timestamp)
            previous = _parse_time(created[name]) if name in created else None
        except ValueError:
            continue
        if previous is None or current > previous:
            created[name] = timestamp
    return created


def select_stale_branches(
    branches: list[dict[str, Any]],
    open_pr_heads: set[str],
    now: datetime,
    minimum_age_seconds: int = MINIMUM_AGE_SECONDS,
) -> list[tuple[str, int]]:
    if now.tzinfo is None:
        raise ValueError("naive_current_time")
    current = now.astimezone(timezone.utc)
    selected: list[tuple[str, int]] = []
    for item in branches:
        name = item.get("name")
        created_at = item.get("createdAt")
        if not isinstance(name, str) or not name.startswith(TARGET_PREFIXES):
            continue
        if name in open_pr_heads:
            continue
        try:
            created = _parse_time(created_at)
        except (TypeError, ValueError):
            continue
        age_seconds = int((current - created).total_seconds())
        if age_seconds > minimum_age_seconds:
            selected.append((name, age_seconds))
    return sorted(selected)


def _gh_json(endpoint: str, *, paginate: bool = False) -> Any:
    command = ["gh", "api"]
    if paginate:
        command.extend(["--paginate", "--slurp"])
    command.append(endpoint)
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise CleanupError("GH_API_READ_FAILED")
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise CleanupError("GH_API_INVALID_JSON") from exc
    if paginate:
        if not isinstance(value, list):
            raise CleanupError("GH_API_PAGE_SHAPE")
        flattened: list[Any] = []
        for page in value:
            if not isinstance(page, list):
                raise CleanupError("GH_API_PAGE_SHAPE")
            flattened.extend(page)
        return flattened
    return value


def response_status(value: str) -> int | None:
    matches = re.findall(r"^HTTP/[0-9.]+\s+([0-9]{3})(?:\s|$)", value, re.MULTILINE)
    return int(matches[-1]) if matches else None


def validate_delete_result(
    delete_returncode: int, delete_response: str,
    verify_returncode: int, verify_response: str,
) -> tuple[int, int]:
    delete_status = response_status(delete_response)
    verify_status = response_status(verify_response)
    if delete_status not in {200, 204, 404, 422}:
        raise CleanupError("GH_API_DELETE_FAILED")
    if verify_status != 404 or verify_returncode == 0:
        raise CleanupError("GH_API_DELETE_NOT_VERIFIED_404")
    return delete_status, verify_status


def _gh_delete_and_verify(repository: str, branch: str) -> None:
    delete_endpoint = f"repos/{repository}/git/refs/heads/{branch}"
    deleted = subprocess.run(
        ["gh", "api", "--include", "-X", "DELETE", delete_endpoint],
        capture_output=True, text=True, check=False,
    )
    verify_endpoint = f"repos/{repository}/git/ref/heads/{branch}"
    verified = subprocess.run(
        ["gh", "api", "--include", verify_endpoint],
        capture_output=True, text=True, check=False,
    )
    delete_status, verify_status = validate_delete_result(
        deleted.returncode, deleted.stdout + "\n" + deleted.stderr,
        verified.returncode, verified.stdout + "\n" + verified.stderr,
    )
    printable = json.dumps(branch, ensure_ascii=True, separators=(",", ":"))
    print(f"CLEANUP_BRANCH name={printable} delete_http={delete_status} verify_http={verify_status}")


def run(repository: str, now: datetime | None = None) -> int:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise CleanupError("REPOSITORY_NAME_INVALID")

    raw_branches = _gh_json(
        f"repos/{repository}/branches?per_page=100",
        paginate=True,
    )
    candidates = [
        item["name"] for item in raw_branches
        if isinstance(item, dict)
        and isinstance(item.get("name"), str)
        and item["name"].startswith(TARGET_PREFIXES)
    ]

    open_prs = _gh_json(
        f"repos/{repository}/pulls?state=open&per_page=100",
        paginate=True,
    )
    open_heads = {
        item.get("head", {}).get("ref")
        for item in open_prs
        if isinstance(item, dict) and isinstance(item.get("head"), dict)
    }

    events = _gh_json(
        f"repos/{repository}/events?per_page=100",
        paginate=True,
    )
    creation_times = branch_creation_times(events)
    enriched = [
        {"name": name, "createdAt": creation_times[name]}
        for name in candidates if name in creation_times
    ]

    selected = select_stale_branches(
        enriched,
        open_heads,
        now or datetime.now(timezone.utc),
    )
    print(
        f"CLEANUP_SCAN branches={len(raw_branches)} "
        f"candidates={len(candidates)} creation_events={len(enriched)} "
        f"selected={len(selected)}"
    )
    for name, age_seconds in selected:
        _gh_delete_and_verify(repository, name)
        print(f"CLEANUP_AGE_SECONDS value={age_seconds}")
    open_pr_skipped = sum(name in open_heads for name in candidates)
    print(
        f"CLEANUP_RESULT status=PASS deleted={len(selected)} "
        f"open_pr_skipped={open_pr_skipped}"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    args = parser.parse_args()
    try:
        return run(args.repository)
    except CleanupError as exc:
        print(f"CLEANUP_ERROR code={exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
