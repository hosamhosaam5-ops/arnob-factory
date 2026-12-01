# ARNOB STUDIO Runbook

## Operating boundary
- Zero spend. No billing changes, new secrets, external uploads, publication or third-party integrations.
- No scheduled workflows. Main changes only through branch -> PR -> green CI -> squash merge.
- Do not relax QA thresholds or change source PCM/model fingerprints.
- All repository artifacts and Actions logs are public. Keep logs ASCII and do not print dialogue, subtitles or transcripts.

## Request and dry-run
1. Add a request under `episode-requests/` using the checked-in schema.
2. Keep `approved_by_owner=false`. Run authorization is separate from publication approval and records the explicit run instruction and PR number.
3. Confirm sourceScript, segment count, format and duration. The estimator calculates speech time from the 8-sample ALIF calibration, then adds the renderer's fixed 0.20-second inter-segment gaps.
4. Push to `run/dry-run/<request-key>`. The workflow validates schema, allowlist, run cap, adapter, PCM references, model hashes, director outputs, duration, publish metadata, launch inspection, ASCII logs and zero inference/render.
5. b-mini execution additionally requires successful b-mini and short-template dry-runs for the same commit SHA and exact request hashes, plus both main CI workflows green on that SHA.
6. Only `run/execute/b-mini` is accepted for the first real run. The workflow rejects attempts other than run_attempt=1 and verifies all gates before model downloads.

## Review and archive
Inspect silence, seed, peak, fingerprints, shard and renderer times, LUFS before/after, A/V difference, audio/video QA, frame QA and advisory WER. A package marked `ready-for-owner-review` is not publication approval. `approved_by_owner` remains false and external upload remains disabled.

On success, the archive workflow verifies source-run identity and fingerprints, creates a GitHub Release and an `artifacts/<id>` branch, downloads them again and checks hashes. Archive trigger branches must be deleted and confirmed HTTP 404.

## Failure and resume
- QA failure: record the exact error and stop; no retry.
- Setup failure: at most three temporary setup attempts, never counted as production inference.
- Resume only from a complete checkpoint for the same SHA and shard; verify PCM, model and media fingerprints.
- Never delete successful products or evidence artifacts. Authorized incident log deletion must record run ID, measured codepoint count, DELETE result and verified 404.
