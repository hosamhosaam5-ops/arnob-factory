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

CI run 50886790083 completed green (unit-and-syntax, preflight and
render-proof1; release-proof1 skipped on the PR by design). The render
job took 17m06s end to end for both variants including setup,
preparation, assembly, QA and artifact upload.

- Viseme: 484.723 s render for 60 frames = **8.079 s/frame**.
- Amplitude: 485.293 s render for 60 frames = **8.088 s/frame**.
- Both clips: 5.000 s, 1280x720, 12 fps, audio/video durations equal,
  Video QA and Audio Mix QA passed, no black frames, longest measured
  silence 0.0646 s.
- A 5-minute episode at the same settings is 3,600 frames, so about
  **8.1 hours of render time on one runner** at 12 fps. That is a
  lower-bound estimate for one character in a similar simple scene; it
  excludes scene setup, retakes, a second character, richer sets,
  heavier fur, higher samples and 24 fps (about 16.2 hours for frame
  count alone).

Frame review verdict: the viseme version is better for Arabic. It
shows varied mouth shapes including closed/rounded moments, while the
amplitude version mostly holds a generic open mouth and cannot show
lip closure or rounding. Rhubarb phonetic cues are therefore the path
to keep, with Arabic-specific correction still needed.

Honest weaknesses: this proves the pipeline, not the final look. The
character reads as a simple toy-like procedural model; the forehead
leaf/hair shapes are odd, the segmented tail reads as separate balls,
the set is sparse, materials are flat rather than fur-like at this
sample count, eye/look-at motion is subtle in sampled frames, and
12 fps is visibly steppy in close-up. Speech ends around 3.58 s,
leaving about 1.4 s of music/rest. The look needs founder review and
art-direction improvement before Proof 2 or any matrix rendering.
