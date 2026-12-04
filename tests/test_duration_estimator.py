from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from duration_estimator import (  # noqa: E402
    calibrated_duration_bounds,
    duration_is_acceptable,
    estimate_render_duration,
    fit,
    fit_calibration,
    load_calibration_samples,
    load_samples,
    normalized_character_count,
)
import evaluate_silma_seed as evaluator  # noqa: E402
from studio.alif_regression import compare  # noqa: E402


class DurationEstimatorTests(unittest.TestCase):
    def test_alif_post_trim_calibration(self) -> None:
        result = fit(load_samples(ROOT, "alif-v1-post-trim"))
        self.assertEqual(result["sample_count"], 8)
        self.assertAlmostEqual(result["seconds_per_word"], 0.50484329646, places=8)
        self.assertAlmostEqual(result["mae_seconds"], 0.3232209956, places=8)
        self.assertAlmostEqual(result["mape_percent"], 12.5208035, places=5)

    def test_b_mini_render_estimate_includes_23_fixed_inter_scene_pauses(self) -> None:
        script = __import__("json").loads((ROOT / "studio/writer/letter-b-mini.json").read_text(encoding="utf-8"))
        calibration = fit(load_samples(ROOT, "alif-v1-post-trim"))
        estimate = estimate_render_duration(script, calibration["seconds_per_word"])
        self.assertEqual(estimate["word_count"], 118)
        self.assertEqual(estimate["pause_count"], 23)
        self.assertAlmostEqual(estimate["speech_seconds"], 59.57158, places=5)
        self.assertAlmostEqual(estimate["calibrated_word_seconds"], 59.571509, places=5)
        self.assertAlmostEqual(estimate["pause_seconds"], 4.6, places=6)
        self.assertAlmostEqual(estimate["render_seconds"], 64.17158, places=5)
        self.assertAlmostEqual(script["targetDurationSeconds"], estimate["render_seconds"], delta=0.25)

    def test_short_template_render_estimate_matches_fractional_duration(self) -> None:
        script = __import__("json").loads((ROOT / "studio/writer/template-comedy-9-12.json").read_text(encoding="utf-8"))
        calibration = fit(load_samples(ROOT, "alif-v1-post-trim"))
        estimate = estimate_render_duration(script, calibration["seconds_per_word"])
        self.assertEqual(estimate["word_count"], 120)
        self.assertEqual(estimate["pause_count"], 19)
        self.assertAlmostEqual(estimate["speech_seconds"], 60.0, places=6)
        self.assertAlmostEqual(estimate["calibrated_word_seconds"], 60.581196, places=5)
        self.assertAlmostEqual(estimate["pause_seconds"], 3.8, places=6)
        self.assertAlmostEqual(estimate["render_seconds"], 63.8, places=5)
        self.assertAlmostEqual(script["targetDurationSeconds"], estimate["render_seconds"], delta=0.25)

    def test_pilot_source_is_separate(self) -> None:
        result = fit(load_samples(ROOT, "pilot-source"))
        self.assertEqual(result["sample_count"], 8)
        self.assertAlmostEqual(result["seconds_per_word"], 0.62681036534, places=8)
        self.assertAlmostEqual(result["mae_seconds"], 0.7406076130, places=8)


    def test_full_duration_calibration_selects_character_model_from_53_samples(self) -> None:
        samples = load_calibration_samples(ROOT)
        result = fit_calibration(samples)
        self.assertEqual(result["sample_count"], 53)
        self.assertEqual(result["selected_model"]["feature"], "normalized_characters")
        self.assertAlmostEqual(
            result["models"]["normalized_characters"]["rmse_seconds"],
            0.4544039442, places=8,
        )
        self.assertLess(
            result["models"]["normalized_characters"]["rmse_seconds"],
            result["models"]["words"]["rmse_seconds"],
        )

    def test_normalized_arabic_character_count_preserves_harakat(self) -> None:
        text = "\u0628\u0627\u0621! \u0628\u064e\u060c \u0628\u064e\u060c \u0628\u064e!"
        self.assertEqual(normalized_character_count(text), 9)

    def test_duration_bounds_reject_truncated_and_overextended_audio(self) -> None:
        expected = 2.0
        bounds = calibrated_duration_bounds(expected, 0.1)
        self.assertAlmostEqual(bounds["minimum_seconds"], 1.5)
        self.assertAlmostEqual(bounds["maximum_seconds"], 2.5)
        self.assertFalse(duration_is_acceptable(expected * 0.39, bounds))
        self.assertFalse(duration_is_acceptable(expected * 2.51, bounds))
        self.assertTrue(duration_is_acceptable(expected, bounds))

    def test_all_alif_and_b_mini_successful_samples_pass_new_duration_window(self) -> None:
        samples = load_calibration_samples(ROOT)
        model = fit_calibration(samples)["selected_model"]
        checked = 0
        for sample in samples:
            if sample["cohort"] not in {"alif-v1", "b-mini", "letter-b-lesson"}:
                continue
            expected = (
                model["intercept_seconds"]
                + model["slope_seconds_per_unit"] * sample["normalized_characters"]
            )
            bounds = calibrated_duration_bounds(expected, model["residual_sigma_seconds"])
            self.assertTrue(
                duration_is_acceptable(sample["actual_seconds"], bounds),
                sample["id"],
            )
            checked += 1
        self.assertEqual(checked, 45)

    def test_chunk_08_corrected_duration_window_accepts_first_signal_candidate(self) -> None:
        source_text = "\u0648\u0628\u064A\u062A! \u0628\u064A\u062A \u0643\u0628\u064A\u0631 \u0648\u062C\u0645\u064A\u0644."
        minimum, maximum, expected = evaluator.duration_window(source_text, None, 0.30)
        self.assertEqual(normalized_character_count(source_text), 16)
        self.assertAlmostEqual(expected, 2.0372286987, places=8)
        self.assertAlmostEqual(minimum, 0.8148914795, places=8)
        self.assertAlmostEqual(maximum, 3.4269131355, places=8)
        self.assertGreaterEqual(2.301833, minimum)
        self.assertLessEqual(2.301833, maximum)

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
