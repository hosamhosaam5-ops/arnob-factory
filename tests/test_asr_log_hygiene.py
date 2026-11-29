from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "studio-asr-smoke.yml"


class AsrLogPrivacyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.source = WORKFLOW.read_text(encoding="utf-8")

    def test_whisper_cli_stdout_and_stderr_are_redirected_to_private_files(self) -> None:
        self.assertRegex(
            self.source,
            re.compile(r"subprocess\.run\(\[.*?\],\s*stdout=stdout,\s*stderr=stderr,\s*check=True", re.S),
        )

    def test_transcript_content_is_never_printed(self) -> None:
        self.assertIn('generated = transcript_path.read_text(encoding="utf-8").strip()', self.source)
        self.assertIn("f\"MODEL={model_name} SEGMENT={index:02d} \"", self.source)
        self.assertNotIn("print(generated)", self.source)
        self.assertNotIn("print(text)", self.source)
        self.assertNotIn("set -x", self.source)

    def test_completed_asr_job_logs_are_scanned_for_arabic_unicode_range(self) -> None:
        self.assertIn("verify-asr-log:", self.source)
        self.assertIn('char <= "\\u06ff"', self.source)
        self.assertIn("ASR_LOG_ARABIC_CHAR_COUNT={count}", self.source)
        self.assertIn("ASR_LOG_PRIVACY_GATE=FAIL", self.source)
        self.assertIn("ASR_LOG_PRIVACY_GATE=PASS", self.source)


if __name__ == "__main__":
    unittest.main()
