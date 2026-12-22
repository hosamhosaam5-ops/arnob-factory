from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.studio.workflow_policy import validate


class WorkflowPolicyTests(unittest.TestCase):
    def make_root(self, workflow: str, filename: str = "sample.yml") -> Path:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        (root / "studio").mkdir()
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / "studio" / "free-services.json").write_text(
            json.dumps({
                "allowedActions": ["actions/checkout@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"],
                "allowedLocalActions": ["./.github/workflows/approved.yml"],
                "allowedRunnerLabels": ["ubuntu-latest"],
            }),
            encoding="utf-8",
        )
        (root / ".github" / "workflows" / filename).write_text(workflow, encoding="utf-8")
        return root

    def tearDown(self) -> None:
        if hasattr(self, "temp"):
            self.temp.cleanup()

    def test_approved_read_only_workflow_passes(self):
        root = self.make_root(
            "name: sample\non:\n  pull_request:\n    branches: [main]\n"
            "permissions:\n  contents: read\njobs:\n  test:\n"
            "    runs-on: ubuntu-latest\n    steps:\n"
            "      - uses: actions/checkout@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n"
        )
        self.assertEqual(validate(root), [])

    def test_unknown_action_fails_closed(self):
        root = self.make_root(
            "name: sample\non:\n  pull_request:\npermissions:\n  contents: read\n"
            "jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
            "      - uses: unapproved/action@v1\n"
            "      - name: named step\n        uses: another/unapproved@v2\n"
        )
        self.assertEqual(
            validate(root).count("action_not_allowlisted:.github/workflows/sample.yml"),
            2,
        )

    def test_write_permission_and_schedule_are_rejected(self):
        root = self.make_root(
            "name: sample\non:\n  schedule:\n    - cron: '0 0 * * *'\n"
            "permissions:\n  contents: write\njobs:\n"
            "  test:\n    runs-on: ubuntu-latest\n"
        )
        errors = validate(root)
        self.assertIn("write_permission_forbidden:.github/workflows/sample.yml", errors)
        self.assertIn("scheduled_workflow_forbidden:.github/workflows/sample.yml", errors)

    def test_unapproved_runner_is_rejected(self):
        root = self.make_root(
            "name: sample\non:\n  pull_request:\npermissions:\n  contents: read\n"
            "jobs:\n  test:\n    runs-on: macos-latest\n"
        )
        self.assertIn("runner_not_allowlisted:.github/workflows/sample.yml", validate(root))

    def test_cleanup_write_exception_is_scoped_to_one_workflow_and_branch_glob(self):
        workflow = (
            "name: cleanup\n"
            "on:\n"
            "  workflow_dispatch:\n"
            "  push:\n"
            "    branches:\n"
            "      - cleanup/**\n"
            "permissions:\n"
            "  contents: write\n"
            "  pull-requests: read\n"
            "jobs:\n"
            "  cleanup:\n"
            "    runs-on: ubuntu-latest\n"
        )
        root = self.make_root(workflow, "_cleanup-tmp-branches.yml")
        self.assertEqual(validate(root), [])

    def test_cleanup_write_exception_rejects_other_push_branches(self):
        workflow = (
            "name: cleanup\n"
            "on:\n"
            "  workflow_dispatch:\n"
            "  push:\n"
            "    branches:\n"
            "      - main\n"
            "permissions:\n"
            "  contents: write\n"
            "  pull-requests: read\n"
            "jobs:\n"
            "  cleanup:\n"
            "    runs-on: ubuntu-latest\n"
        )
        root = self.make_root(workflow, "_cleanup-tmp-branches.yml")
        self.assertIn(
            "write_permission_forbidden:.github/workflows/_cleanup-tmp-branches.yml",
            validate(root),
        )

    def test_run_episode_write_exception_is_scoped_to_run_branches(self):
        workflow = (
            "name: run\n"
            "on:\n"
            "  push:\n"
            "    branches: [run/**]\n"
            "permissions:\n"
            "  actions: read\n"
            "  contents: read\n"
            "jobs:\n"
            "  finalize:\n"
            "    permissions:\n"
            "      actions: read\n"
            "      contents: write\n"
            "  verify-logs:\n"
            "    permissions:\n"
            "      actions: read\n"
            "      contents: read\n"
            "  cleanup:\n"
            "    permissions:\n"
            "      contents: write\n"
        )
        root = self.make_root(workflow, "run-episode.yml")
        self.assertEqual(validate(root), [])

    def test_run_episode_write_exception_rejects_other_push_branches(self):
        workflow = (
            "name: run\n"
            "on:\n"
            "  push:\n"
            "    branches: [main]\n"
            "permissions:\n"
            "  actions: read\n"
            "  contents: read\n"
            "jobs:\n"
            "  finalize:\n"
            "    permissions:\n"
            "      actions: read\n"
            "      contents: write\n"
            "  cleanup:\n"
            "    permissions:\n"
            "      contents: write\n"
        )
        root = self.make_root(workflow, "run-episode.yml")
        self.assertIn("write_permission_forbidden:.github/workflows/run-episode.yml", validate(root))

    def test_archive_waits_for_source_run_completion_before_creating_release(self):
        repository_root = Path(__file__).resolve().parents[1]
        workflow = (repository_root / ".github" / "workflows" / "archive-episode.yml").read_text(encoding="utf-8")
        self.assertGreaterEqual(workflow.count("for attempt in $(seq 1 90)"), 2)
        self.assertIn("ARCHIVE_SOURCE_RUN_WAIT_PASS", workflow)
        self.assertIn("ARCHIVE_SOURCE_RUN_TIMEOUT", workflow)
        self.assertIn("ARCHIVE_FINALIZE_RUN_WAIT", workflow)
        self.assertIn("ARCHIVE_FINALIZE_RUN_TIMEOUT", workflow)
        self.assertIn('assert source.get("conclusion")=="success"', workflow)
        self.assertIn('assert final.get("conclusion")=="success"', workflow)

    def test_archive_episode_write_exception_is_scoped_to_finalizer_workflow_run(self):
        workflow = """name: archive
on:
  workflow_run:
    workflows: ["Finalize b-mini from verified render evidence"]
    types: [completed]
    branches: [finalize/**]
permissions:
  actions: read
  contents: write
jobs:
  archive-and-verify:
    runs-on: ubuntu-latest
"""
        root = self.make_root(workflow, "archive-episode.yml")
        self.assertEqual(validate(root), [])

    def test_archive_episode_write_exception_rejects_other_workflow_run_branches(self):
        workflow = """name: archive
on:
  workflow_run:
    workflows: ["Finalize b-mini from verified render evidence"]
    types: [completed]
    branches: [main]
permissions:
  actions: read
  contents: write
jobs:
  archive-and-verify:
    runs-on: ubuntu-latest
"""
        root = self.make_root(workflow, "archive-episode.yml")
        self.assertIn("write_permission_forbidden:.github/workflows/archive-episode.yml", validate(root))

    def test_publish_episode_write_exception_is_scoped_to_publish_branches(self):
        workflow = """name: publish
on:
  push:
    branches: [publish/**]
permissions:
  actions: read
  contents: write
jobs:
  publish:
    runs-on: ubuntu-latest
"""
        root = self.make_root(workflow, "publish-episode.yml")
        self.assertEqual(validate(root), [])

    def test_publish_episode_write_exception_rejects_other_branches(self):
        workflow = """name: publish
on:
  push:
    branches: [main]
permissions:
  actions: read
  contents: write
jobs:
  publish:
    runs-on: ubuntu-latest
"""
        root = self.make_root(workflow, "publish-episode.yml")
        self.assertIn("write_permission_forbidden:.github/workflows/publish-episode.yml", validate(root))

    def test_arnob_3d_proof1_write_exception_is_scoped_to_main_release(self):
        workflow = """name: proof1
on:
  pull_request:
    branches: [main]
  workflow_dispatch:
    inputs:
      create_release:
        type: boolean
permissions:
  contents: read
jobs:
  release-proof1:
    if: github.event_name == 'workflow_dispatch' && inputs.create_release && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      contents: write
"""
        root = self.make_root(workflow, "arnob-3d-proof1.yml")
        self.assertEqual(validate(root), [])
        root = self.make_root(
            workflow.replace("refs/heads/main", "refs/heads/feature"),
            "arnob-3d-proof1.yml",
        )
        self.assertIn(
            "write_permission_forbidden:.github/workflows/arnob-3d-proof1.yml",
            validate(root),
        )

    def test_arnob_3d_proof15_write_exception_is_scoped_to_main_release(self):
        workflow = """name: proof15
on:
  pull_request:
    branches: [main]
  workflow_dispatch:
    inputs:
      create_release:
        type: boolean
permissions:
  contents: read
jobs:
  release-proof15:
    if: github.event_name == 'workflow_dispatch' && inputs.create_release && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      contents: write
"""
        root = self.make_root(workflow, "arnob-3d-proof15.yml")
        self.assertEqual(validate(root), [])
        root = self.make_root(
            workflow.replace("refs/heads/main", "refs/heads/feature"),
            "arnob-3d-proof15.yml",
        )
        self.assertIn(
            "write_permission_forbidden:.github/workflows/arnob-3d-proof15.yml",
            validate(root),
        )

    def test_repository_policy_cli_output_is_ascii(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            ["python3", "scripts/studio/workflow_policy.py", "--root", str(root)],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(result.stdout.isascii())
        self.assertTrue(result.stderr.isascii())



    def test_finalize_from_evidence_write_exception_is_scoped_to_finalize_branches(self):
        workflow = (
            "name: finalize evidence\n"
            "on:\n"
            "  push:\n"
            "    branches: [finalize/**]\n"
            "permissions:\n"
            "  actions: read\n"
            "  contents: write\n"
            "jobs:\n"
            "  finalize:\n"
            "    runs-on: ubuntu-latest\n"
        )
        root = self.make_root(workflow, "finalize-from-evidence.yml")
        self.assertEqual(validate(root), [])

    def test_finalize_from_evidence_write_exception_rejects_other_push_branches(self):
        workflow = (
            "name: finalize evidence\n"
            "on:\n"
            "  push:\n"
            "    branches: [main]\n"
            "permissions:\n"
            "  actions: read\n"
            "  contents: write\n"
            "jobs:\n"
            "  finalize:\n"
            "    runs-on: ubuntu-latest\n"
        )
        root = self.make_root(workflow, "finalize-from-evidence.yml")
        self.assertIn(
            "write_permission_forbidden:.github/workflows/finalize-from-evidence.yml",
            validate(root),
        )


if __name__ == "__main__":
    unittest.main()
