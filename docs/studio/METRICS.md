# GitHub Actions metrics — read 2026-11-29

Source: GitHub REST API `GET /repos/hosamhosaam5-ops/arnob-factory/actions/runs?per_page=100&page={1,2}`; 178 runs were returned across 20 workflow IDs. For each run, elapsed seconds were calculated from API fields `run_started_at` to `updated_at`, summed by `workflow_id`, and converted to minutes.

Important interpretation:
- These are **workflow wall-elapsed minutes**, not a sum of parallel job CPU/runner durations. The API's per-run timing endpoint was separately checked for run 46254580358, run 46130035251 and run 46250263612; returned Ubuntu billable `total_ms=0` in each sample.
- Repository metadata at read time said `private=false`, `visibility=public`. GitHub's official policy says standard GitHub-hosted runners are free for public repositories. Therefore the effective included-minute threshold is not consumed by these standard public-runner jobs and no 70% warning is applicable while the repository remains public.
- If the repository becomes private, GitHub's included compute usage depends on the owner's plan. Official billing documentation read on 2026-11-29 lists GitHub Free included compute as $12/month and says usage is calculated using runner rates; the official guide equates $300 with 50,000 standard Linux minutes. That is approximately 2,000 Linux-equivalent minutes for $12, so 70% is approximately 1,400 minutes, **conditional on GitHub Free and standard Linux rate**. The repository owner's billing plan is not exposed by this repository API and is not verified.
- The warning trigger is thus: public repo = N/A/free standard runner; private repo = plan must be confirmed, then alert at 70% of that plan's compute allowance. No spending, billing settings, or budgets were changed.

| Workflow ID | Run count | Success | Failed | API elapsed minutes | Billing state |
|---:|---:|---:|---:|---:|---|
| 432141211 | 4 | 1 | 3 | 6.43 | Public standard runner: free |
| 432179216 | 6 | 4 | 2 | 1.43 | Public standard runner: free |
| 432180881 | 3 | 1 | 2 | 10.52 | Public standard runner: free |
| 432214504 | 99 | 67 | 32 | 59.05 | Public standard runner: free |
| 432215617 | 8 | 1 | 7 | 33.08 | Public standard runner: free |
| 433208907 | 3 | 1 | 2 | 11.42 | Public standard runner: free |
| 433521068 | 2 | 1 | 1 | 1.72 | Public standard runner: free |
| 433568488 | 1 | 1 | 0 | 0.42 | Public standard runner: free |
| 433677144 | 3 | 1 | 2 | 1.23 | Public standard runner: free |
| 433695449 | 4 | 1 | 3 | 0.83 | Public standard runner: free |
| 433715951 | 22 | 17 | 4 | 33.42 | Public standard runner: free |
| 433718747 | 1 | 0 | 1 | 4.25 | Public standard runner: free |
| 434110439 | 1 | 1 | 0 | 4.95 | Public standard runner: free |
| 434115141 | 1 | 1 | 0 | 0.28 | Public standard runner: free |
| 434392690 | 9 | 2 | 6 | 346.73 | Public standard runner: free |
| 434501550 | 2 | 1 | 1 | 0.32 | Public standard runner: free |
| 434507405 | 2 | 1 | 1 | 0.27 | Public standard runner: free |
| 434525897 | 3 | 1 | 2 | 0.50 | Public standard runner: free |
| 434530162 | 3 | 1 | 2 | 0.30 | Public standard runner: free |
| 434535294 | 1 | 1 | 0 | 0.17 | Public standard runner: free |

**Totals:** 178 runs, 103 successes, 70 failures, and 517.32 workflow wall-elapsed minutes. Five runs were cancelled/skipped/neutral or otherwise not successful/failed. Totals can differ from the billing metric because parallel jobs share elapsed windows.

Official sources read 2026-11-29:
- GitHub Actions billing and usage: https://docs.github.com/en/actions/concepts/billing-and-usage
- GitHub Actions billing / included compute usage: https://docs.github.com/en/billing/concepts/product-billing/github-actions
- GitHub plan included allowances: https://docs.github.com/en/get-started/learning-about-github/githubs-plans

No scheduled workflow was added or activated.
