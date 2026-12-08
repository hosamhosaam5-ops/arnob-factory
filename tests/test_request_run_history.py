from __future__ import annotations

import inspect
import unittest
from pathlib import Path

from scripts.studio.request_run_history import HistoryError, summarize_history

REQUEST_SHA = "a" * 64
OTHER_SHA = "b" * 64
REQUEST_ID = "b-mini-request-01"


def logs(digest: str, *, inference: bool = False, concurrency: bool = False) -> str:
    rows = [f"REQUEST_EXECUTION_IDENTITY request_sha256={digest} request_id={REQUEST_ID}"]
    if inference:
        rows.append(f"INFERENCE_STARTED request_sha256={digest} shard=shard-01")
        rows.append("COMPLETED_CHUNKS=1/1")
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

    def test_echoed_inference_command_does_not_count_as_runtime_start(self):
        echoed = (
            f"REQUEST_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} request_id={REQUEST_ID}\n"
            f'echo "INFERENCE_STARTED request_sha256={REQUEST_SHA} shard=$SHARD"\n'
            "line 8: SHARD: unbound variable"
        )
        result = summarize_history(
            [self.record("17")],
            {"17": echoed},
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="18",
            max_pre_inference_failures=2,
            single_inference_only=True,
        )
        self.assertFalse(result["priorInferenceStarted"])
        self.assertEqual(result["preInferenceFailuresBeforeRun"], 1)
        self.assertTrue(result["passed"])

    def test_runtime_inference_marker_is_detected_in_actions_log_formats(self):
        logs_value = (
            f"shards\tGenerate\tREQUEST_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} "
            f"request_id={REQUEST_ID}\n"
            f"shards\tGenerate\t2026-12-02T10:27:46.0478685Z "
            f"INFERENCE_STARTED request_sha256={REQUEST_SHA} shard=shard-01\n"
            "COMPLETED_CHUNKS=1/1"
        )
        result = summarize_history(
            [self.record("18")],
            {"18": logs_value},
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="19",
            max_pre_inference_failures=2,
            single_inference_only=True,
        )
        self.assertTrue(result["priorInferenceStarted"])
        self.assertIn("PRIOR_INFERENCE_ALREADY_STARTED", result["reasonCodes"])

    def test_authorized_resume_allows_one_pre_inference_shell_failure_and_exact_render_source(self):
        run17 = (
            f"REQUEST_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} request_id={REQUEST_ID}\n"
            f'echo "INFERENCE_STARTED request_sha256={REQUEST_SHA} shard=$SHARD"\n'
            "line 8: SHARD: unbound variable"
        )
        run18 = (
            f"REQUEST_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} request_id={REQUEST_ID}\n"
            f"2026-12-02T10:27:46.0478685Z INFERENCE_STARTED request_sha256={REQUEST_SHA} "
            "request_id=b-mini-request-01 shard=shard-01\n"
            "COMPLETED_CHUNKS=1/24\n"
            "2026-12-02T10:51:08.1805563Z SHARD_MERGE_PASS episode=letter-b-mini-20261130 "
            "segments=24 shards=3 wav=24 mp3=24 sha256_verified=48 sizes_verified=48"
        )
        result = summarize_history(
            [self.record("17"), self.record("18")],
            {"17": run17, "18": run18},
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="20",
            max_pre_inference_failures=2,
            single_inference_only=True,
            reuse_shard_artifacts_from_run="18",
            max_render_failures=1,
        )
        self.assertEqual(result["preInferenceFailuresBeforeRun"], 1)
        self.assertEqual(result["priorInferenceRunIds"], ["18"])
        self.assertEqual(result["renderFailureRunIds"], ["18"])
        self.assertEqual(result["reasonCodes"], [])
        self.assertTrue(result["passed"])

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

    def test_authorized_resume_source_counts_as_zero_new_inference_runs(self):
        source_logs = (
            f"REQUEST_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} request_id={REQUEST_ID}\n"
            f"INFERENCE_STARTED request_sha256={REQUEST_SHA} shard=shard-01\n"
            "COMPLETED_CHUNKS=24/24\n"
            "SHARD_MERGE_PASS episode=letter-b-mini-20261130 segments=24"
        )
        result = summarize_history(
            [self.record("46860759664")],
            {"46860759664": source_logs},
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="70000000000",
            max_pre_inference_failures=5,
            single_inference_only=True,
            reuse_shard_artifacts_from_run="46860759664",
            max_render_failures=1,
            max_runs=7,
            max_new_inference_runs=0,
        )
        self.assertEqual(result["newInferenceRunCountBeforeRun"], 0)
        self.assertEqual(result["reasonCodes"], [])

    def test_any_unapproved_inference_run_exceeds_zero_cap(self):
        result = summarize_history(
            [self.record("21")],
            {"21": logs(REQUEST_SHA, inference=True)},
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="22",
            max_pre_inference_failures=5,
            single_inference_only=True,
            max_runs=7,
            max_new_inference_runs=0,
        )
        self.assertEqual(result["newInferenceRunCountBeforeRun"], 1)
        self.assertIn("NEW_INFERENCE_RUN_LIMIT_REACHED", result["reasonCodes"])

    def test_eighth_request_run_is_rejected_by_seven_run_cap(self):
        records = [self.record(str(i), conclusion="success") for i in range(1, 8)]
        history = {str(i): logs(REQUEST_SHA) for i in range(1, 8)}
        result = summarize_history(
            records,
            history,
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="8",
            max_pre_inference_failures=5,
            max_runs=7,
            max_new_inference_runs=0,
        )
        self.assertEqual(result["matchedRunCount"], 7)
        self.assertIn("REQUEST_RUN_LIMIT_REACHED", result["reasonCodes"])

    def test_second_render_failure_is_rejected_by_one_failure_cap(self):
        records = [self.record(str(i)) for i in (31, 32)]
        history = {
            str(i): (
                f"REQUEST_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} request_id={REQUEST_ID}\n"
                f"RENDER_PIPELINE_STARTED request_sha256={REQUEST_SHA} run={i}"
            )
            for i in (31, 32)
        }
        result = summarize_history(
            records,
            history,
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="33",
            max_pre_inference_failures=5,
            max_render_failures=1,
            max_runs=7,
            max_new_inference_runs=0,
        )
        self.assertEqual(result["renderFailuresBeforeRun"], 2)
        self.assertIn("RENDER_FAILURE_LIMIT_REACHED", result["reasonCodes"])


    def test_partial_resume_does_not_consume_source_inference_without_explicit_flag(self):
        source_id = "47314717547"
        source_logs = (
            f"REQUEST_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} request_id=letter-b-lesson-20261204\n"
            f"INFERENCE_STARTED request_sha256={REQUEST_SHA} request_id=letter-b-lesson-20261204 shard=shard-02\n"
            "COMPLETED_CHUNKS=13/20\n"
            "Process completed with exit code 1\n"
        )
        result = summarize_history(
            [self.record(source_id, branch="run/execute/resume-01/letter-b-lesson-20261204")],
            {source_id: source_logs},
            request_sha256=REQUEST_SHA,
            request_id="letter-b-lesson-20261204",
            current_run_id="47399999999",
            max_pre_inference_failures=3,
            reuse_shard_artifacts_from_run=source_id,
            max_runs=6,
            max_new_inference_runs=2,
        )
        self.assertEqual(result["newInferenceRunCountBeforeRun"], 0)


    def test_partial_resume_counts_the_authorized_source_as_one_consumed_inference(self):
        source_id = "47314717547"
        request_id = "letter-b-lesson-20261204"
        source_logs = (
            f"REQUEST_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} request_id={request_id}\n"
            f"INFERENCE_STARTED request_sha256={REQUEST_SHA} request_id={request_id} shard=shard-02\n"
            "COMPLETED_CHUNKS=13/20\n"
            "Process completed with exit code 1\n"
        )
        result = summarize_history(
            [self.record(source_id, branch="run/execute/resume-01/letter-b-lesson-20261204")],
            {source_id: source_logs},
            request_sha256=REQUEST_SHA,
            request_id=request_id,
            current_run_id="47399999999",
            max_pre_inference_failures=3,
            reuse_shard_artifacts_from_run=source_id,
            max_render_failures=1,
            max_runs=6,
            max_new_inference_runs=2,
            count_resume_source_as_inference=True,
        )
        self.assertTrue(result["priorInferenceStarted"])
        self.assertEqual(result["preInferenceFailuresBeforeRun"], 0)
        self.assertEqual(result["newInferenceRunCountBeforeRun"], 1)
        self.assertEqual(result["newInferenceRunIds"], [source_id])
        self.assertEqual(result["reasonCodes"], [])

    def test_history_guard_does_not_use_run_number(self):
        from scripts.studio import request_run_history

        self.assertNotIn("run_number", inspect.getsource(request_run_history))



    def test_prior_request_hash_alias_preserves_execution_history_counters(self) -> None:
        old_sha = "f" * 64
        new_sha = "e" * 64
        source_id = "46860759664"
        render_id = "47043375547"
        runs = [
            self.record(source_id),
            self.record(render_id),
        ]
        run_logs = {
            source_id: (
                f"REQUEST_EXECUTION_IDENTITY request_sha256={old_sha} request_id={REQUEST_ID}\n"
                f"INFERENCE_STARTED request_sha256={old_sha} shard=shard-01\n"
                "COMPLETED_CHUNKS=1/24\n"
                "Merge shards and render episode\n"
                "Process completed with exit code 1\n"
            ),
            render_id: (
                f"REQUEST_EXECUTION_IDENTITY request_sha256={old_sha} request_id={REQUEST_ID}\n"
                f"RENDER_PIPELINE_STARTED request_sha256={old_sha} reuse_shard_artifacts_from_run={source_id}\n"
                "SHARD_MERGE_PASS episode=letter-b-mini-20261130\n"
                "AUDIO_VIDEO_QA_PASS segments=24 frames=1519\n"
                "FRAME_VISUAL_QA_PASS frames=1519\n"
                "PUBLISH_PACKAGE_FAIL code=P900\n"
                "Process completed with exit code 2\n"
            ),
        }
        result = summarize_history(
            runs,
            run_logs,
            request_sha256=new_sha,
            prior_request_sha256s=[old_sha],
            request_id=REQUEST_ID,
            current_run_id="47049999999",
            max_pre_inference_failures=5,
            single_inference_only=True,
            reuse_shard_artifacts_from_run=source_id,
            max_render_failures=1,
            max_runs=7,
            max_new_inference_runs=0,
        )
        self.assertEqual(result["matchedRunCount"], 2)
        self.assertEqual(result["renderFailuresBeforeRun"], 1)
        self.assertEqual(result["publishFailuresBeforeRun"], 1)
        self.assertEqual(result["publishFailureRunIds"], [render_id])
        self.assertEqual(result["renderFailureRunIds"], [source_id])
        self.assertEqual(result["priorInferenceRunIds"], [source_id])
        self.assertEqual(result["newInferenceRunCountBeforeRun"], 0)
        self.assertNotIn("RENDER_FAILURE_LIMIT_REACHED", result["reasonCodes"])
        self.assertIn("RESUME_EXECUTION_ALREADY_ATTEMPTED", result["reasonCodes"])


    def test_dry_run_workflow_uses_live_authorized_history_counters(self):
        workflow = (
            Path(__file__).resolve().parents[1]
            / ".github"
            / "workflows"
            / "episode-dry-run.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("python scripts/studio/request_run_history.py", workflow)
        self.assertIn("--count-resume-source-as-inference", workflow)
        self.assertIn("--prior-inference-started", workflow)
        self.assertIn('--new-inference-runs "$NEW_INFERENCE_RUNS"', workflow)
        self.assertNotIn("--pre-inference-failures 0", workflow)
        self.assertNotIn("--request-run-count 0", workflow)


    def test_run_47574955143_reference_setup_failure_is_pre_inference(self):
        from pathlib import Path

        run_id = "47574955143"
        request_id = "letter-b-lesson-20261204"
        fixture = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "workflow-run-47574955143.log"
        )
        source_logs = fixture.read_text(encoding="ascii")
        result = summarize_history(
            [self.record(run_id, branch="run/execute/letter-b-lesson-20261204")],
            {run_id: source_logs},
            request_sha256="27c5c4525e1dd859ba16155dfd54ed5dcc50cc10516605783f80d883a8aad9c8",
            request_id=request_id,
            current_run_id="47580000000",
            max_pre_inference_failures=8,
            max_runs=10,
            max_new_inference_runs=3,
            max_render_failures=1,
        )
        self.assertEqual(result["preInferenceFailuresBeforeRun"], 1)
        self.assertFalse(result["priorInferenceStarted"])
        self.assertEqual(result["newInferenceRunCountBeforeRun"], 0)
        self.assertEqual(result["completedChunkCounts"][run_id], 0)
        self.assertEqual(result["reasonCodes"], [])

    def test_source_run_473147_actual_checkpoints_count_one_inference(self):
        import json
        from pathlib import Path

        fixture_path = (
            Path(__file__).resolve().parent
            / "fixtures"
            / "letter-b-source-run-47314717547.json"
        )
        fixture = json.loads(fixture_path.read_text(encoding="ascii"))
        run = fixture["run"]
        run_id = str(run["id"])
        request_id = "letter-b-lesson-20261204"
        old_request_sha = "5e826847862a54c3cfd723acfeccae651b88f5c9f7eed110aed0605257947508"
        result = summarize_history(
            [run],
            {run_id: fixture["logs"]},
            request_sha256=REQUEST_SHA,
            request_id=request_id,
            current_run_id="47580000000",
            max_pre_inference_failures=8,
            max_runs=10,
            max_new_inference_runs=3,
            max_render_failures=1,
            reuse_shard_artifacts_from_run=run_id,
            count_resume_source_as_inference=True,
            prior_request_sha256s=[old_request_sha],
        )
        self.assertTrue(result["priorInferenceStarted"])
        self.assertEqual(result["completedChunkCounts"][run_id], 13)
        self.assertEqual(result["newInferenceRunCountBeforeRun"], 1)
        self.assertEqual(result["newInferenceRunIds"], [run_id])
        self.assertEqual(
            set(fixture["completedChunkEvidence"]["chunkIds"]),
            {
                "chunk-01", "chunk-02", "chunk-03", "chunk-04", "chunk-05", "chunk-06",
                "chunk-07", "chunk-15", "chunk-16", "chunk-17", "chunk-18", "chunk-19", "chunk-20",
            },
        )

    def test_new_authorization_window_rejects_each_overrun(self):
        pre_runs = [self.record(str(i)) for i in range(1, 10)]
        pre_logs = {str(i): logs(REQUEST_SHA) for i in range(1, 10)}
        pre = summarize_history(
            pre_runs, pre_logs, request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID, current_run_id="10",
            max_pre_inference_failures=8, max_runs=10,
            max_new_inference_runs=3, max_render_failures=1,
        )
        self.assertIn("PRE_INFERENCE_FAILURE_LIMIT_REACHED", pre["reasonCodes"])

        run_rows = [self.record(str(i), conclusion="success") for i in range(1, 11)]
        run_logs = {str(i): logs(REQUEST_SHA) for i in range(1, 11)}
        run_cap = summarize_history(
            run_rows, run_logs, request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID, current_run_id="11",
            max_pre_inference_failures=8, max_runs=10,
            max_new_inference_runs=3, max_render_failures=1,
        )
        self.assertIn("REQUEST_RUN_LIMIT_REACHED", run_cap["reasonCodes"])

        inference_rows = [self.record(str(i)) for i in range(1, 5)]
        inference_logs = {str(i): logs(REQUEST_SHA, inference=True) for i in range(1, 5)}
        inference_cap = summarize_history(
            inference_rows, inference_logs, request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID, current_run_id="5",
            max_pre_inference_failures=8, max_runs=10,
            max_new_inference_runs=3, max_render_failures=1,
        )
        self.assertIn("NEW_INFERENCE_RUN_LIMIT_REACHED", inference_cap["reasonCodes"])

    def test_letter_b_authorization_window_changes_do_not_change_request_digest(self):
        import json
        from pathlib import Path
        from scripts.studio.episode_policy import request_digest

        request_path = (
            Path(__file__).resolve().parents[1]
            / "episode-requests"
            / "letter-b-lesson-20261204.json"
        )
        request = json.loads(request_path.read_text(encoding="utf-8"))
        authorization = request["run_authorization"]
        self.assertEqual(authorization["requestSha256"], "27c5c4525e1dd859ba16155dfd54ed5dcc50cc10516605783f80d883a8aad9c8")
        self.assertEqual(authorization["maxPreInferenceFailures"], 8)
        self.assertEqual(authorization["maxRuns"], 10)
        self.assertEqual(authorization["maxNewInferenceRuns"], 3)
        self.assertEqual(authorization["maxRenderFailures"], 2)
        self.assertEqual(authorization["maxFinalizeRuns"], 3)
        self.assertEqual(request_digest(request_path), authorization["requestSha256"])


    def test_merge_marker_without_completed_chunk_does_not_consume_inference(self):
        run_id = "46870000002"
        source_logs = (
            f"REQUEST_EXECUTION_IDENTITY request_sha256={REQUEST_SHA} request_id={REQUEST_ID}\n"
            f"INFERENCE_STARTED request_sha256={REQUEST_SHA} shard=shard-01\n"
            "SHARD_MERGE_PASS episode=b-mini reused=true\n"
        )
        result = summarize_history(
            [self.record(run_id, conclusion="success")],
            {run_id: source_logs},
            request_sha256=REQUEST_SHA,
            request_id=REQUEST_ID,
            current_run_id="46870000003",
            max_pre_inference_failures=8,
            max_runs=10,
            max_new_inference_runs=3,
            max_render_failures=1,
        )
        self.assertFalse(result["priorInferenceStarted"])
        self.assertEqual(result["completedChunkCounts"][run_id], 0)
        self.assertEqual(result["newInferenceRunCountBeforeRun"], 0)
        self.assertEqual(result["newInferenceRunIds"], [])


if __name__ == "__main__":
    unittest.main()
