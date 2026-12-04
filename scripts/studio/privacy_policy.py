from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

DEFAULT_POLICY = Path("studio/privacy-policy.json")
EXPECTED_FIELDS = {
    "reviewArtifactsOnPublicRepo",
    "retentionDays",
    "noPublicRelease",
    "noPublicBranch",
    "decidedAt",
    "basis",
}
EXPECTED_BASIS = (
    "owner delegated decision; exposure: any signed-in GitHub user with the exact "
    "artifact URL can download; revocable"
)


def validate_policy_document(policy: Any) -> list[str]:
    reasons: list[str] = []
    if not isinstance(policy, dict):
        return ["PRIVACY_POLICY_OBJECT_REQUIRED"]
    if set(policy) != EXPECTED_FIELDS:
        reasons.append("PRIVACY_POLICY_FIELDS_INVALID")
    if policy.get("reviewArtifactsOnPublicRepo") is not True:
        reasons.append("PUBLIC_REVIEW_ARTIFACTS_NOT_APPROVED")
    retention = policy.get("retentionDays")
    if (
        not isinstance(retention, int)
        or isinstance(retention, bool)
        or not 1 <= retention <= 14
    ):
        reasons.append("PRIVACY_RETENTION_LIMIT_EXCEEDED")
    for field, reason in (
        ("noPublicRelease", "PUBLIC_RELEASE_POLICY_FLAG_INVALID"),
        ("noPublicBranch", "PUBLIC_BRANCH_POLICY_FLAG_INVALID"),
    ):
        if type(policy.get(field)) is not bool:
            reasons.append(reason)
    if policy.get("decidedAt") != "2026-12-04":
        reasons.append("PRIVACY_POLICY_DECISION_DATE_INVALID")
    if policy.get("basis") != EXPECTED_BASIS:
        reasons.append("PRIVACY_POLICY_BASIS_INVALID")
    return sorted(set(reasons))


def validate_review_artifact_policy(policy: Any, visibility: str) -> list[str]:
    reasons = validate_policy_document(policy)
    if visibility not in {"public", "private"}:
        reasons.append("REPOSITORY_VISIBILITY_INVALID")
    elif visibility == "public" and (
        not isinstance(policy, dict)
        or policy.get("reviewArtifactsOnPublicRepo") is not True
    ):
        reasons.append("PUBLIC_REVIEW_ARTIFACTS_NOT_APPROVED")
    return sorted(set(reasons))


def validate_public_operation(
    policy: Any, operation: str, approved_by_owner: bool
) -> list[str]:
    reasons = validate_policy_document(policy)
    if operation not in {"release", "branch"}:
        reasons.append("PUBLIC_OPERATION_INVALID")
        return sorted(set(reasons))
    if approved_by_owner is not True:
        reasons.append("OWNER_APPROVAL_REQUIRED")
    if isinstance(policy, dict):
        if operation == "release" and policy.get("noPublicRelease") is True:
            reasons.append("PUBLIC_RELEASE_DISABLED")
        if operation == "branch" and policy.get("noPublicBranch") is True:
            reasons.append("PUBLIC_BRANCH_DISABLED")
    return sorted(set(reasons))


def load_policy(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("PRIVACY_POLICY_OBJECT_REQUIRED")
    return value


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--mode", choices=("review", "release", "branch"), required=True)
    parser.add_argument("--visibility", choices=("public", "private"))
    parser.add_argument("--approved-by-owner", choices=("true", "false"), default="false")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    try:
        policy = load_policy(args.policy)
    except (OSError, ValueError, json.JSONDecodeError):
        policy = None

    if args.mode == "review":
        reasons = (
            ["REPOSITORY_VISIBILITY_REQUIRED"]
            if args.visibility is None
            else validate_review_artifact_policy(policy, args.visibility)
        )
    else:
        reasons = validate_public_operation(
            policy, args.mode, args.approved_by_owner == "true"
        )

    report = {
        "schemaVersion": 1,
        "mode": args.mode,
        "status": "pass" if not reasons else "fail",
        "reasons": reasons,
        "retentionDays": policy.get("retentionDays") if isinstance(policy, dict) else None,
        "approvedByOwner": args.approved_by_owner == "true",
    }
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2) + chr(10),
            encoding="ascii",
        )

    if reasons:
        print(f"PRIVACY_POLICY_REJECT mode={args.mode} reasons={','.join(reasons)}")
        return 2
    if args.mode == "review":
        print(
            f"PRIVACY_REVIEW_ARTIFACT_POLICY_PASS visibility={args.visibility} "
            f"retention_days={policy['retentionDays']}"
        )
    else:
        print(f"PUBLIC_{args.mode.upper()}_POLICY_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
