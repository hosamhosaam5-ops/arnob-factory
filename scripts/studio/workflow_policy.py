#!/usr/bin/env python3
"""Fail-closed static guard for GitHub Actions workflow permissions and allowlists."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ARABIC_RANGE = re.compile(r"[\u0600-\u06FF]")
USES = re.compile(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)", re.MULTILINE)
RUNS_ON = re.compile(r"^\s*runs-on:\s*(.+?)\s*$", re.MULTILINE)
WRITE_PERMISSION = re.compile(
    r"^\s*(?:permissions:\s*write-all|(?:actions|checks|contents|deployments|discussions|id-token|issues|packages|pages|pull-requests|repository-projects|security-events|statuses):\s*write)\s*(?:#.*)?$",
    re.MULTILINE,
)
SCHEDULE = re.compile(r"^\s*schedule:\s*$", re.MULTILINE)


def load_policy(root: Path) -> dict:
    policy_path = root / "studio" / "free-services.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    for key in ("allowedActions", "allowedLocalActions", "allowedRunnerLabels"):
        if not isinstance(policy.get(key), list) or not policy[key]:
            raise ValueError("invalid_service_policy")
    return policy


def workflow_files(root: Path) -> list[Path]:
    folder = root / ".github" / "workflows"
    return sorted({*folder.glob("*.yml"), *folder.glob("*.yaml")})


def _cleanup_write_exception_is_valid(path: Path, content: str) -> bool:
    if path.name != "_cleanup-tmp-branches.yml":
        return False
    if len(re.findall(r"^permissions:\s*$", content, re.MULTILINE)) != 1:
        return False
    expected_permissions = "permissions:\n  contents: write\n  pull-requests: read\n"
    if expected_permissions not in content:
        return False
    event_match = re.search(
        r"(?ms)^on:\n(.*?)(?=^[A-Za-z_][A-Za-z0-9_-]*:\s*$|\Z)",
        content,
    )
    if event_match is None:
        return False
    event_block = event_match.group(1)
    if re.findall(r"^  ([A-Za-z_][A-Za-z0-9_-]*):", event_block, re.MULTILINE) != [
        "workflow_dispatch", "push"
    ]:
        return False
    return re.search(
        r"(?m)^    branches:\s*\n      - cleanup/\*\*\s*$",
        event_block,
    ) is not None


def _push_write_exception_is_valid(path: Path, content: str, *, workflow_name: str, branch_glob: str) -> bool:
    if path.name != workflow_name or SCHEDULE.search(content):
        return False
    event_match = re.search(
        r"(?ms)^on:\n(.*?)(?=^[A-Za-z_][A-Za-z0-9_-]*:\s*$|\Z)",
        content,
    )
    if event_match is None:
        return False
    event_block = event_match.group(1)
    if re.findall(r"^  ([A-Za-z_][A-Za-z0-9_-]*):", event_block, re.MULTILINE) != ["push"]:
        return False
    if f"branches: [{branch_glob}]" not in event_block:
        return False
    if workflow_name == "run-episode.yml":
        required_blocks = (
            "permissions:\n  actions: read\n  contents: read\n",
            "    permissions:\n      actions: read\n      contents: write\n",
            "    permissions:\n      actions: read\n      contents: read\n",
            "    permissions:\n      contents: write\n",
        )
        return (
            all(block in content for block in required_blocks)
            and content.count("contents: write") == 2
            and len(re.findall(r"^\s*permissions:\s*$", content, re.MULTILINE)) == 4
        )
    if workflow_name in {"finalize-from-evidence.yml", "publish-episode.yml"}:
        required = "permissions:\n  actions: read\n  contents: write\n"
        return (
            required in content
            and content.count("contents: write") == 1
            and len(re.findall(r"^\s*permissions:\s*$", content, re.MULTILINE)) == 1
        )
    return False


def _archive_workflow_write_exception_is_valid(path: Path, content: str) -> bool:
    if path.name != "archive-episode.yml" or SCHEDULE.search(content):
        return False
    event_match = re.search(
        r"(?ms)^on:\n(.*?)(?=^[A-Za-z_][A-Za-z0-9_-]*:\s*$|\Z)",
        content,
    )
    if event_match is None:
        return False
    event_block = event_match.group(1)
    if re.findall(r"^  ([A-Za-z_][A-Za-z0-9_-]*):", event_block, re.MULTILINE) != ["workflow_run"]:
        return False
    if 'workflows: ["Finalize b-mini from verified render evidence"]' not in event_block:
        return False
    if "types: [completed]" not in event_block or "branches: [finalize/**]" not in event_block:
        return False
    required = "permissions:\n  actions: read\n  contents: write\n"
    return (
        required in content
        and content.count("contents: write") == 1
        and len(re.findall(r"^\s*permissions:\s*$", content, re.MULTILINE)) == 1
    )


def _arnob_3d_proof1_write_exception_is_valid(path: Path, content: str) -> bool:
    if path.name != "arnob-3d-proof1.yml" or SCHEDULE.search(content):
        return False
    event_match = re.search(
        r"(?ms)^on:\n(.*?)(?=^[A-Za-z_][A-Za-z0-9_-]*:\s*$|\Z)",
        content,
    )
    if event_match is None:
        return False
    event_block = event_match.group(1)
    if re.findall(r"^  ([A-Za-z_][A-Za-z0-9_-]*):", event_block, re.MULTILINE) != [
        "pull_request", "workflow_dispatch"
    ]:
        return False
    return (
        "permissions:\n  contents: read\n" in content
        and "    permissions:\n      contents: write\n" in content
        and content.count("contents: write") == 1
        and "github.event_name == 'workflow_dispatch' && inputs.create_release "
        "&& github.ref == 'refs/heads/main'" in content
    )


def _arnob_3d_proof15_write_exception_is_valid(path: Path, content: str) -> bool:
    if path.name != "arnob-3d-proof15.yml" or SCHEDULE.search(content):
        return False
    event_match = re.search(
        r"(?ms)^on:\n(.*?)(?=^[A-Za-z_][A-Za-z0-9_-]*:\s*$|\Z)",
        content,
    )
    if event_match is None:
        return False
    event_block = event_match.group(1)
    if re.findall(r"^  ([A-Za-z_][A-Za-z0-9_-]*):", event_block, re.MULTILINE) != [
        "pull_request", "workflow_dispatch"
    ]:
        return False
    return (
        "permissions:\n  contents: read\n" in content
        and "    permissions:\n      contents: write\n" in content
        and content.count("contents: write") == 1
        and "github.event_name == 'workflow_dispatch' && inputs.create_release "
        "&& github.ref == 'refs/heads/main'" in content
    )



def _write_permission_exception_is_valid(path: Path, content: str) -> bool:
    return (
        _arnob_3d_proof15_write_exception_is_valid(path, content)
        or _arnob_3d_proof1_write_exception_is_valid(path, content)
        or _cleanup_write_exception_is_valid(path, content)
        or _push_write_exception_is_valid(
            path, content, workflow_name="run-episode.yml", branch_glob="run/**"
        )
        or _archive_workflow_write_exception_is_valid(path, content)
        or _push_write_exception_is_valid(
            path, content, workflow_name="publish-episode.yml", branch_glob="publish/**"
        )
        or _push_write_exception_is_valid(
            path, content, workflow_name="finalize-from-evidence.yml", branch_glob="finalize/**"
        )
    )


def validate(root: Path) -> list[str]:
    policy = load_policy(root)
    actions = set(policy["allowedActions"])
    local_actions = set(policy["allowedLocalActions"])
    runners = set(policy["allowedRunnerLabels"])
    files = workflow_files(root)
    if not files:
        return ["no_workflow_files"]

    errors: list[str] = []
    for path in files:
        content = path.read_text(encoding="utf-8")
        relative = path.relative_to(root).as_posix()
        if ARABIC_RANGE.search(content):
            errors.append(f"workflow_contains_arabic:{relative}")
        if not re.search(r"^permissions:\s*$", content, re.MULTILINE):
            errors.append(f"missing_explicit_permissions:{relative}")
        if WRITE_PERMISSION.search(content) and not _write_permission_exception_is_valid(path, content):
            errors.append(f"write_permission_forbidden:{relative}")
        if SCHEDULE.search(content):
            errors.append(f"scheduled_workflow_forbidden:{relative}")

        for action in USES.findall(content):
            allowed = local_actions if action.startswith("./") else actions
            if action not in allowed:
                errors.append(f"action_not_allowlisted:{relative}")

        for value in RUNS_ON.findall(content):
            normalized = value.strip().strip("[]")
            labels = [item.strip().strip("'\"") for item in normalized.split(",")]
            if not labels or any(label not in runners for label in labels):
                errors.append(f"runner_not_allowlisted:{relative}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    try:
        errors = validate(args.root.resolve())
    except (OSError, ValueError, json.JSONDecodeError):
        print("WORKFLOW_POLICY_RESULT status=ERROR code=POLICY_INPUT_INVALID")
        return 2
    if errors:
        print(f"WORKFLOW_POLICY_RESULT status=FAIL violations={len(errors)}")
        for item in errors:
            print("WORKFLOW_POLICY_VIOLATION code=" + item.split(":", 1)[0])
        return 1
    files = workflow_files(args.root.resolve())
    print(f"WORKFLOW_POLICY_RESULT status=PASS workflows={len(files)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
