# ARNOB 3D — Proof 1.5 "Look-Dev" (Zaatar, 5 s, Blender headless)

Founder task 2026-12-21: improve the Proof 1 look without starting
Proof 2 or any matrix rendering. Same SILMA audio, same three shots and
framing as Proof 1 (baseline: 5 s, 12 fps, 8.079 s/frame viseme) so the
before/after is comparable. Stop for founder review after delivery.

## What changed

Character (`scripts/studio/arnob3d/zaatar_blender.py`):

- Forehead: loose block/oval pieces removed. The leaf marking is now
  painted on the head surface (shader mask from object coordinates,
  with matching vertex-color data) plus a small smooth fur tuft that is
  part of the head silhouette.
- Tail: one continuous tapered Bezier tube with a gentle S-shape and a
  darker tip, replacing the segmented ball tail.
- Whiskers: short curved tapered curves rooted in the muzzle.
- Appeal: rounder proportions, cheek fluff, upper/lower eyelids,
  teeth/tongue, softer paws with toe beans. Original design per
  `docs/studio/CHARACTERS.md` (sage `#7FA99B`, cream `#F3E5C3`, pink
  `#F2A7A7`, nose `#D96C75`, stripe `#4E7A67`, scarf `#E9B44C`,
  folded ear tip, leaf spot). Zaatar/Simsim are the cat/mouse pair;
  Fustuq/Bunduq are not reused for them.
- Scarf: cloth material with stretched wave-wrinkle bump.
- Materials: procedural noise+bump fur feel, low sheen and subsurface,
  no hair particles (frame budget). Warm rim light plus ground-color
  bounce light.

Environment (`scripts/studio/arnob3d/environment.py`, reusable module):

- Gradient sky (warm horizon to soft blue) with soft cloud clusters,
  noise-varied ground, instanced grass tufts and flowers, three
  tree/bush variants, hills, path, soft contact shadow.
- Palette/prop swap API (`garden`, `classroom`) for later episodes.
- Gentle compositor color grade (contrast/saturation).

Animation:

- Idle breathing, weight shift, small head movement; damped-spring
  ears/tail lag and overlap; squash-and-stretch on emphasis;
  anticipation crouch before the closing wave.
- Blink variety (varied length, occasional double blink), saccades,
  look-at with eyelid follow, brows for emotion.
- Hand/body gestures timed to audio emphasis peaks.

Lip-sync (`scripts/studio/arnob3d/lipsync.py`,
`docs/studio/ARABIC-VISEMES.md`):

- Viseme approach kept (Rhubarb phonetic, MIT). Smoothing and
  co-articulation blend neighboring shapes with anticipation instead of
  snapping; bilabial closure held for ba/ma, rounded shape for waw-like
  vowels, wide shape for alif-like vowels.
- Arabic phoneme-to-viseme mapping table and its limits are documented
  in `ARABIC-VISEMES.md`. Rhubarb's phonetic recognizer is not
  Arabic-trained; emphatics/gutturals have no dedicated viseme.

Camera: same three shots with smoothstep easing, subtle handheld
drift, and rack focus (animated focus distance) between shots.

Render: official Blender 4.2.9 build (mirror download, sha256 pinned
in the workflow) with OpenImageDenoise, adaptive sampling, reduced
samples. Timeline is 24 fps; the wide shot renders on twos (12 fps,
odd frames duplicated), close-ups at full 24 fps.

## Self-check

Three stills (wide/medium/close-up) were rendered and compared with
the Proof 1 baseline before the clip, with fix iterations for: tail
and whisker curve parenting (converted to mesh and bone-bound),
eyelid/brow weight, tuft softness, sky gradient direction, cloud
placement, and the painted leaf marking position/contrast. Then the
5 s clip renders in CI with Video QA and Audio Mix QA, a >=12-frame
contact sheet, a before/after contact sheet against the Proof 1
baseline clip, and a 4-setting benchmark (samples/resolution/bounces)
with a contact sheet per setting.

## Measured results

Filled from the CI run artifact before merge (benchmark table, chosen
setting justification, seconds per frame, weaknesses, 5-minute episode
projection, recommendation).
