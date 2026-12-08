from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
import wave
from pathlib import Path

from scripts.studio.merge_silma_shards import MergeRejected, merge_shards


class ResumeSpeakerMetadataTests(unittest.TestCase):
    def write_wav(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(path), "wb") as stream:
            stream.setnchannels(1)
            stream.setsampwidth(2)
            stream.setframerate(24000)
            stream.writeframes(b"\x00\x00" * 24000)

    @staticmethod
    def write_json(path: Path, value: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=True), encoding="ascii")

    def fixture(self, root: Path, *, missing_label: bool = True, wrong_label: bool = False,
                wrong_speaker: bool = False, source_label: str | None = "فستق"):
        labels = ["فستق", "بندق", "فستق"]
        speakers = ["pistachio", "hazelnut", "pistachio"]
        expected_chunks = []
        shard_dirs = []
        weights = {
            "silma": {"sha256": "a" * 64, "expectedSha256": "a" * 64},
            "vocos": {"sha256": "b" * 64, "expectedSha256": "b" * 64},
        }
        source_sha = "c" * 64

        for index in range(3):
            chunk_id = f"chunk-{index + 1:02d}"
            expected = {
                "chunkId": chunk_id,
                "speakerId": speakers[index],
                "speakerArabic": source_label if index == 0 and source_label is not None else labels[index],
                "text": f"segment-{index + 1}",
            }
            expected_chunks.append(expected)

            shard = root / f"shard-{index + 1:02d}"
            wav_path = shard / "chunks" / f"{chunk_id}.wav"
            mp3_path = shard / "mp3" / f"{chunk_id}.mp3"
            self.write_wav(wav_path)
            mp3_path.parent.mkdir(parents=True, exist_ok=True)
            mp3_path.write_bytes(f"mp3-{chunk_id}".encode("ascii"))

            candidate_speaker = expected["speakerId"]
            candidate = {
                "chunkId": chunk_id,
                "speakerId": candidate_speaker,
                "text": expected["text"],
                "timing": {
                    "cpuSeconds": 0.2,
                    "wallSeconds": 0.3,
                    "audioDurationSeconds": 1.0,
                    "rtf": 0.3,
                },
                "wav": {
                    "path": f"chunks/{chunk_id}.wav",
                    "sizeBytes": wav_path.stat().st_size,
                    "sha256": hashlib.sha256(wav_path.read_bytes()).hexdigest(),
                },
                "mp3": {
                    "path": f"mp3/{chunk_id}.mp3",
                    "sizeBytes": mp3_path.stat().st_size,
                    "sha256": hashlib.sha256(mp3_path.read_bytes()).hexdigest(),
                },
            }
            if not (index == 0 and missing_label):
                candidate["speakerArabic"] = "label-conflict" if index == 0 and wrong_label else labels[index]
            if index == 0 and wrong_speaker:
                candidate["speakerId"] = "hazelnut"

            shard_manifest = {
                "schemaVersion": 1,
                "episodeId": "speaker-metadata-test",
                "status": "complete",
                "dryRun": False,
                "modelInferenceInvoked": True,
                "sourceProvenance": {"inputSha256": source_sha},
                "selectedChunkIds": [chunk_id],
                "completedChunks": [candidate],
                "weights": weights,
                "references": {},
                "autoSeedTrials": {},
                "jobElapsedSeconds": 1.0,
            }
            self.write_json(shard / "manifest.json", shard_manifest)
            shard_dirs.append(shard)

        full_manifest = {
            "episodeId": "speaker-metadata-test",
            "source": {"inputSha256": source_sha},
            "chunks": expected_chunks,
        }
        full_path = root / "full.json"
        self.write_json(full_path, full_manifest)
        return shard_dirs, full_path

    def test_partial_resume_restores_missing_arabic_speaker_label_from_approved_script(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.fixture(root, missing_label=True)
            result = merge_shards(
                shards, full, root / "merged", "test-run",
                expected_chunk_count=3,
                expected_shard_sizes=[1, 1, 1],
            )
            resumed = next(item for item in result["completedChunks"] if item["chunkId"] == "chunk-01")
            self.assertEqual(resumed["speakerId"], "pistachio")
            self.assertEqual(resumed["speakerArabic"], "فستق")
            source_wav_sha = hashlib.sha256(
                (shards[0] / "chunks" / "chunk-01.wav").read_bytes()
            ).hexdigest()
            self.assertEqual(resumed["wav"]["sha256"], source_wav_sha)

    def test_partial_resume_rejects_conflicting_candidate_arabic_label(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.fixture(root, missing_label=False, wrong_label=True)
            with self.assertRaisesRegex(MergeRejected, "M115"):
                merge_shards(
                    shards, full, root / "merged", "test-run",
                    expected_chunk_count=3,
                    expected_shard_sizes=[1, 1, 1],
                )

    def test_partial_resume_rejects_speaker_identity_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.fixture(root, wrong_speaker=True)
            with self.assertRaisesRegex(MergeRejected, "M113"):
                merge_shards(
                    shards, full, root / "merged", "test-run",
                    expected_chunk_count=3,
                    expected_shard_sizes=[1, 1, 1],
                )

    def test_merge_rejects_missing_approved_script_speaker_label(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.fixture(root, source_label=None)
            with self.assertRaisesRegex(MergeRejected, "M114"):
                merge_shards(
                    shards, full, root / "merged", "test-run",
                    expected_chunk_count=3,
                    expected_shard_sizes=[1, 1, 1],
                )


if __name__ == "__main__":
    unittest.main()
