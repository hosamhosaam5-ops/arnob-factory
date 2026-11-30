from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
from scripts.studio.seed_cache import cache_key, file_sha256, load_success, store_success

class SeedCacheTests(unittest.TestCase):
    def test_key_depends_on_each_input(self):
        base = cache_key("same text", "a" * 64, 42, "b" * 64, "c" * 64)
        self.assertEqual(base, cache_key("same text", "a" * 64, 42, "b" * 64, "c" * 64))
        self.assertNotEqual(base, cache_key("other text", "a" * 64, 42, "b" * 64, "c" * 64))
        self.assertNotEqual(base, cache_key("same text", "d" * 64, 42, "b" * 64, "c" * 64))
        self.assertNotEqual(base, cache_key("same text", "a" * 64, 43, "b" * 64, "c" * 64))
        self.assertNotEqual(base, cache_key("same text", "a" * 64, 42, "e" * 64, "c" * 64))
        self.assertNotEqual(base, cache_key("same text", "a" * 64, 42, "b" * 64, "f" * 64))
        self.assertEqual(len(base), 64)

    def test_success_cache_hit_skips_generator(self):
        from scripts.studio.seed_cache import cached_success_or_call

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wav, mp3 = root / "candidate.wav", root / "candidate.mp3"
            wav.write_bytes(b"wav-data")
            mp3.write_bytes(b"mp3-data")
            key = cache_key("text", "a" * 64, 7, "b" * 64, "c" * 64)
            store_success(root / "cache", key, wav, mp3, extra={"evaluation": {"pass": True}})
            calls = []
            hit, result = cached_success_or_call(
                root / "cache", key, lambda: calls.append("called")
            )
            self.assertTrue(hit)
            self.assertEqual(calls, [])
            self.assertEqual(result["wavSha256"], file_sha256(result["wavPath"]))

    def test_cached_and_uncached_media_bytes_are_identical(self):
        from scripts.studio.seed_cache import cached_success_or_call

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key = cache_key("identical text", "a" * 64, 7, "b" * 64, "c" * 64)

            def generate():
                wav = root / "generated.wav"
                mp3 = root / "generated.mp3"
                wav.write_bytes(b"deterministic-wav-pcm")
                mp3.write_bytes(b"deterministic-mp3")
                store_success(root / "cache", key, wav, mp3, extra={"evaluation": {"pass": True}})
                return {"wav": wav, "mp3": mp3}

            first_hit, generated = cached_success_or_call(root / "uncached", key, generate)
            second_hit, cached = cached_success_or_call(root / "cache", key, generate)
            self.assertFalse(first_hit)
            self.assertTrue(second_hit)
            self.assertEqual(generated["wav"].read_bytes(), cached["wavPath"].read_bytes())
            self.assertEqual(generated["mp3"].read_bytes(), cached["mp3Path"].read_bytes())

    def test_rejected_seed_is_memoized_and_ascii_encoded(self):
        from scripts.studio.seed_cache import load_rejection, store_rejection

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key = cache_key("نص", "a" * 64, 8, "b" * 64, "c" * 64)
            rejection = {
                "pass": False, "longestInternalSilenceSeconds": 0.48,
                "peakAmplitude": 0.97, "reason": "peak",
            }
            store_rejection(root / "cache", key, rejection)
            self.assertEqual(load_rejection(root / "cache", key), rejection)
            record = (root / "cache" / f"{key}.rejected.json").read_text(encoding="ascii")
            self.assertTrue(record.isascii())

    def test_rejection_does_not_match_changed_key_component(self):
        from scripts.studio.seed_cache import load_rejection, store_rejection

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key = cache_key("text", "a" * 64, 8, "b" * 64, "c" * 64)
            changed = cache_key("text", "a" * 64, 9, "b" * 64, "c" * 64)
            store_rejection(root / "cache", key, {"pass": False, "reason": "silence"})
            self.assertIsNone(load_rejection(root / "cache", changed))

    def test_only_successful_unmodified_cache_entries_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wav, mp3 = root / "candidate.wav", root / "candidate.mp3"
            wav.write_bytes(b"wav-data")
            mp3.write_bytes(b"mp3-data")
            key = cache_key("text", "a" * 64, 7, "b" * 64, "c" * 64)
            self.assertIsNone(load_success(root / "cache", key))
            metadata = store_success(root / "cache", key, wav, mp3)
            restored = load_success(root / "cache", key)
            self.assertEqual(restored["wavSha256"], metadata["wavSha256"])
            self.assertEqual(restored["mp3Sha256"], metadata["mp3Sha256"])
            restored["wavPath"].write_bytes(b"changed")
            self.assertIsNone(load_success(root / "cache", key))


if __name__ == "__main__":
    unittest.main()
