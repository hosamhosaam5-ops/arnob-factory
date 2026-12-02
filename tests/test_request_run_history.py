from __future__ import annotations

import inspect
import unittest

from scripts.studio.request_run_history import HistoryError, summarize_history

REQUEST_SHA = "a" * 64
OTHER_SHA = "b" * 64
REQUEST_ID = "b-mini-request-01"


def logs(digest: str, *, inference: bool = False, concurrency: bool = False) -> str:
    rows = [f"REQUEST_EXECUTION_IDENTITY request_sha256={digest} request_id={REQUEST_ID}"]
    if inference:
        rows.append(f"INFERENCE_STARTED request_sha256={digest} shard=shard-01")
    if concurrency:
        rows.append(f"REQUEST_CONCURRENCY_REJECT request_sha256={digest}")
    return "\n".join(rows)


class RequestRunHistoryTests(unittest.TestCase):
    def record(
        self,
        run_id: str,
        *,
        status: str = "completed",
        conclusion: str = "failure",
        branch: str = "run/execute/b-mini-request-01",
    ) -> dict:
        return {
            "id": run_id,
            "status": status,
            "conclusion": conclusion,
            "head_branch": branch,
        }

    def test_only_matching_request_hash_counts_failed_pre_inference_runs(self):
        result = summarize_history(
            [self.record("1"), self.record("2")],
            {"1": logs(REQUEST_SHA), "2": logs(OTHER_SHA)},
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="3",
            max_pre_inference_failures=2,
            single_inference_only=True,
        )
        self.assertEqual(result["preInferenceFailuresBeforeRun"], 1)
        self.assertEqual(result["matchedRunCount"], 1)
        self.assertTrue(result["passed"])

    def test_third_failed_pre_inference_attempt_is_rejected(self):
        records = [self.record(str(i)) for i in (1, 2, 3)]
        logs_by_run = {str(i): logs(REQUEST_SHA) for i in (1, 2, 3)}
        result = summarize_history(
            records,
            logs_by_run,
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="4",
            max_pre_inference_failures=2,
            single_inference_only=True,
        )
        self.assertEqual(result["preInferenceFailuresBeforeRun"], 3)
        self.assertIn("PRE_INFERENCE_FAILURE_LIMIT_REACHED", result["reasonCodes"])

    def test_any_prior_inference_start_blocks_another_run(self):
        result = summarize_history(
            [self.record("9")],
            {"9": logs(REQUEST_SHA, inference=True)},
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="10",
            max_pre_inference_failures=2,
            single_inference_only=True,
        )
        self.assertTrue(result["priorInferenceStarted"])
        self.assertIn("PRIOR_INFERENCE_ALREADY_STARTED", result["reasonCodes"])

    def test_simultaneous_run_for_same_request_is_rejected(self):
        result = summarize_history(
            [self.record("11", status="in_progress", conclusion="")],
            {},
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="12",
            max_pre_inference_failures=2,
        )
        self.assertIn("CONCURRENT_REQUEST_RUN", result["reasonCodes"])

    def test_second_simultaneous_run_sees_first_concurrency_rejection(self):
        result = summarize_history(
            [self.record("13")],
            {"13": logs(REQUEST_SHA, concurrency=True)},
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="14",
            max_pre_inference_failures=2,
            single_inference_only=True,
        )
        self.assertNotIn("CONCURRENT_REQUEST_RUN", result["reasonCodes"])
        self.assertEqual(result["preInferenceFailuresBeforeRun"], 1)
        self.assertEqual(result["matchedRunCount"], 1)

    def test_same_request_branch_without_identity_marker_fails_closed(self):
        with self.assertRaisesRegex(HistoryError, "REQUEST_IDENTITY_MISSING"):
            summarize_history(
                [self.record("15")],
                {"15": "checkout failed before request identity was logged"},
                request_sha256=REQUEST_SHA,
                request_id=REQUEST_ID,
                current_run_id="16",
                max_pre_inference_failures=2,
            )

    def test_history_guard_does_not_use_run_number(self):
        from scripts.studio import request_run_history

        self.assertNotIn("run_number", inspect.getsource(request_run_history))


if __name__ == "__main__":
    unittest.main()
