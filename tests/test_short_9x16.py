import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "studio"))

from short_9x16 import plan_short, validate_box


class Short9x16Tests(unittest.TestCase):
    def test_plan_short_layout(self):
        plan = plan_short(45, [{"id": "s1", "durationSeconds": 20}, {"id": "s2", "durationSeconds": 25}])
        self.assertEqual((plan["width"], plan["height"]), (1080, 1920))
        self.assertIs(plan["externalUpload"], False)
        self.assertTrue(validate_box(plan["characterZone"]))

    def test_plan_short_rejects_bad_duration(self):
        with self.assertRaises(ValueError):
            plan_short(90, [{"id": "s1", "durationSeconds": 90}])
        with self.assertRaises(ValueError):
            plan_short(30, [{"id": "s1", "durationSeconds": 10}])


if __name__ == "__main__":
    unittest.main()
