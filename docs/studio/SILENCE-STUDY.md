# Silence study — measured observations

This study links existing text features to measured internal low-level intervals. It is descriptive, not causal.

- ALIF V1: 8 clips from the fixed Run #8 artifact, measured from each source WAV.
- Pilot: 8 clips from the earlier read-only audit.
- Seed trial: five measured candidates on chunk-03 plus one initial calibration comparison; candidates use the same utterance and are not independent text examples.
- Features: token count; punctuation count; Arabic diacritic presence; ordinal position of the first transcript token. Without forced alignment, actual first-word onset timestamp is unknown.
- Silence method: -50 dBFS threshold and 0.02 s detector minimum. These are low-level intervals, not proof of absolute digital-zero silence.

The pilot contains 4/8 clips above the strict video silence limit of 0.5 s; ALIF V1 contains 0/8 above 0.5 s under this detector. The longest pilot run is 0.873333 s (clip 06), and the longest ALIF run is 0.444875 s (clip 04).

**Observed writing heuristic:** keep one clause or short exchange per spoken segment. This is conservative editorial advice only; no causal claim and no QA threshold change.
