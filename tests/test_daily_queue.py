import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "studio"))

from daily_queue import plan_day

SCHEDULE = {
    "externalUpload": False,
    "entries": [
        {"id": "letter-b", "date": "2026-12-18", "kind": "lesson", "externalUpload": False},
        {"id": "short-1", "date": "2026-12-18", "kind": "short", "externalUpload": False},
    ],
}


class DailyQueueTests(unittest.TestCase):
    def test_plan_day_complete_dry_run(self):
        plan = plan_day(SCHEDULE, "2026-12-18")
        self.assertIs(plan["complete"], True)
        self.assertIs(plan["dryRun"], True)
        self.assertIs(plan["externalUpload"], False)

    def test_plan_day_refuses_external_upload(self):
        with self.assertRaises(ValueError):
            plan_day({"externalUpload": True, "entries": []}, "2026-12-18")


if __name__ == "__main__":
    unittest.main()
