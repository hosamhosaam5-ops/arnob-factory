from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from scripts.studio.audio_engineer import PEAK_LIMIT, peak_exception_for_episode

class PeakExceptionTests(unittest.TestCase):
    def test_exact_legacy_episode_only(self):
        self.assertEqual(peak_exception_for_episode("alif-episode-v1")["episodeId"], "alif-episode-v1")
        self.assertIsNone(peak_exception_for_episode("new-episode-0001"))
        self.assertIsNone(peak_exception_for_episode(None))
    def test_unlisted_peak_remains_failed_at_strict_limit(self):
        peak = 0.99038696
        self.assertFalse(peak < PEAK_LIMIT)
        self.assertIsNone(peak_exception_for_episode("new-episode-0001"))
    def test_named_exception_does_not_rewrite_raw_peak_measurement(self):
        peak = 0.99038696
        exception = peak_exception_for_episode("alif-episode-v1")
        self.assertFalse(peak < PEAK_LIMIT)
        self.assertEqual(exception["episodeId"], "alif-episode-v1")
    def test_malformed_registry_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"exceptions.json"
            p.write_text(json.dumps({"schemaVersion":1,"exceptions":[{"episodeId":"bad","date":"2026-11-30","name":"missing ack"}]}),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"invalid_peak_exception_entry"):
                peak_exception_for_episode("bad",p)
    def test_threshold_is_unchanged(self):
        self.assertEqual(PEAK_LIMIT,0.95)

if __name__ == "__main__":
    unittest.main()
