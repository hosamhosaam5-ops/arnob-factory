from __future__ import annotations

import unittest

from scripts.studio.finalize_run_history import summarize_finalize_history


REQUEST_SHA = "e" * 64
SOURCE_RUN = "47043375547"
ARTIFACT = "15689042617"


class FinalizeHistoryTests(unittest.TestCase):
    def test_dry_run_does_not_consume_finalize_counter(self) -> None:
        report = summarize_finalize_history(
            [{"id": "1", "status": "completed"}],
            {"1": "FINALIZE_EVIDENCE_VERIFY_PASS source_run_id=47043375547"},
            request_sha256=REQUEST_SHA,
            source_run_id=SOURCE_RUN,
            artifact_id=ARTIFACT,
            current_run_id="2",
            max_finalize_runs=2,
        )
        self.assertEqual(report["finalizeRunsBeforeRun"], 0)
        self.assertTrue(report["passed"])

    def test_execute_marker_counts_only_matching_request_source_and_artifact(self) -> None:
        marker = (
            f"2026-12-03T10:00:00Z FINALIZE_EXECUTION_IDENTITY "
            f"request_sha256={REQUEST_SHA} source_run_id={SOURCE_RUN} artifact_id={ARTIFACT}"
        )
        report = summarize_finalize_history(
            [{"id": "11", "status": "completed"}],
            {"11": marker},
            request_sha256=REQUEST_SHA,
            source_run_id=SOURCE_RUN,
            artifact_id=ARTIFACT,
            current_run_id="12",
            max_finalize_runs=2,
        )
        self.assertEqual(report["finalizeRunsBeforeRun"], 1)
        self.assertTrue(report["passed"])

    def test_second_prior_execution_hits_two_run_cap(self) -> None:
        marker = (
            f"FINALIZE_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} "
            f"source_run_id={SOURCE_RUN} artifact_id={ARTIFACT}"
        )
        report = summarize_finalize_history(
            [{"id": "11"}, {"id": "12"}],
            {"11": marker, "12": marker},
            request_sha256=REQUEST_SHA,
            source_run_id=SOURCE_RUN,
            artifact_id=ARTIFACT,
            current_run_id="13",
            max_finalize_runs=2,
        )
        self.assertIn("FINALIZE_RUN_LIMIT_REACHED", report["reasonCodes"])
        self.assertFalse(report["passed"])

    def test_other_source_artifact_does_not_consume_counter(self) -> None:
        marker = (
            f"FINALIZE_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} "
            f"source_run_id=47000000000 artifact_id={ARTIFACT}"
        )
        report = summarize_finalize_history(
            [{"id": "11"}],
            {"11": marker},
            request_sha256=REQUEST_SHA,
            source_run_id=SOURCE_RUN,
            artifact_id=ARTIFACT,
            current_run_id="12",
            max_finalize_runs=2,
        )
        self.assertEqual(report["finalizeRunsBeforeRun"], 0)


    def test_active_finalize_run_rejects_concurrent_execution(self) -> None:
        marker = (
            f"FINALIZE_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} "
            f"source_run_id={SOURCE_RUN} artifact_id={ARTIFACT}"
        )
        report = summarize_finalize_history(
            [{"id": "21", "status": "in_progress"}],
            {"21": marker},
            request_sha256=REQUEST_SHA,
            source_run_id=SOURCE_RUN,
            artifact_id=ARTIFACT,
            current_run_id="22",
            max_finalize_runs=2,
        )
        self.assertIn("FINALIZE_ALREADY_RUNNING", report["reasonCodes"])
        self.assertFalse(report["passed"])

if __name__ == "__main__":
    unittest.main()
