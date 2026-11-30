# Audio Engineer — measurements and calibration

**Scope:** existing artifacts only; no SILMA inference, no model/PCM reference edits, no internal-silence trimming, no normalization or publishing.

## Provenance
- ALIF V1 source: Run #8 artifact ID 15257366397, SHA-pinned WAVs and manifest.
- Pilot source: assets/audio/manifest.json, episode-pilot-1, 8 WAVs.
- Seed evidence: artifacts 15252239333 and 15253057317; chunk-03 candidate results 4246–4250.
- Initial calibration candidate 4245 is a baseline comparison, not a pass.

## Seed selection

| Evidence | Segment | Attempts with measured result | Accepted seed | Rejection: silence | Rejection: peak |
|---|---|---:|---:|---:|---:|
| Auto-seed candidate set | chunk-03 | 5 (4246–4250) | 4250 | 3/5 (60%) | 1/5 (20%) |
| ALIF production Run #8 | chunk-03 | selected result only | 4250 | — | — |
| ALIF production Run #8 | chunks 01,02,04–08 | no seed field in manifest | UNKNOWN | UNKNOWN | UNKNOWN |

For five trials, 1/5 (20%) passed all measured seed checks. Seed 4249 passed silence (0.253833 s) but failed peak at 0.99996948. Seeds 4246, 4247 and 4248 failed the strict 0.45 s silence limit (0.461875, 0.520708 and 0.535833 s). Seed 4250 passed with 0.394083 s internal silence and 0.88256836 peak. Seed 4245 was the initial calibration candidate; the calibration comparison measured 0.542750 s internal silence, so it did not pass the later strict silence bound.

These rates describe one text/voice/segment only, not a global success estimate.

## Internal silence study

All ALIF rows use source WAVs from the fixed Run #8 artifact; FFmpeg silencedetect was measured at -50 dB with 0.02 s minimum. The renderer's existing edge-only trim preserves internal silence.

| Clip | Text words | Punctuation marks | Tashkeel | First textual token | Longest internal low-level run (s) |
|---|---:|---:|---|---:|---:|
| ALIF 01 | 5 | 2 | yes | 1 | 0.103042 |
| ALIF 02 | 6 | 2 | yes | 1 | 0.304250 |
| ALIF 03 | 5 | 5 | yes | 1 | 0.394042 |
| ALIF 04 | 5 | 5 | yes | 1 | 0.444875 |
| ALIF 05 | 4 | 5 | yes | 1 | 0.432708 |
| ALIF 06 | 5 | 5 | yes | 1 | 0.049333 |
| ALIF 07 | 7 | 6 | yes | 1 | 0.408250 |
| ALIF 08 | 5 | 2 | yes | 1 | 0.368292 |

| Pilot clip | Text words | Punctuation marks | Tashkeel | First textual token | Longest internal low-level run (s) |
|---|---:|---:|---|---:|---:|
| Pilot 01 | 14 | 3 | yes | 1 | 0.769208 |
| Pilot 02 | 14 | 3 | yes | 1 | 0.405708 |
| Pilot 03 | 14 | 3 | yes | 1 | 0.769208 |
| Pilot 04 | 13 | 3 | yes | 1 | 0.563042 |
| Pilot 05 | 13 | 3 | yes | 1 | 0.834083 |
| Pilot 06 | 13 | 3 | yes | 1 | 0.873333 |
| Pilot 07 | 11 | 2 | yes | 1 | 0.281125 |
| Pilot 08 | 13 | 3 | yes | 1 | 0.769208 |

The seed rows use the same ALIF 03 utterance, so they are repeated observations of one text rather than independent text samples. Pilot and ALIF each contain only eight segments. Every transcript is diacritized and begins with its first token at position 1; no forced alignment exists, so actual first-word onset time is UNKNOWN.

No causal relationship is established between word count, punctuation, tashkeel or token position and measured silence. The pilot shows several long low-level runs despite similar text features; this is a cue to review segmentation/prosody, not proof of linguistic cause. Advisory rule: keep one clause or short exchange per TTS segment. This is editorial advice only; no threshold change.

## ASR advisory
The existing Whisper.cpp Base measurement on ALIF V1 recorded 27 word edits across 42 reference words: micro WER = 64.29%. It remains advisory and is not a blocking gate.

## Loudness and gain

- Official YouTube upload encoding settings were read on **2026-11-30**: they specify supported audio codecs, 48 kHz sample rate and recommended upload bitrates, but do not define a LUFS-I target. The viewer-side **Stable volume** feature adjusts playback levels to balance quiet and loud sections; this is not an upload loudness specification or a guarantee that a quiet source will be raised for every viewer. ARNOB therefore measures and reports the original source rather than relying on playback processing. Sources: [YouTube recommended upload encoding settings](https://support.google.com/youtube/answer/1722171?hl=en) and [YouTube volume and audio enhancements](https://support.google.com/youtube/answer/14106294).
- Owner-specified ARNOB advisory acceptance range: **-23 to -14 LUFS-I inclusive**. This is a measurement-and-warning band, not a YouTube requirement and not a blocking QA gate. Values outside the band remain reportable; they do not fail audio QA solely because of loudness.
- When LUFS-I is below -23, the mixer may request gain to the lower boundary (-23 LUFS-I), but applies it only if the predicted post-gain **raw sample peak remains strictly below 0.95**. Otherwise it applies 0 dB and reports `requested_gain_would_violate_peak_gate`. Above -14, it does not attenuate the source; it reports a warning only. Unavailable LUFS is also warning-only.
- The strict raw peak gate remains **<0.95** for new audio. Voice-only silence remains <0.5 s, seed selection silence <0.45 s, and A/V duration difference ≤0.15 s. No limiter, voice compressor, clipping repair or silence cutting is added. The ALIF V1 exact-ID legacy exception remains separate; no new episode inherits it.
- Reference mix artifact: run 46314019551, artifact 15330763997. Source voice was -20.2 LUFS-I, sample peak 0.99038696, true peak +0.1 dBFS and longest internal -50 dBFS run 0.444875 s. Under the previous -16 fixed target, the requested +4.2 dB predicted peak 1.60621957; gain was correctly refused and remained 0 dB. Under the new advisory band, -20.2 is in range, so no LUFS-driven gain is requested; raw peak still fails <0.95 and cannot be cured by the mixed track.
- The sidechain mix measured -20.3 LUFS-I, sample peak 0.71008301, true peak -3.0 dBFS and A/V delta 0.000000 s. The mixed track alone is below 0.95, but the unmodified source voice is above 0.95; overall peak readiness remains FAIL. Voice-only max silence 0.444875 s passes <0.5 s and is checked before mixing; the separate 0.6 s synthetic-gap test confirms music does not override the raw-voice gate.

## CC0 mix source
- assets/audio/music/calm-theme-pebonius.ogg (pebonius), CC0-1.0; source page https://opengameart.org/content/calm-music-0; SHA-256 is checked in LICENSES.json.
- FFmpeg sidechaincompress acts on the music bed only. Voice-only silence is always checked before this mix.


## Distributed SILMA trial 3.7 — 2026-11-30

No inference was run. The existing runner accepts the ALIF chunks manifest and single-chunk push request, while letter-b-mini supplies a segments array and the requested shard size is four segments. The runner's reference preflight also expects a reference-manifest.json under the supplied references directory; this exact manifest was not present at the inspected root path. To avoid an invalid trial, no temporary workflow, inference, or audio artifact was created.

Accordingly, there are no measured shard durations, model download times, chosen seeds, silence/peak values, rejection counts, no-pass segment counts, cache-hit counts, resume measurements or deterministic cross-run hashes. Actual speedup and 48-segment timing are UNKNOWN. Do not infer a parallelism factor from shard count alone.
