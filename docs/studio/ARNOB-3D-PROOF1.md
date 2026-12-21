# ARNOB 3D — Proof 1 (Zaatar, 5 s, Blender headless)

Founder task 2026-12-21: prove one original character in real 3D with
lip-sync, eye animation and scripted camera, rendered headless on
GitHub Actions. Proof 1 only; no parallel/matrix rendering; stop for
founder review of the look before any Proof 2.

## Character

Zaatar the cat, exactly as defined in `docs/studio/CHARACTERS.md`:
sage body `#7FA99B`, cream muzzle/belly `#F3E5C3`, pink inner ears
`#F2A7A7`, nose `#D96C75`, darker green stripes and forehead leaf spot
`#4E7A67`, yellow dotted scarf `#E9B44C`, folded ear tip. Fustuq and
Bunduq are not used for the cat/mouse pair.

Procedural Blender build (`scripts/studio/arnob3d/zaatar_blender.py`):
rounded body/head, ears, striped tail, big eyes with iris/pupil/glint,
soft sheen material with procedural noise bump (fur-like), simple
armature (root, spine, head, jaw, ears, arms, legs, 3 tail bones),
face shape keys `A`, `E`, `O`, `U`, `MBP`, `blink`, `brows`, mouth
cavity/tongue/teeth driven by the same weights, random blinks every
2-5 s, pupil look-at drift, ear/tail/arm secondary motion, warm
3-point area lighting, soft shadows, depth of field, and scripted
camera shots from `scripts/studio/arnob3d/shots.json` (wide, close-up
push-in, medium close-up push-in).

## Audio and lip-sync

Existing repo SILMA sample `assets/audio/chunks/07-pistachio.wav`
(manifest chunk-07; SILMA code MIT, weights Apache-2.0, see
`LICENSES.json`). The first complete sentence ends at ~3.59 s; the
clip keeps 0-3.75 s and pads to exactly 5.0 s under a gentle repo
music bed so no word is cut. Provenance is written to
`audio-provenance.json` by `prepare_proof1.py`; dialogue text is never
printed to Actions logs (ASCII-only rule).

Two approaches are rendered for comparison:

1. **Viseme**: Rhubarb Lip Sync 1.14.0 (MIT, pinned zip sha256 in
   `LICENSES.json`, separate executable) with the phonetic recognizer,
   which upstream documents as the language-independent choice for
   non-English recordings. Mouth shapes A-H/X map onto our shape keys.
2. **Amplitude-only**: jaw openness from the WAV RMS envelope.

## Render and QA

Cycles, 16 samples with denoising and adaptive sampling, 1280x720,
12 fps (on twos), 60 frames per variant, single runner (no matrix).
Assembly and QA reuse the existing `inspectVideoQuality` (Video QA)
and `mixAudioForVideo` (Audio Mix QA) from `src/production/`.

## Measured results

Filled from the CI run artifact before merge (render seconds per
frame, QA verdicts, weaknesses, 5-minute episode estimate).
