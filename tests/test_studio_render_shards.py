from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "studio" / "render_shards.py"
sys.path.insert(0, str(ROOT / "scripts"))

from studio.render_shards import build_tasks, compare  # noqa: E402


class RenderShardTests(unittest.TestCase):
    def test_task_keys_are_deterministic_and_do_not_expose_text(self):
        scenes = [{
            "index": 1,
            "chunkId": "chunk-01",
            "speakerId": "pistachio",
            "text": "sensitive fixture phrase",
            "startSeconds": 0.0,
            "durationSeconds": 1.0,
            "endSeconds": 1.0,
            "envelope": [0.1] * 24,
        }]
        first = build_tasks(scenes, 1.0, "a" * 64)
        second = build_tasks(scenes, 1.0, "a" * 64)
        self.assertEqual(first, second)
        self.assertNotIn("sensitive fixture phrase", first[0]["taskKey"])
        self.assertEqual(len(first), 24)

    def test_hash_comparison_requires_exact_frames_and_bytes(self):
        expected = {"frame_000001.png": {"sha256": "a" * 64, "sizeBytes": 4}}
        self.assertTrue(compare(expected, expected)["equal"])
        changed = {"frame_000001.png": {"sha256": "b" * 64, "sizeBytes": 4}}
        self.assertFalse(compare(expected, changed)["equal"])
        self.assertFalse(compare(expected, {})["equal"])

    def test_cli_rejects_worker_limit_and_logs_ascii(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--input-dir", directory,
                    "--baseline-dir", directory,
                    "--output-dir", directory,
                    "--workers", "4",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())


if __name__ == "__main__":
    unittest.main()
