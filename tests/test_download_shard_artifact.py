from __future__ import annotations

import unittest

from scripts.studio.download_shard_artifact import source_branch_matches


class SourceRunBranchTests(unittest.TestCase):
    def test_accepts_exact_non_retry_execution_branch(self):
        self.assertTrue(source_branch_matches("run/execute/episode-01", "episode-01"))

    def test_accepts_exact_numeric_retry_execution_branch(self):
        self.assertTrue(source_branch_matches("run/execute/retry-1/episode-01", "episode-01"))
        self.assertTrue(source_branch_matches("run/execute/retry-12/episode-01", "episode-01"))

    def test_rejects_unrecognized_nested_execution_branch(self):
        self.assertFalse(
            source_branch_matches("run/execute/arbitrary/episode-01", "episode-01")
        )
        self.assertFalse(
            source_branch_matches("run/execute/retry-1/extra/episode-01", "episode-01")
        )

    def test_rejects_wrong_request_identity(self):
        self.assertFalse(source_branch_matches("run/execute/retry-1/other", "episode-01"))

    def test_rejects_invalid_retry_number_and_prefix_suffix(self):
        for branch in (
            "run/execute/retry-0/episode-01",
            "run/execute/retry-x/episode-01",
            "xrun/execute/episode-01",
            "run/execute/episode-01-extra",
        ):
            with self.subTest(branch=branch):
                self.assertFalse(source_branch_matches(branch, "episode-01"))


if __name__ == "__main__":
    unittest.main()
