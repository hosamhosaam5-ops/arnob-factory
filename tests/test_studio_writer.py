from __future__ import annotations

import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from duration_estimator import evaluate, fit_ols, main as duration_main  # noqa: E402
from studio.validate_script import main as script_main, validate_script  # noqa: E402


SCRIPT_PATHS = (
    "studio/scripts/letter-b.json",
    "studio/scripts/letter-t.json",
    "studio/scripts/letter-th.json",
    "studio/scripts/templates/story-age-6-8.json",
    "studio/scripts/templates/story-age-9-12.json",
    "studio/scripts/templates/short-comedy-9-16.json",
    "studio/scripts/letter-alif-regression.json",
)


def load_script(relative_path: str) -> dict:
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def dictionary_form(word: str) -> str:
    lexicon = json.loads(
        (ROOT / "studio" / "lexicon" / "ar-pronunciation.json").read_text(encoding="utf-8")
    )
    for entry in lexicon["entries"]:
        if entry["word"] == word:
            return entry["diacritizedForm"]
    raise AssertionError("W_TEST_LEXICON")


class WriterValidationTests(unittest.TestCase):
    def test_all_authored_scripts_pass(self) -> None:
        for relative_path in SCRIPT_PATHS:
            with self.subTest(script=relative_path):
                self.assertEqual(validate_script(load_script(relative_path)), [], "W_TEST_VALID")

    def test_rejects_missing_research_brief(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        data["sourceResearchBrief"] = "../../outside.json"
        self.assertIn("W004", validate_script(data), "W_TEST_SOURCE")

    def test_rejects_unknown_word(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        data["segments"][0]["rawText"] = "غزال"
        data["segments"][0]["diacritizedText"] = "غَزَال"
        self.assertIn("W009", validate_script(data), "W_TEST_WORD")

    def test_rejects_unmarked_spoken_word(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        data["segments"][0]["diacritizedText"] = data["segments"][0]["rawText"]
        self.assertIn("W010", validate_script(data), "W_TEST_TASHKEEL")

    def test_rejects_noncanonical_lexicon_form(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        data["segments"][0]["diacritizedText"] = "صَبَاحِ الْخَيْرِ يَا فُسْتُقُ"
        self.assertIn("W011", validate_script(data), "W_TEST_FORM")

    def test_rejects_more_than_eight_words(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        words = ["صباح", "الخير", "يا", "فستق", "انا", "بندق", "اليوم", "بذرة", "صغيرة"]
        data["segments"][0]["rawText"] = " ".join(words)
        data["segments"][0]["diacritizedText"] = " ".join(dictionary_form(word) for word in words)
        self.assertIn("W007", validate_script(data), "W_TEST_WORD_COUNT")

    def test_rejects_expected_pause_over_limit(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        data["segments"][0]["pauseAfterSeconds"] = 0.36
        self.assertIn("W013", validate_script(data), "W_TEST_PAUSE")

    def test_rejects_prompt_without_interaction(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        question_index = next(
            index for index, segment in enumerate(data["segments"])
            if "؟" in segment["rawText"]
        )
        data["segments"][question_index].pop("interaction", None)
        self.assertIn("W015", validate_script(data), "W_TEST_INTERACTION")

    def test_rejects_unlicensed_sfx_reference(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        data["segments"][0]["interaction"] = {
            "kind": "sfx",
            "cue": "assets/audio/sfx/not-listed.wav",
        }
        self.assertIn("W016", validate_script(data), "W_TEST_LICENSE")

    def test_rejects_missing_repetition_word(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        data["teachingWords"] = ["بيت", "بذرة"]
        errors = validate_script(data)
        self.assertIn("W020", errors, "W_TEST_TEACHING_WORD")
        self.assertIn("W021", errors, "W_TEST_REPETITION")

    def test_script_cli_output_is_ascii_for_pass_and_fail(self) -> None:
        valid_path = ROOT / "studio" / "scripts" / "letter-b.json"
        valid_out = StringIO()
        with redirect_stdout(valid_out):
            valid_code = script_main(["--file", str(valid_path)])
        self.assertEqual(valid_code, 0, "W_TEST_CLI_PASS")
        self.assertTrue(valid_out.getvalue().isascii(), "W_TEST_CLI_ASCII_PASS")

        bad_data = load_script("studio/scripts/letter-b.json")
        bad_data["segments"][0]["rawText"] = "غزال"
        bad_data["segments"][0]["diacritizedText"] = "غَزَال"
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json") as handle:
            json.dump(bad_data, handle, ensure_ascii=False)
            handle.flush()
            bad_out = StringIO()
            bad_err = StringIO()
            with redirect_stdout(bad_out), redirect_stderr(bad_err):
                bad_code = script_main(["--file", handle.name])
        self.assertEqual(bad_code, 2, "W_TEST_CLI_FAIL")
        self.assertTrue(bad_out.getvalue().isascii(), "W_TEST_CLI_ASCII_FAIL")
        self.assertTrue(bad_err.getvalue().isascii(), "W_TEST_CLI_STDERR_ASCII")


    def test_rejects_segment_over_six_seconds(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        data["segments"][0]["durationSeconds"] = 6.01
        self.assertIn("W012", validate_script(data), "W_TEST_HARD_DURATION")

    def test_rejects_focus_word_without_interaction_cue(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        data["segments"][2].pop("interaction", None)
        self.assertIn("W015", validate_script(data), "W_TEST_FOCUS_CUE")

    def test_rejects_blocked_lexicon_term(self) -> None:
        data = load_script("studio/scripts/letter-b.json")
        data["segments"][0]["rawText"] = "قتل"
        data["segments"][0]["diacritizedText"] = "قَتْل"
        errors = validate_script(data)
        self.assertTrue(errors, "W_TEST_BLOCKED")


class DurationEstimatorTests(unittest.TestCase):
    def test_ols_is_reproducible_from_eight_alif_samples(self) -> None:
        calibration = json.loads(
            (ROOT / "studio" / "calibration" / "alif-duration.json").read_text(encoding="utf-8")
        )
        intercept, slope = fit_ols(calibration["trainingSamples"])
        self.assertAlmostEqual(intercept, 0.0826815, places=6, msg="D_TEST_INTERCEPT")
        self.assertAlmostEqual(slope, 0.481019, places=6, msg="D_TEST_SLOPE")

    def test_pilot_holdout_metrics_are_eight_samples(self) -> None:
        calibration = json.loads(
            (ROOT / "studio" / "calibration" / "alif-duration.json").read_text(encoding="utf-8")
        )
        intercept, slope = fit_ols(calibration["trainingSamples"])
        result = evaluate(calibration["pilotHoldout"]["samples"], intercept, slope)
        self.assertEqual(result["sample_count"], 8, "D_TEST_HOLDOUT_COUNT")
        self.assertAlmostEqual(result["mae_seconds"], 1.800595375, places=6, msg="D_TEST_HOLDOUT_MAE")
        self.assertAlmostEqual(result["mape_percent"], 20.4000708, places=5, msg="D_TEST_HOLDOUT_MAPE")

    def test_duration_cli_output_is_ascii(self) -> None:
        output = StringIO()
        error = StringIO()
        script_path = ROOT / "studio" / "scripts" / "letter-alif-regression.json"
        with redirect_stdout(output), redirect_stderr(error):
            code = duration_main(["--script", str(script_path)])
        self.assertEqual(code, 0, "D_TEST_CLI_EXIT")
        self.assertTrue(output.getvalue().isascii(), "D_TEST_CLI_ASCII")
        self.assertTrue(error.getvalue().isascii(), "D_TEST_STDERR_ASCII")


if __name__ == "__main__":
    unittest.main()
