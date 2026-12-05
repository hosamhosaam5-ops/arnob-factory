from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
CONTRACT_PATH = ROOT / "studio" / "calibration" / "artifact-retention-contract.json"
RETIRED_ARTIFACT_IDS = ("15253057317", "15257366397")
MINIMUM_RETENTION_DAYS = 30
DOLLAR = chr(36)


def upload_step_retention(content: str, marker: str) -> int:
    start = content.find(marker)
    if start < 0:
        raise AssertionError(f"ARTIFACT_UPLOAD_STEP_MISSING:{marker}")
    retention = re.search(r"(?m)^\s*retention-days:\s*([0-9]+)\s*$", content[start:])
    if retention is None:
        raise AssertionError(f"ARTIFACT_RETENTION_MISSING:{marker}")
    return int(retention.group(1))


class PermanentArtifactRetentionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))

    def test_permanent_workflows_do_not_reference_retired_external_artifacts(self):
        for path in sorted((*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml"))):
            content = path.read_text(encoding="utf-8")
            permanent = bool(re.search(r"(?m)^  (?:push|pull_request):\s*$", content))
            if not permanent:
                continue
            with self.subTest(workflow=path.name):
                for artifact_id in RETIRED_ARTIFACT_IDS:
                    self.assertNotIn(artifact_id, content)

    def test_external_source_contract_has_minimum_retention(self):
        minimum = self.contract["minimumExternalArtifactRetentionDays"]
        self.assertGreaterEqual(minimum, MINIMUM_RETENTION_DAYS)
        by_source = {
            str(item.get("sourceRunId")): item
            for item in self.contract.get("externalSources", [])
        }
        for run_id in ("46860759664", "47314717547"):
            with self.subTest(source_run_id=run_id):
                self.assertIn(run_id, by_source)
                self.assertGreaterEqual(by_source[run_id]["artifactRetentionDays"], minimum)
        preserved = by_source["47314717547"]
        self.assertEqual(preserved["artifactName"], "b-lesson-shards-preserved")
        self.assertEqual(preserved["artifactId"], 15941970200)
        self.assertEqual(preserved["artifactRetentionDays"], 90)
        self.assertEqual(preserved["preservationRunId"], "47541386807")

    def test_cross_run_downloads_are_backed_by_a_retention_contract(self):
        by_source = {
            str(item.get("sourceRunId")): item
            for item in self.contract.get("externalSources", [])
        }
        for path in sorted((*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml"))):
            content = path.read_text(encoding="utf-8")
            permanent = bool(re.search(r"(?m)^  (?:push|pull_request):\s*$", content))
            if not permanent:
                continue
            if "download_shard_artifact.py" in content:
                self.assertIn("47314717547", by_source)
                self.assertIn("46860759664", by_source)
                self.assertGreaterEqual(by_source["47314717547"]["artifactRetentionDays"], 30)
                self.assertGreaterEqual(by_source["46860759664"]["artifactRetentionDays"], 30)
            if "gh run download" in content:
                dry_run = next(
                    row for row in self.contract["externalSources"]
                    if row.get("source") == "episode-dry-run.yml"
                )
                self.assertGreaterEqual(dry_run["artifactRetentionDays"], 30)

    def test_unified_release_checks_do_not_use_cross_run_actions_artifacts(self):
        for name in ("unified-episode-validation.yml", "unified-episode-pipeline.yml"):
            content = (WORKFLOWS / name).read_text(encoding="utf-8")
            with self.subTest(workflow=name):
                self.assertIn("verify_alif_release.py", content)
                self.assertNotIn("actions/download-artifact@", content)
                self.assertNotIn("run-id:", content)
                self.assertNotIn("15253057317", content)
                self.assertNotIn("15257366397", content)

    def test_required_verification_artifacts_have_at_least_thirty_days(self):
        required = {
            "unified-episode-validation.yml": (
                "name: unified-episode-pr-preflight-" + DOLLAR + "{{ github.event.pull_request.number }}",
            ),
            "unified-episode-pipeline.yml": (
                "name: unified-episode-" + DOLLAR + "{{ inputs.episode_name }}-" + DOLLAR + "{{ github.run_id }}",
            ),
            "audio-reference-mix.yml": (
                "name: arnob-audio-reference-" + DOLLAR + "{{ github.event.pull_request.number }}-" + DOLLAR + "{{ github.run_id }}",
            ),
            "run-episode.yml": (
                "name: episode-resume-check-" + DOLLAR + "{{ github.run_id }}",
                "name: episode-dry-run-" + DOLLAR + "{{ github.run_id }}",
                "name: episode-run-evidence-" + DOLLAR + "{{ github.run_id }}",
                "name: episode-shard-" + DOLLAR + "{{ matrix.shard }}-" + DOLLAR + "{{ github.run_id }}",
            ),
        }
        for workflow_name, markers in required.items():
            content = (WORKFLOWS / workflow_name).read_text(encoding="utf-8")
            for marker in markers:
                with self.subTest(workflow=workflow_name, artifact=marker):
                    self.assertGreaterEqual(
                        upload_step_retention(content, marker), MINIMUM_RETENTION_DAYS
                    )


if __name__ == "__main__":
    unittest.main()
