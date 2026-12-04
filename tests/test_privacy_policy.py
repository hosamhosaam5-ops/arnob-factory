from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from studio.privacy_policy import (  # noqa: E402
    validate_policy_document,
    validate_public_operation,
    validate_review_artifact_policy,
)


def valid_policy() -> dict:
    return {
        "reviewArtifactsOnPublicRepo": True,
        "retentionDays": 14,
        "noPublicRelease": True,
        "noPublicBranch": True,
        "decidedAt": "2026-12-04",
        "basis": (
            "owner delegated decision; exposure: any signed-in GitHub user with the exact "
            "artifact URL can download; revocable"
        ),
    }


class PrivacyPolicyTests(unittest.TestCase):
    def test_missing_policy_is_rejected(self) -> None:
        self.assertTrue(validate_policy_document(None))

    def test_retention_sixty_is_rejected(self) -> None:
        policy = valid_policy()
        policy["retentionDays"] = 60
        self.assertIn("PRIVACY_RETENTION_LIMIT_EXCEEDED", validate_policy_document(policy))

    def test_release_without_owner_approval_is_rejected(self) -> None:
        reasons = validate_public_operation(valid_policy(), "release", False)
        self.assertIn("OWNER_APPROVAL_REQUIRED", reasons)

    def test_public_review_artifact_is_allowed_by_current_policy(self) -> None:
        self.assertEqual(validate_review_artifact_policy(valid_policy(), "public"), [])

    def test_owner_approval_does_not_override_explicit_no_public_release(self) -> None:
        reasons = validate_public_operation(valid_policy(), "release", True)
        self.assertIn("PUBLIC_RELEASE_DISABLED", reasons)

    def test_owner_approval_does_not_override_explicit_no_public_branch(self) -> None:
        reasons = validate_public_operation(valid_policy(), "branch", True)
        self.assertIn("PUBLIC_BRANCH_DISABLED", reasons)

    def test_owner_approval_allows_release_only_after_policy_is_opened(self) -> None:
        policy = valid_policy()
        policy["noPublicRelease"] = False
        self.assertEqual(validate_public_operation(policy, "release", True), [])

    def test_owner_approval_allows_branch_only_after_policy_is_opened(self) -> None:
        policy = valid_policy()
        policy["noPublicBranch"] = False
        self.assertEqual(validate_public_operation(policy, "branch", True), [])

    def test_missing_review_artifact_permission_is_rejected(self) -> None:
        policy = valid_policy()
        policy["reviewArtifactsOnPublicRepo"] = False
        self.assertIn(
            "PUBLIC_REVIEW_ARTIFACTS_NOT_APPROVED",
            validate_review_artifact_policy(policy, "public"),
        )


if __name__ == "__main__":
    unittest.main()
