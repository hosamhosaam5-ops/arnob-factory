# GitHub Actions metrics — refreshed 2026-11-30

**Source:** GitHub REST API `GET /repos/hosamhosaam5-ops/arnob-factory/actions/runs?per_page=100&page={1,2,3}`; all 269 returned run records were read (269 unique IDs) across 22 workflow IDs. For each run, elapsed wall time was calculated as `updated_at - run_started_at`, summed by workflow ID and converted to minutes.

**Important:** these figures are workflow wall-elapsed time, not billable runner minutes and not summed parallel job execution. The API's per-run usage endpoint was separately sampled on runs 46254580358, 46130035251 and 46250263612; those samples returned Ubuntu billable `total_ms=0`. Do not interpret the current 571.24 wall-elapsed minutes as a bill or monthly compute quota.

Repository metadata read 2026-11-29: `private=false`, `visibility=public`. Official GitHub documentation states that standard GitHub-hosted runner use is free for public repositories. Therefore the 70% allowance warning is **not applicable while this repository remains public** for standard runner jobs. If it becomes private, the included compute allowance depends on the owner's plan, which this repository API does not expose. Official docs read 2026-11-29 describe GitHub Free included compute as $12/month and use a standard Linux equivalent rate; this implies approximately 2,000 standard Linux minutes and a conditional 70% line of approximately 1,400 minutes only for that plan/rate. It is not verified that the owner's plan is Free, so that conditional threshold is not applied to this public repository. No billing settings, budgets or spending were changed.

| Workflow ID | Workflow | Runs | Success | Failure | Cancelled | API wall minutes |
|---:|---|---:|---:|---:|---:|---:|
| 432141211 | .github/workflows/character-episode-v1.yml | 4 | 1 | 3 | 0 | 6.43 |
| 432179216 | character unit checks | 6 | 4 | 2 | 0 | 1.43 |
| 432180881 | character episode v2 CPU render | 3 | 1 | 2 | 0 | 10.52 |
| 432214504 | letter-card unit and syntax checks | 147 | 90 | 52 | 5 | 89.28 |
| 432215617 | letter-card SILMA and render pipeline | 8 | 1 | 7 | 0 | 33.08 |
| 433208907 | SILMA chunk 03 recalibration and bounded seed trials | 3 | 1 | 2 | 0 | 11.42 |
| 433521068 | SILMA chunk 03 replacement preflight | 2 | 1 | 1 | 0 | 1.72 |
| 433568488 | Alif | 1 | 1 | 0 | 0 | 0.42 |
| 433677144 | Temporary Alif v1 binary persistence | 3 | 1 | 2 | 0 | 1.23 |
| 433695449 | Persist approved SILMA reference assets | 4 | 1 | 3 | 0 | 0.83 |
| 433715951 | Unified episode pull-request preflight (dry run only) | 61 | 31 | 23 | 7 | 54.50 |
| 433718747 | Temporary chunk-03 auto-seed verification | 1 | 0 | 1 | 0 | 4.25 |
| 434110439 | Temporary SILMA auto-seed 8 trial (chunk-03) | 1 | 1 | 0 | 0 | 4.95 |
| 434115141 | Temporary cleanup of owner-authorized auto-seed branches | 1 | 1 | 0 | 0 | 0.28 |
| 434392690 | .github/workflows/studio-asr-smoke.yml | 9 | 2 | 6 | 1 | 346.73 |
| 434501550 | One-time approved ASR log removal | 2 | 1 | 1 | 0 | 0.32 |
| 434507405 | One-time cancellation of duplicate ASR run | 2 | 1 | 1 | 0 | 0.27 |
| 434525897 | One-time CC0 audio import | 3 | 1 | 2 | 0 | 0.50 |
| 434530162 | Remove one-time ASR log verifier | 3 | 1 | 2 | 0 | 0.30 |
| 434535294 | One-time cancel superseded PR preflight | 1 | 1 | 0 | 0 | 0.17 |
| 434997981 | Audio reference mix measurement | 3 | 2 | 1 | 0 | 1.93 |
| 435005520 | Renderer shard and checkpoint validation | 1 | 0 | 1 | 0 | 0.68 |

**Totals:** 269 runs, 144 successful, 112 failed, 13 cancelled, 0 other/non-final, 571.24 wall-elapsed minutes across completed runs. The 22 workflow counts reconcile to the 269 unique API records.

## Production pipeline invariant

- Workflow ID: `432215617`.
- Actual API runs: exactly 8, numbered #1–#8. Runs #1–#7 failed; run #8 (`46130035251`) succeeded on `3177f6a3e9917e2f4d37cc43f0a1865a4da60d71`.
- No additional production invocation was initiated during Part 2.
- The 147 runs of workflow `432214504` are validation/unit checks, not the production pipeline. The 61 runs of `433715951` are explicitly dry-run PR preflights.

Official sources read 2026-11-29:
- https://docs.github.com/en/actions/concepts/billing-and-usage
- https://docs.github.com/en/billing/concepts/product-billing/github-actions
- https://docs.github.com/en/get-started/learning-about-github/githubs-plans

No scheduled workflow was added or enabled. The daily delivery plan remains documentation only.
