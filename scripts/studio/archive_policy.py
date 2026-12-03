#!/usr/bin/env python3
"""Owner-controlled publication approval validation; this module is read-only."""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any


def validate_owner_approval(document: dict[str, Any], episode_id: str) -> tuple[bool, str]:
    records = document.get("records")
    if not isinstance(records, list):
        return False, "APPROVAL_RECORDS_INVALID"
    matches = [
        row for row in records
        if isinstance(row, dict) and row.get("episodeId") == episode_id
    ]
    if len(matches) != 1:
        return False, "APPROVAL_RECORD_NOT_UNIQUE"
    row = matches[0]
    if row.get("approved_by_owner") is not True:
        return False, "OWNER_APPROVAL_FALSE"
    approved_at = row.get("approvedAt")
    if not isinstance(approved_at, str) or not approved_at.strip():
        return False, "APPROVAL_TIMESTAMP_MISSING"
    try:
        parsed = datetime.fromisoformat(approved_at.replace("Z", "+00:00"))
    except ValueError:
        return False, "APPROVAL_TIMESTAMP_INVALID"
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return False, "APPROVAL_TIMESTAMP_NOT_TIMEZONE_AWARE"
    return True, "OWNER_APPROVAL_PASS"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--approvals", type=Path, required=True)
    parser.add_argument("--episode-id", required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        document = json.loads(args.approvals.read_text(encoding="utf-8"))
        passed, code = validate_owner_approval(document, args.episode_id)
    except (OSError, ValueError, json.JSONDecodeError):
        passed, code = False, "APPROVAL_INPUT_INVALID"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(
                {"episodeId": args.episode_id, "passed": passed, "code": code},
                ensure_ascii=True,
                sort_keys=True,
                indent=2,
            ) + "\n",
            encoding="ascii",
        )
    print(f"{code} episode={args.episode_id}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
