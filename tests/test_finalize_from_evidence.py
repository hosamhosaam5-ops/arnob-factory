from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.studio.finalize_from_evidence import (
    EvidenceError,
    safe_extract,
    verify_source_log,
    write_seal_evidence,
)


class FinalizeEvidenceTests(unittest.TestCase):
    def test_source_log_requires_both_qa_passes_and_package_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "source.log"
            path.write_text(
                "AUDIO_VIDEO_QA_PASS request_sha256=" + "a" * 64 + "\n"
                "FRAME_VISUAL_QA_PASS frames=1519\n"
                "PUBLISH_PACKAGE_FAIL code=P900\n",
                encoding="ascii",
            )
            verify_source_log(path, "a" * 64)

    def test_source_log_rejects_arabic_codepoints(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "source.log"
            path.write_text("AUDIO_VIDEO_QA_PASS حرف\n", encoding="utf-8")
            with self.assertRaisesRegex(EvidenceError, "F111"):
                verify_source_log(path, "a" * 64)

    def test_zip_extraction_rejects_parent_path(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive_path = root / "malicious.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("../outside.txt", "bad")
            with zipfile.ZipFile(archive_path, "r") as archive:
                with self.assertRaisesRegex(EvidenceError, "F104"):
                    safe_extract(archive, root / "extract")

    def test_seal_records_package_without_owner_approval(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = {
                "status": "ready-for-owner-review",
                "approved_by_owner": False,
                "externalUpload": False,
                "video": {"sha256": "a" * 64},
                "audioMix": {"sha256": "b" * 64},
            }
            verification = {
                "verified": True,
                "mode": "finalize_from_evidence",
                "dryRun": True,
                "sourceRunId": 47043375547,
                "sourceArtifactId": 15689042617,
                "sourceArtifactSha256": "c" * 64,
                "videoSha256": "a" * 64,
                "audioMixMp3Sha256": "b" * 64,
                "audioVideoQaPassed": True,
                "frameVisualQaPassedFromReport": True,
                "inferenceThisRun": False,
                "renderReused": True,
                "originalRunEvidenceModified": False,
            }
            package_path = root / "package.json"
            output_path = root / "finalize-evidence.json"
            package_path.write_text(json.dumps(package), encoding="utf-8")
            result = write_seal_evidence(
                verification, package_path, output_path,
                finalizer_run_id=47050000000,
                finalize_runs_before=0,
                max_finalize_runs=2,
            )
            self.assertEqual(result["finalizeRunCountAfter"], 1)
            self.assertIs(result["approved_by_owner"], False)
            self.assertIs(result["externalUpload"], False)
            self.assertTrue(result["publishPackageCreated"])
            self.assertEqual(json.loads(output_path.read_text())["state"], "ready-for-owner-review-awaiting-owner")


if __name__ == "__main__":
    unittest.main()
