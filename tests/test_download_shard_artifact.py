from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.studio.download_shard_artifact import (
    EXPECTED_COMPLETED_IDS,
    EXPECTED_IDS,
    verify_preservation_inventory,
    source_branch_matches,
)


class SourceRunBranchTests(unittest.TestCase):
    def test_accepts_exact_non_retry_execution_branch(self):
        self.assertTrue(source_branch_matches("run/execute/episode-01", "episode-01"))

    def test_accepts_exact_numeric_retry_execution_branch(self):
        self.assertTrue(source_branch_matches("run/execute/retry-1/episode-01", "episode-01"))
        self.assertTrue(source_branch_matches("run/execute/retry-12/episode-01", "episode-01"))

    def test_rejects_unrecognized_nested_execution_branch(self):
        self.assertFalse(source_branch_matches("run/execute/arbitrary/episode-01", "episode-01"))
        self.assertFalse(source_branch_matches("run/execute/retry-1/extra/episode-01", "episode-01"))

    def test_rejects_wrong_request_identity(self):
        self.assertFalse(source_branch_matches("run/execute/retry-1/other", "episode-01"))

    def test_rejects_invalid_retry_number_and_prefix_suffix(self):
        for branch in (
            "run/execute/retry-0/episode-01",
            "run/execute/retry-x/episode-01",
            "xrun/execute/episode-01",
            "run/execute/episode-01-extra",
        ):
            with self.subTest(branch=branch):
                self.assertFalse(source_branch_matches(branch, "episode-01"))


class PreservedShardInventoryTests(unittest.TestCase):
    def fixture(self, root: Path) -> None:
        records = []
        for shard in EXPECTED_IDS:
            folder = root / shard
            folder.mkdir(parents=True)
            payload = json.dumps(
                {"status": "failed" if shard == "shard-02" else "complete",
                 "selectedChunkIds": EXPECTED_IDS[shard]},
                sort_keys=True,
            ).encode("ascii")
            manifest = folder / "manifest.json"
            manifest.write_bytes(payload)
            records.append({
                "path": f"{shard}/manifest.json",
                "sizeBytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            })
        preservation = {
            "schemaVersion": 1,
            "sourceRunId": 47314717547,
            "requestId": "letter-b-lesson-20261204",
            "sourceArtifactNames": [
                f"episode-shard-{name}-47314717547" for name in EXPECTED_IDS
            ],
            "expectedChunkIdsByShard": EXPECTED_IDS,
            "completedChunkIds": EXPECTED_COMPLETED_IDS,
            "archiveSha256AndSizesVerifiedByDownloader": True,
            "mediaSha256AndSizesVerified": True,
            "referencesFileAndPcmFingerprintsVerified": True,
            "weightsAndReferenceFingerprintsConsistentAcrossShards": True,
            "fileCount": len(records),
            "files": records,
        }
        (root / "PRESERVATION.json").write_text(
            json.dumps(preservation, sort_keys=True), encoding="ascii"
        )

    def test_exact_source_manifest_and_every_file_fingerprint_are_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            result = verify_preservation_inventory(
                root, "47314717547", "letter-b-lesson-20261204", "shard-02"
            )
            self.assertEqual(result, root / "shard-02")

    def test_modified_preserved_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            (root / "shard-01" / "manifest.json").write_text("changed", encoding="ascii")
            with self.assertRaisesRegex(ValueError, "PRESERVATION_FILE_FINGERPRINT_REJECT"):
                verify_preservation_inventory(
                    root, "47314717547", "letter-b-lesson-20261204", "shard-01"
                )

    def test_unexpected_completed_chunk_set_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            path = root / "PRESERVATION.json"
            data = json.loads(path.read_text(encoding="ascii"))
            data["completedChunkIds"].append("chunk-08")
            path.write_text(json.dumps(data), encoding="ascii")
            with self.assertRaisesRegex(ValueError, "PRESERVATION_COMPLETED_CHUNK_SET_REJECT"):
                verify_preservation_inventory(
                    root, "47314717547", "letter-b-lesson-20261204", "shard-01"
                )

    def test_inventory_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            path = root / "PRESERVATION.json"
            data = json.loads(path.read_text(encoding="ascii"))
            data["files"][0]["path"] = "../escape"
            path.write_text(json.dumps(data), encoding="ascii")
            with self.assertRaisesRegex(ValueError, "PRESERVATION_FILE_ROW_REJECT"):
                verify_preservation_inventory(
                    root, "47314717547", "letter-b-lesson-20261204", "shard-01"
                )


if __name__ == "__main__":
    unittest.main()
