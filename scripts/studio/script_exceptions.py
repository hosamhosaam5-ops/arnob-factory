from __future__ import annotations

import json
from pathlib import Path
from typing import Any

OWNER_APPROVAL_REFERENCE = "owner-instruction-2026-12-04-letter-b-lesson-20261204"
OWNER_APPROVED_EPISODE = "letter-b-lesson-20261204"
REQUIRED_FIELDS = {"episodeId", "rule", "approvedBy", "approvedAt", "reference"}


def load_script_exceptions(root: Path) -> list[dict[str, Any]]:
    try:
        value = json.loads(
            (root / "studio" / "script-exceptions.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError, json.JSONDecodeError):
        return []
    if not isinstance(value, dict) or value.get("schemaVersion") != 1:
        return []
    rows = value.get("exceptions")
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def word_limit_exception_status(script: dict[str, Any], root: Path) -> str:
    episode_id = script.get("episodeId")
    rows = [
        row for row in load_script_exceptions(root)
        if row.get("episodeId") == episode_id
    ]
    if not rows:
        return "missing"
    if len(rows) != 1:
        return "invalid"
    row = rows[0]
    if (
        set(row) != REQUIRED_FIELDS
        or row.get("rule") != "word-limit-soft"
        or row.get("approvedBy") != "owner"
        or not isinstance(row.get("approvedAt"), str)
        or not row.get("approvedAt")
        or not isinstance(row.get("reference"), str)
        or not row.get("reference", "").startswith("owner-")
    ):
        return "invalid"
    return "valid"


def word_limit_warning_segments(
    script: dict[str, Any], root: Path
) -> list[tuple[int, int]]:
    if (
        script.get("ageGroup") != "3-5"
        or word_limit_exception_status(script, root) != "valid"
    ):
        return []
    from studio.validate_script import tokens

    return [
        (index, len(tokens(segment.get("rawText", ""))))
        for index, segment in enumerate(script.get("segments", []), 1)
        if 5 < len(tokens(segment.get("rawText", ""))) <= 8
    ]
