from __future__ import annotations

import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from studio.publish_package import (  # noqa: E402
    PublishPackageError,
    validate_audio_video_duration,
    validate_episode_duration,
)
from studio.validate_contracts import validate_document  # noqa: E402


def valid_package() -> dict:
    import json
    return json.loads((ROOT / "examples" / "studio" / "publish-package.valid.json").read_text(encoding="utf-8"))


class EpisodeDurationPolicyTests(unittest.TestCase):
    def test_mini_63_29_seconds_is_accepted(self) -> None:
        package = valid_package()
        package["episodeType"] = "mini"
        package["video"]["durationSeconds"] = 63.29
        package["audioMix"]["durationSeconds"] = 63.34
        package["audioMix"]["videoDurationDifferenceSeconds"] = 0.05
        package["durationMeasurement"]["measuredSeconds"] = 63.29
        package["planningEstimateSeconds"] = 64.17158
        package["chapters"] = [
            {"startSeconds": 0, "title": "Opening"},
            {"startSeconds": 20, "title": "Learning"},
            {"startSeconds": 50, "title": "Review"},
        ]
        self.assertEqual(validate_episode_duration("mini", 63.29), (30.0, 120.0))
        self.assertEqual(validate_document("publish-package", package), [])

    def test_300_seconds_is_rejected_for_mini(self) -> None:
        package = valid_package()
        package["episodeType"] = "mini"
        package["video"]["durationSeconds"] = 300
        package["audioMix"]["durationSeconds"] = 300
        package["durationMeasurement"]["measuredSeconds"] = 300
        self.assertTrue(validate_document("publish-package", package))
        with self.assertRaises(PublishPackageError) as raised:
            validate_episode_duration("mini", 300)
        self.assertEqual(raised.exception.code, "P111")

    def test_full_episode_outside_range_is_rejected(self) -> None:
        package = valid_package()
        package["episodeType"] = "full"
        package["video"]["durationSeconds"] = 200
        package["audioMix"]["durationSeconds"] = 200
        package["durationMeasurement"]["measuredSeconds"] = 200
        package["chapters"] = [
            {"startSeconds": 0, "title": "Opening"},
            {"startSeconds": 60, "title": "Middle"},
            {"startSeconds": 120, "title": "Review"},
        ]
        self.assertTrue(validate_document("publish-package", package))
        with self.assertRaises(PublishPackageError) as raised:
            validate_episode_duration("full", 200)
        self.assertEqual(raised.exception.code, "P111")

    def test_audio_video_difference_above_150ms_is_rejected(self) -> None:
        with self.assertRaises(PublishPackageError) as raised:
            validate_audio_video_duration(63.291667, 63.441668)
        self.assertEqual(raised.exception.code, "P112")
        self.assertEqual(raised.exception.metrics["tolerance_seconds"], 0.15)

    def test_audio_video_difference_at_150ms_is_accepted(self) -> None:
        self.assertAlmostEqual(validate_audio_video_duration(63.0, 63.15), 0.15, places=6)


if __name__ == "__main__":
    unittest.main()
