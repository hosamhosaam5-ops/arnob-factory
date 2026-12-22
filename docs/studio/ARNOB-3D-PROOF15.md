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

CI run 50904846022: `render-proof15` passed in 42m04s (benchmark +
clip + QA + artifact), preflight and unit-and-syntax passed. The
Proof 1 workflow initially failed on this branch
(`PROOF1_QA_FAIL code=254`, run 50904845967): the shared Blender
script had hard-coded a 24 fps default and forced OpenImageDenoise,
while Proof 1 cue tracks are 12 fps and its apt Blender has no
OpenImageDenoise. Fixed without weakening QA: render fps now
defaults to the cue track's own fps (explicit `--fps` still wins),
and denoising falls back off with an honest log line when the build
lacks OpenImageDenoise. A regression test pins the fps behavior.

Benchmark (close-up frames 30/45/60/75, Blender 4.2.9 Cycles CPU,
1280x720 base, OpenImageDenoise + adaptive sampling):

| Setting | Mean s/frame | Relative speed |
| --- | ---: | ---: |
| s16-r100-b12 | 32.996 | 1.00x |
| s8-r100-b6 | 20.805 | 1.59x |
| s4-r100-b4 | 14.674 | 2.25x |
| s8-r75-b4 | 11.861 | 2.78x |

Chosen setting: **s4-r100-b4**. In the per-setting contact sheets it
is visually indistinguishable from s8/s16 after denoising (same
eye/mouth/whisker detail at 720p), while s8-r75 is softer on
whiskers and eye edges because it renders 960x540 and upscales.
s4 keeps native 720p at 2.25x the baseline speed; the extra 19%
from r75 is not worth the softness for close-ups.

5-minute projection at s4-r100-b4 on the actual timeline mix
(one third wide on twos = 12 fps effective, two thirds close-up at
24 fps, averaging 20 rendered fps): 6,000 frames x 14.674 s =
**about 24.5 hours on one runner**. That is an upper bound, since
benchmark frames are close-ups and wide frames render cheaper; it
excludes setup, retakes, a second character and richer sets. Even
so, single-runner CPU rendering is not a production path for
5-minute episodes without parallel rendering (not started here) or
a cheaper look.

Clip QA: 5.000 s, 1280x720, 24 fps timeline, audio/video durations
equal, Video QA and Audio Mix QA passed, no black frames, longest
silence 0.065 s.

What improved versus Proof 1: continuous tapered tail instead of
segmented balls, painted leaf marking instead of loose forehead
blocks, rooted curved whiskers, richer reusable environment
(gradient sky, clouds, grass/flowers, hills, three tree variants),
softer scarf/paws, eyelids/brows/saccades, viseme co-articulation
with bilabial hold, eased camera with rack focus, and real
denoising. Identity and framing stayed comparable.

What is still weak, honestly: the character still reads as a simple
procedural toy, not semi-realistic; eyelids give a sleepy look in
several frames; cheek fluff reads like headphones; the sky is pale
warm rather than blue; the pine is a plain cone; the leaf marking
edge is hard; there is no real fur. Speech ends around 3.6 s,
leaving about 1.4 s of music/rest, as in the baseline.

Recommendation: **fix more before Proof 2**. The pipeline,
benchmark and lip-sync path are proven and worth continuing, but
the look needs another art-direction pass (eyelids, cheeks, sky,
fur feel) and founder review of this clip before any two-character
or parallel-rendering work.
