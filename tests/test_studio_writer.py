from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from studio.validate_script import (  # noqa: E402
    load_lexicon,
    normalize_arabic,
    repeated_segment_blocks,
    validate_script_document,
)


class WriterScriptTests(unittest.TestCase):
    def load(self, name: str) -> dict:
        return json.loads(
            (ROOT / "studio" / "writer" / name).read_text(encoding="utf-8")
        )

    def test_b_and_mini_pass_and_mini_matches_first_24(self) -> None:
        full = self.load("letter-b.json")
        mini = self.load("letter-b-mini.json")
        self.assertEqual(validate_script_document(full), [])
        self.assertEqual(validate_script_document(mini), [])
        self.assertEqual(len(full["segments"]), 48)
        self.assertEqual(len(mini["segments"]), 24)
        self.assertEqual(mini["segments"], full["segments"][:24])
        seconds = sum(
            item["durationSeconds"] + item["pauseAfterSeconds"]
            for item in mini["segments"]
        )
        self.assertAlmostEqual(seconds, mini["targetDurationSeconds"], places=3)
        full_seconds = sum(
            item["durationSeconds"] + item["pauseAfterSeconds"]
            for item in full["segments"]
        )
        self.assertAlmostEqual(
            full_seconds, full["targetDurationSeconds"], places=3
        )
        self.assertLess(full["targetDurationSeconds"], 300)
        stages = {item["learningStage"] for item in mini["segments"]}
        self.assertTrue(
            {"listen", "distinguish", "pronounce", "compose"}.issubset(stages)
        )

    def test_legacy_t_and_th_are_rejected_for_one_duplicate_block(self) -> None:
        for name in ("letter-t.json", "letter-th.json"):
            with self.subTest(script=name):
                data = self.load(name)
                blocks = repeated_segment_blocks(data)
                self.assertEqual(len(blocks), 1)
                self.assertEqual(blocks[0]["length"], 48)
                self.assertIn("S017", validate_script_document(data))

    def test_cli_reports_numeric_duplicate_block_indexes_only(self) -> None:
        for name in ("letter-t.json", "letter-th.json"):
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "studio" / "validate_script.py"),
                    "--script",
                    str(ROOT / "studio" / "writer" / name),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertTrue(result.stdout.isascii())
            self.assertTrue(result.stderr.isascii())
            self.assertIn(
                "SCRIPT_REPEAT_BLOCK start=1 end=48 repeat=49 length=48",
                result.stdout,
            )

    def test_story_templates_remain_valid(self) -> None:
        names = (
            "template-story-6-8.json",
            "template-story-9-12.json",
            "template-comedy-9-12.json",
        )
        for name in names:
            with self.subTest(script=name):
                self.assertEqual(validate_script_document(self.load(name)), [])

    def test_alif_words_are_in_lexicon(self) -> None:
        import re

        alif = json.loads(
            (ROOT / "assets" / "episodes" / "letter-alif.json").read_text(
                encoding="utf-8"
            )
        )
        lexicon = load_lexicon(ROOT)
        pattern = re.compile(
            r"[\u0621-\u064A\u066E-\u06D3]"
            r"[\u0621-\u064A\u066E-\u06D3\u064B-\u065F\u0670]*"
        )
        words = {
            normalize_arabic(word)
            for scene in alif["scenes"]
            for word in pattern.findall(scene["narrationText"])
        }
        self.assertTrue(words.issubset(lexicon))

    def test_missing_diacritics_rejected(self) -> None:
        script = self.load("letter-b.json")
        script["segments"][0]["diacritizedText"] = script["segments"][0]["rawText"]
        self.assertIn("S004", validate_script_document(script))

    def test_word_cap_rejected(self) -> None:
        script = self.load("letter-b.json")
        script["segments"][0]["rawText"] += " اليوم يا"
        script["segments"][0]["diacritizedText"] += " الْيَوْمَ يَا"
        self.assertIn("S002", validate_script_document(script))

    def test_duplicate_block_is_rejected(self) -> None:
        script = self.load("letter-b.json")
        script["segments"] = script["segments"][:24] + script["segments"][:24]
        for index, segment in enumerate(script["segments"], 1):
            segment["order"] = index
            segment["segmentId"] = f"seg-{index:03d}"
        script["targetDurationSeconds"] = sum(
            segment["durationSeconds"] + segment["pauseAfterSeconds"]
            for segment in script["segments"]
        )
        self.assertIn("S017", validate_script_document(script))

    def test_target_repetition_is_required(self) -> None:
        script = self.load("letter-b.json")
        for segment in script["segments"]:
            segment["rawText"] = segment["rawText"].replace("بيت", "بندق")
            segment["diacritizedText"] = segment["diacritizedText"].replace(
                "بَيت", "بُنْدُقُ"
            )
        self.assertIn("S015", validate_script_document(script))

    def test_target_occurrence_requires_visual_or_sfx(self) -> None:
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

    def test_cli_pass_and_fail_logs_are_ascii(self) -> None:
        good = ROOT / "studio" / "writer" / "letter-b.json"
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "studio" / "validate_script.py"),
                "--script",
                str(good),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())

        with tempfile.TemporaryDirectory() as directory:
            bad = Path(directory) / "bad.json"
            document = self.load("letter-b.json")
            document["segments"][0]["diacritizedText"] = document["segments"][0][
                "rawText"
            ]
            bad.write_text(json.dumps(document), encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "studio" / "validate_script.py"),
                    "--script",
                    str(bad),
                ],
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())


if __name__ == "__main__":
    unittest.main()
