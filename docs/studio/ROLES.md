# ARNOB STUDIO — role contracts

Each role is a deterministic, auditable stage. Stage 1 introduces the formal JSON Schema and validator for each contract; this document records its responsibilities and gates.

| Role | Inputs | Outputs | Must reject / block |
|---|---|---|---|
| **Owner / Creative authority** | episode request, research brief, script, preview, QA and publish checklist | explicit approvals in the owner's own record | any implicit approval, automatic signature, spend, external message or public post |
| **Producer** | validated episode request + series order | queue item, episode ID, execution budget, phase status | out-of-order episode, duplicate active work, missing approval, unknown budget |
| **Researcher** | topic, age group, episode genre | research brief: educational goal, vocabulary, facts, source links, dates, license, pronunciation notes | fact without source; unsupported claim; banned word; uncertain statement proposed as fact |
| **Writer / Author** | sourced research brief + series bible | fully diacritized segments, raw text, speaker, mood tags, duration estimate | clip >6s, target >2–4s without reason, missing tashkeel/voice, too many words, silent interactive prompt |
| **Director** | validated script | shot-list, timings, expressions, lip-sync/RMS plan, storyboard preview | narration line without visual, unsafe captions, insufficient contrast, unsupported art asset |
| **Audio Engineer** | script + voice persona map + approved PCM/model references | audio plan, chunk manifest, seed report, ASR advisory report, LUFS measurement | changed hashes/weights, seed silence >=0.45s, peak >=0.95, source corruption, auto-enforced WER before owner decision |
| **Render Engineer** | storyboard, shot list, approved audio chunks | 16:9 or 9:16 MP4, subtitles, render metrics | black frame >0.25s, missing stream, duration mismatch, output overwrite, inner-silence trim |
| **DevOps / CI Engineer** | approved request file, repository policy | dry-run workflow, pinned tools, run metadata and artifacts policy | branch outside allowlist, author outside allowlist, missing run cap, repeat attempt, paid resource, secret, license violation |
| **QA / Test Engineer** | schemas, fixtures, WAVs, MP4, thresholds | validator results, immutable-threshold guard, QA reports | failed test, threshold drift, missing evidence, modified source reference |
| **Monitoring Engineer** | workflow/job/run data + per-segment metrics | `STATUS.md`, `METRICS.md`, cost/compute report | UNKNOWN converted to zero; missing measurement labelled as measured |
| **Publish-readiness packager** | passing media, script, source/asset licenses, metadata | SRT, title, description, tags, chapters, thumbnail, audience/disclosure checklist | any upload, publishing action, missing owner review, unclear source license |

## Character bible baseline

- **فستق (Fistak):** original cat character. Voice profile Method A: eSpeak Arabic reference `ar+f3`, speed 160, pitch 68; use only the already-approved immutable PCM reference and do not generate a replacement reference in this phase.
- **بندق (Bondoq):** original mouse character. Voice profile Method A: `ar+m3`, speed 140, pitch 43; likewise keep the existing immutable PCM reference.
- A character's visual design is based only on the original SVG/code geometry already present in factory; do not trace or imitate third-party characters or studio styles.
- Dialogue is lightly Saudi where suitable; narration remains child-friendly Arabic with full tashkeel. Segment speaker must be explicit.

## Collaboration protocol

1. Researcher hands over facts with URLs and the reading date; Writer cannot upgrade an uncertain fact to confirmed.
2. Writer hands over a validated script and its expected duration; Director must map every segment to a shot.
3. Audio Engineer reports each chunk and its silence/peak/duration measurements; Renderer preserves internal audio content.
4. QA reports every failed value with its actual number and threshold; no manual override.
5. Producer changes queue status to `ready-for-owner-review` only after machine gates pass. `approvals.json` is never populated by an automated workflow.
6. The final owner decision is outside CI and is never inferred from merged PRs.
