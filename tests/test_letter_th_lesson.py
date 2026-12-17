import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from studio.validate_script import validate_script_document  # noqa: E402


class LetterThLessonTests(unittest.TestCase):
    def setUp(self):
        self.script = json.loads(
            (ROOT / "studio/writer/letter-th-lesson-20261218.json").read_text(encoding="utf-8"))

    def test_script_passes_voice_gate_and_all_checks(self):
        self.assertEqual(validate_script_document(self.script), [])

    def test_letter_title_and_focus(self):
        self.assertEqual(self.script["title"], "حكايتنا حرف الثاء")
        words = [w for s in self.script["segments"] for w in s["rawText"].split()]
        for word in ("ثعلب", "ثلج", "ثوب", "ثمرة"):
            self.assertGreaterEqual(words.count(word), 2)
        speakers = {s["speakerId"] for s in self.script["segments"]}
        self.assertEqual(speakers, {"fistak", "bondoq"})

    def test_request_is_local_only_and_authorized(self):
        request = json.loads(
            (ROOT / "studio/publish/letter-th-lesson-20261218-request-draft.json").read_text(encoding="utf-8"))
        self.assertEqual(request["metadataDraft"]["title"], "حكايتنا حرف الثاء")
        self.assertIs(request["externalUpload"], False)
        self.assertIs(request["approved_by_owner"], False)
        self.assertTrue(request["run_authorization"]["authorized"])


if __name__ == "__main__":
    unittest.main()
