from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from duration_estimator import fit, load_samples  # noqa: E402


def compare(root: Path = ROOT) -> dict[str, Any]:
    original = json.loads((root / "assets/episodes/letter-alif.json").read_text(encoding="utf-8"))
    rebuilt = json.loads((root / "studio/writer/alif-regression.json").read_text(encoding="utf-8"))
    old, new = original.get("scenes", []), rebuilt.get("segments", [])
    identical = sum(a.get("narrationText") == b.get("diacritizedText") for a, b in zip(old, new))
    calibration = fit(load_samples(root, "alif-v1-post-trim"))
    measured = sum(x["actual_seconds"] for x in calibration["rows"])
    estimated = sum(x["wordCount"] for x in new) * calibration["seconds_per_word"]
    return {"old_segments": len(old), "new_segments": len(new), "identical_segments": identical, "different_segments": max(len(old), len(new))-identical, "measured_seconds": measured, "estimated_seconds": estimated, "absolute_total_difference_seconds": abs(estimated-measured), "sample_count": calibration["sample_count"]}


def main() -> int:
    result = compare()
    valid = result["old_segments"] == result["new_segments"] == 8 and result["different_segments"] == 0
    print(f"ALIF_REGRESSION_{'PASS' if valid else 'FAIL'} old_segments={result['old_segments']} new_segments={result['new_segments']} identical={result['identical_segments']} different={result['different_segments']} measured_s={result['measured_seconds']:.6f} estimated_s={result['estimated_seconds']:.6f} total_abs_delta_s={result['absolute_total_difference_seconds']:.6f} sample_n={result['sample_count']}")
    return 0 if valid else 2


if __name__ == "__main__":
    raise SystemExit(main())
