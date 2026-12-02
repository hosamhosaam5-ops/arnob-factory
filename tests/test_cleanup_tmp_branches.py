from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from scripts.studio.cleanup_tmp_branches import (
    CleanupError, branch_creation_times, select_stale_branches, validate_delete_result,
)


class CleanupTmpBranchesTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 30, 20, 0, 0, tzinfo=timezone.utc)

    def date(self, age_seconds: int) -> str:
        value = self.now - timedelta(seconds=age_seconds)
        return value.isoformat().replace("+00:00", "Z")

    def test_deleted_branch_http_404_is_idempotent_after_verified_404(self):
        self.assertEqual(
            validate_delete_result(
                1, "HTTP/2 404 Not Found\\n",
                1, "HTTP/2 404 Not Found\\n",
            ),
            (404, 404),
        )

    def test_delete_http_422_is_idempotent_only_when_get_confirms_404(self):
        self.assertEqual(
            validate_delete_result(
                1, "HTTP/2 422 Unprocessable Entity\\n",
                1, "HTTP/2 404 Not Found\\n",
            ),
            (422, 404),
        )
        with self.assertRaises(CleanupError):
            validate_delete_result(
                1, "HTTP/2 422 Unprocessable Entity\\n",
                0, "HTTP/2 200 OK\\n",
            )

    def test_deleted_branch_http_404_is_idempotent_after_verified_404(self):
        self.assertEqual(
            validate_delete_result(
                1, "HTTP/2 404 Not Found\\n",
                1, "HTTP/2 404 Not Found\\n",
            ),
            (404, 404),
        )

    def test_delete_http_422_is_idempotent_only_when_get_confirms_404(self):
        self.assertEqual(
            validate_delete_result(
                1, "HTTP/2 422 Unprocessable Entity\\n",
                1, "HTTP/2 404 Not Found\\n",
            ),
            (422, 404),
        )
        with self.assertRaises(CleanupError):
            validate_delete_result(
                1, "HTTP/2 422 Unprocessable Entity\\n",
                0, "HTTP/2 200 OK\\n",
            )

    def test_selects_only_old_tmp_and_run_branches_without_open_prs(self):
        branches = [
            {"name": "tmp/old", "createdAt": self.date(7200)},
            {"name": "run/old", "createdAt": self.date(7201)},
            {"name": "tmp/open-pr", "createdAt": self.date(9000)},
            {"name": "run/young", "createdAt": self.date(3599)},
            {"name": "feature/old", "createdAt": self.date(9000)},
        ]
        selected = select_stale_branches(branches, {"tmp/open-pr"}, self.now)
        self.assertEqual(selected, [("run/old", 7201), ("tmp/old", 7200)])

    def test_one_hour_boundary_is_not_old_enough(self):
        branches = [{"name": "tmp/boundary", "createdAt": self.date(3600)}]
        self.assertEqual(select_stale_branches(branches, set(), self.now), [])

    def test_open_pull_request_excludes_old_branch(self):
        branches = [{"name": "run/active", "createdAt": self.date(5000)}]
        self.assertEqual(select_stale_branches(branches, {"run/active"}, self.now), [])

    def test_missing_creation_event_is_not_treated_as_old(self):
        branches = [{"name": "tmp/unknown", "createdAt": None}]
        self.assertEqual(select_stale_branches(branches, set(), self.now), [])

    def test_branch_creation_uses_latest_matching_create_event(self):
        events = [
            {
                "type": "CreateEvent",
                "created_at": self.date(7200),
                "payload": {"ref_type": "branch", "ref": "tmp/recreated"},
            },
            {
                "type": "CreateEvent",
                "created_at": self.date(300),
                "payload": {"ref_type": "branch", "ref": "tmp/recreated"},
            },
            {
                "type": "PushEvent",
                "created_at": self.date(9000),
                "payload": {"ref": "tmp/not-create"},
            },
            {
                "type": "CreateEvent",
                "created_at": self.date(9000),
                "payload": {"ref_type": "tag", "ref": "tmp/tag"},
            },
        ]
        self.assertEqual(
            branch_creation_times(events),
            {"tmp/recreated": self.date(300)},
        )


if __name__ == "__main__":
    unittest.main()
