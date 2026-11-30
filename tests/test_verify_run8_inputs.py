from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "studio" / "verify_run8_inputs.py"
sys.path.insert(0, str(ROOT / "scripts"))

from studio.verify_run8_inputs import validate_metadata, wav_fingerprint  # noqa: E402

SILMA_SHA = "f43256d0b78b8803c638aed0875da5a4b372b4a784690a0156e5baff14f7336c"
VOCOS_SHA = "97ec976ad1fd67a33ab2682d29c0ac7df85234fae875aefcc5fb215681a91b2a"
LEGACY_PISTACHIO = "31bcd745b476ea64d5a03ee6b8bf285de5ae822537f27c14902f2043f5ce0836"
PISTACHIO = "f5318de003d2a9d41852478cddcf9439be976132f1d420aab72a10c78c97389f"
PISTACHIO_PCM = "724b5f6020aef1f87d0942d15cb2f6aa78a70fbbfbf86d2800cd2b99972a49cb"
HAZELNUT = "d8bc7d163a0ece3c4b885619473ddf8ac2cd4894672227aaa5d141bd82108e5d"
HAZELNUT_PCM = "225479707276b3947c1e453da4074798b968183a2a969ceae0869ca69e14e9da"
APPROVAL_ID = "pistachio-ar-f3-method-a-v2"


def fixture_documents():
    weights = {
        "silma": {"sha256": SILMA_SHA, "expectedSha256": SILMA_SHA, "verifiedBeforeInference": True},
        "vocos": {"sha256": VOCOS_SHA, "expectedSha256": VOCOS_SHA, "verifiedBeforeInference": True},
    }
    old_refs = {
        "pistachio": {"path": "pistachio-reference.wav", "sha256": LEGACY_PISTACHIO, "sizeBytes": 231352, "sampleRate": 24000, "channels": 1},
        "hazelnut": {"path": "hazelnut-reference.wav", "sha256": HAZELNUT, "sizeBytes": 268820, "sampleRate": 24000, "channels": 1},
    }
    chunks = []
    for index in range(1, 9):
        chunk_id = f"chunk-{index:02d}"
        speaker = "pistachio" if index % 2 else "hazelnut"
        ref = dict(old_refs[speaker])
        if chunk_id == "chunk-03":
            ref.update({
                "sha256": PISTACHIO,
                "canonicalSha256": PISTACHIO,
                "pcmSha256": PISTACHIO_PCM,
                "approvalId": APPROVAL_ID,
                "legacyReferenceSha256": LEGACY_PISTACHIO,
                "legacyReferenceReproducible": False,
            })
        chunks.append({"chunkId": chunk_id, "speakerId": speaker, "reference": ref})
    manifest = {
        "schemaVersion": 1,
        "status": "complete",
        "episodeId": "letter-alif",
        "dryRun": False,
        "modelInferenceInvoked": True,
        "nfeStep": 16,
        "method": "A",
        "chunksPlanned": 8,
        "weights": weights,
        "references": old_refs,
        "completedChunks": chunks,
        "replacementHistory": [{
            "chunkId": "chunk-03",
            "referenceSha256": PISTACHIO,
            "referenceTransition": {
                "approvalId": APPROVAL_ID,
                "fromSha256": LEGACY_PISTACHIO,
                "toSha256": PISTACHIO,
                "pcmSha256": PISTACHIO_PCM,
            },
        }],
    }
    weight_preflight = {"status": "PASS", "weights": weights}
    reference_manifest = {
        "method": "A",
        "engine": "eSpeak NG",
        "license": "GPL-3.0-or-later",
        "files": {
            "pistachio": {**old_refs["pistachio"], "durationSeconds": 4.818208},
            "hazelnut": {**old_refs["hazelnut"], "durationSeconds": 5.598792},
        },
        "personas": {
            "pistachio": {"voice": "ar+f3", "speed": 160, "pitch": 68, "file": "pistachio-reference.wav"},
            "hazelnut": {"voice": "ar+m3", "speed": 140, "pitch": 43, "file": "hazelnut-reference.wav"},
        },
    }
    approval = {
        "approvalId": APPROVAL_ID,
        "fileSha256": PISTACHIO,
        "sha256": PISTACHIO,
        "pcmSha256": PISTACHIO_PCM,
        "sampleRate": 24000,
        "channels": 1,
        "samples": 115637,
        "sizeBytes": 231352,
        "supersedes": {"sha256": LEGACY_PISTACHIO, "reproducible": False},
        "references": {
            "pistachio": {
                "file": "pistachio-reference.wav",
                "fileSha256": PISTACHIO,
                "pcmSha256": PISTACHIO_PCM,
                "sampleRate": 24000,
                "channels": 1,
                "samples": 115637,
            },
            "hazelnut": {
                "file": "hazelnut-reference.wav",
                "fileSha256": HAZELNUT,
                "pcmSha256": HAZELNUT_PCM,
                "sampleRate": 24000,
                "channels": 1,
                "samples": 134371,
            },
        },
    }
    baseline = {
        "frameCount": 535,
        "frames": [
            {"path": f"frames/frame_{index:06d}.png", "sha256": hashlib.sha256(str(index).encode()).hexdigest(), "sizeBytes": 100}
            for index in range(1, 536)
        ],
    }
    return manifest, weight_preflight, reference_manifest, approval, baseline


class Run8InputFingerprintTests(unittest.TestCase):
    def test_fixed_metadata_accepts_only_the_documented_reference_transition(self):
        documents = fixture_documents()
        result = validate_metadata(*documents)
        self.assertEqual(result, {"chunks": 8, "frames": 535, "weights": 2, "references": 2})

    def test_weight_digest_mismatch_fails_closed(self):
        documents = fixture_documents()
        documents[1]["weights"]["silma"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "weight_sha_mismatch"):
            validate_metadata(*documents)

    def test_unapproved_reference_on_untouched_chunk_fails_closed(self):
        documents = fixture_documents()
        documents[0]["completedChunks"][0]["reference"]["sha256"] = PISTACHIO
        with self.assertRaisesRegex(ValueError, "legacy_pistachio_chunk_reference_mismatch"):
            validate_metadata(*documents)

    def test_reference_transition_must_match_approval(self):
        documents = fixture_documents()
        documents[0]["replacementHistory"][0]["referenceTransition"]["toSha256"] = LEGACY_PISTACHIO
        with self.assertRaisesRegex(ValueError, "reference_transition_target_mismatch"):
            validate_metadata(*documents)

    def test_baseline_must_contain_535_ordered_unique_frames(self):
        documents = fixture_documents()
        documents[4]["frames"].pop()
        with self.assertRaisesRegex(ValueError, "baseline_frame_records_mismatch"):
            validate_metadata(*documents)

    def test_wav_fingerprint_reports_file_and_pcm_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.wav"
            pcm = b"\x00\x00\x01\x00" * 4
            with wave.open(str(path), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(24000)
                audio.writeframes(pcm)
            result = wav_fingerprint(path)
            self.assertEqual(result["pcmSha256"], hashlib.sha256(pcm).hexdigest())
            self.assertEqual(result["sampleRate"], 24000)
            self.assertEqual(result["channels"], 1)
            self.assertEqual(result["samples"], 8)

    def test_cli_failure_output_is_ascii(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--input-dir", directory,
                    "--baseline-dir", directory,
                    "--references-dir", directory,
                    "--approval-file", str(Path(directory) / "missing.json"),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())
        self.assertIn("RUN8_INPUT_FINGERPRINT_RESULT status=FAIL", result.stdout)


if __name__ == "__main__":
    unittest.main()
