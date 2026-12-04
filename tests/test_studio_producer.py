from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from studio.automation_guard import violations  # noqa: E402
from studio.producer import (  # noqa: E402
    build_status,
    validate_approvals,
    validate_queue,
    validate_transition,
)
from studio.service_guard import validate as validate_services  # noqa: E402


class ProducerTests(unittest.TestCase):
    def test_queue_shape_and_alif_release(self) -> None:
        queue = json.loads((ROOT / "studio" / "queue.json").read_text())
        self.assertEqual(validate_queue(queue), [])
        alif = next(
            episode
            for episode in queue["episodes"]
            if episode["episodeId"] == "letter-alif"
        )
        self.assertTrue(alif["status"] == "نُفِّذت")
        self.assertTrue(alif["releaseUrl"].endswith("/alif-episode-v1"))

    def test_sequence_counts(self) -> None:
        queue = json.loads((ROOT / "studio" / "queue.json").read_text())
        sequence = {item["series"]: item for item in queue["sequence"]}
        expected = [28, 26, 10, 10]
        series = (
            "arabic-letters",
            "english-letters",
            "arabic-numbers",
            "english-numbers",
        )
        actual = [len(sequence[item]["items"]) for item in series]
        self.assertEqual(actual, expected)

    def test_transition_requires_matching_owner_record(self) -> None:
        self.assertEqual(validate_transition("مخططة", "بحث"), [])
        self.assertTrue(validate_transition("مخططة", "إنتاج"))
        self.assertTrue(validate_transition("QA", "جاهزة للنشر"))
        approval = {
            "approved_by_owner": True,
            "approvalId": "owner-approved-001",
            "approvedAt": "2026-11-29T20:00:00Z",
        }
        self.assertEqual(validate_transition("QA", "جاهزة للنشر", approval), [])

    def test_approval_records_enforce_owner_signature_fields(self) -> None:
        approvals = json.loads((ROOT / "studio" / "approvals.json").read_text())
        self.assertEqual(validate_approvals(approvals), [])
        valid = {
            "episodeId": "episode-001",
            "approved_by_owner": True,
            "approvalId": "owner-approved-001",
            "approvedAt": "2026-11-29T20:00:00Z",
        }
        self.assertEqual(validate_approvals({"records": [valid]}), [])
        invalid = dict(valid, approvalId=None)
        self.assertTrue(validate_approvals({"records": [invalid]}))

    def test_scripts_and_workflows_do_not_write_owner_approval_or_ready_state(self):
        suffixes = {".py", ".js", ".mjs", ".sh", ".yml", ".yaml"}
        paths = [
            path
            for root in (ROOT / "scripts", ROOT / ".github" / "workflows")
            for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in suffixes
        ]
        self.assertEqual(violations(paths), [])

    def test_service_guard_accepts_current_workflows(self) -> None:
        policy = json.loads((ROOT / "studio" / "free-services.json").read_text())
        workflows = list((ROOT / ".github" / "workflows").glob("*.yml"))
        self.assertEqual(validate_services(workflows, policy), [])

    def test_run_episode_passes_authorized_pre_inference_failure_limit(self) -> None:
        workflow = (ROOT / ".github" / "workflows" / "run-episode.yml").read_text(encoding="utf-8")
        self.assertIn(
            'echo "max_pre_inference_failures=$MAX_PRE_FAILURES"',
            workflow,
        )
        self.assertIn('} >> "$GITHUB_OUTPUT"', workflow)
        self.assertIn(
            "MAX_PRE_FAILURES: ${{ steps.history.outputs.max_pre_inference_failures }}",
            workflow,
        )

    def test_service_guard_rejects_unlisted_action_and_schedule(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.yml"
            path.write_text(
                "on:\n"
                "  schedule:\n"
                "    - cron: '0 0 * * *'\n"
                "jobs:\n"
                "  x:\n"
                "    runs-on: windows-latest\n"
                "    steps:\n"
                "      - uses: unlisted/action@main\n",
                encoding="utf-8",
            )
            policy = json.loads(
                (ROOT / "studio" / "free-services.json").read_text()
            )
            self.assertTrue(validate_services([path], policy))

    def test_status_snapshot_is_data_only(self) -> None:
        queue = json.loads((ROOT / "studio" / "queue.json").read_text())
        status = build_status(
            queue, [{"id": 46130035251, "conclusion": "success"}]
        )
        self.assertIn("46130035251", status)
        self.assertIn(f"Episode count: {len(queue['episodes'])}", status)

    def test_service_guard_cli_output_has_no_arabic(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "studio" / "service_guard.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())

    def test_automation_guard_cli_output_has_no_arabic(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "studio" / "automation_guard.py"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())

    def test_launch_gate_failure_output_has_no_arabic(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "launch_gate.py"),
                "--episode-id",
                "episode-001",
                "--brief",
                "missing-brief.json",
                "--script",
                "missing-script.json",
                "--shot-list",
                "missing-shot-list.json",
                "--bundle-manifest",
                "missing-bundle.json",
                "--approval",
                "missing-approval.json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())


if __name__ == "__main__":
    unittest.main()
