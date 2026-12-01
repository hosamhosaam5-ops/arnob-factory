from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from director import (  # noqa: E402
    MAX_FLASHES_PER_SECOND,
    build_shot_list,
    contrast_ratio,
    is_flash_safe,
    max_flash_events_per_second,
)


class DirectorTests(unittest.TestCase):
    def script(self) -> dict:
        return json.loads(
            (ROOT / "studio" / "writer" / "letter-b.json").read_text(
                encoding="utf-8"
            )
        )

    def test_deterministic_shots(self) -> None:
        script = self.script()
        first, timing_first = build_shot_list(script)
        second, timing_second = build_shot_list(script)
        self.assertEqual(first, second)
        self.assertEqual(timing_first, timing_second)

    def test_every_segment_has_a_shot_and_timing_row(self) -> None:
        script = self.script()
        shot_list, timing = build_shot_list(script)
        self.assertEqual(len(shot_list["shots"]), len(script["segments"]))
        self.assertEqual(len(timing), len(script["segments"]))
        self.assertEqual(
            len({item["segmentId"] for item in shot_list["shots"]}),
            len(script["segments"]),
        )

    def test_render_pause_field_drives_timing_without_changing_writer_pauses(self) -> None:
        script = json.loads(
            (ROOT / "studio" / "writer" / "letter-b-mini.json").read_text(encoding="utf-8")
        )
        _, timing = build_shot_list(script)
        first, second = timing[0], timing[1]
        self.assertAlmostEqual(second["startSeconds"], first["endSeconds"] + 0.2, places=6)
        self.assertEqual(script["segments"][0]["pauseAfterSeconds"], 0.08)

    def test_landscape_and_portrait_dimensions(self) -> None:
        script = self.script()
        landscape, _ = build_shot_list(script)
        self.assertEqual((landscape["width"], landscape["height"]), (1280, 720))
        script["format"] = "9:16"
        portrait, _ = build_shot_list(script)
        self.assertEqual((portrait["width"], portrait["height"]), (1080, 1920))
        self.assertTrue(
            all(max(item["safeArea"].values()) <= 0.2 for item in portrait["shots"])
        )

    def test_contrast_and_flash_limits_are_locked(self) -> None:
        self.assertGreaterEqual(contrast_ratio(), 4.5)
        self.assertEqual(MAX_FLASHES_PER_SECOND, 3)
        sample = [0, 0.5, 0, 0.5, 0, 0.5, 0, 0.5]
        self.assertEqual(max_flash_events_per_second(sample, 4), 4)
        self.assertFalse(is_flash_safe(sample, 4))
        self.assertTrue(is_flash_safe([0, 0.1, 0.2, 0.25, 0.3], 4))

    def test_cli_pass_and_fail_logs_are_ascii(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            success = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "director.py"),
                    "--script",
                    str(ROOT / "studio" / "writer" / "letter-b.json"),
                    "--output-dir",
                    directory,
                    "--no-storyboard",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(success.returncode, 0, success.stderr)
            self.assertTrue(success.stdout.isascii())
            self.assertTrue(success.stderr.isascii())

            bad = Path(directory) / "bad.json"
            bad.write_text("{", encoding="utf-8")
            failure = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "director.py"),
                    "--script",
                    str(bad),
                    "--output-dir",
                    directory,
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(failure.returncode, 2)
            self.assertTrue(failure.stdout.isascii())
            self.assertTrue(failure.stderr.isascii())


if __name__ == "__main__":
    unittest.main()
