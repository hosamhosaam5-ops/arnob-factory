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
