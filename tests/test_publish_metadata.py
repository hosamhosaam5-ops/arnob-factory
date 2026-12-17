import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "studio"))

from publish_metadata import generate_metadata, hashtag


class PublishMetadataTests(unittest.TestCase):
    def test_letter_lesson_metadata(self):
        meta = generate_metadata({"series": "letters", "subjectArabic": "حرف الباء", "tags": ["حرف الباء"]})
        self.assertIn("حرف الباء", meta["title"])
        self.assertTrue(meta["hashtags"])
        self.assertIn("#حرف_الباء", meta["hashtags"])
        self.assertIs(meta["madeForKids"], True)
        self.assertIs(meta["externalUpload"], False)

    def test_short_metadata_and_hashtag_cleanup(self):
        meta = generate_metadata({"kind": "short", "subjectArabic": "أرنوب والجزر"})
        self.assertIn("شورت", meta["title"])
        self.assertEqual(hashtag("  حرف الباء! "), "#حرف_الباء")
        self.assertEqual(hashtag("   "), "")


if __name__ == "__main__":
    unittest.main()



class LetterTitleTemplateTests(unittest.TestCase):
    def test_letter_episodes_use_owner_title_template(self):
        for subject, expected in (
            ("حرف الباء", "حكايتنا حرف الباء"),
            ("حرف التاء", "حكايتنا حرف التاء"),
        ):
            meta = generate_metadata(
                {"series": "arabic-letters", "subjectArabic": subject})
            self.assertTrue(meta["title"].startswith(expected), meta["title"])
            self.assertNotIn("البذرة", meta["title"])
            self.assertIs(meta["externalUpload"], False)
