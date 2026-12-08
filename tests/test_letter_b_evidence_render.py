from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from scripts.render_character_episode import load_sources
from scripts.studio.request_run_history import summarize_history
from scripts.studio.finalize_from_evidence import (
    EvidenceError,
    LETTER_B_REQUEST_SHA256,
    LETTER_B_SOURCE_ARTIFACT_SHA256,
    LETTER_B_ARTIFACT_SIZE_BYTES,
    verify_letter_b_evidence,
    validate_letter_b_finalize_authorization,
)


ROOT = Path(__file__).resolve().parents[1]
REQUEST_PATH = ROOT / "episode-requests" / "letter-b-lesson-20261204.json"


def write_wav(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(24000)
        stream.writeframes(b"\x00\x00" * 2400)


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


class LetterBEvidenceFixture:
    def __init__(self, root: Path, *, missing_source_label: bool = False, wrong_speaker: bool = False):
        self.root = root
        self.episode = root / "episode"
        self.approved_script = root / "approved-script.json"
        self.approved_script.write_text('{"fixture":"approved"}\n', encoding="ascii")
        script_digest = sha256(self.approved_script.read_bytes())
        (self.episode / "chunks").mkdir(parents=True)
        (self.episode / "mp3").mkdir(parents=True)
        completed = []
        approved = []
        for index in range(1, 21):
            chunk_id = f"chunk-{index:02d}"
            speaker = "pistachio" if index % 2 else "hazelnut"
            label = "Fistak" if speaker == "pistachio" else "Bandoq"
            source_row = {
                "chunkId": chunk_id,
                "speakerId": speaker,
                "speakerArabic": None if missing_source_label and index == 8 else label,
                "text": f"segment-{index:02d}",
            }
            approved.append(source_row)

            wav_path = self.episode / "chunks" / f"{chunk_id}.wav"
            write_wav(wav_path)
            wav_bytes = wav_path.read_bytes()
            mp3_path = self.episode / "mp3" / f"{chunk_id}.mp3"
            mp3_bytes = f"mp3-payload-{index}".encode("ascii")
            mp3_path.write_bytes(mp3_bytes)
            candidate = {
                "chunkId": chunk_id,
                "speakerId": ("pistachio" if wrong_speaker and index == 8 else speaker),
                "text": f"segment-{index:02d}",
                "wav": {
                    "path": f"chunks/{chunk_id}.wav",
                    "sizeBytes": len(wav_bytes),
                    "sha256": sha256(wav_bytes),
                },
                "mp3": {
                    "path": f"mp3/{chunk_id}.mp3",
                    "sizeBytes": len(mp3_bytes),
                    "sha256": sha256(mp3_bytes),
                },
            }
            if index != 8:
                candidate["speakerArabic"] = label
            completed.append(candidate)

        manifest = {
            "episodeId": "letter-b-lesson-20261204",
            "episodeScriptSha256": script_digest,
            "status": "complete",
            "dryRun": False,
            "completedChunks": completed,
            "sourceManifest": {
                "episodeId": "letter-b-lesson-20261204",
                "schemaVersion": 1,
                "status": "complete",
                "source": {
                    "scriptId": "letter-b-lesson-20261204",
                    "inputSha256": script_digest,
                },
                "chunks": approved,
            },
        }
        (self.episode / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=True, sort_keys=True) + "\n",
            encoding="ascii",
        )
        evidence_dir = root / "run-evidence"
        evidence_dir.mkdir()
        evidence = {
            "runId": 48010589225,
            "githubSha": "04d8e791607d677f6a86f7e21f8bf268bfb89d2d",
            "requestSha256": LETTER_B_REQUEST_SHA256,
            "inferenceStarted": True,
            "inferenceThisRun": True,
            "inferenceSourceRunId": 47314717547,
            "allShardsCompleted": True,
            "renderCompleted": False,
            "publishPackageCreated": False,
            "ownerApproval": False,
            "externalUpload": False,
            "spendUsd": 0,
        }
        (evidence_dir / "run-evidence.json").write_text(
            json.dumps(evidence, ensure_ascii=True, sort_keys=True) + "\n",
            encoding="ascii",
        )


class LetterBEvidenceAuthorizationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.request = json.loads(REQUEST_PATH.read_text(encoding="utf-8"))
        self.history = {
            "requestSha256": LETTER_B_REQUEST_SHA256,
            "passed": True,
            "maxNewInferenceRuns": 3,
            "maxPreInferenceFailures": 8,
            "maxRuns": 10,
            "maxRenderFailures": 2,
            "renderFailuresBeforeRun": 1,
            "newInferenceRunCountBeforeRun": 2,
            "matchedRunCount": 5,
        }

    def test_updated_request_remains_valid_under_the_episode_schema(self) -> None:
        from scripts.studio.validate_contracts import validate_document

        self.assertEqual(validate_document("episode-request", self.request), [])

    def test_authorization_window_preserves_request_identity_and_inference_cap(self) -> None:
        auth = self.request["run_authorization"]
        self.assertEqual(auth["requestSha256"], LETTER_B_REQUEST_SHA256)
        self.assertEqual(auth["maxNewInferenceRuns"], 3)
        self.assertEqual(auth["maxRenderFailures"], 2)
        self.assertEqual(auth["maxFinalizeRuns"], 3)
        result = validate_letter_b_finalize_authorization(
            self.request,
            prior_finalize_runs=0,
            prior_render_failures=1,
            new_inference_runs_before=2,
            inference_invoked=False,
        )
        self.assertFalse(result["newInferenceInvoked"])

    def test_new_inference_is_rejected_even_when_the_counter_has_capacity(self) -> None:
        with self.assertRaisesRegex(EvidenceError, "LB006"):
            validate_letter_b_finalize_authorization(
                self.request,
                prior_finalize_runs=0,
                prior_render_failures=1,
                new_inference_runs_before=2,
                inference_invoked=True,
            )

    def test_finalize_run_budget_is_enforced(self) -> None:
        with self.assertRaisesRegex(EvidenceError, "LB008"):
            validate_letter_b_finalize_authorization(
                self.request,
                prior_finalize_runs=3,
                prior_render_failures=1,
                new_inference_runs_before=2,
            )

    def test_render_failure_budget_is_enforced(self) -> None:
        with self.assertRaisesRegex(EvidenceError, "LB010"):
            validate_letter_b_finalize_authorization(
                self.request,
                prior_finalize_runs=0,
                prior_render_failures=2,
                new_inference_runs_before=2,
            )

    def test_new_inference_counter_cannot_be_increased_or_exceeded(self) -> None:
        changed = json.loads(json.dumps(self.request))
        changed["run_authorization"]["maxNewInferenceRuns"] = 4
        with self.assertRaisesRegex(EvidenceError, "LB003"):
            validate_letter_b_finalize_authorization(
                changed,
                prior_finalize_runs=0,
                prior_render_failures=1,
                new_inference_runs_before=2,
            )
        with self.assertRaisesRegex(EvidenceError, "LB012"):
            validate_letter_b_finalize_authorization(
                self.request,
                prior_finalize_runs=0,
                prior_render_failures=1,
                new_inference_runs_before=4,
            )


class LetterBEvidenceVerificationTests(unittest.TestCase):
    def test_failed_evidence_only_render_is_counted_by_request_history(self) -> None:
        run = {
            "id": 49999999999,
            "head_branch": "finalize/letter-b-lesson-20261204-20261208b",
            "status": "completed",
            "conclusion": "failure",
        }
        logs = (
            "REQUEST_EXECUTION_IDENTITY request_sha256=" + LETTER_B_REQUEST_SHA256 + "\n"
            "RENDER_PIPELINE_STARTED request_sha256=" + LETTER_B_REQUEST_SHA256 + "\n"
        )
        history = summarize_history(
            [run],
            {str(run["id"]): logs},
            request_sha256=LETTER_B_REQUEST_SHA256,
            request_id="letter-b-lesson-20261204",
            current_run_id="50000000000",
            max_render_failures=2,
            max_runs=10,
            max_new_inference_runs=3,
        )
        self.assertEqual(history["renderFailuresBeforeRun"], 1)
        self.assertEqual(history["renderFailureRunIds"], [str(run["id"])])
        self.assertTrue(history["passed"])

    def request(self) -> dict:
        return json.loads(REQUEST_PATH.read_text(encoding="utf-8"))

    def history(self) -> dict:
        return {
            "requestSha256": LETTER_B_REQUEST_SHA256,
            "passed": True,
            "maxNewInferenceRuns": 3,
            "maxPreInferenceFailures": 8,
            "maxRuns": 10,
            "maxRenderFailures": 2,
            "renderFailuresBeforeRun": 1,
            "newInferenceRunCountBeforeRun": 2,
            "matchedRunCount": 5,
        }

    def test_verified_artifact_contains_twenty_wav_mp3_pairs_and_canonical_label_for_chunk_08(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = LetterBEvidenceFixture(Path(directory))
            report = verify_letter_b_evidence(
                Path(directory),
                artifact_digest=f"sha256:{LETTER_B_SOURCE_ARTIFACT_SHA256}",
                artifact_size_bytes=LETTER_B_ARTIFACT_SIZE_BYTES,
                request=self.request(),
                prior_finalize_runs=0,
                history_report=self.history(),
                approved_script_path=fixture.approved_script,
            )
        self.assertEqual(report["segmentCount"], 20)
        self.assertEqual(report["wavCount"], 20)
        self.assertEqual(report["mp3Count"], 20)
        self.assertEqual(report["speakerLabelsRestoredInRendererMemory"], ["chunk-08"])
        self.assertTrue(report["sourceManifestUnmodified"])
        self.assertFalse(report["newInferenceInvoked"])

    def test_missing_approved_source_label_is_a_hard_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = LetterBEvidenceFixture(Path(directory), missing_source_label=True)
            with self.assertRaisesRegex(EvidenceError, "LB045"):
                verify_letter_b_evidence(
                    Path(directory),
                    artifact_digest=f"sha256:{LETTER_B_SOURCE_ARTIFACT_SHA256}",
                    artifact_size_bytes=LETTER_B_ARTIFACT_SIZE_BYTES,
                    request=self.request(),
                    prior_finalize_runs=0,
                    history_report=self.history(),
                    approved_script_path=fixture.approved_script,
                )

    def test_speaker_identity_mismatch_is_rejected_before_render(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = LetterBEvidenceFixture(Path(directory), wrong_speaker=True)
            with self.assertRaisesRegex(EvidenceError, "LB044"):
                verify_letter_b_evidence(
                    Path(directory),
                    artifact_digest=f"sha256:{LETTER_B_SOURCE_ARTIFACT_SHA256}",
                    artifact_size_bytes=LETTER_B_ARTIFACT_SIZE_BYTES,
                    request=self.request(),
                    prior_finalize_runs=0,
                    history_report=self.history(),
                    approved_script_path=fixture.approved_script,
                )

    def test_approved_source_script_hash_mismatch_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = LetterBEvidenceFixture(Path(directory))
            fixture.approved_script.write_text('{"fixture":"altered"}\\n', encoding="ascii")
            with self.assertRaisesRegex(EvidenceError, "LB035"):
                verify_letter_b_evidence(
                    Path(directory),
                    artifact_digest=f"sha256:{LETTER_B_SOURCE_ARTIFACT_SHA256}",
                    artifact_size_bytes=LETTER_B_ARTIFACT_SIZE_BYTES,
                    request=self.request(),
                    prior_finalize_runs=0,
                    history_report=self.history(),
                    approved_script_path=fixture.approved_script,
                )

    def test_wrong_zip_digest_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = LetterBEvidenceFixture(Path(directory))
            with self.assertRaisesRegex(EvidenceError, "LB020"):
                verify_letter_b_evidence(
                    Path(directory),
                    artifact_digest="sha256:" + "0" * 64,
                    artifact_size_bytes=LETTER_B_ARTIFACT_SIZE_BYTES,
                    request=self.request(),
                    prior_finalize_runs=0,
                    history_report=self.history(),
                    approved_script_path=fixture.approved_script,
                )


class RendererSpeakerMetadataPreflightTests(unittest.TestCase):
    def test_stub_render_is_reached_only_after_missing_label_is_restored_in_memory(self) -> None:
        from scripts import render_character_episode

        class StubRenderReached(Exception):
            pass

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            LetterBEvidenceFixture(root)
            input_dir = root / "episode"
            original = json.loads((input_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertNotIn("speakerArabic", next(
                row for row in original["completedChunks"] if row["chunkId"] == "chunk-08"
            ))

            def stub_render(input_dir, output_dir, manifest, chunks, sources):
                chunk = next(row for row in chunks if row["chunkId"] == "chunk-08")
                self.assertEqual(chunk["speakerArabic"], "Bandoq")
                self.assertEqual(len(sources), 20)
                raise StubRenderReached()

            args = SimpleNamespace(
                input_dir=str(input_dir),
                output_dir=str(root / "render-output"),
                smoke_seconds=None,
                integration_smoke=False,
            )
            with mock.patch.object(
                render_character_episode,
                "make_audio_timeline",
                side_effect=stub_render,
            ):
                with self.assertRaises(StubRenderReached):
                    render_character_episode.render(args)

            persisted = json.loads((input_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertNotIn("speakerArabic", next(
                row for row in persisted["completedChunks"] if row["chunkId"] == "chunk-08"
            ))

    def test_missing_canonical_label_fails_before_render_stub_is_called(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            LetterBEvidenceFixture(root, missing_source_label=True)
            with self.assertRaisesRegex(RuntimeError, "Approved speaker label missing before render"):
                load_sources(root / "episode")


if __name__ == "__main__":
    unittest.main()
