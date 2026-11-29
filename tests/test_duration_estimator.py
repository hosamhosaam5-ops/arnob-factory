from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from duration_estimator import fit, load_samples  # noqa: E402
from studio.alif_regression import compare  # noqa: E402


class DurationEstimatorTests(unittest.TestCase):
    def test_alif_post_trim_calibration(self) -> None:
        result = fit(load_samples(ROOT, "alif-v1-post-trim"))
        self.assertEqual(result["sample_count"], 8)
        self.assertAlmostEqual(result["seconds_per_word"], 0.50484329646, places=8)
        self.assertAlmostEqual(result["mae_seconds"], 0.3232209956, places=8)
        self.assertAlmostEqual(result["mape_percent"], 12.5208035, places=5)

    def test_pilot_source_is_separate(self) -> None:
        result = fit(load_samples(ROOT, "pilot-source"))
        self.assertEqual(result["sample_count"], 8)
        self.assertAlmostEqual(result["seconds_per_word"], 0.62681036534, places=8)
        self.assertAlmostEqual(result["mae_seconds"], 0.7406076130, places=8)

    def test_alif_regression(self) -> None:
        result = compare(ROOT)
        self.assertEqual((result["old_segments"], result["new_segments"]), (8, 8))
        self.assertEqual((result["identical_segments"], result["different_segments"]), (8, 0))
        self.assertAlmostEqual(result["absolute_total_difference_seconds"], 0.05475145, places=6)

    def test_estimator_cli_is_ascii(self) -> None:
        result = subprocess.run([sys.executable, str(ROOT / "scripts/duration_estimator.py"), "--words", "20"], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())

    def test_alif_regression_cli_is_ascii(self) -> None:
        result = subprocess.run([sys.executable, str(ROOT / "scripts/studio/alif_regression.py")], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())


if __name__ == "__main__":
    unittest.main()
