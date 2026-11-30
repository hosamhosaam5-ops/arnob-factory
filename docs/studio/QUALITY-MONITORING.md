# Quality and monitoring — 2026-11-30

## Raw voice gate before music

The source voice is measured before any music is mixed. The measurement uses the raw WAV and keeps the strict house limits:
- Longest internal low-level run: strictly less than 0.5 s at -50 dBFS, with the existing 0.02 s detector minimum.
- Raw sample peak: strictly less than 0.95.
- Seed selection remains stricter: internal silence strictly less than 0.45 s and peak strictly less than 0.95.
- Video QA remains at 0.5 s maximum silence and 0.15 s maximum A/V duration difference. These are unchanged.

The regression test_voice_gap_rejected_even_if_music_fills_mixed_output inserts a 0.6 s gap into a synthetic raw voice track and layers music beneath it. The test records that the raw voice fails its silence gate even when the mixed track's measured gap falls below 0.5 s. The source gate remains failed; the music bed cannot conceal a raw-voice defect.

## Fixed Run 8 reference measurement

Source: immutable ALIF Run 8 artifact 15257366397; reference-mix measurement run 46314019551; output artifact 15330763997.

| Measurement | Observed | Gate | Result |
|---|---:|---:|---|
| Raw voice integrated loudness | -20.2 LUFS-I | Advisory target -16 LUFS-I | Below target; no automatic gain |
| Raw voice sample peak | 0.99038696 | Strictly <0.95 | FAIL |
| Raw voice longest internal silence | 0.444875 s | Strictly <0.5 s | PASS |
| Requested gain | +4.2 dB | Predicted peak must remain <0.95 | Refused |
| Predicted peak after requested gain | 1.60621957 | Strictly <0.95 | FAIL |
| Applied gain | 0 dB | Preserve source if peak gate fails | PASS |
| Mixed track sample peak | 0.71008301 | Strictly <0.95 | Mixed track only |
| A/V duration delta | 0.000 s | <=0.15 s | PASS |

**Overall source readiness is FAIL** because the raw voice peak exceeds 0.95. The mixed track peak does not override that result. No limiter, voice compressor, source normalization or internal-silence removal was applied; source WAVs remained unchanged.

## Production boundary

The production workflow ID 432215617 has exactly eight runs in the current snapshot: runs #1–#7 failed and run #8 succeeded. The Part 3 DevOps and QA checks did not dispatch that workflow. PR validation used static/unit checks and a synthetic dry-run path only; no SILMA inference, production rendering, release, upload or publishing occurred.

## CI and log hygiene

PR #22 (DevOps) was merged as squash commit a13fb05b3baaa5fd56520ee8f11b48ecba94d455. Its final PR checks passed 114 unit tests, Ruff, Python compilation, Node/Bash/YAML checks, Actionlint across all eight workflows and the workflow policy scanner. The scanner reported WORKFLOW_POLICY_RESULT status=PASS workflows=8; final PR unit/preflight logs contained zero Arabic-range codepoints. The post-merge main unit/syntax run 46352590695 also succeeded.

This document records measured status only; it does not mark the raw voice as ready, approve a new episode, or alter any QA threshold.
