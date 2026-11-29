from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from studio.validate_research_brief import validate_brief  # noqa: E402


class ResearchBriefTests(unittest.TestCase):
    def load(self, code: str) -> dict:
        return json.loads(
            (ROOT / "studio" / "research" / f"letter-{code}.json").read_text()
        )

    def test_three_golden_briefs_pass(self) -> None:
        for code in ("b", "t", "th"):
            with self.subTest(brief=code):
                self.assertEqual(validate_brief(self.load(code)), [])

    def test_fact_without_source_is_rejected(self) -> None:
        brief = self.load("b")
        brief["facts"][0]["sourceIds"] = []
        self.assertIn("R004", validate_brief(brief))

    def test_uncertain_fact_without_source_is_rejected(self) -> None:
        brief = self.load("b")
        brief["facts"][0]["status"] = "uncertain"
        brief["facts"][0]["sourceIds"] = []
        self.assertIn("R004", validate_brief(brief))

    def test_vocabulary_outside_age_list_is_rejected(self) -> None:
        brief = self.load("b")
        brief["vocabulary"][0]["word"] = "سَمَك"
        self.assertIn("R006", validate_brief(brief))

    def test_first_letter_mismatch_is_rejected(self) -> None:
        brief = self.load("b")
        brief["vocabulary"][0]["word"] = "ثَلْج"
        self.assertIn("R007", validate_brief(brief))

    def test_unknown_license_is_rejected(self) -> None:
        brief = self.load("t")
        brief["sources"][0]["license"] = "AGPL-3.0"
        self.assertIn("R003", validate_brief(brief))

    def test_validator_output_has_no_arabic(self) -> None:
        path = ROOT / "studio" / "research" / "letter-b.json"
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "studio" / "validate_research_brief.py"),
                "--brief",
                str(path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())


if __name__ == "__main__":
    unittest.main()
