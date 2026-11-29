from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from studio.validate_script import load_lexicon, normalize_arabic, validate_script_document  # noqa: E402


class WriterScriptTests(unittest.TestCase):
    def load(self, name: str) -> dict:
        return json.loads((ROOT / "studio" / "writer" / name).read_text(encoding="utf-8"))

    def test_all_letter_scripts_and_templates_pass(self) -> None:
        for name in ("letter-b.json", "letter-t.json", "letter-th.json", "template-story-6-8.json", "template-story-9-12.json", "template-comedy-9-12.json"):
            with self.subTest(script=name):
                self.assertEqual(validate_script_document(self.load(name)), [])

    def test_letter_scripts_have_repetition_and_pause_limits(self) -> None:
        for name in ("letter-b.json", "letter-t.json", "letter-th.json"):
            script = self.load(name)
            self.assertEqual(len(script["segments"]), 120)
            self.assertAlmostEqual(sum(x["durationSeconds"] for x in script["segments"]), 300, places=3)
            self.assertTrue(all(x["pauseAfterSeconds"] <= 0.35 for x in script["segments"]))

    def test_template_formats_and_durations(self) -> None:
        a, b, c = self.load("template-story-6-8.json"), self.load("template-story-9-12.json"), self.load("template-comedy-9-12.json")
        self.assertEqual((a["format"], a["targetDurationSeconds"]), ("16:9", 300))
        self.assertEqual((b["format"], b["targetDurationSeconds"]), ("16:9", 300))
        self.assertEqual((c["format"], c["targetDurationSeconds"], len(c["segments"])), ("9:16", 60, 20))

    def test_approved_alif_words_are_covered_by_lexicon(self) -> None:
        import re
        alif = json.loads((ROOT / "assets" / "episodes" / "letter-alif.json").read_text(encoding="utf-8"))
        lexicon = load_lexicon(ROOT)
        pattern = re.compile(r"[\\u0621-\\u064A\\u066E-\\u06D3][\\u0621-\\u064A\\u066E-\\u06D3\\u064B-\\u065F\\u0670]*")
        words = {
            normalize_arabic(word)
            for scene in alif["scenes"]
            for word in pattern.findall(scene["narrationText"])
        }
        self.assertTrue(words.issubset(lexicon))

    def test_lexicon_retains_alif_inflection_variants(self) -> None:
        lexicon = load_lexicon(ROOT)
        self.assertIn("أَرْنَب", lexicon["ارنب"])
        self.assertIn("أَرْنَبٌ", lexicon["ارنب"])
        self.assertIn("أَسَد", lexicon["اسد"])
        self.assertIn("أَسَدٌ", lexicon["اسد"])

    def test_missing_diacritics_are_rejected(self) -> None:
        script = self.load("letter-b.json")
        script["segments"][0]["diacritizedText"] = script["segments"][0]["rawText"]
        self.assertIn("S004", validate_script_document(script))

    def test_age_word_limit_is_rejected(self) -> None:
        script = self.load("letter-b.json")
        script["segments"][0]["rawText"] += " اليوم يا"
        script["segments"][0]["diacritizedText"] += " الْيَوْمَ يَا"
        self.assertIn("S002", validate_script_document(script))

    def test_target_example_must_repeat(self) -> None:
        script = self.load("letter-b.json")
        for segment in script["segments"]:
            segment["rawText"] = segment["rawText"].replace("بيت", "بندق")
            segment["diacritizedText"] = segment["diacritizedText"].replace("بَيت", "بُنْدُقُ")
        self.assertIn("S015", validate_script_document(script))

    def test_blocked_term_is_rejected(self) -> None:
        script = self.load("letter-b.json")
        term = json.loads((ROOT / "studio" / "vocab" / "blocked-terms.json").read_text(encoding="utf-8"))["blockedTerms"][0]
        script["segments"][0]["rawText"] += " " + term
        script["segments"][0]["diacritizedText"] += " " + term
        self.assertIn("S009", validate_script_document(script))

    def test_target_occurrence_needs_visual_or_sfx(self) -> None:
        script = self.load("letter-b.json")
        for segment in script["segments"]:
            if "بيت" in segment["rawText"].split():
                segment.pop("interaction", None)
                break
        self.assertIn("S013", validate_script_document(script))

    def test_duration_model_mismatch_is_rejected(self) -> None:
        script = self.load("letter-b.json")
        script["segments"][0]["durationSeconds"] += 0.5
        script["segments"][1]["durationSeconds"] -= 0.5
        self.assertIn("S008", validate_script_document(script))

    def test_validator_output_is_ascii_on_pass_and_fail(self) -> None:
        good_path = ROOT / "studio" / "writer" / "letter-b.json"
        good = subprocess.run([sys.executable, str(ROOT / "scripts" / "studio" / "validate_script.py"), "--script", str(good_path)], capture_output=True, text=True, check=False)
        self.assertEqual(good.returncode, 0)
        self.assertTrue(good.stdout.isascii())
        self.assertTrue(good.stderr.isascii())
        with tempfile.TemporaryDirectory() as directory:
            bad_path = Path(directory) / "bad.json"
            bad_doc = self.load("letter-b.json")
            bad_doc["segments"][0]["diacritizedText"] = bad_doc["segments"][0]["rawText"]
            bad_path.write_text(json.dumps(bad_doc), encoding="utf-8")
            bad = subprocess.run([sys.executable, str(ROOT / "scripts" / "studio" / "validate_script.py"), "--script", str(bad_path)], capture_output=True, text=True, check=False)
        self.assertEqual(bad.returncode, 2)
        self.assertTrue(bad.stdout.isascii())
        self.assertTrue(bad.stderr.isascii())


if __name__ == "__main__":
    unittest.main()
