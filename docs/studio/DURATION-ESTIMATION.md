# Duration estimation calibration

Calibration source: successful production run #8 (workflow run `46130035251`), artifact `letter-card-alif-007-46130035251`, from the Alif release. The eight post-trim durations were read from the existing preflight trimmed timeline; the artifact's media was not modified. The estimator fits ordinary least squares using segment word count.

| Segment | Words | Measured post-trim (s) | Estimated (s) | Absolute error (s) | Absolute error (%) |
|---|---:|---:|---:|---:|---:|
| chunk-01 | 5 | 2.099917 | 2.487776 | 0.387859 | 18.470 |
| chunk-02 | 6 | 3.566375 | 2.968795 | 0.597580 | 16.756 |
| chunk-03 | 5 | 2.418625 | 2.487776 | 0.069151 | 2.859 |
| chunk-04 | 5 | 2.673833 | 2.487776 | 0.186057 | 6.958 |
| chunk-05 | 4 | 1.928542 | 2.006757 | 0.078215 | 4.056 |
| chunk-06 | 5 | 1.999833 | 2.487776 | 0.487943 | 24.399 |
| chunk-07 | 7 | 3.111917 | 3.449814 | 0.337897 | 10.858 |
| chunk-08 | 5 | 3.065208 | 2.487776 | 0.577432 | 18.838 |

- Fitted slope: approximately `0.48101900` seconds per word.
- Fitted intercept: approximately `0.08268150` seconds.
- Training MAE: `0.340267s`; MAPE: `12.8994%`.
- Training sample size: **8 segments only**. A result this small is a rough planning baseline, not a reliable predictive guarantee.

## Pilot holdout (not used to fit)

The eight committed `episode-pilot-1` WAV durations and word counts were measured from the unchanged manifest and verified WAVs. They total `65.573210s`. Applying the Alif coefficients to those word counts gives holdout MAE `1.800595s` and MAPE `20.4001%` (n=8). The pilot values are original file durations; the Alif training set uses post-trim durations. The measurement bases differ, so this is a diagnostic indication of transfer error, not a like-for-like benchmark.

The complete numeric sample data and reproducible fitting routine are in `studio/calibration/alif-duration.json` and `scripts/duration_estimator.py`. The estimator emits only ASCII identifiers and numeric values.
