from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from scripts.studio.cleanup_tmp_branches import select_stale_branches


class CleanupTmpBranchesTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 30, 20, 0, 0, tzinfo=timezone.utc)

    def date(self, age_seconds: int) -> str:
        value = self.now - timedelta(seconds=age_seconds)
        return value.isoformat().replace("+00:00", "Z")

    def test_selects_only_old_tmp_and_run_branches_without_open_prs(self):
        branches = [
            {"name": "tmp/old", "commitDate": self.date(7200)},
            {"name": "run/old", "commitDate": self.date(7201)},
            {"name": "tmp/open-pr", "commitDate": self.date(9000)},
            {"name": "run/young", "commitDate": self.date(3599)},
            {"name": "feature/old", "commitDate": self.date(9000)},
        ]
        selected = select_stale_branches(branches, {"tmp/open-pr"}, self.now)
        self.assertEqual(
            selected,
            [("run/old", 7201), ("tmp/old", 7200)],
        )

    def test_one_hour_boundary_is_not_old_enough(self):
        branches = [{"name": "tmp/boundary", "commitDate": self.date(3600)}]
        self.assertEqual(select_stale_branches(branches, set(), self.now), [])

    def test_open_pull_request_excludes_old_branch(self):
        branches = [{"name": "run/active", "commitDate": self.date(5000)}]
        self.assertEqual(
            select_stale_branches(branches, {"run/active"}, self.now),
            [],
        )

    def test_invalid_or_missing_commit_date_is_skipped(self):
        branches = [
            {"name": "tmp/missing", "commitDate": None},
            {"name": "run/invalid", "commitDate": "not-a-date"},
        ]
        self.assertEqual(select_stale_branches(branches, set(), self.now), [])


if __name__ == "__main__":
    unittest.main()
