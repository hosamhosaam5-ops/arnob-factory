from __future__ import annotations

import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from scripts.studio.partial_resume import (
    PartialResumeError,
    assemble_partial_shard,
    build_resume_plan,
    pcm_sha256,
    sha256_file,
)


class PartialResumeTests(unittest.TestCase):
    def wav(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(path), "wb") as stream:
            stream.setnchannels(1)
            stream.setsampwidth(2)
            stream.setframerate(24000)
            stream.writeframes(b"\x01\x00" * 240)

    def reference_records(self, root: Path) -> dict:
        references = {}
        for speaker in ("pistachio", "hazelnut"):
            name = f"{speaker}-reference.wav"
            path = root / "references" / name
            self.wav(path)
            references[speaker] = {
                "path": name,
                "sizeBytes": path.stat().st_size,
                "sha256": sha256_file(path),
                "pcmSha256": pcm_sha256(path),
                "sampleRate": 24000,
                "channels": 1,
                "sampleWidthBytes": 2,
                "samples": 240,
            }
        return references

    def chunk(self, root: Path, chunk_id: str, speaker: str, text: str, value: int) -> dict:
        stem = chunk_id.replace("chunk-", "")
        wav_path = root / "chunks" / f"{stem}-{speaker}.wav"
        mp3_path = root / "chunks" / f"{stem}-{speaker}.mp3"
        self.wav(wav_path)
        mp3_path.parent.mkdir(parents=True, exist_ok=True)
        mp3_path.write_bytes(f"mp3-{value}".encode("ascii"))
        return {
            "chunkId": chunk_id,
            "speakerId": speaker,
            "text": text,
            "settings": {"seed": 4242 + int(stem)},
            "timing": {
                "cpuSeconds": 1.0,
                "wallSeconds": 2.0,
                "audioDurationSeconds": 1.0,
                "rtf": 2.0,
            },
            "wav": {
                "path": wav_path.relative_to(root).as_posix(),
                "sizeBytes": wav_path.stat().st_size,
                "sha256": sha256_file(wav_path),
                "durationSeconds": 1.0,
                "peakAmplitude": 0.5,
                "rmsAmplitude": 0.1,
            },
            "mp3": {
                "path": mp3_path.relative_to(root).as_posix(),
                "sizeBytes": mp3_path.stat().st_size,
                "sha256": sha256_file(mp3_path),
                "durationSeconds": 1.0,
            },
        }

    def source_manifest(
        self,
        root: Path,
        shard: str,
        selected: list[str],
        completed: list[dict],
        status: str,
        refs: dict,
    ) -> dict:
        root.mkdir(parents=True, exist_ok=True)
        for record in refs.values():
            name = record["path"]
            source_refs = self._reference_root / "references" / name
            (root / "references").mkdir(exist_ok=True)
            (root / "references" / name).write_bytes(source_refs.read_bytes())
        manifest = {
            "schemaVersion": 1,
            "episodeId": "partial-test-episode",
            "status": status,
            "dryRun": False,
            "modelInferenceInvoked": True,
            "episodeScriptSha256": "1" * 64,
            "sourceProvenance": {
                "inputSha256": "2" * 64,
                "scriptId": "partial-test-episode",
            },
            "selectedChunkIds": selected,
            "completedChunks": completed,
            "weights": {
                "silma": {"sha256": "3" * 64, "expectedSha256": "3" * 64, "verifiedBeforeInference": True},
                "vocos": {"sha256": "4" * 64, "expectedSha256": "4" * 64, "verifiedBeforeInference": True},
            },
            "references": refs,
            "autoSeedTrials": {},
        }
        (root / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=True), encoding="ascii"
        )
        return manifest

    def fixture(self, root: Path):
        full = {
            "episodeId": "partial-test-episode",
            "source": {"inputSha256": "2" * 64},
            "chunks": [
                {"chunkId": "chunk-01", "speakerId": "pistachio", "text": "one"},
                {"chunkId": "chunk-02", "speakerId": "hazelnut", "text": "two"},
                {"chunkId": "chunk-03", "speakerId": "pistachio", "text": "three"},
                {"chunkId": "chunk-04", "speakerId": "hazelnut", "text": "four"},
            ],
        }
        self._reference_root = root / "refs"
        refs = self.reference_records(self._reference_root)
        from scripts.studio import partial_resume
        reference_pins = {
            speaker: {
                key: record[key]
                for key in (
                    "sha256", "pcmSha256", "sizeBytes",
                    "sampleRate", "channels", "sampleWidthBytes", "samples",
                )
            }
            for speaker, record in refs.items()
        }
        self.reference_pin_patch = patch.object(
            partial_resume, "EXPECTED_REFERENCE_FINGERPRINTS", reference_pins
        )
        self.reference_pin_patch.start()
        self.addCleanup(self.reference_pin_patch.stop)
        self.weight_pin_patch = patch.object(
            partial_resume, "EXPECTED_WEIGHT_SHA256",
            {"silma": "3" * 64, "vocos": "4" * 64},
        )
        self.weight_pin_patch.start()
        self.addCleanup(self.weight_pin_patch.stop)
        matrix = [
            {"shard": "shard-01", "ids": ["chunk-01", "chunk-02"], "count": 2},
            {"shard": "shard-02", "ids": ["chunk-03"], "count": 1},
            {"shard": "shard-03", "ids": ["chunk-04"], "count": 1},
        ]
        sources = {}
        manifests = {}
        for shard, ids, completed, status in (
            ("shard-01", ["chunk-01", "chunk-02"], ["chunk-01"], "failed"),
            ("shard-02", ["chunk-03"], ["chunk-03"], "complete"),
            ("shard-03", ["chunk-04"], ["chunk-04"], "complete"),
        ):
            directory = root / "source" / shard
            rows = [
                self.chunk(
                    directory,
                    chunk_id,
                    full["chunks"][int(chunk_id[-2:]) - 1]["speakerId"],
                    full["chunks"][int(chunk_id[-2:]) - 1]["text"],
                    int(chunk_id[-2:]),
                )
                for chunk_id in completed
            ]
            manifests[shard] = self.source_manifest(directory, shard, ids, rows, status, refs)
            sources[shard] = directory
        plan = build_resume_plan(
            full, matrix, sources, {}, ["chunk-02"], source_run_id=47314717547
        )
        return full, matrix, sources, refs, plan, manifests

    def test_partial_shard_plan_keeps_existing_media_and_only_marks_missing_chunk(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            full, matrix, sources, _, plan, _ = self.fixture(root)
            first = next(item for item in plan["shards"] if item["shard"] == "shard-01")
            self.assertEqual(first["mode"], "partial")
            self.assertEqual(first["existingChunkIds"], ["chunk-01"])
            self.assertEqual(first["missingChunkIds"], ["chunk-02"])
            self.assertEqual(plan["newInferenceChunkIds"], ["chunk-02"])
            self.assertTrue(plan["allExistingMediaVerified"])
            self.assertEqual(plan["preservedChunkCount"], 3)
            self.assertEqual(plan["sourceRunId"], 47314717547)


    def test_calibrated_candidate_is_preserved_and_not_marked_for_new_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            full, matrix, sources, _, _, manifests = self.fixture(root)
            source = sources["shard-01"]
            candidate_dir = source / "auto-seed-trials" / "chunk-02"
            candidate_dir.mkdir(parents=True)
            wav_path = candidate_dir / "seed-4245.wav"
            mp3_path = candidate_dir / "seed-4245.mp3"
            self.wav(wav_path)
            mp3_path.write_bytes(b"candidate-mp3")
            expected = full["chunks"][1]
            candidate = {
                "chunkId": "chunk-02",
                "speakerId": expected["speakerId"],
                "text": expected["text"],
                "settings": {"seed": 4245},
                "wav": {
                    "path": "auto-seed-trials/chunk-02/seed-4245.wav",
                    "sizeBytes": wav_path.stat().st_size,
                    "sha256": sha256_file(wav_path),
                    "durationSeconds": 2.301833,
                },
                "mp3": {
                    "path": "auto-seed-trials/chunk-02/seed-4245.mp3",
                    "sizeBytes": mp3_path.stat().st_size,
                    "sha256": sha256_file(mp3_path),
                },
            }
            (candidate_dir / "seed-4245.manifest.json").write_text(
                json.dumps({
                    "status": "complete", "dryRun": False,
                    "completedChunks": [candidate],
                }),
                encoding="ascii",
            )
            source_manifest = manifests["shard-01"]
            source_manifest["completedChunks"] = [source_manifest["completedChunks"][0]]
            source_manifest["autoSeedTrials"] = {
                "chunk-02": [{
                    "attempt": 3, "seed": 4245, "passesDuration": False,
                    "passesInternalSilence": True, "passesPeakAmplitude": True,
                    "passesRms": True, "pass": False, "cacheHit": False,
                }]
            }
            (source / "manifest.json").write_text(
                json.dumps(source_manifest), encoding="ascii"
            )
            measured = {
                "pass": True, "passesDuration": True,
                "passesInternalSilence": True, "passesPeakAmplitude": True,
                "passesRms": True, "durationSeconds": 2.301833,
                "expectedDurationSeconds": 2.5, "durationMinimumSeconds": 0.8,
                "durationMaximumSeconds": 3.4, "durationToleranceSeconds": 0.4,
                "durationPolicy": "calibrated-character-regression-residual-band",
                "durationCalibration": {"model": "character-ols"},
                "longestInternalSilenceSeconds": 0.142083,
                "peakAmplitude": 0.54541016, "rmsAmplitude": 0.06396221,
            }
            with patch("scripts.studio.partial_resume.analyze_candidate", return_value=measured):
                plan = build_resume_plan(
                    full, matrix, sources, {"chunk-02": 4245}, [],
                    source_run_id=47314717547,
                )
            first = next(row for row in plan["shards"] if row["shard"] == "shard-01")
            self.assertEqual(first["mode"], "complete")
            self.assertEqual(first["preservedChunkIds"], ["chunk-01", "chunk-02"])
            self.assertEqual(first["missingChunkIds"], [])
            self.assertEqual(plan["newInferenceChunkIds"], [])
            self.assertEqual(first["selectedCandidateChunks"]["chunk-02"]["seed"], 4245)
            self.assertTrue(first["selectedCandidateChunks"]["chunk-02"]["trialEvidence"]["pass"])

    def test_resume_rejects_existing_segment_with_mismatched_script_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            full, matrix, sources, _, _, manifests = self.fixture(root)
            manifest = manifests["shard-01"]
            manifest["completedChunks"][0]["text"] = "owner text was changed"
            (sources["shard-01"] / "manifest.json").write_text(
                json.dumps(manifest), encoding="ascii"
            )
            with self.assertRaisesRegex(PartialResumeError, "CHUNK_CONTENT_MISMATCH"):
                build_resume_plan(
                    full, matrix, sources, {}, ["chunk-02"], source_run_id=47314717547
                )

    def test_assembly_uses_only_missing_generated_chunk_and_preserves_existing_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            full, matrix, sources, refs, plan, manifests = self.fixture(root)
            source = sources["shard-01"]
            generated = root / "generated"
            generated.mkdir()
            generated_refs = generated / "references"
            generated_refs.mkdir()
            for record in refs.values():
                name = record["path"]
                (generated_refs / name).write_bytes(
                    (self._reference_root / "references" / name).read_bytes()
                )
            new_item = self.chunk(generated, "chunk-02", "hazelnut", "two", 2)
            generated_manifest = {
                "schemaVersion": 1,
                "episodeId": "partial-test-episode",
                "status": "complete",
                "dryRun": False,
                "modelInferenceInvoked": True,
                "episodeScriptSha256": "1" * 64,
                "sourceProvenance": {
                    "inputSha256": "2" * 64,
                    "scriptId": "partial-test-episode",
                },
                "selectedChunkIds": ["chunk-02"],
                "completedChunks": [new_item],
                "weights": manifests["shard-01"]["weights"],
                "references": refs,
                "autoSeedTrials": {"chunk-02": []},
            }
            (generated / "manifest.json").write_text(
                json.dumps(generated_manifest), encoding="ascii"
            )
            old_sha = manifests["shard-01"]["completedChunks"][0]["wav"]["sha256"]
            output = root / "assembled"
            result = assemble_partial_shard(
                source, generated, full, plan, "shard-01", output
            )
            self.assertEqual(
                [item["chunkId"] for item in result["completedChunks"]],
                ["chunk-01", "chunk-02"],
            )
            self.assertEqual(result["completedChunks"][0]["wav"]["sha256"], old_sha)
            self.assertEqual(result["completedChunks"][0]["resumeSource"], "preserved")
            self.assertEqual(result["completedChunks"][1]["resumeSource"], "new-inference")
            self.assertEqual(result["generatedChunkIds"], ["chunk-02"])
            self.assertTrue(result["partialResume"])

    def test_assembly_rejects_regeneration_of_already_preserved_segment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            full, matrix, sources, refs, plan, manifests = self.fixture(root)
            source = sources["shard-01"]
            generated = root / "generated"
            generated.mkdir()
            (generated / "references").mkdir()
            for record in refs.values():
                name = record["path"]
                (generated / "references" / name).write_bytes(
                    (self._reference_root / "references" / name).read_bytes()
                )
            duplicate = self.chunk(generated, "chunk-01", "pistachio", "one", 1)
            missing = self.chunk(generated, "chunk-02", "hazelnut", "two", 2)
            generated_manifest = {
                "episodeId": "partial-test-episode",
                "status": "complete",
                "dryRun": False,
                "episodeScriptSha256": "1" * 64,
                "sourceProvenance": {"inputSha256": "2" * 64},
                "selectedChunkIds": ["chunk-01", "chunk-02"],
                "completedChunks": [duplicate, missing],
                "weights": manifests["shard-01"]["weights"],
                "references": refs,
                "autoSeedTrials": {},
            }
            (generated / "manifest.json").write_text(
                json.dumps(generated_manifest), encoding="ascii"
            )
            with self.assertRaisesRegex(PartialResumeError, "GENERATED_CHUNK_SET_MISMATCH"):
                assemble_partial_shard(
                    source, generated, full, plan, "shard-01", root / "out"
                )


if __name__ == "__main__":
    unittest.main()
