# Duration calibration

**Read date:** 2026-11-29. The model is a one-parameter least-squares fit through the origin: `estimate_seconds = word_count × seconds_per_word`.

| Cohort | n | Measurement basis | Seconds/word | MAE (s) | MAPE |
|---|---:|---|---:|---:|---:|
| ALIF V1 | 8 | Release WAV, after trim | 0.504843 | 0.323221 | 12.52% |
| episode-pilot-1 | 8 | Source WAV manifest, not post-trim | 0.626810 | 0.740608 | 9.63% |

ALIF post-trim is the default estimator cohort. Pilot source durations remain separate and are not averaged with ALIF.

## ALIF V1 post-trim — per segment

| ID | Words | Actual (s) | Estimate (s) | Absolute error (s) | Error (%) |
|---:|---:|---:|---:|---:|---:|
| 1 | 5 | 2.099833 | 2.524216 | 0.424383 | 20.21% |
| 2 | 6 | 3.566292 | 3.029060 | 0.537232 | 15.06% |
| 3 | 5 | 2.420917 | 2.524216 | 0.103299 | 4.27% |
| 4 | 5 | 2.692292 | 2.524216 | 0.168076 | 6.24% |
| 5 | 4 | 1.928458 | 2.019373 | 0.090915 | 4.71% |
| 6 | 5 | 1.999750 | 2.524216 | 0.524466 | 26.23% |
| 7 | 7 | 3.356708 | 3.533903 | 0.177195 | 5.28% |
| 8 | 5 | 3.084417 | 2.524216 | 0.560201 | 18.16% |

## Pilot source — per segment

| ID | Words | Actual (s) | Estimate (s) | Absolute error (s) | Error (%) |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 8.662167 | 8.775345 | 0.113178 | 1.31% |
| 2 | 14 | 10.020542 | 8.775345 | 1.245197 | 12.43% |
| 3 | 14 | 8.812667 | 8.775345 | 0.037322 | 0.42% |
| 4 | 13 | 8.189000 | 8.148535 | 0.040465 | 0.49% |
| 5 | 13 | 6.442042 | 8.148535 | 1.706493 | 26.49% |
| 6 | 13 | 7.872375 | 8.148535 | 0.276160 | 3.51% |
| 7 | 11 | 5.907375 | 6.894914 | 0.987539 | 16.72% |
| 8 | 13 | 9.667042 | 8.148535 | 1.518507 | 15.71% |

Each cohort contains only eight segments from one episode. These are small calibration samples, not validated prediction intervals or general duration accuracy claims. Prosody, punctuation, speaker, dialogue, TTS version and length may change timing. ALIF data is post-trim; pilot figures are source WAV duration. The cohorts are intentionally not pooled.


## Combined seed-duration calibration — 2026-12-04

This calibration is a seed-selection aid, not an audio/video quality gate. It does not modify silence, peak, RMS, A/V synchronization, LUFS, flash, contrast, or other QA thresholds.

### Sample set and normalization

The fit contains 53 measured segments: 8 ALIF V1 segments, 8 pilot segments, 24 b-mini segments, and 13 completed segments from letter-b-lesson-20261204 (chunks 01–07 and 15–20). The failed chunk-08 candidates are excluded from fitting. Source run/artifact identifiers and numeric records are in studio/duration-samples.json; no owner-provided script text is copied there.

Text counts use Unicode NFC, remove Arabic harakat U+064B–U+065F and U+0670 and tatweel U+0640, then count Arabic base letters U+0621–U+064A and U+066E–U+06D3. Word count uses the same normalized text and the repository's Arabic word-token expression.

The compared ordinary least-squares models both include an intercept:
- duration = a + b × words: MAE 0.373557 s, RMSE 0.532277 s, residual σ 0.542614 s.
- duration = a + b × normalized characters: MAE 0.273345 s, RMSE 0.369027 s, residual σ 0.376193 s.

The character model is selected because it has the lower in-sample residual RMSE. Its fitted coefficients are a = -0.5947502317 s and b = 0.1581227701 s/character. The residual standard deviation uses sqrt(SSE / (n - 2)), with n=53.

For any candidate, calculate expected = a + b × normalized characters, tolerance = max(0.5 s, 3σ), and intersect [expected - tolerance, expected + tolerance] with the absolute safety interval [0.40 × expected, 2.50 × expected]. The latter limits only duration-based seed filtering; they are not QA thresholds.

### Historical current-estimator comparison

The current estimate column below uses the pre-change ALIF-only, zero-intercept calibration (0.50484329646 s/word). Error is absolute deviation from the measured duration. The new-model estimate and signed residual are also included for auditability.

| Cohort | Segment | Words | Normalized chars | Measured (s) | Current estimate (s) | Current abs error (s) | Selected estimate (s) | New residual (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| alif-v1 | alif-01 | 5 | 20 | 2.099833 | 2.524216 | 0.424383 | 2.567705 | -0.467872 |
| alif-v1 | alif-02 | 6 | 26 | 3.566292 | 3.029060 | 0.537232 | 3.516442 | 0.049850 |
| alif-v1 | alif-03 | 5 | 19 | 2.420917 | 2.524216 | 0.103299 | 2.409582 | 0.011335 |
| alif-v1 | alif-04 | 5 | 17 | 2.692292 | 2.524216 | 0.168076 | 2.093337 | 0.598955 |
| alif-v1 | alif-05 | 4 | 16 | 1.928458 | 2.019373 | 0.090915 | 1.935214 | -0.006756 |
| alif-v1 | alif-06 | 5 | 19 | 1.999750 | 2.524216 | 0.524466 | 2.409582 | -0.409832 |
| alif-v1 | alif-07 | 7 | 26 | 3.356708 | 3.533903 | 0.177195 | 3.516442 | -0.159734 |
| alif-v1 | alif-08 | 5 | 24 | 3.084417 | 2.524216 | 0.560201 | 3.200196 | -0.115779 |
| pilot | chunk-01 | 14 | 60 | 8.662167 | 7.067806 | 1.594361 | 8.892616 | -0.230449 |
| pilot | chunk-02 | 14 | 59 | 10.020542 | 7.067806 | 2.952736 | 8.734493 | 1.286049 |
| pilot | chunk-03 | 14 | 60 | 8.812667 | 7.067806 | 1.744861 | 8.892616 | -0.079949 |
| pilot | chunk-04 | 13 | 53 | 8.189000 | 6.562963 | 1.626037 | 7.785757 | 0.403243 |
| pilot | chunk-05 | 13 | 48 | 6.442042 | 6.562963 | 0.120921 | 6.995143 | -0.553101 |
| pilot | chunk-06 | 13 | 54 | 7.872375 | 6.562963 | 1.309412 | 7.943879 | -0.071504 |
| pilot | chunk-07 | 11 | 44 | 5.907375 | 5.553276 | 0.354099 | 6.362652 | -0.455277 |
| pilot | chunk-08 | 13 | 63 | 9.667042 | 6.562963 | 3.104079 | 9.366984 | 0.300058 |
| b-mini | seg-001 | 5 | 20 | 2.315292 | 2.524216 | 0.208924 | 2.567705 | -0.252413 |
| b-mini | seg-002 | 5 | 18 | 2.373750 | 2.524216 | 0.150466 | 2.251460 | 0.122290 |
| b-mini | seg-003 | 5 | 16 | 1.883333 | 2.524216 | 0.640883 | 1.935214 | -0.051881 |
| b-mini | seg-004 | 5 | 18 | 2.385083 | 2.524216 | 0.139133 | 2.251460 | 0.133623 |
| b-mini | seg-005 | 5 | 21 | 2.423792 | 2.524216 | 0.100424 | 2.725828 | -0.302036 |
| b-mini | seg-006 | 5 | 21 | 2.548833 | 2.524216 | 0.024617 | 2.725828 | -0.176995 |
| b-mini | seg-007 | 5 | 19 | 2.300875 | 2.524216 | 0.223341 | 2.409582 | -0.108707 |
| b-mini | seg-008 | 5 | 20 | 2.926292 | 2.524216 | 0.402076 | 2.567705 | 0.358587 |
| b-mini | seg-009 | 5 | 19 | 2.403458 | 2.524216 | 0.120758 | 2.409582 | -0.006124 |
| b-mini | seg-010 | 5 | 18 | 2.151875 | 2.524216 | 0.372341 | 2.251460 | -0.099585 |
| b-mini | seg-011 | 5 | 23 | 2.734917 | 2.524216 | 0.210701 | 3.042073 | -0.307156 |
| b-mini | seg-012 | 5 | 20 | 2.821208 | 2.524216 | 0.296992 | 2.567705 | 0.253503 |
| b-mini | seg-013 | 5 | 25 | 3.270292 | 2.524216 | 0.746076 | 3.358319 | -0.088027 |
| b-mini | seg-014 | 5 | 20 | 2.583958 | 2.524216 | 0.059742 | 2.567705 | 0.016253 |
| b-mini | seg-015 | 5 | 20 | 2.335500 | 2.524216 | 0.188716 | 2.567705 | -0.232205 |
| b-mini | seg-016 | 5 | 19 | 2.625250 | 2.524216 | 0.101034 | 2.409582 | 0.215668 |
| b-mini | seg-017 | 5 | 23 | 2.641125 | 2.524216 | 0.116909 | 3.042073 | -0.400948 |
| b-mini | seg-018 | 5 | 20 | 2.740458 | 2.524216 | 0.216242 | 2.567705 | 0.172753 |
| b-mini | seg-019 | 5 | 19 | 2.232667 | 2.524216 | 0.291549 | 2.409582 | -0.176915 |
| b-mini | seg-020 | 4 | 17 | 2.453875 | 2.019373 | 0.434502 | 2.093337 | 0.360538 |
| b-mini | seg-021 | 5 | 20 | 2.550583 | 2.524216 | 0.026367 | 2.567705 | -0.017122 |
| b-mini | seg-022 | 4 | 18 | 2.582958 | 2.019373 | 0.563585 | 2.251460 | 0.331498 |
| b-mini | seg-023 | 5 | 21 | 2.568292 | 2.524216 | 0.044076 | 2.725828 | -0.157536 |
| b-mini | seg-024 | 5 | 21 | 2.913875 | 2.524216 | 0.389659 | 2.725828 | 0.188047 |
| letter-b-lesson | letter-b-01 | 5 | 19 | 2.369500 | 2.524216 | 0.154716 | 2.409582 | -0.040082 |
| letter-b-lesson | letter-b-02 | 6 | 25 | 3.067500 | 3.029060 | 0.038440 | 3.358319 | -0.290819 |
| letter-b-lesson | letter-b-03 | 4 | 14 | 2.153583 | 2.019373 | 0.134210 | 1.618969 | 0.534614 |
| letter-b-lesson | letter-b-04 | 4 | 6 | 1.231917 | 2.019373 | 0.787456 | 0.353986 | 0.877931 |
| letter-b-lesson | letter-b-05 | 7 | 18 | 2.430500 | 3.533903 | 1.103403 | 2.251460 | 0.179040 |
| letter-b-lesson | letter-b-06 | 6 | 20 | 2.662833 | 3.029060 | 0.366227 | 2.567705 | 0.095128 |
| letter-b-lesson | letter-b-07 | 5 | 24 | 2.537333 | 2.524216 | 0.013117 | 3.200196 | -0.662863 |
| letter-b-lesson | letter-b-15 | 4 | 14 | 1.595750 | 2.019373 | 0.423623 | 1.618969 | -0.023219 |
| letter-b-lesson | letter-b-16 | 4 | 17 | 2.155833 | 2.019373 | 0.136460 | 2.093337 | 0.062496 |
| letter-b-lesson | letter-b-17 | 5 | 21 | 2.468250 | 2.524216 | 0.055966 | 2.725828 | -0.257578 |
| letter-b-lesson | letter-b-18 | 5 | 22 | 2.177125 | 2.524216 | 0.347091 | 2.883951 | -0.706826 |
| letter-b-lesson | letter-b-19 | 5 | 13 | 2.153042 | 2.524216 | 0.371174 | 1.460846 | 0.692196 |
| letter-b-lesson | letter-b-20 | 6 | 24 | 2.865833 | 3.029060 | 0.163227 | 3.200196 | -0.334363 |

### chunk-08 old and corrected windows

The source contains 4 words and 16 normalized Arabic base letters. The former per-letter bounds are 16 × 0.04 = 0.64 s through 16 × 0.12 = 1.92 s; the evaluator's existing 0.80-second minimum clamp made its effective lower bound 0.80 s. Every old candidate failed the upper bound because its measured duration was 2.301833–2.741542 s.

The selected model predicts 1.935214 s. 3σ = 1.128578 s, so tolerance = 1.128578 s (greater than the 0.5-second floor). Intersecting the tolerance interval with the hard 40%/250% interval yields the corrected window **0.806636–3.063792 s**.

The eight candidate measurements, in original order:

| Seed | Duration (s) | Longest internal silence (s) | Peak | RMS | New duration | Silence <0.45 | Peak <0.95 | RMS >0.01 |
|---:|---:|---:|---:|---:|---|---|---|---|
| 4243 | 2.594250 | 0.540958 | 0.655060 | 0.091429 | pass | fail | pass | pass |
| 4244 | 2.627417 | 0.517792 | 0.602631 | 0.084761 | pass | fail | pass | pass |
| 4245 | 2.301833 | 0.142083 | 0.545410 | 0.063962 | pass | pass | pass | pass |
| 4246 | 2.559125 | 0.421625 | 0.611053 | 0.079793 | pass | pass | pass | pass |
| 4247 | 2.386167 | 0.315250 | 0.626892 | 0.077107 | pass | pass | pass | pass |
| 4248 | 2.607250 | 0.333458 | 0.682495 | 0.071909 | pass | pass | pass | pass |
| 4249 | 2.741542 | 0.508333 | 0.502808 | 0.064716 | pass | fail | pass | pass |
| 4250 | 2.703500 | 0.655208 | 0.534546 | 0.059268 | pass | fail | pass | pass |

Seed 4245 is the first candidate to pass duration, internal silence, peak and RMS together. It is retained from the failed run's candidate WAV/MP3 files; no new SILMA inference was needed or performed for chunk-08.

The existing failed execution produced successful audio only for chunks 01–07 and 15–20. Chunks 09–14 were not synthesized because shard-02 stopped at chunk-08. The current workflow's resume mode is all-three-shards/all-or-nothing and is scoped to the legacy b-mini request. Therefore the selected chunk-08 candidate plus the two successful shard artifacts do not form a complete resume checkpoint for this lesson. No inference was started for chunks 09–14, and no render or review bundle is claimed by this calibration change.

