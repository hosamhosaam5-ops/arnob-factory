# ARNOB STUDIO — architecture and stage gates

## Purpose

A file-first production control plane for original Arabic children's educational and story videos. The system stops at a local, owner-reviewable publish package. It does not publish to YouTube, send Telegram, call Cloudflare, create paid resources, or upload final media externally.

## End-to-end flow

```mermaid
flowchart TD
  A[Owner episode request] --> B[Producer: queue + consent gate]
  B -->|approved request only| C[Researcher: sourced research brief]
  C -->|facts verified + age vocabulary| D[Writer/Author: tashkeel script]
  D -->|script validator + duration| E[Director: shot list + storyboard]
  E -->|storyboard preview and safe-area check| F[Audio Engineer: audio plan]
  F --> G[SILMA seed selection on pinned references]
  G -->|audio manifest + seed metrics| H[Renderer: 16:9 / 9:16]
  H --> I[QA: immutable thresholds + source hashes]
  I -->|pass only| J[Local archive + hashes]
  J --> K[Publish-package builder]
  K --> L[Ready for owner review]
  L --> M[Owner approval / manual publication outside this system]
  I -->|fail| X[Retain failed evidence; block]
  B -->|missing approval / budget / license| X
```

## Component boundaries

| Component | Input | Output | Gate |
|---|---|---|---|
| Producer | `episode-request.json` | queue item, approval reference, cost envelope | owner consent must be present, never synthesized by code |
| Researcher | topic + age profile | `research-brief.json` with one source per fact | no unreferenced fact in script |
| Writer | verified research brief + series bible | `script.json` | fully diacritized Arabic, age vocabulary, per-segment limits |
| Director | validated script | `shot-list.json`, storyboard PNG | every narration segment maps to shot; text safe-area/contrast |
| Audio engineer | script + persona references | `audio-plan.json`, SILMA manifest, seed diagnostics | pinned PCM/model hashes; seed silence <0.45s; peak <0.95 |
| Renderer | shot-list + approved WAVs | MP4 + SRT + render manifest | duration/format/source integrity; no inner silence removal |
| QA | render + audio + manifests | QA report and package fingerprints | silence <0.5s; A/V delta <0.15s; -50dB; peak <0.95 |
| Archive | passing outputs | internal metadata, checksums, retained logs | no external media release/upload without a separate owner-approved rule |
| Publish package | passing media + sources + owner checklist | title, description, tags, chapters, thumbnail, SRT, disclosures | state = `ready-for-owner-review`; no publish call |
| Monitor | Actions run metadata, QA metrics | STATUS/METRICS | unknown data remains UNKNOWN, not zero |

## State machine

```mermaid
stateDiagram-v2
  [*] --> planned
  planned --> research: request valid
  research --> authoring: facts sourced
  authoring --> directing: script valid
  directing --> audio: shot list valid
  audio --> rendering: audio checks pass
  rendering --> qa: media created
  qa --> ready_for_owner_review: every QA gate passes
  qa --> blocked: any gate fails
  ready_for_owner_review --> approved_by_owner: explicit owner record only
  approved_by_owner --> manually_published: owner acts outside system
  blocked --> planned: new version after review; prior evidence retained
```

## Hard invariants

- Main changes only through a pull request whose CI is green, then squash merge.
- No paid APIs, secrets, Cloudflare resources, Telegram or YouTube connections.
- No schedule activation; the Asia/Riyadh 12:00 target remains disabled configuration.
- Do not mutate PCM references or SILMA/Vocos weights.
- Audio QA thresholds are immutable. Internal pauses are preserved by the renderer; long gaps are fixed at script/audio-design stage, not cropped from the center of audio.
- Failure reports and media evidence are retained. No destructive cleanup or overwriting a previous artifact.
- The publish-package is a checklist for the owner, not an upload client.
