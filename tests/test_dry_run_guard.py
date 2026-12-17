from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from studio import dry_run_guard, episode_policy  # noqa: E402


INCIDENT_SHA = "3f81e7cc7cc5948e7555179cddaa228d826d9c10"
REQUEST_SHA = "fc11a710a6d9af89fb4fb5e838da44ad0e7810fbe28b304d21064c1576c08189"
INCIDENT_BRANCH = "preflight/dry-run/b-mini"


def run_record(
    run_id: int,
    *,
    sha: str = INCIDENT_SHA,
    branch: str = INCIDENT_BRANCH,
    event: str = "push",
    status: str = "completed",
    conclusion: str = "success",
    created_at: str = "2026-12-02T15:00:00Z",
) -> dict:
    return {
        "id": run_id,
        "head_sha": sha,
        "head_branch": branch,
        "event": event,
        "status": status,
        "conclusion": conclusion,
        "created_at": created_at,
    }


def passing_proof() -> dict:
    return {
        "status": "pass",
        "passed": True,
        "requestSha256": REQUEST_SHA,
        "commitSha": INCIDENT_SHA,
        "inferenceStarted": False,
        "modelInferenceInvoked": False,
        "rendererInvoked": False,
        "spendUsd": 0,
        "externalUpload": False,
    }


class DryRunGuardTests(unittest.TestCase):
    def test_regression_run_46926173227_is_found_after_head_sha_query(self) -> None:
        # The API's branch= filter omitted this successful run. The caller now
        # fetches by head_sha and applies the exact branch filter locally.
        pages = [
            {"workflow_runs": [run_record(46926173227)]},
            {"workflow_runs": [
                run_record(46926173228, branch="preflight/dry-run/other"),
                run_record(46926173229, sha="0" * 40),
            ]},
        ]
        selected = dry_run_guard.select_prior_dry_run(
            pages, commit_sha=INCIDENT_SHA, branch=INCIDENT_BRANCH
        )
        self.assertIsNotNone(selected)
        self.assertEqual(selected["id"], 46926173227)

    def test_only_completed_successful_push_on_exact_branch_is_selected(self) -> None:
        payload = [
            run_record(1, conclusion="failure"),
            run_record(2, event="workflow_dispatch"),
            run_record(3, status="in_progress", conclusion=""),
            run_record(4, branch="preflight/dry-run/short-template-9x16"),
        ]
        self.assertIsNone(dry_run_guard.select_prior_dry_run(
            payload, commit_sha=INCIDENT_SHA, branch=INCIDENT_BRANCH
        ))

    def test_latest_matching_run_is_selected_deterministically(self) -> None:
        payload = [
            run_record(10, created_at="2026-12-02T14:00:00Z"),
            run_record(11, created_at="2026-12-02T15:00:00Z"),
        ]
        selected = dry_run_guard.select_prior_dry_run(
            payload, commit_sha=INCIDENT_SHA, branch=INCIDENT_BRANCH
        )
        self.assertEqual(selected["id"], 11)

    def test_retry_dry_run_branch_for_same_request_is_selected(self) -> None:
        payload = [run_record(20, branch="preflight/dry-run/r2/b-mini")]
        selected = dry_run_guard.select_prior_dry_run(
            payload, commit_sha=INCIDENT_SHA, branch=INCIDENT_BRANCH
        )
        self.assertEqual(selected["id"], 20)

    def test_workflow_queries_by_head_sha_then_filters_locally(self) -> None:
        workflow = (ROOT / ".github/workflows/run-episode.yml").read_text(encoding="utf-8")
        self.assertIn("--paginate --slurp", workflow)
        self.assertIn("episode-dry-run.yml/runs?head_sha=$GITHUB_SHA&per_page=100", workflow)
        self.assertIn("dry_run_guard.py --runs-json", workflow)
        self.assertNotIn("episode-dry-run.yml/runs?branch=$DRY_BRANCH", workflow)

    def test_incident_proof_passes_when_all_required_evidence_is_present(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dry-run-report.json"
            path.write_text(json.dumps(passing_proof()), encoding="ascii")
            reasons = episode_policy.validate_dry_run_proof(
                path, request_sha256=REQUEST_SHA, commit_sha=INCIDENT_SHA
            )
        self.assertEqual(reasons, [])

    def test_proof_rejects_different_commit_sha(self) -> None:
        proof = passing_proof()
        proof["commitSha"] = "0" * 40
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "proof.json"
            path.write_text(json.dumps(proof), encoding="ascii")
            reasons = episode_policy.validate_dry_run_proof(
                path, request_sha256=REQUEST_SHA, commit_sha=INCIDENT_SHA
            )
        self.assertIn("DRY_RUN_COMMIT_SHA_MISMATCH", reasons)

    def test_proof_rejects_different_request_fingerprint(self) -> None:
        proof = passing_proof()
        proof["requestSha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "proof.json"
            path.write_text(json.dumps(proof), encoding="ascii")
            reasons = episode_policy.validate_dry_run_proof(
                path, request_sha256=REQUEST_SHA, commit_sha=INCIDENT_SHA
            )
        self.assertIn("DRY_RUN_REQUEST_HASH_MISMATCH", reasons)

    def test_proof_rejects_inference_started(self) -> None:
        proof = passing_proof()
        proof["inferenceStarted"] = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "proof.json"
            path.write_text(json.dumps(proof), encoding="ascii")
            reasons = episode_policy.validate_dry_run_proof(
                path, request_sha256=REQUEST_SHA, commit_sha=INCIDENT_SHA
            )
        self.assertIn("DRY_RUN_INFERENCE_STARTED", reasons)


if __name__ == "__main__":
    unittest.main()
