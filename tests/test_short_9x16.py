import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "studio"))

from short_9x16 import plan_short, validate_box


def test_plan_short_layout():
    plan = plan_short(45, [{"id": "s1", "durationSeconds": 20}, {"id": "s2", "durationSeconds": 25}])
    assert (plan["width"], plan["height"]) == (1080, 1920)
    assert plan["externalUpload"] is False
    assert validate_box(plan["characterZone"])


def test_plan_short_rejects_bad_duration():
    with pytest.raises(ValueError):
        plan_short(90, [{"id": "s1", "durationSeconds": 90}])
    with pytest.raises(ValueError):
        plan_short(30, [{"id": "s1", "durationSeconds": 10}])
