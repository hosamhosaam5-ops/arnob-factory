from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


adapter = load_module("script_to_chunks", ROOT / "scripts" / "studio" / "script_to_chunks.py")
silma = load_module("silma_adapter_integration", ROOT / "scripts" / "silma_episode.py")


class ScriptToChunksIntegrationTests(unittest.TestCase):
    def load(self, path: Path):
        raw = path.read_bytes()
        return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()

    def test_alif_legacy_source_is_preserved_exactly_and_generator_accepts(self):
        source, digest = self.load(ROOT / "assets" / "episodes" / "letter-alif.json")
        result = adapter.adapt_script(source, digest)
        self.assertEqual(result["episodeId"], "letter-alif")
        self.assertEqual(result["chunks"], source["chunks"])
        self.assertEqual(silma.validate_episode_manifest(result), [])
        self.assertEqual(result["source"]["scriptId"], "letter-alif")
        self.assertEqual(result["source"]["inputSha256"], digest)

    def test_alif_chunk_fields_and_release_source_fingerprint_are_pinned(self):
        source_path = ROOT / "assets" / "episodes" / "letter-alif.json"
        source, digest = self.load(source_path)
        fixture = json.loads((ROOT / "studio" / "writer" / "alif-regression.json").read_text(encoding="utf-8"))
        self.assertEqual(fixture["sourceBlobSha"], "49553cc0215afabcb6ac39b1d0fff2537d860709")

    def test_alif_regression_fingerprint_tracks_current_generator_input(self):
        source_path = ROOT / "assets" / "episodes" / "letter-alif.json"
        raw = source_path.read_bytes()
        source = json.loads(raw.decode("utf-8"))
        fixture = json.loads((ROOT / "studio" / "writer" / "alif-regression.json").read_text(encoding="utf-8"))
        git_blob = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + bytes([0]) + raw).hexdigest()
        self.assertEqual(fixture["sourcePath"], "assets/episodes/letter-alif.json")
        self.assertEqual(fixture["sourceBlobSha"], git_blob)
        input_sha256 = hashlib.sha256(raw).hexdigest()
        generated = adapter.adapt_script(source, input_sha256)
        self.assertEqual(generated["source"]["inputSha256"], input_sha256)
        self.assertEqual(generated["chunks"], source["chunks"])
        self.assertEqual(len(source["chunks"]), 8)
        self.assertEqual(
            set(source["chunks"][0]),
            {"chunkId", "speakerId", "speakerArabic", "text", "reference", "settings"},
        )
        self.assertEqual(source["episodeId"], "letter-alif")
        self.assertEqual(len(input_sha256), 64)

    def test_letter_b_mini_all_24_segments_convert_and_pass_generator_preflight(self):
        source, digest = self.load(ROOT / "studio" / "writer" / "letter-b-mini.json")
        result = adapter.adapt_script(source, digest)
        self.assertEqual(len(result["chunks"]), 24)
        self.assertEqual(result["episodeId"], source["episodeId"])
        self.assertEqual(silma.validate_episode_manifest(result, source["episodeId"]), [])
        self.assertEqual(
            [item["chunkId"] for item in result["chunks"]],
            [f"chunk-{index:02d}" for index in range(1, 25)],
        )

    def test_text_is_the_original_diacritized_text_not_raw_text(self):
        source, digest = self.load(ROOT / "studio" / "writer" / "letter-b-mini.json")
        result = adapter.adapt_script(source, digest)
        for segment, chunk in zip(source["segments"], result["chunks"]):
            self.assertEqual(chunk["text"], segment["diacritizedText"])
            self.assertNotEqual(chunk["text"], segment["rawText"])

    def test_persona_to_reference_and_voice_settings_are_exact(self):
        source, digest = self.load(ROOT / "studio" / "writer" / "letter-b-mini.json")
        result = adapter.adapt_script(source, digest)
        for segment, chunk in zip(source["segments"], result["chunks"]):
            if segment["speakerId"] == "fistak":
                self.assertEqual(chunk["speakerId"], "pistachio")
                self.assertEqual(chunk["reference"]["generatedFile"], "references/pistachio-reference.wav")
                self.assertEqual((chunk["settings"]["voice"], chunk["settings"]["referenceSpeed"], chunk["settings"]["referencePitch"]), ("ar+f3", 160, 68))
            else:
                self.assertEqual(chunk["speakerId"], "hazelnut")
                self.assertEqual(chunk["reference"]["generatedFile"], "references/hazelnut-reference.wav")
                self.assertEqual((chunk["settings"]["voice"], chunk["settings"]["referenceSpeed"], chunk["settings"]["referencePitch"]), ("ar+m3", 140, 43))
            self.assertEqual(chunk["settings"]["nfeStep"], 16)

    def test_episode_id_script_id_and_input_hash_are_deterministic(self):
        source, digest = self.load(ROOT / "studio" / "writer" / "letter-b-mini.json")
        first = adapter.adapt_script(source, digest)
        second = adapter.adapt_script(source, digest)
        self.assertEqual(first, second)
        self.assertEqual(first["episodeId"], "letter-b-mini-20261130")
        self.assertEqual(first["source"], {"scriptId": first["episodeId"], "inputSha256": digest})

    def test_chunk_selector_preserves_order_and_rejects_unknown_or_duplicate_ids(self):
        chunks = [{"chunkId": f"chunk-{index:02d}"} for index in range(1, 7)]
        selected = silma.select_chunks(chunks, ["chunk-02", "chunk-03", "chunk-05", "chunk-06"])
        self.assertEqual([x["chunkId"] for x in selected], ["chunk-02", "chunk-03", "chunk-05", "chunk-06"])
        with self.assertRaises(ValueError):
            silma.select_chunks(chunks, ["chunk-01", "chunk-01"])
        with self.assertRaises(ValueError):
            silma.select_chunks(chunks, ["chunk-99"])

    def test_episode_id_default_preserves_alif_behavior(self):
        source, digest = self.load(ROOT / "assets" / "episodes" / "letter-alif.json")
        result = adapter.adapt_script(source, digest)
        self.assertEqual(silma.validate_episode_manifest(result), [])
        self.assertEqual(silma.validate_episode_manifest(result, "letter-b-mini-20261130"), ["G003"])

    def test_adapter_rejections_are_numeric_and_ascii_only(self):
        with tempfile.TemporaryDirectory() as directory:
            source, _ = self.load(ROOT / "studio" / "writer" / "letter-b-mini.json")
            source["schemaVersion"] = 7
            input_path, output_path = Path(directory) / "invalid.json", Path(directory) / "out.json"
            input_path.write_text(json.dumps(source, ensure_ascii=False), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "studio" / "script_to_chunks.py"),
                 "--script", str(input_path), "--output", str(output_path)],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())
        self.assertIn("ADAPTER_REJECT code=E002 index=0", result.stderr)
        self.assertFalse(output_path.exists())

    def test_builder_recreates_committed_reference_manifest_without_espeak(self):
        rebuilt = adapter.build_reference_manifest(ROOT / "assets" / "references")
        committed = json.loads((ROOT / "assets" / "references" / "reference-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(rebuilt, committed)

    def test_reference_manifest_passes_generator_preflight(self):
        _, details = silma.validate_reference_manifest(ROOT / "assets" / "references")
        self.assertEqual(set(details), {"pistachio", "hazelnut"})
        self.assertEqual(details["pistachio"]["pcmSha256"], "724b5f6020aef1f87d0942d15cb2f6aa78a70fbbfbf86d2800cd2b99972a49cb")
        self.assertEqual(details["hazelnut"]["pcmSha256"], "225479707276b3947c1e453da4074798b968183a2a969ceae0869ca69e14e9da")

    def test_push_shard_authorization_binds_exact_ids_and_attempt(self):
        import os

        old_values = {name: os.environ.get(name) for name in ("GITHUB_EVENT_NAME", "GITHUB_RUN_ATTEMPT", "ARNOB_RUN_REQUEST_PATH")}
        old_episode = silma.EPISODE_ID
        ids = ["chunk-01", "chunk-02", "chunk-03", "chunk-04"]
        with tempfile.TemporaryDirectory() as directory:
            request = Path(directory) / "request.json"
            request.write_text(json.dumps({
                "schemaVersion": 1, "episodeId": "letter-b-mini-20261130",
                "purpose": "shard-trial", "chunkIds": ids,
                "autoSeed": True, "maxSeeds": 8,
            }), encoding="ascii")
            os.environ["GITHUB_EVENT_NAME"] = "push"
            os.environ["GITHUB_RUN_ATTEMPT"] = "1"
            os.environ["ARNOB_RUN_REQUEST_PATH"] = str(request)
            silma.EPISODE_ID = "letter-b-mini-20261130"
            try:
                result = silma.authorize_run_event("push", "1", ids, None, True, 8)
                self.assertEqual(result["chunkIds"], ids)
                with self.assertRaises(RuntimeError):
                    silma.authorize_run_event("push", "1", ids[:-1], None, True, 8)
                with self.assertRaises(RuntimeError):
                    silma.authorize_run_event("push", "2", ids, None, True, 8)
            finally:
                silma.EPISODE_ID = old_episode
                for name, value in old_values.items():
                    if value is None:
                        os.environ.pop(name, None)
                    else:
                        os.environ[name] = value

    def test_checkpoint_restore_copies_only_verified_completed_audio(self):
        import hashlib

        previous = (silma.CHUNKS, silma.EPISODE_ID, silma.SCRIPT_MANIFEST_SHA256)
        chunk = {"chunkId": "chunk-01", "speakerId": "pistachio", "text": "TEST"}
        model, vocoder, pcm, source_sha = "a" * 64, "b" * 64, "c" * 64, "d" * 64
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source, target = root / "checkpoint", root / "target"
                (source / "chunks").mkdir(parents=True)
                wav_bytes, mp3_bytes = b"wav-completed", b"mp3-completed"
                (source / "chunks" / "01-pistachio.wav").write_bytes(wav_bytes)
                (source / "chunks" / "01-pistachio.mp3").write_bytes(mp3_bytes)
                wav_sha = hashlib.sha256(wav_bytes).hexdigest()
                mp3_sha = hashlib.sha256(mp3_bytes).hexdigest()
                payload = {
                    "episodeId": "letter-b-mini-20261130",
                    "episodeScriptSha256": source_sha,
                    "autoSeed": True, "status": "complete",
                    "selectedChunkIds": ["chunk-01"],
                    "weights": {
                        "silma": {"sha256": model, "verifiedBeforeInference": True},
                        "vocos": {"sha256": vocoder, "verifiedBeforeInference": True},
                    },
                    "references": {"pistachio": {"pcmSha256": pcm}},
                    "completedChunks": [{
                        "chunkId": "chunk-01", "speakerId": "pistachio", "text": "TEST",
                        "wav": {"path": "chunks/01-pistachio.wav", "sha256": wav_sha},
                        "mp3": {"path": "chunks/01-pistachio.mp3", "sha256": mp3_sha},
                    }],
                }
                (source / "manifest.json").write_text(json.dumps(payload), encoding="ascii")
                silma.CHUNKS, silma.EPISODE_ID, silma.SCRIPT_MANIFEST_SHA256 = [chunk], "letter-b-mini-20261130", source_sha
                restored = silma.restore_completed_chunks(source, target, [chunk], model, vocoder, {"pistachio": {"pcmSha256": pcm}})
                self.assertEqual(len(restored), 1)
                self.assertTrue(restored[0]["resumedCheckpoint"])
                self.assertEqual((target / "chunks" / "01-pistachio.wav").read_bytes(), wav_bytes)
                self.assertEqual((target / "chunks" / "01-pistachio.mp3").read_bytes(), mp3_bytes)
        finally:
            silma.CHUNKS, silma.EPISODE_ID, silma.SCRIPT_MANIFEST_SHA256 = previous


if __name__ == "__main__":
    unittest.main()
