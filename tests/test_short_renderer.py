import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from studio.short_renderer import HEIGHT, WIDTH, render_frame  # noqa: E402


class ShortRendererTests(unittest.TestCase):
    def setUp(self):
        self.board = json.loads(
            (ROOT / "studio/shorts/short-001-microphone.json").read_text(encoding="utf-8"))

    def test_storyboard_is_vertical_short_and_local_only(self):
        self.assertEqual(self.board["format"], "9:16")
        self.assertIs(self.board["externalUpload"], False)
        self.assertIs(self.board["publish"]["externalUpload"], False)
        total = sum(s["seconds"] for s in self.board["scenes"])
        self.assertLessEqual(total, 60)
        self.assertGreaterEqual(total, 30)

    def test_original_characters_only(self):
        self.assertEqual(set(self.board["characters"]),
                         {"zaatar", "simsim", "rayhan", "laymouna"})

    def test_frame_renders_at_1080x1920(self):
        img = render_frame(self.board["scenes"][0], 0.5, self.board["title"])
        self.assertEqual(img.size, (WIDTH, HEIGHT))
        self.assertEqual((WIDTH, HEIGHT), (1080, 1920))


if __name__ == "__main__":
    unittest.main()
