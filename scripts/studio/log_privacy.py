#!/usr/bin/env python3
"""Scan downloaded workflow job logs without echoing their contents."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any


def count_arabic_codepoints(value: str) -> int:
    return sum(1 for char in value if "\u0600" <= char <= "\u06ff")


def scan_logs(root: Path) -> dict[str, Any]:
    if not root.exists() or not root.is_dir():
        raise ValueError("LOG_ROOT_INVALID")
    file_count = 0
    codepoint_count = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() == ".zip":
            continue
        file_count += 1
        codepoint_count += count_arabic_codepoints(path.read_text(encoding="utf-8", errors="ignore"))
    return {"fileCount": file_count, "arabicCodepoints": codepoint_count}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = scan_logs(args.root)
    except (OSError, ValueError):
        print("JOB_LOG_SCAN_FAIL code=L901")
        return 2
    print(f"JOB_LOG_SCAN files={result['fileCount']} arabic_codepoints={result['arabicCodepoints']}")
    if result["arabicCodepoints"]:
        print("JOB_LOG_PRIVACY_GATE=FAIL")
        return 2
    print("JOB_LOG_PRIVACY_GATE=PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
