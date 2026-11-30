from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "studio" / "render_shards.py"
sys.path.insert(0, str(ROOT / "scripts"))

from studio.render_shards import build_tasks, compare, restore_checkpoint, save_checkpoint, stage_wav_only_input  # noqa: E402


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

    def test_baseline_frame_window_uses_existing_av_limit_without_padding_audio(self):
        scenes = [{
            "index": 1,
            "chunkId": "chunk-01",
            "speakerId": "pistachio",
            "text": "fixture",
            "startSeconds": 0.0,
            "durationSeconds": 22.158417,
            "endSeconds": 22.158417,
            "envelope": [0.1] * 532,
        }]
        tasks = build_tasks(scenes, 22.158417, "b" * 64, frame_count=535)
        self.assertEqual(len(tasks), 535)
        self.assertEqual(tasks[-1]["level"], 0.0)
        self.assertAlmostEqual(535 / 24 - 22.158417, 0.1332496667, places=6)
        with self.assertRaisesRegex(RuntimeError, "audio_video_duration_delta_exceeds_limit"):
            build_tasks(scenes, 22.0, "b" * 64, frame_count=535)

    def test_hash_comparison_requires_exact_frames_and_bytes(self):
        expected = {"frame_000001.png": {"sha256": "a" * 64, "sizeBytes": 4}}
        self.assertTrue(compare(expected, expected)["equal"])
        changed = {"frame_000001.png": {"sha256": "b" * 64, "sizeBytes": 4}}
        self.assertFalse(compare(expected, changed)["equal"])
        self.assertFalse(compare(expected, {})["equal"])

    def test_wav_only_staging_preserves_source_and_excludes_mp3(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            chunks = source / "chunks"
            chunks.mkdir(parents=True)
            wav = chunks / "01-pistachio.wav"
            wav.write_bytes(b"approved-wav")
            (chunks / "01-pistachio.mp3").write_bytes(b"unneeded-mp3")
            manifest = {
                "completedChunks": [{
                    "chunkId": "chunk-01",
                    "speakerId": "pistachio",
                    "wav": {"path": "chunks/01-pistachio.wav", "sha256": "fixture"},
                }]
            }
            (source / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            original_wav = wav.read_bytes()
            original_mp3 = (chunks / "01-pistachio.mp3").read_bytes()

            staged = stage_wav_only_input(source, Path(directory) / "work")
            staged_files = sorted(path.name for path in (staged / "chunks").iterdir())

            self.assertEqual(staged_files, ["01-pistachio.wav"])
            self.assertTrue((staged / "chunks" / "01-pistachio.wav").is_symlink())
            self.assertEqual((staged / "chunks" / "01-pistachio.wav").read_bytes(), original_wav)
            self.assertEqual(wav.read_bytes(), original_wav)
            self.assertEqual((chunks / "01-pistachio.mp3").read_bytes(), original_mp3)

    def test_partial_checkpoint_restores_only_verified_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            source_frames = source / "frames"
            source_frames.mkdir(parents=True)
            good = b"verified-frame"
            bad = b"tampered-frame"
            (source_frames / "frame_000001.png").write_bytes(good)
            (source_frames / "frame_000002.png").write_bytes(bad)
            records = [
                {
                    "frame": 1,
                    "taskKey": "key-1",
                    "sha256": hashlib.sha256(good).hexdigest(),
                    "sizeBytes": len(good),
                },
                {
                    "frame": 2,
                    "taskKey": "key-2",
                    "sha256": "0" * 64,
                    "sizeBytes": len(bad),
                },
            ]
            save_checkpoint(source / "checkpoint.json", records)
            tasks = [
                {"frame": 1, "taskKey": "key-1"},
                {"frame": 2, "taskKey": "key-2"},
                {"frame": 3, "taskKey": "key-3"},
            ]
            destination = Path(directory) / "resumed" / "frames"
            result = restore_checkpoint(tasks, source, destination)
            self.assertEqual(result, {"restored": 1, "rendered": 2})
            self.assertEqual(
                (destination / "frame_000001.png").read_bytes(),
                good,
            )
            self.assertFalse((destination / "frame_000002.png").exists())
            self.assertFalse((destination / "frame_000003.png").exists())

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
