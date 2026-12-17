import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from studio.validate_script import validate_script_document  # noqa: E402


class LetterTLessonTests(unittest.TestCase):
    def setUp(self):
        self.script = json.loads(
            (ROOT / "studio/writer/letter-t-lesson-20261217.json").read_text(encoding="utf-8"))

    def test_script_passes_voice_gate_and_all_checks(self):
        self.assertEqual(validate_script_document(self.script), [])

    def test_letter_title_and_focus(self):
        self.assertEqual(self.script["title"], "حكايتنا حرف التاء")
        words = [w for s in self.script["segments"] for w in s["rawText"].split()]
        self.assertGreaterEqual(words.count("تفاح"), 4)
        speakers = {s["speakerId"] for s in self.script["segments"]}
        self.assertEqual(speakers, {"fistak", "bondoq"})

    def test_request_is_local_only_and_authorized(self):
        request = json.loads(
            (ROOT / "studio/publish/letter-t-lesson-request-draft.json").read_text(encoding="utf-8"))
        self.assertEqual(request["metadataDraft"]["title"], "حكايتنا حرف التاء")
        self.assertIs(request["externalUpload"], False)
        self.assertIs(request["approved_by_owner"], False)
        self.assertTrue(request["run_authorization"]["authorized"])


if __name__ == "__main__":
    unittest.main()
