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

This is a candidate-selection estimator only, not an audio quality gate. Silence, peak, RMS, A/V synchronization, LUFS, flash, contrast and other QA thresholds are unchanged.

### Corpus and normalization

The fit uses 53 measured segments: ALIF V1 8, pilot 8, b-mini 24, and latest Letter B successful chunks 01–07 and 15–20 (13). Failed chunk-08 candidates are excluded from fitting. Numeric-only source/run/artifact provenance is in studio/duration-samples.json; source script text is not copied there.

Normalize to Unicode NFC and strip tatweel U+0640 only. Count Arabic base letters U+0621–U+064A and U+066E–U+06D3 plus harakat U+064B–U+065F and U+0670 as orthographic characters. Harakat are retained because they encode vowels that materially affect spoken duration; word tokenization separately ignores them.

Both OLS models include an intercept. Residual sigma is sqrt(SSE / (n - 2)):
- Words: MAE 0.373557 s; RMSE 0.532277 s; sigma 0.542614 s.
- Normalized orthographic characters: MAE 0.342131 s; RMSE 0.454404 s; sigma 0.463228 s.

The character model has the lower residual RMSE and is selected: a = 0.9020909323 s, b = 0.0709461104 s/character (n=53).

For each candidate: expected = a + b × normalized characters; tolerance = max(0.5 s, 3σ); valid range is the intersection of [expected - tolerance, expected + tolerance] with [0.40 × expected, 2.50 × expected]. These bounds only sort/filter candidates; they are not quality thresholds.

### Full measured table

Current estimate is the previous ALIF-only zero-intercept calibration (0.50484329646 seconds/word); current error is absolute error. New residual is measured minus selected-model estimate.

| Cohort | Segment | Words | Normalized characters | Measured s | Current estimate s | Current absolute error s | New estimate s | New residual s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| alif-v1 | alif-01 | 5 | 31 | 2.099833 | 2.524216 | 0.424383 | 3.101420 | -1.001587 |
| alif-v1 | alif-02 | 6 | 45 | 3.566292 | 3.029060 | 0.537232 | 4.094666 | -0.528374 |
| alif-v1 | alif-03 | 5 | 35 | 2.420917 | 2.524216 | 0.103299 | 3.385205 | -0.964288 |
| alif-v1 | alif-04 | 5 | 33 | 2.692292 | 2.524216 | 0.168076 | 3.243313 | -0.551021 |
| alif-v1 | alif-05 | 4 | 28 | 1.928458 | 2.019373 | 0.090915 | 2.888582 | -0.960124 |
| alif-v1 | alif-06 | 5 | 31 | 1.999750 | 2.524216 | 0.524466 | 3.101420 | -1.101670 |
| alif-v1 | alif-07 | 7 | 44 | 3.356708 | 3.533903 | 0.177195 | 4.023720 | -0.667012 |
| alif-v1 | alif-08 | 5 | 39 | 3.084417 | 2.524216 | 0.560201 | 3.668989 | -0.584572 |
| pilot | chunk-01 | 14 | 110 | 8.662167 | 7.067806 | 1.594361 | 8.706163 | -0.043996 |
| pilot | chunk-02 | 14 | 114 | 10.020542 | 7.067806 | 2.952736 | 8.989948 | 1.030594 |
| pilot | chunk-03 | 14 | 108 | 8.812667 | 7.067806 | 1.744861 | 8.564271 | 0.248396 |
| pilot | chunk-04 | 13 | 101 | 8.189000 | 6.562963 | 1.626037 | 8.067648 | 0.121352 |
| pilot | chunk-05 | 13 | 86 | 6.442042 | 6.562963 | 0.120921 | 7.003456 | -0.561414 |
| pilot | chunk-06 | 13 | 99 | 7.872375 | 6.562963 | 1.309412 | 7.925756 | -0.053381 |
| pilot | chunk-07 | 11 | 83 | 5.907375 | 5.553276 | 0.354099 | 6.790618 | -0.883243 |
| pilot | chunk-08 | 13 | 115 | 9.667042 | 6.562963 | 3.104079 | 9.060894 | 0.606148 |
| b-mini | seg-001 | 5 | 20 | 2.315292 | 2.524216 | 0.208924 | 2.321013 | -0.005721 |
| b-mini | seg-002 | 5 | 18 | 2.373750 | 2.524216 | 0.150466 | 2.179121 | 0.194629 |
| b-mini | seg-003 | 5 | 16 | 1.883333 | 2.524216 | 0.640883 | 2.037229 | -0.153896 |
| b-mini | seg-004 | 5 | 18 | 2.385083 | 2.524216 | 0.139133 | 2.179121 | 0.205962 |
| b-mini | seg-005 | 5 | 21 | 2.423792 | 2.524216 | 0.100424 | 2.391959 | 0.031833 |
| b-mini | seg-006 | 5 | 21 | 2.548833 | 2.524216 | 0.024617 | 2.391959 | 0.156874 |
| b-mini | seg-007 | 5 | 19 | 2.300875 | 2.524216 | 0.223341 | 2.250067 | 0.050808 |
| b-mini | seg-008 | 5 | 20 | 2.926292 | 2.524216 | 0.402076 | 2.321013 | 0.605279 |
| b-mini | seg-009 | 5 | 19 | 2.403458 | 2.524216 | 0.120758 | 2.250067 | 0.153391 |
| b-mini | seg-010 | 5 | 18 | 2.151875 | 2.524216 | 0.372341 | 2.179121 | -0.027246 |
| b-mini | seg-011 | 5 | 23 | 2.734917 | 2.524216 | 0.210701 | 2.533851 | 0.201066 |
| b-mini | seg-012 | 5 | 20 | 2.821208 | 2.524216 | 0.296992 | 2.321013 | 0.500195 |
| b-mini | seg-013 | 5 | 25 | 3.270292 | 2.524216 | 0.746076 | 2.675744 | 0.594548 |
| b-mini | seg-014 | 5 | 20 | 2.583958 | 2.524216 | 0.059742 | 2.321013 | 0.262945 |
| b-mini | seg-015 | 5 | 20 | 2.335500 | 2.524216 | 0.188716 | 2.321013 | 0.014487 |
| b-mini | seg-016 | 5 | 19 | 2.625250 | 2.524216 | 0.101034 | 2.250067 | 0.375183 |
| b-mini | seg-017 | 5 | 23 | 2.641125 | 2.524216 | 0.116909 | 2.533851 | 0.107274 |
| b-mini | seg-018 | 5 | 20 | 2.740458 | 2.524216 | 0.216242 | 2.321013 | 0.419445 |
| b-mini | seg-019 | 5 | 19 | 2.232667 | 2.524216 | 0.291549 | 2.250067 | -0.017400 |
| b-mini | seg-020 | 4 | 17 | 2.453875 | 2.019373 | 0.434502 | 2.108175 | 0.345700 |
| b-mini | seg-021 | 5 | 20 | 2.550583 | 2.524216 | 0.026367 | 2.321013 | 0.229570 |
| b-mini | seg-022 | 4 | 18 | 2.582958 | 2.019373 | 0.563585 | 2.179121 | 0.403837 |
| b-mini | seg-023 | 5 | 21 | 2.568292 | 2.524216 | 0.044076 | 2.391959 | 0.176333 |
| b-mini | seg-024 | 5 | 21 | 2.913875 | 2.524216 | 0.389659 | 2.391959 | 0.521916 |
| letter-b-lesson | letter-b-01 | 5 | 20 | 2.369500 | 2.524216 | 0.154716 | 2.321013 | 0.048487 |
| letter-b-lesson | letter-b-02 | 6 | 25 | 3.067500 | 3.029060 | 0.038440 | 2.675744 | 0.391756 |
| letter-b-lesson | letter-b-03 | 4 | 14 | 2.153583 | 2.019373 | 0.134210 | 1.895336 | 0.258247 |
| letter-b-lesson | letter-b-04 | 4 | 9 | 1.231917 | 2.019373 | 0.787456 | 1.540606 | -0.308689 |
| letter-b-lesson | letter-b-05 | 7 | 21 | 2.430500 | 3.533903 | 1.103403 | 2.391959 | 0.038541 |
| letter-b-lesson | letter-b-06 | 6 | 20 | 2.662833 | 3.029060 | 0.366227 | 2.321013 | 0.341820 |
| letter-b-lesson | letter-b-07 | 5 | 24 | 2.537333 | 2.524216 | 0.013117 | 2.604798 | -0.067465 |
| letter-b-lesson | letter-b-15 | 4 | 14 | 1.595750 | 2.019373 | 0.423623 | 1.895336 | -0.299586 |
| letter-b-lesson | letter-b-16 | 4 | 17 | 2.155833 | 2.019373 | 0.136460 | 2.108175 | 0.047658 |
| letter-b-lesson | letter-b-17 | 5 | 22 | 2.468250 | 2.524216 | 0.055966 | 2.462905 | 0.005345 |
| letter-b-lesson | letter-b-18 | 5 | 22 | 2.177125 | 2.524216 | 0.347091 | 2.462905 | -0.285780 |
| letter-b-lesson | letter-b-19 | 5 | 16 | 2.153042 | 2.524216 | 0.371174 | 2.037229 | 0.115813 |
| letter-b-lesson | letter-b-20 | 6 | 24 | 2.865833 | 3.029060 | 0.163227 | 2.604798 | 0.261035 |

### chunk-08 diagnosis and selection

The source contains 4 words and 16 normalized orthographic characters. The old nominal interval was 16 × 0.04 = 0.64 s to 16 × 0.12 = 1.92 s; the evaluator's existing 0.80 s lower clamp made the effective interval 0.80–1.92 s. All eight durations exceeded the upper bound; the signal gates were separate.

The selected model predicts 2.037229 s for chunk-08. 3σ = 1.389684 s, so tolerance is 1.389684 s. Intersecting with the hard 40%/250% limits yields **0.814891–3.426913 s**.

| Seed | Duration s | Longest internal silence s | Peak | RMS | Duration | Silence <0.45 | Peak <0.95 | RMS >0.01 |
|---:|---:|---:|---:|---:|---|---|---|---|
| 4243 | 2.594250 | 0.540958 | 0.655060 | 0.091429 | pass | fail | pass | pass |
| 4244 | 2.627417 | 0.517792 | 0.602631 | 0.084761 | pass | fail | pass | pass |
| 4245 | 2.301833 | 0.142083 | 0.545410 | 0.063962 | pass | pass | pass | pass |
| 4246 | 2.559125 | 0.421625 | 0.611053 | 0.079793 | pass | pass | pass | pass |
| 4247 | 2.386167 | 0.315250 | 0.626892 | 0.077107 | pass | pass | pass | pass |
| 4248 | 2.607250 | 0.333458 | 0.682495 | 0.071909 | pass | pass | pass | pass |
| 4249 | 2.741542 | 0.508333 | 0.502808 | 0.064716 | pass | fail | pass | pass |
| 4250 | 2.703500 | 0.655208 | 0.534546 | 0.059268 | pass | fail | pass | pass |

Seed 4245 is the first candidate in original order passing duration and all unchanged signal gates: 2.301833 s, longest internal silence 0.142083 s, peak 0.54541016, RMS 0.06396221. Candidate WAV SHA-256: 999fefd2c228b7a2a869f460db5712e5921f17a39172a51200a561223b605621; MP3 SHA-256: d172c686d69d207b17fac809c0c7861d6ef2bb50183e3c88d21e3b445f5878a5. Reused from the failed run; no new inference was performed.

Regression check: all 8 ALIF, 24 b-mini and 13 successful Letter B segments pass the duration filter (45/45). Chunks 09–14 are missing; there is no complete three-shard resume checkpoint. Existing resume requires all three shards and is scoped to the b-mini request. This PR does not create missing audio or claim a render/review artifact.
