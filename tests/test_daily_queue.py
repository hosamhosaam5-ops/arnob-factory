import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "studio"))

from daily_queue import plan_day

SCHEDULE = {
    "externalUpload": False,
    "entries": [
        {"id": "letter-b", "date": "2026-12-18", "kind": "lesson", "externalUpload": False},
        {"id": "short-1", "date": "2026-12-18", "kind": "short", "externalUpload": False},
    ],
}


def test_plan_day_complete_dry_run():
    plan = plan_day(SCHEDULE, "2026-12-18")
    assert plan["complete"] is True
    assert plan["dryRun"] is True
    assert plan["externalUpload"] is False


def test_plan_day_refuses_external_upload():
    bad = {"externalUpload": True, "entries": []}
    with pytest.raises(ValueError):
        plan_day(bad, "2026-12-18")
