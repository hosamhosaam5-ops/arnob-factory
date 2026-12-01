# Contributing

1. Read current main SHA and `docs/studio/PROGRESS.md` before changes.
2. Use a scoped branch from current main; never push directly to main.
3. Add positive and negative tests for every validator, guard, workflow and log scanner.
4. Run unit, syntax, Ruff, contract, Actionlint and relevant dry-run checks.
5. Open a PR; require green CI and review the complete diff before squash merge.
6. Preserve approved PCM references, model weights and fingerprints. Never alter thresholds to force a pass.
7. Use only permitted licenses. LGPL/GPL tools must remain separate executables; CC-BY assets require complete attribution.
8. Do not add schedules, external upload, publication, billing or new secrets.
9. Do not print dialogue, Arabic subtitles or transcripts in Actions logs. Logs must be ASCII-only.
