from __future__ import annotations

from pathlib import Path

from scripts.studio.archive_policy import validate_owner_approval


ROOT = Path(__file__).resolve().parents[1]
EPISODE_ID = "letter-b-mini-20261130"


def approval_record(*, approved: bool = True, approved_at: str | None = "2026-12-03T18:00:00+03:00") -> dict:
    return {
        "schemaVersion": 1,
        "policy": "owner-entered only",
        "records": [
            {
                "episodeId": EPISODE_ID,
                "approved_by_owner": approved,
                "approvalId": "owner-review-001" if approved else None,
                "approvedAt": approved_at,
            }
        ],
    }


def test_owner_approval_requires_true_flag() -> None:
    passed, code = validate_owner_approval(approval_record(approved=False), EPISODE_ID)
    assert not passed
    assert code == "OWNER_APPROVAL_FALSE"


def test_owner_approval_requires_timestamp() -> None:
    passed, code = validate_owner_approval(approval_record(approved_at=None), EPISODE_ID)
    assert not passed
    assert code == "APPROVAL_TIMESTAMP_MISSING"


def test_owner_approval_rejects_invalid_timestamp() -> None:
    passed, code = validate_owner_approval(approval_record(approved_at="not-a-date"), EPISODE_ID)
    assert not passed
    assert code == "APPROVAL_TIMESTAMP_INVALID"


def test_owner_approval_requires_timezone_aware_timestamp() -> None:
    passed, code = validate_owner_approval(approval_record(approved_at="2026-12-03T18:00:00"), EPISODE_ID)
    assert not passed
    assert code == "APPROVAL_TIMESTAMP_NOT_TIMEZONE_AWARE"


def test_owner_approval_accepts_owner_entered_timestamp() -> None:
    passed, code = validate_owner_approval(approval_record(), EPISODE_ID)
    assert passed
    assert code == "OWNER_APPROVAL_PASS"


def test_owner_approval_rejects_missing_or_duplicate_record() -> None:
    passed, code = validate_owner_approval({"records": []}, EPISODE_ID)
    assert not passed
    assert code == "APPROVAL_RECORD_NOT_UNIQUE"
    duplicate = approval_record()
    duplicate["records"].append(approval_record()["records"][0])
    passed, code = validate_owner_approval(duplicate, EPISODE_ID)
    assert not passed
    assert code == "APPROVAL_RECORD_NOT_UNIQUE"


def test_default_archive_workflow_has_no_public_release_or_artifacts_branch() -> None:
    workflow = (ROOT / ".github/workflows/archive-episode.yml").read_text(encoding="utf-8")
    assert "workflow_run:" in workflow
    assert "branches: [finalize/**]" in workflow
    assert "gh release create" not in workflow
    assert "refs/heads/artifacts/" not in workflow
    assert "artifacts/$EPISODE_ID" not in workflow
    assert "permissions.push" in workflow
    assert "PRIVATE_ARCHIVE_FALLBACK" in workflow
    assert "actions/artifacts/$SOURCE_ARTIFACT_ID" in workflow
    assert "expires_at" in workflow
    assert "studio/queue.json" in workflow
    assert "MANIFEST_ARTIFACT_ID" in workflow


def test_finalizer_does_not_create_public_archive_trigger_branch() -> None:
    workflow = (ROOT / ".github/workflows/finalize-from-evidence.yml").read_text(encoding="utf-8")
    assert "archive-request.json" not in workflow
    assert "refs/heads/archive/" not in workflow
    assert "actions/upload-artifact" in workflow
    assert "Delete finalize branch" in workflow


def test_public_release_and_artifacts_branch_are_behind_owner_approval_gate() -> None:
    workflow = (ROOT / ".github/workflows/publish-episode.yml").read_text(encoding="utf-8")
    approval = workflow.index("Validate current owner approval immediately before public writes")
    validator = workflow.index("python scripts/studio/archive_policy.py")
    release = workflow.index("gh release create")
    branch = workflow.index('refs/heads/$branch')
    assert "branches: [publish/**]" in workflow
    assert approval < validator < release < branch
    assert "studio/approvals.json?ref=main" in workflow


def test_automation_never_writes_owner_approvals_file() -> None:
    workflows = list((ROOT / ".github/workflows").glob("*.yml")) + list((ROOT / ".github/workflows").glob("*.yaml"))
    content = "\n".join(path.read_text(encoding="utf-8") for path in workflows)
    assert 'PUT "repos/$REPOSITORY/contents/studio/approvals.json"' not in content
    assert "create_file.*studio/approvals.json" not in content
    assert "update_file.*studio/approvals.json" not in content


def test_workflows_keep_logs_ascii_only() -> None:
    workflows = list((ROOT / ".github/workflows").glob("*.yml")) + list((ROOT / ".github/workflows").glob("*.yaml"))
    for workflow in workflows:
        assert not any("\u0600" <= char <= "\u06ff" for char in workflow.read_text(encoding="utf-8"))
