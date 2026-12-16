"""Daily publishing queue — dry-run planner only.

Reads studio/schedule.json and prints today's plan (one lesson + one short).
It never uploads, never schedules cron, and refuses any entry that tries to
enable external upload: publishing requires explicit owner approval first.
"""

from __future__ import annotations

import json
import sys
from datetime import date


def plan_day(schedule: dict, day: str) -> dict:
    if schedule.get("externalUpload") is not False:
        raise ValueError("schedule must keep externalUpload=false until owner approval")
    entries = [e for e in schedule.get("entries", []) if e.get("date") == day]
    for entry in entries:
        if entry.get("externalUpload") not in (False, None):
            raise ValueError(f"entry {entry.get('id')} tries to enable external upload")
    lessons = [e for e in entries if e.get("kind") == "lesson"]
    shorts = [e for e in entries if e.get("kind") == "short"]
    return {
        "date": day,
        "dryRun": True,
        "externalUpload": False,
        "lesson": lessons[0] if lessons else None,
        "short": shorts[0] if shorts else None,
        "complete": bool(lessons and shorts),
    }


def main(argv: list[str]) -> int:
    path = argv[1] if len(argv) > 1 else "studio/schedule.json"
    day = argv[2] if len(argv) > 2 else date.today().isoformat()
    with open(path, encoding="utf-8") as fh:
        schedule = json.load(fh)
    print(json.dumps(plan_day(schedule, day), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
