from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
from scripts.studio.seed_cache import cache_key, load_success, store_success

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
