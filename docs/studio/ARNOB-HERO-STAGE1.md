# ARNOB HERO Stage 1 — maximum quality stills (owner addendum 2026-12-22)

Owner verdict on Proof 1.5 look: bad. This stage rebuilds Zaatar and the world
Hero-first. Rules kept: $0, original characters only (repo Zaatar design),
no publishing, **no Proof 2 / Stage 2 until owner approves**, honest scores.

## What was built (`scripts/studio/arnob3d/hero_stage1.py`)
- Hero default for every shot: 1920x1080, 192 samples cap, adaptive sampling
  (threshold 0.025), OpenImageDenoise (albedo+normal), 8 max bounces
  (glossy/transmission 8), motion blur 0.35 shutter, AgX. One 3840x2160
  close-up still. Caustics tested and left off: no visible gain, large cost.
  Draft tier (960x540) exists for iteration only and is never delivered.
- Character depth: real particle fur (clumped, kinked, root->tip colour,
  hair BSDF) on head/body/cheeks/ears/tuft/tail/limbs; hair dynamics on
  ears/tail/tufts + keyframed whisker idle sway; cloth-simulated scarf tail
  with pinned top row and baked cache; layered eye (SSS sclera, radial-fibre
  iris, pupil, glossy cornea dome, wet meniscus ring, reflection cards
  visible only to glossy rays); SSS + micro-bump skin/pads/nose, short-fur
  fur-to-skin blend at muzzle/belly/paws; forehead leaf marking and folded
  ear tip kept; brow ridges are furred, not slabs.
- Turnaround sheet (front, 3/4, side, back) and expression sheet (happy,
  surprised, sad, laugh, visemes A/E/O/MBP) rendered at Hero resolution.
- World: Nishita sky, sun + warm key/cool fill/rim/ground bounce, depth
  layers (hills, round + pine trees with furred canopies, bushes, flowers,
  foreground bokeh), grass hair with dynamics, SSS clouds, floating dust,
  volumetric light-shaft volume (low density), hand-made colour script per
  scene (`COLOR_SCRIPT`), compositor glare + subtle chromatic dispersion +
  vignette + colour balance. Film grain node is not available in this
  Blender build's compositor; grain is the one compositing item not applied.

## Measured cost (local 1.5-CPU VM; CI runner is 4 vCPU / 16 GB)
- Draft 480x270, 12 samples: build ~60 s, render ~54-65 s (close/wide).
- Profiling: fur and volume dominate; hiding fur cut a 2-sample 480x270
  render from ~56 s to ~24 s.
- Hero estimate from draft scaling (16x pixels, adaptive ~3-4x samples):
  roughly 45-70 min/frame locally, ~18-28 min/frame on a CI runner.
  That is inside the owner's ~600 s/frame budget only on CI-class hardware
  if adaptive sampling stops early; it must be confirmed by the CI run's
  own `HERO_RESULT` timings, not assumed.
- 5-minute episode projection at an assumed 300 s/frame on CI:
  12 fps = 3,600 frames = 300 runner-hours (15 h wall at 20 concurrent);
  24 fps = 7,200 frames = 600 runner-hours (30 h wall at 20 concurrent).
  At 600 s/frame those double. `hero_chunks.py` computes this from any
  measured seconds/frame and plans per-frame chunks capped at ~5 h with
  resume (finished frames skipped) and per-chunk artifacts.

## GitHub Actions terms — plain assessment
20 concurrent jobs is the official Free-account concurrency limit and
rendering is not banned by name (cryptomining is). But saturating 20 jobs
for hours, repeatedly, as a render farm risks GitHub's "excessive usage in
public repositories" / disproportionate-burden clauses and account
restriction; there is no official safe-hours harbour. Lighter schedule:
manual dispatch only, 4-5 concurrent jobs as the norm, ~10-15 runner-hours
per day maximum and not daily, short artifact retention (Free artifact
storage is 500 MB), proxy first and Hero only for approved final shots.
Long-term heavy rendering belongs on a self-hosted runner or dedicated
service, not GitHub-hosted runners.

## Cadence
Daily 12:00 Hero delivery is not realistic. Realistic: one Hero episode
(1 minute, 12 fps) every 5-7 days under the lighter schedule above, with
Standard-tier shorts/episodes filling the daily slot; a 5-minute Hero
episode is a multi-week event render, not a routine product.

## Quality gate scores (0-5, honest, from draft stills; Hero re-score on CI stills)
| Item | Score | Why |
|---|---:|---|
| Silhouette appeal | 3 | Readable pear body, ears, tail; limbs still simple |
| Face/eye life | 2 | Eyes layered but lids/meniscus read oddly, iris small |
| Fur believability | 3 | Real strands and clumping; still cottony, grey-leaning |
| Lighting richness | 3 | Warm key/rim/sky; background blows out pale |
| Environment depth | 2 | Layers exist; hills/trees read as mint blobs |
| Colour harmony | 2 | Sage/scarf right family; overall desaturated wash |
| Noise/artifacts | 3 | OIDN clean at draft; DOF + volume soften detail |
| Overall film quality | 2 | Better than Proof 1.5, not film quality yet |

**Gate result: FAIL — not every item >= 4. Stage 2 must not start.**
Iterations used: 5 (exposure/volume, fur length/kink, colour saturation,
eye/meniscus, environment saturation). Blockers: procedural modelling
ceiling (no sculpted forms), eye construction, environment art direction.
Recommendation: owner reviews Hero stills; next investment is sculpted
character forms + eye rebuild + environment palette pass, still Stage 1,
before any animation/Proof 2. Flow remains the publishable production line.
