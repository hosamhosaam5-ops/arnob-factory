from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import wave
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import launch_gate  # noqa: E402
from studio import asr_wer, episode_policy, finalize_from_evidence, frame_visual_qa, log_privacy, merge_silma_shards, publish_package, request_run_history  # noqa: E402


def write_wav(path: Path) -> tuple[str, str]:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = b"\x00\x00" * 64
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(24000)
        handle.writeframes(pcm)
    return hashlib.sha256(path.read_bytes()).hexdigest(), hashlib.sha256(pcm).hexdigest()


class PublishMetadataTests(unittest.TestCase):
    def test_valid_metadata_is_accepted(self) -> None:
        self.assertEqual(
            publish_package.validate_metadata({
                "title": "Arabic letter learning",
                "description": "An original early-learning episode about one letter.",
                "tags": ["Arabic", "letters", "early learning"],
            }),
            [],
        )

    def test_title_over_limit_is_rejected(self) -> None:
        errors = publish_package.validate_metadata({
            "title": "A" * 101,
            "description": "A valid description for the episode.",
            "tags": ["Arabic"],
        })
        self.assertIn("P101", errors)

    def test_description_under_limit_is_rejected(self) -> None:
        errors = publish_package.validate_metadata({
            "title": "Arabic letters",
            "description": "Short",
            "tags": ["Arabic"],
        })
        self.assertIn("P102", errors)

    def test_empty_tags_are_rejected(self) -> None:
        errors = publish_package.validate_metadata({
            "title": "Arabic letters",
            "description": "A valid description for the episode.",
            "tags": [],
        })
        self.assertIn("P103", errors)

    def test_overlong_tag_is_rejected(self) -> None:
        errors = publish_package.validate_metadata({
            "title": "Arabic letters",
            "description": "A valid description for the episode.",
            "tags": ["A" * 41],
        })
        self.assertIn("P104", errors)

    def test_trademark_in_metadata_is_rejected(self) -> None:
        errors = publish_package.validate_metadata({
            "title": "Mickey learns Arabic",
            "description": "An original educational story.",
            "tags": ["Arabic"],
        })
        self.assertIn("P105", errors)

    def test_unsubstantiated_claim_is_rejected(self) -> None:
        errors = publish_package.validate_metadata({
            "title": "Arabic letters",
            "description": "This is scientifically proven to teach every child.",
            "tags": ["Arabic"],
        })
        self.assertIn("P106", errors)

    def test_srt_time_keeps_millisecond_precision(self) -> None:
        self.assertEqual(publish_package.srt_time(61.65158), "00:01:01,652")

    def test_srt_uses_supplied_scene_timing(self) -> None:
        srt = publish_package.build_srt([
            {"startSeconds": 0.0, "endSeconds": 2.25, "text": "First caption"},
            {"startSeconds": 2.45, "endSeconds": 4.0, "text": "Second caption"},
        ])
        self.assertIn("00:00:00,000 --> 00:00:02,250", srt)
        self.assertIn("00:00:02,450 --> 00:00:04,000", srt)
        self.assertIn("Second caption", srt)

    def test_srt_rejects_overlapping_cues(self) -> None:
        with self.assertRaisesRegex(ValueError, "P203"):
            publish_package.build_srt([
                {"startSeconds": 0.0, "endSeconds": 3.0, "text": "First"},
                {"startSeconds": 2.5, "endSeconds": 4.0, "text": "Second"},
            ])

    def test_srt_requires_zero_start(self) -> None:
        with self.assertRaisesRegex(ValueError, "P202"):
            publish_package.build_srt([
                {"startSeconds": 0.1, "endSeconds": 1.0, "text": "Caption"},
            ])

    def test_srt_rejects_empty_timeline(self) -> None:
        with self.assertRaisesRegex(ValueError, "P204"):
            publish_package.build_srt([])

    def test_chapters_are_zero_anchored_and_spaced(self) -> None:
        script = {"segments": [{"learningStage": "listen"}, {"learningStage": "pronounce"}, {"learningStage": "compose"}]}
        scenes = [
            {"startSeconds": 0.0},
            {"startSeconds": 5.0},
            {"startSeconds": 10.2},
            {"startSeconds": 20.4},
        ]
        chapters = publish_package.build_chapters(script, scenes)
        self.assertEqual([row["startSeconds"] for row in chapters], [0, 10, 20])
        self.assertEqual(chapters[0]["title"], "Listen 01")

    def test_platform_acknowledgements_are_owner_controlled_and_current(self) -> None:
        rows = publish_package.acknowledgment_rows()
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(row["decision"] == "owner-review-required" for row in rows))
        self.assertTrue(all(row["readDate"] == "2026-12-01" for row in rows))
        self.assertEqual(
            {row["url"] for row in rows},
            {
                publish_package.AUDIENCE_URL,
                publish_package.AI_DISCLOSURE_URL,
                publish_package.HOW_MADE_URL,
            },
        )

    def test_license_registry_returns_assets_attributions_and_toolchain(self) -> None:
        licenses, attributions, toolchain = publish_package.resolve_licenses(ROOT / "LICENSES.json")
        names = {row["asset"] for row in licenses}
        self.assertIn("SILMA model weights", names)
        self.assertIn("whisper.cpp multilingual Tiny model", names)
        self.assertIsInstance(attributions, list)
        tool_names = {row["name"] for row in toolchain}
        self.assertIn("FFmpeg system binary", tool_names)
        self.assertIn("librsvg / rsvg-convert", tool_names)
        self.assertTrue(next(row for row in toolchain if row["name"] == "FFmpeg system binary")["separateExecutable"])


class EpisodePolicyTests(unittest.TestCase):
    def test_request_digest_ignores_authorization_block_but_tracks_other_fields(self) -> None:
        request_path = ROOT / "episode-requests/b-mini.json"
        before = episode_policy.request_digest(request_path)
        request = json.loads(request_path.read_text(encoding="utf-8"))
        request["run_authorization"]["authorizationRef"] = "different-audit-reference"
        request["run_authorization"]["requestSha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / "request.json"
            changed.write_text(json.dumps(request), encoding="utf-8")
            after_auth_change = episode_policy.request_digest(changed)
            request["topic"] = "content change"
            changed.write_text(json.dumps(request), encoding="utf-8")
            after_content_change = episode_policy.request_digest(changed)
        self.assertEqual(before, after_auth_change)
        self.assertNotEqual(before, after_content_change)

    def test_episode_policy_rejects_branch_sha_not_equal_to_live_main(self) -> None:
        request_path = ROOT / "episode-requests/b-mini.json"
        _, _, reasons = episode_policy.validate_request(
            request_path, ROOT / "studio/writer/letter-b-mini.json",
            actor="hosamhosaam5-ops", branch="run/execute/b-mini-request-01",
            expected_sha="a" * 40, main_head_sha="b" * 40,
        )
        self.assertIn("MAIN_SHA_REJECT", reasons)

    def test_b_mini_allows_only_the_authorized_prior_inference_resume(self) -> None:
        request_path = ROOT / "episode-requests/b-mini.json"
        _, _, reasons = episode_policy.validate_request(
            request_path, ROOT / "studio/writer/letter-b-mini.json",
            actor="hosamhosaam5-ops", branch="run/execute/b-mini-request-01",
            expected_sha="a" * 40, pre_inference_failures=2,
            prior_inference_started=True, new_inference_runs=0,
        )
        self.assertEqual(reasons, [])

    def test_b_mini_rejects_prior_inference_without_resume_source(self) -> None:
        request = json.loads((ROOT / "episode-requests/b-mini.json").read_text(encoding="utf-8"))
        request["run_authorization"].pop("reuseShardArtifactsFromRun")
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / "request.json"
            changed.write_text(json.dumps(request), encoding="utf-8")
            _, _, reasons = episode_policy.validate_request(
                changed, ROOT / "studio/writer/letter-b-mini.json",
                actor="hosamhosaam5-ops", branch="run/execute/b-mini-request-01",
                expected_sha="a" * 40, pre_inference_failures=2,
                prior_inference_started=True, new_inference_runs=0,
            )
        self.assertIn("PRIOR_INFERENCE_ALREADY_STARTED", reasons)

    def test_episode_policy_cli_bootstraps_studio_package_without_pythonpath(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "policy-report.json"
            env = dict(os.environ)
            env.pop("PYTHONPATH", None)
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts/studio/episode_policy.py"),
                    "--request", str(ROOT / "episode-requests/b-mini.json"),
                    "--script", str(ROOT / "studio/writer/letter-b-mini.json"),
                    "--actor", "hosamhosaam5-ops",
                    "--branch", "preflight/dry-run/b-mini",
                    "--sha", "a" * 40,
                    "--pre-inference-failures", "0",
                    "--main-head-sha", "a" * 40,
                    "--mode", "dry-run",
                    "--report", str(report),
                ],
                cwd=ROOT, env=env, capture_output=True, text=True, check=False,
            )
            payload = json.loads(report.read_text(encoding="ascii"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["reasonCodes"], [])
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())

    def test_publish_package_entrypoint_bootstraps_studio_imports_without_pythonpath(self) -> None:
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        probe = (
            "import runpy; "
            f"runpy.run_path({str(ROOT / 'scripts/studio/publish_package.py')!r}, "
            "run_name='publish_package_import_probe'); "
            "from studio.validate_contracts import validate_document; "
            "print('PUBLISH_PACKAGE_IMPORT_PASS')"
        )
        result = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=ROOT, env=env, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PUBLISH_PACKAGE_IMPORT_PASS", result.stdout)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())

    def test_short_template_request_matches_script_contract(self) -> None:
        request_path = ROOT / "episode-requests" / "short-template-9x16.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        script_path = ROOT / request["sourceScript"]
        _, _, reasons = episode_policy.validate_request(
            request_path,
            script_path,
            actor="hosamhosaam5-ops",
            branch="run/dry-run/short-template-9x16",
            expected_sha="a" * 40,
            pre_inference_failures=0,
        )
        self.assertEqual(reasons, [])

    def test_b_mini_request_matches_the_rendered_episode_contract(self) -> None:
        request_path = ROOT / "episode-requests" / "b-mini.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        script = json.loads((ROOT / request["sourceScript"]).read_text(encoding="utf-8"))
        _, _, reasons = episode_policy.validate_request(
            request_path, ROOT / request["sourceScript"],
            actor="hosamhosaam5-ops", branch="run/dry-run/b-mini",
            expected_sha="a" * 40, pre_inference_failures=0,
        )
        self.assertEqual(reasons, [])
        self.assertEqual(script["format"], "16:9")
        self.assertEqual(len(script["segments"]), 24)
        full_script = json.loads((ROOT / "studio/writer/letter-b.json").read_text(encoding="utf-8"))
        self.assertEqual(script["segments"], full_script["segments"][:24])
        self.assertEqual(script["renderPauseSeconds"], 0.2)
        self.assertAlmostEqual(script["targetDurationSeconds"], 64.17158, places=5)

    def test_b_mini_allows_five_failed_pre_inference_attempts(self) -> None:
        request_path = ROOT / "episode-requests" / "b-mini.json"
        _, _, reasons = episode_policy.validate_request(
            request_path, ROOT / "studio/writer/letter-b-mini.json",
            actor="hosamhosaam5-ops", branch="run/execute/b-mini-request-01",
            expected_sha="a" * 40, pre_inference_failures=5,
        )
        self.assertEqual(reasons, [])

    def test_b_mini_rejects_sixth_failed_pre_inference_attempt(self) -> None:
        request_path = ROOT / "episode-requests" / "b-mini.json"
        _, _, reasons = episode_policy.validate_request(
            request_path, ROOT / "studio/writer/letter-b-mini.json",
            actor="hosamhosaam5-ops", branch="run/execute/b-mini-request-01",
            expected_sha="a" * 40, pre_inference_failures=6,
        )
        self.assertIn("PRE_INFERENCE_FAILURE_LIMIT_REACHED", reasons)

    def test_b_mini_rejects_eighth_request_run(self) -> None:
        request_path = ROOT / "episode-requests" / "b-mini.json"
        _, _, reasons = episode_policy.validate_request(
            request_path, ROOT / "studio/writer/letter-b-mini.json",
            actor="hosamhosaam5-ops", branch="run/execute/b-mini-request-01",
            expected_sha="a" * 40, request_run_count=7,
        )
        self.assertIn("REQUEST_RUN_LIMIT_REACHED", reasons)

    def test_b_mini_rejects_any_new_inference_run(self) -> None:
        request_path = ROOT / "episode-requests" / "b-mini.json"
        _, _, reasons = episode_policy.validate_request(
            request_path, ROOT / "studio/writer/letter-b-mini.json",
            actor="hosamhosaam5-ops", branch="run/execute/b-mini-request-01",
            expected_sha="a" * 40, new_inference_runs=1,
        )
        self.assertIn("NEW_INFERENCE_RUN_LIMIT_REACHED", reasons)

    def test_b_mini_rejects_modified_request_hash(self) -> None:
        request = json.loads((ROOT / "episode-requests/b-mini.json").read_text(encoding="utf-8"))
        request["topic"] = "altered after authorization"
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / "request.json"
            changed.write_text(json.dumps(request), encoding="utf-8")
            _, _, reasons = episode_policy.validate_request(
                changed, ROOT / request["sourceScript"],
                actor="hosamhosaam5-ops", branch="run/execute/b-mini-request-01",
                expected_sha="a" * 40, pre_inference_failures=0,
            )
        self.assertIn("REQUEST_SHA256_MISMATCH", reasons)

    def test_b_mini_rejects_a_format_override(self) -> None:
        request = json.loads((ROOT / "episode-requests/b-mini.json").read_text(encoding="utf-8"))
        request["format"] = "9:16"
        with tempfile.TemporaryDirectory() as directory:
            changed_request = Path(directory) / "request.json"
            changed_request.write_text(json.dumps(request), encoding="utf-8")
            _, _, reasons = episode_policy.validate_request(
                changed_request, ROOT / request["sourceScript"],
                actor="hosamhosaam5-ops", branch="run/dry-run/b-mini",
                expected_sha="a" * 40, pre_inference_failures=0,
            )
        self.assertIn("SCRIPT_FORMAT_MISMATCH", reasons)

    def test_b_mini_rejects_a_duration_override(self) -> None:
        request = json.loads((ROOT / "episode-requests/b-mini.json").read_text(encoding="utf-8"))
        request["planningTargetDurationSeconds"] = 100
        with tempfile.TemporaryDirectory() as directory:
            changed_request = Path(directory) / "request.json"
            changed_request.write_text(json.dumps(request), encoding="utf-8")
            request["run_authorization"]["requestSha256"] = episode_policy.request_digest(changed_request)
            changed_request.write_text(json.dumps(request), encoding="utf-8")
            _, _, reasons = episode_policy.validate_request(
                changed_request, ROOT / request["sourceScript"],
                actor="hosamhosaam5-ops", branch="run/dry-run/b-mini",
                expected_sha="a" * 40, pre_inference_failures=0,
            )
        self.assertIn("SCRIPT_DURATION_MISMATCH", reasons)

    def test_run_workflow_checks_out_source_for_log_privacy_script(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        self.assertIn("Checkout exact run commit for log scanner", workflow)
        self.assertIn("ref: ${{ github.sha }}", workflow)
        self.assertIn("persist-credentials: false", workflow)

    def test_unit_ci_concurrency_isolated_by_pr_head_sha(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "letter-card-checks.yml").read_text(encoding="utf-8")
        self.assertIn(
            "group: letter-card-checks-${{ github.workflow }}-${{ github.ref }}-${{ github.event.pull_request.head.sha || github.sha }}",
            workflow,
        )

    def test_unit_ci_skips_apt_when_ffmpeg_present_and_bounds_acquire(self) -> None:
        # PR #74's unit job hung in apt-get until the step timeout; the same
        # check passed on main after merge. Skip apt when ffmpeg/ffprobe are
        # already installed and bound every acquire instead of masking or
        # extending the failure.
        workflow = (ROOT / ".github" / "workflows" / "letter-card-checks.yml").read_text(encoding="utf-8")
        step_start = workflow.index("name: Install FFmpeg for audio trim integration tests")
        step_end = workflow.index("name: Prepare Python", step_start)
        step = workflow[step_start:step_end]
        self.assertIn("command -v ffmpeg", step)
        self.assertIn("command -v ffprobe", step)
        self.assertIn("Acquire::http::Timeout=30", step)
        self.assertIn("Acquire::https::Timeout=30", step)
        self.assertIn("timeout-minutes: 10", step)
        self.assertNotIn("continue-on-error", step)

    def test_evidence_workflows_skip_apt_and_split_apt_from_pip(self) -> None:
        # Dry-runs 49926101618 / 49927250814 failed in the combined
        # apt+pip install step before any evidence check. Apt is skipped
        # when the tools already exist, apt and pip are separate steps so
        # the failing layer is obvious, and acquire timeouts are bounded.
        for name, apt_step, pip_step in (
            (
                "dry-run-finalize-from-evidence.yml",
                "Install deterministic media inspection system dependencies (apt)",
                "Install deterministic media inspection Python dependencies (pip)",
            ),
            (
                "finalize-from-evidence.yml",
                "Install local rendering and measured QA system dependencies (apt)",
                "Install local rendering and measured QA Python dependencies (pip)",
            ),
        ):
            with self.subTest(workflow=name):
                workflow = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
                self.assertIn(apt_step, workflow)
                self.assertIn(pip_step, workflow)
                self.assertIn("command -v ffmpeg", workflow)
                self.assertIn("command -v ffprobe", workflow)
                self.assertIn("command -v rsvg-convert", workflow)
                self.assertIn("dpkg -s fonts-noto-core", workflow)
                self.assertIn("Acquire::http::Timeout=30", workflow)
                self.assertIn("Acquire::https::Timeout=30", workflow)
                self.assertNotIn("Timeout=300", workflow)
                self.assertNotIn("continue-on-error", workflow)

    def test_run_workflow_uses_request_hash_history_and_no_run_number_guard(self) -> None:
        workflow_dir = ROOT / ".github" / "workflows"
        run_workflow = (workflow_dir / "run-episode.yml").read_text(encoding="utf-8")
        dry_workflow = (workflow_dir / "episode-dry-run.yml").read_text(encoding="utf-8")
        self.assertIn("request_run_history.py", run_workflow)
        self.assertIn("REQUEST_EXECUTION_IDENTITY request_sha256=", run_workflow)
        self.assertIn("INFERENCE_STARTED request_sha256=$REQUEST_SHA", run_workflow)
        generate_start = run_workflow.index("name: Run one bounded SILMA attempt")
        generate_end = run_workflow.index("name: Compare regenerated or reused seeds", generate_start)
        generate_step = run_workflow[generate_start:generate_end]
        self.assertIn("SHARD: ${{ matrix.shard }}", generate_step)
        self.assertIn("shard=$SHARD", generate_step)
        self.assertIn("run-episode-${{ github.repository }}-${{ github.ref_name }}", run_workflow)
        self.assertIn('test "$RUN_ATTEMPT" = "1"', run_workflow)
        self.assertNotIn("RUN_NUMBER", run_workflow)
        self.assertNotIn("run_number", run_workflow)
        self.assertIn("episode-dry-run.yml", run_workflow)
        self.assertIn("preflight/dry-run/", dry_workflow)
        self.assertNotIn("--run-count", dry_workflow)
    def test_audio_video_qa_reads_the_verified_voice_track_path_from_render_report(self) -> None:
        source = (ROOT / "scripts/studio/episode_media_qa.mjs").read_text(encoding="utf-8")
        self.assertIn("renderReport.audioProcessing?.voiceTrackPath", source)
        self.assertIn('path.basename(voiceTrackName) !== voiceTrackName', source)
        self.assertIn("await fs.access(voiceTrack)", source)
        self.assertNotIn('path.join(render, "episode-audio.wav")', source)

    def test_finalize_install_uses_bounded_apt_retries(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        finalize = workflow[workflow.index("  finalize:"):]
        self.assertIn("sudo apt-get -o Acquire::Retries=3 update", finalize)
        self.assertIn("sudo apt-get -o Acquire::Retries=3 install", finalize)

    def test_b_mini_authorization_resumes_exact_prior_shards_without_inference(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        resume = workflow[workflow.index("id: resume"):workflow.index("      - name: Upload previous-shard decision evidence")]
        self.assertIn('REQUEST_ID" = "b-mini-request-01', resume)
        self.assertIn("resume_from_shard_artifacts", resume)
        self.assertIn('"inferenceSkipped":True', resume)
        self.assertIn('"weightsSkipped":True', resume)
        self.assertIn('"allThreeShardsRequired":True', resume)
        self.assertIn('echo "reuse_approved=false"', resume)
        self.assertIn("needs.preflight.outputs.resume_from_shard_artifacts == ''", workflow)
        self.assertIn("needs.preflight.outputs.resume_from_shard_artifacts != ''", workflow)
    def test_run_workflow_records_resume_and_old_seed_comparison(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        self.assertIn("verify_resume_artifacts.py", workflow)
        self.assertIn("check_seed_fidelity.py", workflow)
        self.assertIn("episode-reuse-${{ github.run_id }}", workflow)
        self.assertIn("seed-fidelity.json", workflow)

    def test_full_regeneration_uses_fresh_run_scoped_seed_cache(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        self.assertIn("ARNOB_SEED_CACHE_DIR: ${{ runner.temp }}/seed-cache-${{ github.run_id }}-${{ matrix.shard }}", workflow)
        self.assertIn('mkdir -p "$ARNOB_SEED_CACHE_DIR"', workflow)
        self.assertNotIn("arnob-seeds-${{ runner.os }}-${{ matrix.shard }}", workflow)
        self.assertNotIn("path: ${{ runner.temp }}/seed-cache", workflow)

    def test_run_workflow_keeps_shard_inputs_outside_silma_output_dir(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        self.assertIn("INPUT_DIR: ${{ runner.temp }}/shard-inputs/${{ matrix.shard }}", workflow)
        self.assertIn('script_to_chunks.py --script "$SCRIPT" --output "$INPUT_DIR/full.json"', workflow)
        self.assertIn('out=Path(os.environ["INPUT_DIR"])', workflow)
        self.assertIn("SHARD_INPUT_DIR: ${{ runner.temp }}/shard-inputs/${{ matrix.shard }}", workflow)
        self.assertIn('--output-dir "$OUT"', workflow)
        self.assertIn('--episode-manifest "$SHARD_INPUT_DIR/shard.json"', workflow)
        self.assertIn('validate_silma_episode.py "$OUT" "$SHARD_INPUT_DIR/shard.json"', workflow)
        self.assertNotIn('--episode-manifest "$OUT/shard.json"', workflow)

    def test_run_workflow_reports_setup_failure_without_echoing_arabic(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        self.assertIn("CPU_SETUP_LOG_ARABIC_CODEPOINTS=", workflow)
        self.assertIn("CPU_SETUP_DIAGNOSTICS=SUPPRESSED", workflow)
        self.assertIn(r'"\u0600" <= char <= "\u06ff"', workflow)

    def test_run_workflow_scans_only_completed_non_skipped_job_logs(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        self.assertIn(
            'select(.name != "verify-logs" and .status == "completed" and .conclusion != "skipped")',
            workflow,
        )
        self.assertIn('JOB_LOG_PRIVACY_GATE', (ROOT / "scripts" / "studio" / "log_privacy.py").read_text(encoding="utf-8"))

    def test_job_log_privacy_auditor_detects_arabic_codepoints_without_echoing_content(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "ascii.log").write_text("RUN_PASS id=123\n", encoding="utf-8")
            (root / "mixed.log").write_text("RUN_PASS id=456 \u0600\u06ff\n", encoding="utf-8")
            result = log_privacy.scan_logs(root)
        self.assertEqual(result["fileCount"], 2)
        self.assertEqual(result["arabicCodepoints"], 2)

    def test_job_log_privacy_auditor_accepts_ascii_logs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "one.log").write_text("RUN_PASS id=123\n", encoding="ascii")
            result = log_privacy.scan_logs(root)
        self.assertEqual(result["fileCount"], 1)
        self.assertEqual(result["arabicCodepoints"], 0)

    def test_request_is_rejected_for_non_allowlisted_actor(self) -> None:
        request_path = ROOT / "episode-requests" / "short-template-9x16.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        _, _, reasons = episode_policy.validate_request(
            request_path,
            ROOT / request["sourceScript"],
            actor="external-contributor",
            branch="run/dry-run/short-template-9x16",
            expected_sha="a" * 40,
            pre_inference_failures=0,
        )
        self.assertIn("ACTOR_NOT_ALLOWLISTED", reasons)

    def test_preflight_validates_exact_authorized_run_shard_artifacts(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "unified-episode-validation.yml").read_text(encoding="utf-8")
        self.assertIn("reuseShardArtifactsFromRun", workflow)
        self.assertIn("scripts/studio/download_shard_artifact.py", workflow)
        self.assertIn("scripts/validate_silma_episode.py", workflow)
        self.assertIn("RESUME_SOURCE_ARTIFACTS_PASS", workflow)
        self.assertNotIn("REFERENCE_VERIFICATION_MODE_MISMATCH", workflow)

    def test_preflight_dry_run_namespace_accepts_exact_owner_request(self) -> None:
        request_path = ROOT / "episode-requests" / "b-mini.json"
        _, _, reasons = episode_policy.validate_request(
            request_path, ROOT / "studio/writer/letter-b-mini.json",
            actor="hosamhosaam5-ops", branch="preflight/dry-run/b-mini",
            expected_sha="a" * 40, pre_inference_failures=0,
        )
        self.assertEqual(reasons, [])

    def test_request_is_rejected_outside_run_branch_namespace(self) -> None:
        request_path = ROOT / "episode-requests" / "short-template-9x16.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        _, _, reasons = episode_policy.validate_request(
            request_path,
            ROOT / request["sourceScript"],
            actor="hosamhosaam5-ops",
            branch="feature/short-template",
            expected_sha="a" * 40,
            pre_inference_failures=0,
        )
        self.assertIn("BRANCH_NOT_RUN_PREFIX", reasons)

    def test_execution_cap_rejects_tenth_run(self) -> None:
        request_path = ROOT / "episode-requests" / "short-template-9x16.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        _, _, reasons = episode_policy.validate_request(
            request_path,
            ROOT / request["sourceScript"],
            actor="hosamhosaam5-ops",
            branch="run/execute/short-template-9x16",
            expected_sha="a" * 40,
            pre_inference_failures=0,
            request_run_count=9,
        )
        self.assertIn("RUN_CAP_REACHED", reasons)

    def test_owner_publish_approval_must_remain_false(self) -> None:
        request_path = ROOT / "episode-requests" / "short-template-9x16.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        request["approved_by_owner"] = True
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / "request.json"
            changed.write_text(json.dumps(request), encoding="utf-8")
            _, _, reasons = episode_policy.validate_request(
                changed,
                ROOT / request["sourceScript"],
                actor="hosamhosaam5-ops",
                branch="run/dry-run/short-template-9x16",
                expected_sha="a" * 40,
                pre_inference_failures=0,
            )
        self.assertIn("OWNER_APPROVAL_MUST_REMAIN_FALSE", reasons)

    def test_dry_run_proof_matches_both_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            proof = Path(directory) / "proof.json"
            proof.write_text(json.dumps({
                "status": "pass",
                "passed": True,
                "requestSha256": "a" * 64,
                "commitSha": "b" * 40,
                "inferenceStarted": False,
                "modelInferenceInvoked": False,
                "rendererInvoked": False,
                "spendUsd": 0,
                "externalUpload": False,
            }), encoding="ascii")
            self.assertEqual(
                episode_policy.validate_dry_run_proof(
                    proof, request_sha256="a" * 64, commit_sha="b" * 40
                ),
                [],
            )

    def test_dry_run_proof_rejects_request_hash_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            proof = Path(directory) / "proof.json"
            proof.write_text(json.dumps({
                "status": "pass",
                "passed": True,
                "requestSha256": "a" * 64,
                "commitSha": "b" * 40,
                "inferenceStarted": False,
                "modelInferenceInvoked": False,
                "rendererInvoked": False,
                "spendUsd": 0,
                "externalUpload": False,
            }), encoding="ascii")
            self.assertIn(
                "DRY_RUN_REQUEST_HASH_MISMATCH",
                episode_policy.validate_dry_run_proof(
                    proof, request_sha256="c" * 64, commit_sha="b" * 40
                ),
            )

    def test_dry_run_proof_rejects_commit_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            proof = Path(directory) / "proof.json"
            proof.write_text(json.dumps({
                "status": "pass",
                "passed": True,
                "requestSha256": "a" * 64,
                "commitSha": "b" * 40,
                "inferenceStarted": False,
                "modelInferenceInvoked": False,
                "rendererInvoked": False,
                "spendUsd": 0,
                "externalUpload": False,
            }), encoding="ascii")
            self.assertIn(
                "DRY_RUN_COMMIT_SHA_MISMATCH",
                episode_policy.validate_dry_run_proof(
                    proof, request_sha256="a" * 64, commit_sha="d" * 40
                ),
            )

    def test_dry_run_proof_rejects_inference_started(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            proof = Path(directory) / "proof.json"
            proof.write_text(json.dumps({
                "status": "pass",
                "passed": True,
                "requestSha256": "a" * 64,
                "commitSha": "b" * 40,
                "inferenceStarted": True,
                "modelInferenceInvoked": True,
                "rendererInvoked": False,
                "spendUsd": 0,
                "externalUpload": False,
            }), encoding="ascii")
            reasons = episode_policy.validate_dry_run_proof(
                proof, request_sha256="a" * 64, commit_sha="b" * 40
            )
        self.assertIn("DRY_RUN_INFERENCE_STARTED", reasons)

    def test_dry_run_proof_rejects_missing_inference_started_marker(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            proof = Path(directory) / "proof.json"
            proof.write_text(json.dumps({
                "status": "pass",
                "passed": True,
                "requestSha256": "a" * 64,
                "commitSha": "b" * 40,
                "modelInferenceInvoked": False,
                "rendererInvoked": False,
                "spendUsd": 0,
                "externalUpload": False,
            }), encoding="ascii")
            reasons = episode_policy.validate_dry_run_proof(
                proof, request_sha256="a" * 64, commit_sha="b" * 40
            )
        self.assertIn("DRY_RUN_INFERENCE_STARTED", reasons)

    def test_dry_run_proof_rejects_failed_status(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            proof = Path(directory) / "proof.json"
            proof.write_text(json.dumps({
                "status": "fail",
                "passed": False,
                "requestSha256": "a" * 64,
                "commitSha": "b" * 40,
                "inferenceStarted": False,
                "modelInferenceInvoked": False,
                "rendererInvoked": False,
                "spendUsd": 0,
                "externalUpload": False,
            }), encoding="ascii")
            self.assertIn(
                "DRY_RUN_PROOF_NOT_PASSING",
                episode_policy.validate_dry_run_proof(
                    proof, request_sha256="a" * 64, commit_sha="b" * 40
                ),
            )

    def run_full_dry_run(self, request_name: str, branch_name: str, directory: str) -> subprocess.CompletedProcess[str]:
        output_dir = Path(directory) / "run-report"
        request = ROOT / "episode-requests" / request_name
        return subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "studio" / "pipeline_dry_run.py"),
                "--request", str(request),
                "--actor", "hosamhosaam5-ops",
                "--branch", branch_name,
                "--sha", "a" * 40,
                "--pre-inference-failures", "0",
                "--request-run-count", "0",
                "--main-head-sha", "a" * 40,
                "--output-dir", str(output_dir),
            ],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_short_template_full_dry_run_passes_without_inference_or_render(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_full_dry_run(
                "short-template-9x16.json", "run/dry-run/short-template-9x16", directory
            )
            report = json.loads((Path(directory) / "run-report" / "dry-run-report.json").read_text(encoding="ascii"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(report["passed"])
        self.assertFalse(report["modelInferenceInvoked"])
        self.assertFalse(report["rendererInvoked"])
        self.assertEqual(report["spendUsd"], 0)
        self.assertFalse(report["externalUpload"])
        self.assertTrue(all(stage["passed"] for stage in report["stages"]))
        self.assertEqual(sum(1 for char in result.stdout + result.stderr if "\u0600" <= char <= "\u06ff"), 0)

    def test_b_mini_full_dry_run_passes_without_inference_or_render(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_full_dry_run(
                "b-mini.json", "run/dry-run/b-mini", directory
            )
            report = json.loads((Path(directory) / "run-report" / "dry-run-report.json").read_text(encoding="ascii"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(report["passed"])
        self.assertFalse(report["modelInferenceInvoked"])
        self.assertFalse(report["rendererInvoked"])
        self.assertEqual(report["spendUsd"], 0)
        self.assertFalse(report["externalUpload"])
        self.assertTrue(all(stage["passed"] for stage in report["stages"]))
        self.assertAlmostEqual(report["durationEstimate"]["renderEstimateSeconds"], 64.17158, places=5)
        self.assertAlmostEqual(report["durationEstimate"]["plannedSpeechSeconds"], 59.57158, places=5)
        self.assertAlmostEqual(report["durationEstimate"]["wordCalibrationSpeechSeconds"], 59.571509, places=5)
        self.assertAlmostEqual(report["durationEstimate"]["requestTargetSeconds"], 63.291667, places=5)
        self.assertAlmostEqual(report["durationEstimate"]["planningTargetSeconds"], 64.17158, places=5)
        self.assertEqual(sum(1 for char in result.stdout + result.stderr if "\u0600" <= char <= "\u06ff"), 0)

    def test_launch_gate_inspection_accepts_valid_short_dry_run(self) -> None:
        request_path = ROOT / "episode-requests" / "short-template-9x16.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        script_path = ROOT / request["sourceScript"]
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "report.json"
            report.write_text(json.dumps({
                "status": "pass",
                "passed": True,
                "reasonCodes": [],
            }), encoding="ascii")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                result = launch_gate.inspect_dry_run(request_path, script_path, report)
        self.assertEqual(result, 0)
        self.assertIn("OWNER_APPROVAL=false", output.getvalue())

    def test_launch_gate_rejects_failed_dry_run(self) -> None:
        request_path = ROOT / "episode-requests" / "short-template-9x16.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        script_path = ROOT / request["sourceScript"]
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "report.json"
            report.write_text(json.dumps({
                "status": "fail",
                "passed": False,
                "reasonCodes": ["FORMAT_MISMATCH"],
            }), encoding="ascii")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                result = launch_gate.inspect_dry_run(request_path, script_path, report)
        self.assertEqual(result, 2)
        self.assertIn("DRY_RUN_NOT_PASSING", output.getvalue())


class FrameAndWerTests(unittest.TestCase):
    def test_default_caption_contrast_is_above_minimum(self) -> None:
        self.assertGreaterEqual(frame_visual_qa.contrast_ratio(), 4.5)

    def test_constant_luminance_sequence_has_no_flash_events(self) -> None:
        self.assertEqual(frame_visual_qa.max_flash_events_per_second([0.4] * 60), 0)

    def test_repeated_high_luminance_changes_are_counted(self) -> None:
        values = [0.0, 1.0, 0.0, 1.0, 0.0, 1.0] + [1.0] * 30
        self.assertEqual(frame_visual_qa.max_flash_events_per_second(values), 5)

    def test_frame_inspection_fingerprints_every_frame(self) -> None:
        from PIL import Image

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index in range(3):
                Image.new("RGB", (16, 16), "#FFF8EA").save(root / f"frame_{index + 1:06d}.png")
            report = frame_visual_qa.inspect_frames(root)
        self.assertEqual(report["frameCount"], 3)
        self.assertEqual(len(report["frameFingerprints"]), 3)
        self.assertTrue(all(len(row["sha256"]) == 64 for row in report["frameFingerprints"]))

    def test_frame_inspection_rejects_empty_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "FRAME_SEQUENCE_EMPTY"):
                frame_visual_qa.inspect_frames(Path(directory))

    def test_wer_identical_sequences_have_zero_edits(self) -> None:
        tokens = ["alif", "ba", "ta"]
        self.assertEqual(asr_wer.edit_distance(tokens, tokens), 0)

    def test_wer_counts_one_substitution(self) -> None:
        self.assertEqual(asr_wer.edit_distance(["alif", "ba"], ["alif", "ta"]), 1)

    def test_wer_counts_insertions_and_deletions(self) -> None:
        self.assertEqual(asr_wer.edit_distance(["alif", "ba"], ["alif", "ba", "ta"]), 1)
        self.assertEqual(asr_wer.edit_distance(["alif", "ba", "ta"], ["alif", "ta"]), 1)

    def test_wer_normalizes_punctuation_and_tashkeel(self) -> None:
        self.assertEqual(
            asr_wer.normalize_arabic("بَابٌ، بَيْتٌ!"),
            asr_wer.normalize_arabic("باب بيت"),
        )


class ShardMergeTests(unittest.TestCase):
    def build_fixture(self, root: Path, *, duplicate_second: bool = False, mismatch_weights: bool = False) -> tuple[list[Path], Path]:
        source_sha = "a" * 64
        full_manifest = {
            "episodeId": "episode-merge-test",
            "source": {"inputSha256": source_sha},
            "chunks": [
                {
                    "chunkId": f"chunk-{index:02d}",
                    "speakerId": "pistachio" if index % 2 else "hazelnut",
                    "speakerArabic": "فستق" if index % 2 else "بندق",
                }
                for index in range(1, 25)
            ],
        }
        full_path = root / "full.json"
        full_path.write_text(json.dumps(full_manifest), encoding="ascii")
        shard_dirs = []
        for shard_index in range(3):
            shard_dir = root / f"shard-{shard_index + 1}"
            shard_dir.mkdir()
            reference_dir = shard_dir / "references"
            reference_dir.mkdir()
            reference_data = {}
            for persona in ("pistachio", "hazelnut"):
                name = f"{persona}-reference.wav"
                file_sha, pcm_sha = write_wav(reference_dir / name)
                reference_data[persona] = {
                    "path": name,
                    "sha256": file_sha,
                    "pcmSha256": pcm_sha,
                }
            ids = (
                [f"chunk-{index:02d}" for index in range(1, 9)]
                if shard_index == 0
                else [f"chunk-{index:02d}" for index in range(9, 17)]
                if shard_index == 1
                else [f"chunk-{index:02d}" for index in range(17, 25)]
            )
            if duplicate_second and shard_index == 1:
                ids = [f"chunk-{index:02d}" for index in range(1, 9)]
            chunks = []
            for offset, chunk_id in enumerate(ids, start=1):
                chunk_dir = shard_dir / "chunks"
                speaker_id = "pistachio" if offset % 2 else "hazelnut"
                wav_path = chunk_dir / f"{offset:02d}-{speaker_id}.wav"
                wav_sha, _ = write_wav(wav_path)
                mp3_path = chunk_dir / f"{offset:02d}-{speaker_id}.mp3"
                mp3_path.write_bytes((chunk_id + "-mp3").encode("ascii"))
                chunks.append({
                    "chunkId": chunk_id,
                    "speakerId": speaker_id,
                    "timing": {
                        "cpuSeconds": 2.0,
                        "wallSeconds": 3.0,
                        "audioDurationSeconds": 2.5,
                    },
                    "wav": {
                        "path": f"chunks/{wav_path.name}",
                        "sha256": wav_sha,
                        "sizeBytes": wav_path.stat().st_size,
                    },
                    "mp3": {
                        "path": f"chunks/{mp3_path.name}",
                        "sha256": hashlib.sha256(mp3_path.read_bytes()).hexdigest(),
                        "sizeBytes": mp3_path.stat().st_size,
                    },
                })
            weights = {
                "silma": {"sha256": "b" * 64},
                "vocos": {"sha256": "c" * 64},
            }
            if mismatch_weights and shard_index == 1:
                weights["silma"]["sha256"] = "d" * 64
            manifest = {
                "episodeId": "episode-merge-test",
                "status": "complete",
                "dryRun": False,
                "modelInferenceInvoked": True,
                "sourceProvenance": {"inputSha256": source_sha},
                "selectedChunkIds": ids,
                "completedChunks": chunks,
                "autoSeedTrials": {},
                "jobElapsedSeconds": 30.0,
                "weights": weights,
                "references": reference_data,
            }
            (shard_dir / "manifest.json").write_text(json.dumps(manifest), encoding="ascii")
            shard_dirs.append(shard_dir)
        return shard_dirs, full_path

    def test_merges_all_24_chunks_and_preserves_reference_pcm(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.build_fixture(root)
            output = root / "merged"
            merged = merge_silma_shards.merge_shards(shards, full, output, "12345")
            self.assertEqual(len(merged["completedChunks"]), 24)
            self.assertEqual(merged["mergedShardCount"], 3)
            self.assertTrue(merged["modelInferenceInvoked"])
            self.assertTrue((output / "references" / "pistachio-reference.wav").is_file())
            self.assertEqual(merged["completedChunks"][0]["wav"]["path"], "chunks/chunk-01-pistachio.wav")
            self.assertEqual(merged["completedChunks"][0]["mp3"]["path"], "mp3/chunk-01-pistachio.mp3")
            self.assertEqual(len(list((output / "chunks").glob("*.wav"))), 24)
            self.assertEqual(len(list((output / "mp3").glob("*.mp3"))), 24)
            self.assertEqual(len({item["wav"]["path"] for item in merged["completedChunks"]}), 24)
            self.assertEqual(len({item["mp3"]["path"] for item in merged["completedChunks"]}), 24)

    def test_merges_three_synthetic_chunks_with_explicit_test_contract(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.build_fixture(root)
            full_data = json.loads(full.read_text(encoding="ascii"))
            expected_chunks = []
            for shard_index, shard_dir in enumerate(shards):
                manifest_path = shard_dir / "manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="ascii"))
                unselected = manifest["completedChunks"][3:]
                for unused in unselected:
                    for media_key in ("wav", "mp3"):
                        (shard_dir / unused[media_key]["path"]).unlink()
                selected = manifest["completedChunks"][:3]
                for offset, chunk in enumerate(selected, start=1):
                    chunk_id = f"chunk-{shard_index * 3 + offset:02d}"
                    chunk["chunkId"] = chunk_id
                    label = "فستق" if chunk["speakerId"] == "pistachio" else "بندق"
                    expected_chunks.append({
                        "chunkId": chunk_id,
                        "speakerId": chunk["speakerId"],
                        "speakerArabic": label,
                    })
                manifest["selectedChunkIds"] = [item["chunkId"] for item in selected]
                manifest["completedChunks"] = selected
                manifest_path.write_text(json.dumps(manifest), encoding="ascii")
            full_data["chunks"] = expected_chunks
            full.write_text(json.dumps(full_data), encoding="ascii")
            merged = merge_silma_shards.merge_shards(
                shards, full, root / "merged-three", "synthetic",
                expected_chunk_count=9, expected_chunks_per_shard=3,
                model_inference_invoked=False,
            )
            self.assertEqual(len(merged["completedChunks"]), 9)
            self.assertEqual(len({item["wav"]["path"] for item in merged["completedChunks"]}), 9)
            self.assertEqual(len({item["mp3"]["path"] for item in merged["completedChunks"]}), 9)
            self.assertEqual(merged["mergedShardCount"], 3)
            self.assertFalse(merged["modelInferenceInvoked"])

    def test_merge_rejects_existing_destination_collision(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.build_fixture(root)
            output = root / "merged"
            write_wav(output / "chunks" / "chunk-01-pistachio.wav")
            with self.assertRaisesRegex(merge_silma_shards.MergeRejected, "M127 actual=1 expected=0"):
                merge_silma_shards.merge_shards(shards, full, output, "12345")

    def test_merge_rejects_wrong_source_size(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.build_fixture(root)
            manifest_path = shards[0] / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="ascii"))
            manifest["completedChunks"][0]["wav"]["sizeBytes"] += 1
            manifest_path.write_text(json.dumps(manifest), encoding="ascii")
            with self.assertRaisesRegex(merge_silma_shards.MergeRejected, "M123"):
                merge_silma_shards.merge_shards(shards, full, root / "merged", "12345")

    def test_merge_rejects_wrong_source_sha256(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.build_fixture(root)
            source_file = shards[0] / "chunks" / "01-pistachio.wav"
            payload = bytearray(source_file.read_bytes())
            payload[-1] ^= 1
            source_file.write_bytes(payload)
            with self.assertRaisesRegex(merge_silma_shards.MergeRejected, "M125"):
                merge_silma_shards.merge_shards(shards, full, root / "merged", "12345")

    def test_merge_rejects_missing_media_file_count(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.build_fixture(root)
            (shards[0] / "chunks" / "01-pistachio.wav").unlink()
            with self.assertRaisesRegex(merge_silma_shards.MergeRejected, "M121 actual=7 expected=8"):
                merge_silma_shards.merge_shards(shards, full, root / "merged", "12345")

    def test_merge_rejects_divergent_weight_fingerprints(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.build_fixture(root, mismatch_weights=True)
            with self.assertRaisesRegex(merge_silma_shards.MergeRejected, "M106"):
                merge_silma_shards.merge_shards(shards, full, root / "merged", "12345")

    def test_merge_rejects_duplicate_chunk_ids(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.build_fixture(root, duplicate_second=True)
            with self.assertRaisesRegex(merge_silma_shards.MergeRejected, "M109"):
                merge_silma_shards.merge_shards(shards, full, root / "merged", "12345")

    def test_merge_rejects_wrong_full_episode_size(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shards, full = self.build_fixture(root)
            data = json.loads(full.read_text(encoding="ascii"))
            data["chunks"] = data["chunks"][:-1]
            full.write_text(json.dumps(data), encoding="ascii")
            with self.assertRaisesRegex(merge_silma_shards.MergeRejected, "M101 actual=23 expected=24"):
                merge_silma_shards.merge_shards(shards, full, root / "merged", "12345")


class RequestRunHistoryTests(unittest.TestCase):
    def test_authorized_failed_inference_source_is_allowed_for_resume(self) -> None:
        request_sha = "a" * 64
        source_id = "46860759664"
        runs = [{
            "id": source_id, "head_branch": "run/execute/b-mini-request-01",
            "status": "completed", "conclusion": "failure",
        }]
        logs = {
            source_id: (
                f"REQUEST_EXECUTION_IDENTITY request_sha256={request_sha} request_id=b-mini-request-01\n"
                f"INFERENCE_STARTED request_sha256={request_sha} shard=shard-01\n"
                "COMPLETED_CHUNKS=1/24\n"
                "Merge shards and render episode\nProcess completed with exit code 1\n"
            )
        }
        result = request_run_history.summarize_history(
            runs, logs, request_sha256=request_sha, request_id="b-mini-request-01",
            current_run_id="99999999999", max_pre_inference_failures=2,
            single_inference_only=True, reuse_shard_artifacts_from_run=source_id,
            max_render_failures=1,
        )
        self.assertTrue(result["passed"], result["reasonCodes"])
        self.assertEqual(result["priorInferenceRunIds"], [source_id])
        self.assertEqual(result["renderFailuresBeforeRun"], 1)

    def test_other_prior_inference_run_is_rejected(self) -> None:
        request_sha = "b" * 64
        runs = [{
            "id": "46860000000", "head_branch": "run/execute/b-mini-request-01",
            "status": "completed", "conclusion": "failure",
        }]
        logs = {
            "46860000000": (
                f"REQUEST_EXECUTION_IDENTITY request_sha256={request_sha}\n"
                f"INFERENCE_STARTED request_sha256={request_sha}\n"
                "COMPLETED_CHUNKS=1/24\n"
                "Merge shards and render episode\n"
            )
        }
        result = request_run_history.summarize_history(
            runs, logs, request_sha256=request_sha, request_id="b-mini-request-01",
            current_run_id="99999999999", max_pre_inference_failures=2,
            single_inference_only=True, reuse_shard_artifacts_from_run="46860759664",
            max_render_failures=1,
        )
        self.assertIn("PRIOR_INFERENCE_ALREADY_STARTED", result["reasonCodes"])
        self.assertFalse(result["passed"])

    def test_second_render_failure_exceeds_authorized_budget(self) -> None:
        request_sha = "c" * 64
        runs = [
            {"id": "46860759664", "head_branch": "run/execute/b-mini-request-01",
             "status": "completed", "conclusion": "failure"},
            {"id": "46870000000", "head_branch": "run/execute/b-mini-request-01",
             "status": "completed", "conclusion": "failure"},
        ]
        logs = {
            run["id"]: (
                f"REQUEST_EXECUTION_IDENTITY request_sha256={request_sha}\n"
                f"INFERENCE_STARTED request_sha256={request_sha}\n"
                "COMPLETED_CHUNKS=1/24\\n"
                "Merge shards and render episode\n"
            ) for run in runs
        }
        result = request_run_history.summarize_history(
            runs, logs, request_sha256=request_sha, request_id="b-mini-request-01",
            current_run_id="99999999999", max_pre_inference_failures=2,
            single_inference_only=True, reuse_shard_artifacts_from_run="46860759664",
            max_render_failures=1,
        )
        self.assertEqual(result["renderFailuresBeforeRun"], 2)
        self.assertIn("RENDER_FAILURE_LIMIT_REACHED", result["reasonCodes"])


    def test_resume_render_run_cannot_be_replayed_after_qa_failure(self) -> None:
        request_sha = "d" * 64
        runs = [
            {"id": "46860759664", "head_branch": "run/execute/b-mini-request-01",
             "status": "completed", "conclusion": "failure"},
            {"id": "46870000000", "head_branch": "run/execute/b-mini-request-01",
             "status": "completed", "conclusion": "failure"},
        ]
        logs = {
            "46860759664": (
                f"REQUEST_EXECUTION_IDENTITY request_sha256={request_sha}\n"
                f"INFERENCE_STARTED request_sha256={request_sha}\n"
                "COMPLETED_CHUNKS=1/24\\n"
                "Merge shards and render episode\n"
            ),
            "46870000000": (
                f"REQUEST_EXECUTION_IDENTITY request_sha256={request_sha}\n"
                f"RENDER_PIPELINE_STARTED request_sha256={request_sha} reuse_shard_artifacts_from_run=46860759664\n"
            ),
        }
        result = request_run_history.summarize_history(
            runs, logs, request_sha256=request_sha, request_id="b-mini-request-01",
            current_run_id="99999999999", max_pre_inference_failures=2,
            single_inference_only=True, reuse_shard_artifacts_from_run="46860759664",
            max_render_failures=1,
        )
        self.assertEqual(result["renderFailuresBeforeRun"], 2)
        self.assertIn("RENDER_FAILURE_LIMIT_REACHED", result["reasonCodes"])
        self.assertIn("RESUME_EXECUTION_ALREADY_ATTEMPTED", result["reasonCodes"])

    def test_successful_resume_render_cannot_be_replayed(self) -> None:
        request_sha = "e" * 64
        runs = [
            {"id": "46860759664", "head_branch": "run/execute/b-mini-request-01",
             "status": "completed", "conclusion": "failure"},
            {"id": "46870000001", "head_branch": "run/execute/b-mini-request-01",
             "status": "completed", "conclusion": "success"},
        ]
        logs = {
            "46860759664": (
                f"REQUEST_EXECUTION_IDENTITY request_sha256={request_sha}\n"
                f"INFERENCE_STARTED request_sha256={request_sha}\n"
                "COMPLETED_CHUNKS=1/24\\n"
                "Merge shards and render episode\n"
            ),
            "46870000001": (
                f"REQUEST_EXECUTION_IDENTITY request_sha256={request_sha}\n"
                f"RENDER_PIPELINE_STARTED request_sha256={request_sha} reuse_shard_artifacts_from_run=46860759664\n"
                f"RENDER_PIPELINE_COMPLETED request_sha256={request_sha}\n"
            ),
        }
        result = request_run_history.summarize_history(
            runs, logs, request_sha256=request_sha, request_id="b-mini-request-01",
            current_run_id="99999999999", max_pre_inference_failures=2,
            single_inference_only=True, reuse_shard_artifacts_from_run="46860759664",
            max_render_failures=1,
        )
        self.assertIn("RESUME_EXECUTION_ALREADY_ATTEMPTED", result["reasonCodes"])


class ResumeShardWorkflowDependencyTests(unittest.TestCase):
    def test_resume_shards_install_schema_dependency_before_adapter(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        install_name = "      - name: Install schema dependency for verified shard resume"
        adapter_name = "      - name: Create exact shard manifest and request"
        self.assertIn(install_name, workflow)
        self.assertLess(workflow.index(install_name), workflow.index(adapter_name))
        install_step = workflow[workflow.index(install_name):workflow.index(adapter_name)]
        self.assertIn("if: needs.preflight.outputs.resume_from_shard_artifacts != ''", install_step)
        self.assertIn(
            "pip install --disable-pip-version-check --no-input --no-cache-dir -r scripts/requirements-studio.txt",
            install_step,
        )

    def test_resume_check_report_ends_with_json_newline_not_literal_backslash_n(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        self.assertIn('indent=2)+"\\n",encoding="ascii")', workflow)


class ResumeFinalizeConditionTests(unittest.TestCase):
    def test_finalize_runs_after_successful_resume_when_weights_are_skipped(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        start = workflow.index("  finalize:")
        end = workflow.index("  verify-logs:", start)
        finalize = workflow[start:end]
        self.assertIn("needs: [preflight, shards]", finalize)
        self.assertIn(
            "if: ${{ !cancelled() && needs.preflight.result == 'success' && needs.preflight.outputs.mode == 'execute' && needs.shards.result == 'success' }}",
            finalize,
        )
        self.assertIn(
            "if: needs.preflight.outputs.resume_from_shard_artifacts == ''",
            workflow[workflow.index("  weights:"):start],
        )


class MeasuredEpisodeDurationTests(unittest.TestCase):
    def test_bmini_request_digest_uses_measured_video_duration_and_planning_target(self) -> None:
        request = ROOT / "episode-requests" / "b-mini.json"
        self.assertEqual(
            episode_policy.request_digest(request),
            "495418160d15b622c16502346a633e1a0fa99dd3117f345e43165298f1e9ef4c",
        )

    def test_launch_gate_dry_run_compares_writer_to_planning_target(self) -> None:
        request = {
            "approved_by_owner": False,
            "externalUpload": False,
            "format": "16:9",
            "targetDurationSeconds": 63.291667,
            "planningTargetDurationSeconds": 64.17158,
        }
        script = {"format":"16:9","targetDurationSeconds":64.17158}
        report = {"passed":True,"status":"pass","reasonCodes":[]}
        with tempfile.TemporaryDirectory() as directory:
            request_path = Path(directory) / "request.json"
            script_path = Path(directory) / "script.json"
            report_path = Path(directory) / "dry-run.json"
            request_path.write_text(json.dumps(request), encoding="utf-8")
            script_path.write_text(json.dumps(script), encoding="utf-8")
            report_path.write_text(json.dumps(report), encoding="utf-8")
            self.assertEqual(launch_gate.inspect_dry_run(request_path,script_path,report_path),0)

    def test_mini_measured_duration_63_29_is_accepted(self) -> None:
        self.assertAlmostEqual(
            publish_package.validate_episode_durations("mini", 63.291667, 63.291),
            0.000667,
            places=6,
        )

    def test_300_seconds_is_rejected_for_mini(self) -> None:
        with self.assertRaisesRegex(publish_package.PublishPackageError, "P206"):
            publish_package.validate_episode_durations("mini", 300.0, 300.0)

    def test_full_outside_range_is_rejected(self) -> None:
        with self.assertRaisesRegex(publish_package.PublishPackageError, "P206"):
            publish_package.validate_episode_durations("full", 180.0, 180.0)

    def test_audio_video_difference_above_015_is_rejected(self) -> None:
        with self.assertRaisesRegex(publish_package.PublishPackageError, "P207"):
            publish_package.validate_episode_durations("mini", 63.291667, 63.442)

    def test_exactly_015_seconds_audio_video_difference_is_accepted(self) -> None:
        self.assertAlmostEqual(
            publish_package.validate_episode_durations("mini", 63.0, 63.15),
            0.15,
            places=6,
        )



class FinalizeFromEvidenceTests(unittest.TestCase):
    def make_evidence_fixture(self, root: Path) -> tuple[dict, Path]:
        source = root / "source"
        episode = source / "episode"
        render = source / "render"
        qa = source / "qa"
        (episode / "chunks").mkdir(parents=True)
        (episode / "mp3").mkdir()
        (render / "frames").mkdir(parents=True)
        qa.mkdir()
        wav = episode / "chunks" / "chunk-01.wav"
        mp3_chunk = episode / "mp3" / "chunk-01.mp3"
        wav.write_bytes(b"wav-fixture")
        mp3_chunk.write_bytes(b"mp3-fixture")
        frame_rows = []
        for index in (1, 2):
            frame = render / "frames" / f"frame_{index:04d}.png"
            frame.write_bytes(f"frame-{index}".encode("ascii"))
            frame_rows.append({"file":frame.name,"sha256":hashlib.sha256(frame.read_bytes()).hexdigest()})
        mp4 = qa / "episode.mp4"
        mp3 = qa / "episode-audio-mix.mp3"
        mp4.write_bytes(b"measured-video")
        mp3.write_bytes(b"measured-audio")
        mp4_sha=hashlib.sha256(mp4.read_bytes()).hexdigest()
        mp3_sha=hashlib.sha256(mp3.read_bytes()).hexdigest()
        wav_sha=hashlib.sha256(wav.read_bytes()).hexdigest()
        chunk_mp3_sha=hashlib.sha256(mp3_chunk.read_bytes()).hexdigest()
        (episode / "manifest.json").write_text(json.dumps({
            "status":"complete","episodeId":"letter-b-mini-20261130",
            "completedChunks":[{
                "chunkId":"chunk-01",
                "wav":{"path":"chunks/chunk-01.wav","sha256":wav_sha,"sizeBytes":wav.stat().st_size},
                "mp3":{"path":"mp3/chunk-01.mp3","sha256":chunk_mp3_sha,"sizeBytes":mp3_chunk.stat().st_size},
            }],
        }),encoding="utf-8")
        (source / "run-evidence").mkdir()
        (source / "run-evidence" / "run-evidence.json").write_text(json.dumps({
            "runId":47043375547,"githubSha":"3"*40,"requestSha256":"f"*64,
            "inferenceStarted":True,"inferenceThisRun":False,"inferenceSourceRunId":46860759664,
            "allShardsCompleted":True,"renderCompleted":True,"publishPackageCreated":False,
            "videoSha256":mp4_sha,"audioMixMp3Sha256":mp3_sha,
            "audioVideoQaPassed":True,"audioMixQaPassed":True,"videoQaPassed":True,"frameVisualQaPassed":None,
        }),encoding="utf-8")
        (render / "render-report.json").write_text(json.dumps({
            "picture":{"durationSeconds":63.291667},
        }),encoding="utf-8")
        (qa / "audio-video-qa.json").write_text(json.dumps({
            "status":"pass","passed":True,"avDurationDifferenceSeconds":0.000667,
            "video":{"sha256":mp4_sha},
            "finalMixedAudioMp3":{"sha256":mp3_sha},
            "lufs":{"before":-19.90,"after":-19.50},
            "audioMeasurements":{
                "rawVoiceTrack":{"maxSilenceSegmentSeconds":0.2595,"peakAmplitude":0.936522},
                "finalMixedTrack":{"maxSilenceSegmentSeconds":0.263771,"peakAmplitude":0.697073},
            },
            "frameFingerprints":frame_rows,
        }),encoding="utf-8")
        (qa / "audio-mix-qa.json").write_text(json.dumps({"passed":True}),encoding="utf-8")
        (qa / "video-qa.json").write_text(json.dumps({"passed":True}),encoding="utf-8")
        (qa / "frame-visual-qa.json").write_text(json.dumps({
            "status":"pass","frameCount":2,"maxFlashEventsPerSecond":0,"contrastRatio":9.531,
            "frameFingerprints":frame_rows,
        }),encoding="utf-8")
        request={
            "episodeId":"letter-b-mini-20261130",
            "run_authorization":{"requestSha256":"a"*64},
            "durationSource":{
                "kind":"rendered-video","runId":47043375547,"artifactId":15689042617,
                "artifactZipSha256":"b"*64,"videoSha256":mp4_sha,
            },
        }
        return request, source

    def verify_fixture(self, request: dict, source: Path) -> dict:
        with (
            patch.object(finalize_from_evidence,"SOURCE_RUN_ID",47043375547),
            patch.object(finalize_from_evidence,"SOURCE_ARTIFACT_ID",15689042617),
            patch.object(finalize_from_evidence,"SOURCE_COMMIT_SHA","3"*40),
            patch.object(finalize_from_evidence,"SOURCE_ARTIFACT_SHA256","b"*64),
            patch.object(finalize_from_evidence,"SOURCE_REQUEST_SHA256","f"*64),
            patch.object(finalize_from_evidence,"SOURCE_MP4_SHA256",hashlib.sha256((source/"qa/episode.mp4").read_bytes()).hexdigest()),
            patch.object(finalize_from_evidence,"SOURCE_SHARD_RUN_ID",46860759664),
            patch.object(finalize_from_evidence,"EXPECTED_SEGMENTS",1),
            patch.object(finalize_from_evidence,"EXPECTED_FRAMES",2),
            patch.object(finalize_from_evidence,"ffprobe_stream_duration",side_effect=[63.291667,63.291]),
        ):
            return finalize_from_evidence.verify_evidence(source,artifact_digest="sha256:"+"b"*64,request=request)

    def test_source_artifact_and_all_media_fingerprints_are_verified_without_render(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            request, source = self.make_evidence_fixture(Path(directory))
            report=self.verify_fixture(request,source)
            self.assertEqual(report["segmentCount"],1)
            self.assertEqual(report["frameCount"],2)
            self.assertFalse(report["newInferenceInvoked"])
            self.assertFalse(report["newRenderInvoked"])
            self.assertEqual(report["qa"]["audioVideo"],"pass")

    def test_frame_visual_pass_is_read_from_canonical_report_when_legacy_flag_is_null(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            request, source = self.make_evidence_fixture(Path(directory))
            run_evidence_path=source/"run-evidence"/"run-evidence.json"
            run_evidence=json.loads(run_evidence_path.read_text(encoding="utf-8"))
            self.assertIsNone(run_evidence.get("frameVisualQaPassed"))
            report=self.verify_fixture(request,source)
            self.assertEqual(report["qa"]["frameVisual"],"pass")

    def test_frame_visual_failure_is_rejected_even_when_run_evidence_flags_are_otherwise_valid(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            request, source = self.make_evidence_fixture(Path(directory))
            frame_report_path=source/"qa"/"frame-visual-qa.json"
            frame_report=json.loads(frame_report_path.read_text(encoding="utf-8"))
            frame_report["status"]="fail"
            frame_report_path.write_text(json.dumps(frame_report),encoding="utf-8")
            with self.assertRaisesRegex(finalize_from_evidence.EvidenceError,"F033"):
                self.verify_fixture(request,source)

    def test_run_evidence_maps_frame_visual_status_to_boolean(self) -> None:
        root=Path(__file__).resolve().parents[1]
        workflow=(root/".github"/"workflows"/"run-episode.yml").read_text(encoding="utf-8")
        self.assertIn('"frameVisualQaPassed":report("frame-visual-qa.json").get("status") == "pass"',workflow)

    def test_evidence_dry_run_installs_ffprobe_before_verification(self) -> None:
        root=Path(__file__).resolve().parents[1]
        workflow=(root/".github"/"workflows"/"dry-run-finalize-from-evidence.yml").read_text(encoding="utf-8")
        self.assertIn("install -y --no-install-recommends ffmpeg",workflow)
        self.assertIn("command -v ffprobe",workflow)
        self.assertIn("FFPROBE_READY=PASS",workflow)

    def test_artifact_zip_digest_mismatch_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            request, source = self.make_evidence_fixture(Path(directory))
            with patch.object(finalize_from_evidence,"SOURCE_ARTIFACT_SHA256","b"*64):
                with self.assertRaisesRegex(finalize_from_evidence.EvidenceError,"F001"):
                    finalize_from_evidence.verify_evidence(source,artifact_digest="sha256:"+"c"*64,request=request)


    def test_letter_b_partial_resume_policy_consumes_real_run_history_fixture(self) -> None:
        request_path = ROOT / "episode-requests/letter-b-lesson-20261204.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        authorization = request["run_authorization"]
        fixture_path = ROOT / "tests/fixtures/letter-b-source-run-47314717547.json"
        fixture = json.loads(fixture_path.read_text(encoding="ascii"))
        source_run = fixture["run"]
        source_run_id = str(source_run["id"])

        self.assertEqual(episode_policy.request_digest(request_path), authorization["requestSha256"])
        self.assertEqual(
            (authorization["maxPreInferenceFailures"], authorization["maxRuns"],
             authorization["maxNewInferenceRuns"], authorization["maxRenderFailures"]),
            (8, 10, 3, 2),
        )

        history = request_run_history.summarize_history(
            [source_run],
            {source_run_id: fixture["logs"]},
            request_sha256=authorization["requestSha256"],
            prior_request_sha256s=[authorization["previousRequestSha256"]],
            request_id=request["id"],
            current_run_id="47999999999",
            max_pre_inference_failures=authorization["maxPreInferenceFailures"],
            reuse_shard_artifacts_from_run=authorization["reuseShardArtifactsFromRun"],
            max_render_failures=authorization["maxRenderFailures"],
            max_runs=authorization["maxRuns"],
            max_new_inference_runs=authorization["maxNewInferenceRuns"],
            count_resume_source_as_inference=authorization["countResumeSourceAsInference"],
        )
        self.assertTrue(history["priorInferenceStarted"])
        self.assertEqual(history["priorInferenceRunIds"], ["47314717547"])
        self.assertEqual(history["newInferenceRunCountBeforeRun"], 1)
        self.assertEqual(history["reasonCodes"], [])
        self.assertTrue(history["passed"])

        common = [
            sys.executable, str(ROOT / "scripts/studio/episode_policy.py"),
            "--request", str(request_path),
            "--script", str(ROOT / request["sourceScript"]),
            "--actor", "hosamhosaam5-ops",
            "--branch", "run/execute/letter-b-lesson-20261204",
            "--sha", "a" * 40,
            "--pre-inference-failures", str(history["preInferenceFailuresBeforeRun"]),
            "--request-run-count", str(history["matchedRunCount"]),
            "--new-inference-runs", str(history["newInferenceRunCountBeforeRun"]),
            "--main-head-sha", "a" * 40,
            "--mode", "dry-run",
        ]
        with tempfile.TemporaryDirectory() as directory:
            accepted_report = Path(directory) / "accepted.json"
            accepted = subprocess.run(
                common + ["--prior-inference-started", "--report", str(accepted_report)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            accepted_payload = json.loads(accepted_report.read_text(encoding="ascii"))

            omitted_report = Path(directory) / "omitted.json"
            omitted = subprocess.run(
                common + ["--report", str(omitted_report)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            omitted_payload = json.loads(omitted_report.read_text(encoding="ascii"))

        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        # Voice gate (2026-12-17): letter-B regeneration is blocked until its
        # 55 unverified words gain documented vocalized forms (S021), so the
        # resume policy now rejects on SCRIPT_SEMANTIC_INVALID alone; the
        # authorized resume source is still counted, which is what this
        # test guards. Evidence-only finalize does not use this policy.
        self.assertFalse(accepted_payload["passed"])
        self.assertEqual(accepted_payload["reasonCodes"], ["SCRIPT_SEMANTIC_INVALID"])
        self.assertNotIn("AUTHORIZED_RESUME_SOURCE_NOT_COUNTED", accepted_payload["reasonCodes"])
        self.assertNotIn("AUTHORIZED_RESUME_SOURCE_NOT_COUNTED", accepted.stdout)
        self.assertNotIn("AUTHORIZED_RESUME_SOURCE_NOT_COUNTED", accepted.stderr)
        self.assertEqual(omitted.returncode, 0, omitted.stdout + omitted.stderr)
        self.assertFalse(omitted_payload["passed"])
        self.assertIn("AUTHORIZED_RESUME_SOURCE_NOT_COUNTED", omitted_payload["reasonCodes"])

    def test_letter_b_resume_rejects_inference_missing_from_the_history_record(self) -> None:
        request_path = ROOT / "episode-requests/letter-b-lesson-20261204.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        authorization = request["run_authorization"]
        fixture_path = ROOT / "tests/fixtures/letter-b-source-run-47314717547.json"
        fixture = json.loads(fixture_path.read_text(encoding="ascii"))
        source_run_id = str(fixture["run"]["id"])
        history = request_run_history.summarize_history(
            [fixture["run"]],
            {source_run_id: fixture["identityOnlyLogs"]},
            request_sha256=authorization["requestSha256"],
            prior_request_sha256s=[authorization["previousRequestSha256"]],
            request_id=request["id"],
            current_run_id="47999999999",
            max_pre_inference_failures=authorization["maxPreInferenceFailures"],
            reuse_shard_artifacts_from_run=authorization["reuseShardArtifactsFromRun"],
            max_render_failures=authorization["maxRenderFailures"],
            max_runs=authorization["maxRuns"],
            max_new_inference_runs=authorization["maxNewInferenceRuns"],
            count_resume_source_as_inference=authorization["countResumeSourceAsInference"],
        )
        self.assertFalse(history["priorInferenceStarted"])
        self.assertIn("AUTHORIZED_RESUME_SOURCE_NOT_FOUND", history["reasonCodes"])
        self.assertFalse(history["passed"])

    def test_letter_b_resume_policy_reads_the_replacement_authorization_limits(self) -> None:
        request_path = ROOT / "episode-requests/letter-b-lesson-20261204.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        _, _, within_window = episode_policy.validate_request(
            request_path, ROOT / request["sourceScript"],
            actor="hosamhosaam5-ops",
            branch="run/execute/letter-b-lesson-20261204",
            expected_sha="a" * 40,
            pre_inference_failures=6,
            prior_inference_started=True,
            main_head_sha="a" * 40,
            request_run_count=7,
            new_inference_runs=1,
        )
        # Within every authorization limit, the only remaining rejection is
        # the voice gate blocking letter-B regeneration (S021) until its 55
        # unverified words are documented; see test_voice_gate.py.
        self.assertEqual(within_window, ["SCRIPT_SEMANTIC_INVALID"])
        _, _, too_many_pre_failures = episode_policy.validate_request(
            request_path, ROOT / request["sourceScript"],
            actor="hosamhosaam5-ops",
            branch="run/execute/letter-b-lesson-20261204",
            expected_sha="a" * 40,
            pre_inference_failures=9,
            prior_inference_started=True,
            main_head_sha="a" * 40,
            request_run_count=7,
            new_inference_runs=1,
        )
        self.assertIn("PRE_INFERENCE_FAILURE_LIMIT_REACHED", too_many_pre_failures)
        _, _, too_many_runs = episode_policy.validate_request(
            request_path, ROOT / request["sourceScript"],
            actor="hosamhosaam5-ops",
            branch="run/execute/letter-b-lesson-20261204",
            expected_sha="a" * 40,
            pre_inference_failures=6,
            prior_inference_started=True,
            main_head_sha="a" * 40,
            request_run_count=10,
            new_inference_runs=1,
        )
        self.assertIn("REQUEST_RUN_LIMIT_REACHED", too_many_runs)
        _, _, too_many_inference_runs = episode_policy.validate_request(
            request_path, ROOT / request["sourceScript"],
            actor="hosamhosaam5-ops",
            branch="run/execute/letter-b-lesson-20261204",
            expected_sha="a" * 40,
            pre_inference_failures=6,
            prior_inference_started=True,
            main_head_sha="a" * 40,
            request_run_count=7,
            new_inference_runs=3,
        )
        self.assertIn("NEW_INFERENCE_RUN_LIMIT_REACHED", too_many_inference_runs)

    def test_run_episode_workflow_passes_required_arguments_to_each_preflight_guard(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        lines = workflow.splitlines()

        def command_blocks(script_name: str) -> list[str]:
            blocks: list[str] = []
            for index, line in enumerate(lines):
                if f"python scripts/studio/{script_name}" not in line:
                    continue
                block = [line]
                cursor = index
                while block[-1].rstrip().endswith(chr(92)) and cursor + 1 < len(lines):
                    cursor += 1
                    block.append(lines[cursor])
                blocks.append("\n".join(block))
            return blocks

        required = {
            "privacy_policy.py": {"--mode", "--visibility", "--report"},
            "dry_run_guard.py": {"--runs-json", "--sha", "--branch"},
            "episode_policy.py": {
                "--request", "--script", "--actor", "--branch", "--sha",
                "--pre-inference-failures", "--request-run-count", "--new-inference-runs",
                "--main-head-sha", "--proof", "--mode", "--report",
            },
            "pipeline_dry_run.py": {
                "--request", "--actor", "--branch", "--sha", "--main-head-sha",
                "--pre-inference-failures", "--request-run-count", "--new-inference-runs",
                "--output-dir",
            },
            "verify_resume_artifacts.py": {
                "--repository", "--request", "--source-script", "--output-dir",
                "--report", "--github-output",
            },
        }
        for script_name, required_options in required.items():
            blocks = command_blocks(script_name)
            self.assertTrue(blocks, f"missing validator invocation: {script_name}")
            for block in blocks:
                for option in required_options:
                    self.assertIn(option, block, f"{script_name} missing {option}: {block}")

        history_args = workflow.split("HISTORY_ARGS=(", 1)[1].split(")", 1)[0]
        for option in ("--repository", "--request-sha", "--request-id", "--current-run-id", "--report"):
            self.assertIn(option, history_args)
        for option in (
            "--authorization-base-sha", "--prior-request-sha256",
            "--count-resume-source-as-inference", "--max-pre-inference-failures",
            "--max-render-failures", "--max-runs", "--max-new-inference-runs",
            "--reuse-shard-artifacts-from-run",
        ):
            self.assertIn(option, workflow)
        self.assertIn('python scripts/studio/request_run_history.py "${HISTORY_ARGS[@]}"', workflow)
        self.assertIn('PRIOR_INFERENCE: ${{ steps.history.outputs.prior_inference_started }}', workflow)
        self.assertIn('POLICY_PRIOR_INFERENCE_ARGS+=(--prior-inference-started)', workflow)
        self.assertIn('"${POLICY_PRIOR_INFERENCE_ARGS[@]}"', workflow)
        self.assertIn('PRIOR_INFERENCE_STARTED: ${{ steps.req.outputs.prior_inference_started }}', workflow)
        self.assertIn('PIPELINE_PRIOR_INFERENCE_ARGS+=(--prior-inference-started)', workflow)
        self.assertIn('"${PIPELINE_PRIOR_INFERENCE_ARGS[@]}"', workflow)

if __name__ == "__main__":
    unittest.main()
