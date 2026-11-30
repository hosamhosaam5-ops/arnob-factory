# ARNOB STUDIO — المعمارية

## سير الحلقة

```mermaid
flowchart TD
  A[Episode request] --> B[Producer]
  B -->|queue + approval reference + zero-spend gate| C[Researcher]
  C -->|facts, sources, dates, licenses, vocabulary| D[Writer]
  D -->|raw text + full tashkeel + speaker + timing| E[Director]
  E -->|shot list + storyboard + safe areas| F[Audio engineer]
  F -->|voice map + audio plan + pinned hashes| G[SILMA bounded seed search]
  G -->|WAV/MP3 + RTF + seed diagnostics| H[Renderer]
  H -->|16:9/9:16 candidate + SRT + manifest| I[QA: video + ASR + audio]
  I -->|all immutable gates pass| J[Archive]
  J --> K[Publish package builder]
  K --> L[Ready for owner review]
  L --> M[Owner decision outside CI]
  M --> N[Manual publication outside ARNOB]
  I -->|failed check| X[Retain evidence; block]
  B -->|missing approval, license, budget| X
```

## مراحل ومدخلات ومخرجات وبوابات

| المرحلة | المدخل | المخرج | البوابة |
|---|---|---|---|
| Request | موضوع، سلسلة، عمر، نوع، صيغة، سقف التشغيل | episode-request | schema valid، صفر إنفاق، محلي فقط؛ `approved_by_owner` يظل false ما لم يضبطه المالك صراحة |
| Producer | request + queue | queue item، episode ID، status، approval reference | لا تداخل؛ سقف تشغيل؛ لا توليد للموافقة |
| Researcher | الموضوع والعمر والهدف | research brief: facts, sources, dates, licenses, vocabulary | كل حقيقة لها مصدر وقراءة حديثة؛ uncertain ليس confirmed |
| Writer | research brief + series lexicon | raw + diacritized script، speaker IDs، emotion، timing | لغة آمنة، تشكيل كامل، segment ≤6s، مجموع المدة مطابق |
| Director | validated script | shot-list + storyboard preview + transitions | كل segment مرتبط بلقطة؛ safe areas/contrast؛ أصول أصلية |
| Audio engineer | script + persona references | audio-plan، seed list، pronunciation/ASR/LUFS diagnostics | LUFS-I -23..-14 warning-only؛ PCM/model hashes ثابتة، NFE16، seed silence <0.45، raw peak <0.95 |
| SILMA | audio-plan | bounded seed candidates + WAV/MP3 + manifest | max 8 seeds، لا retry دون موافقة، بصمات ثابتة |
| Renderer | storyboard + approved WAVs | MP4 16:9/9:16 + SRT + report | لا حذف للصمت الداخلي؛ لا overwrite؛ format/duration checks |
| QA | rendered files + source hashes | تقرير فيديو وصوت وASR | silence <0.5s، A/V ≤0.15s، detector -50dB، peak <0.95، black ≤0.25s؛ ASR smoke لا يعادل WER |
| Archive | أدلة النجاح والفشل | hashes + logs + manifests | حفظ الأدلة؛ لا رفع خارجي |
| Publish package | وسائط ناجحة + metadata + licenses | title/description/tags/chapters/thumb/subtitles/disclosures | ready-for-owner-review فقط، بلا publish API |
| Owner | الحزمة الكاملة | قرار صريح | CI أو PR لا يعد موافقة محتوى |

## قيود النظام

- arnob-factory هو مستودع التنفيذ. arnob-studio الخاص قُرئ كسياق فقط ولم يُعدل.
- Writer/Researcher مهام تأليف ينفذها الوكيل لكل حلقة؛ لا استدعاء LLM API مجاني مثبت.
- whisper.cpp MIT مرشح ASR؛ نجاح build/inference لا يثبت WER ولا ينشئ QA gate دلالياً.
- لا GPU مدفوع، ولا مفاتيح أو خدمات مدفوعة، ولا Cloudflare/Telegram/YouTube.
- schedule 12:00 Riyadh غير مفعّل.
- QA thresholds وPCM/SILMA/Vocos hashes ثابتة؛ لا قص للصمت الداخلي ولا رفع gain لإخفاء clipping.


## Content-addressed SILMA cache

The SILMA generator checks a cache key made from the SHA-256 of source text, approved reference PCM, seed, SILMA weights and Vocos weights. A verified successful WAV/MP3 pair is reused without inference; identical previously rejected auto-seed candidates are skipped and recorded in the manifest. Cache entries cannot override the evaluator, change the candidate order, or relax silence/peak/duration limits. Workflow logs contain identifiers and truncated fingerprints only.

## LUFS advisory range

Integrated loudness uses the owner-approved -23 to -14 LUFS-I inclusive measurement band. This is a warning-only diagnostic, not a blocking gate and not a YouTube specification. A below-range gain request is constrained by the unchanged raw sample-peak limit of strictly less than 0.95; no positive gain is applied when that prediction would violate the limit. Above-range levels are reported but not attenuated automatically.

## Audio integrity rule

Voice-only silence is measured before any music/SFX mix. A mixed track cannot overrule a failed voice-only silence result. The reference mixer has no limiter on the output and no voice normalization. Source PCM/model hashes remain immutable.


## Legacy ALIF peak exception

Only alif-episode-v1 has a dated owner-acknowledged audit exception. Its raw source measurement remains a fail at 0.99038696 against the unchanged `<0.95` limit. The mixed measurement (0.718) cannot override the raw measurement. All new audio remains strict; exceptions are exact-ID only and fail-closed.


## Distributed SILMA execution boundary

The distributed trial requires an adapter between writer segments and the generator's existing chunks contract. The adapter must preserve source text, persona mapping, ordering and duration metadata; it must not alter seed order or any QA threshold. Each shard must independently verify the approved pistachio/hazelnut PCM references and exact SILMA/Vocos weight fingerprints before inference, then checkpoint each completed segment and restore the same cache namespace across shards.

The existing generator currently hard-codes the ALIF episode ID and a one-chunk push request. It is not yet a four-segment shard runner for letter-b-mini. Until an adapter and parity/resume tests exist, do not dispatch the distributed workflow. No 3.7 inference was run on 2026-11-30; shard performance and 48-segment timing remain UNKNOWN.


## Writer → generator adapter (2026-11-30)

\`script_to_chunks.py\` maps validated writer segments to generator chunks deterministically. Order maps to \`chunk-NN\`; speaker IDs map to fixed persona/reference/settings; \`diacritizedText\` is copied unchanged to \`text\`; episode and source IDs are preserved; source bytes are SHA-256 fingerprinted. Legacy ALIF chunks are copied without mutation.

The generator defaults \`--episode-id\` to \`letter-alif\`, accepts explicit ordered \`--chunk-ids\`, and supports verified checkpoint restore that skips completed chunk IDs. A restore requires matching episode, source manifest, selection, text/speaker, PCM reference, SILMA/Vocos model and media hashes.

The reference manifest is deterministic and built from pinned WAV assets without running eSpeak. Full-file and PCM hashes plus container metadata and voice configuration are validated before inference. No audio acceptance threshold is altered.


---

## SILMA 3.7 shard trial — measured state, 2026-11-30

### Operational topology

- PR #33 merged the permanent stale-ref cleaner `.github/workflows/_cleanup-tmp-branches.yml`. The cleaner supports manual dispatch or pushes to `cleanup/**` only; no schedule is installed.
- It enumerates repository branches, protects open-PR heads, and relies on the latest branch `CreateEvent` timestamp for age. Only refs under `tmp/**` or `run/**` older than one hour are eligible. Missing creation events are skipped. After delete, a GET 404 is mandatory evidence.
- The disposable `_shard-trial.yml` existed only on `tmp/shard-trial-20261130`; it was never added to main. The final resume run uploaded its checkpoint artifact before deleting the branch and recording `TEMP_BRANCH_DELETE=HTTP_404`. Direct GET confirmed the ref was 404 and the temporary workflow file was absent from main.

### SILMA 3.7 data path

- Source: `studio/writer/letter-b-mini.json` (24 ordered segments); the trial used only the first 12.
- The writer adapter produced the canonical manifest. Three shards each selected exactly four ordered IDs: 01–04, 05–08, and 09–12. Each shard used Python 3.12, the CPU-only SILMA stack, Method A committed references, `--auto-seed --max-seeds 8 --chunk-ids`, and checkpoint/cache artifacts.
- The SHA-256 identities of SILMA and Vocos weights and both reference PCM streams were checked before inference in every shard. QA constants remained unchanged: maximum internal silence 0.45s, peak <0.95, and existing duration/RMS checks.
- All 12 segments passed on their first tested seed. Rejected seed count=0; failed segments=0; no segment exhausted eight seeds. Each selected seed, longest internal silence, peak amplitude, and media fingerprints are recorded in `docs/studio/PROGRESS.md`.
- Resume run 3 restored shard-01 and skipped all four already-completed segments. Its manifest reports `modelInferenceInvoked=false`, `resumedCompletedSegmentCount=4`, and exact WAV/MP3 parity for all four IDs.

### Timing and resource model

- The 3 measured full-shard wall times were 235.598203s, 223.512829s, and 345.761060s. Cold weight retrieval took 11.433583s; action-cache restores, warm model lookups, seed-cache restores, memory snapshots and disk usage are recorded in the progress report.
- The 48-segment end-to-end projection models twelve four-segment shards. Serial means 12 shards one after another; parallel means three concurrent shard slots over four waves. It adds the shared cold weight retrieval once. It remains an extrapolation—not a 48-segment execution—and assumes comparable runner capacity, cache behavior, install cost and segment distribution.
- The per-segment inference-only projection is reported separately from end-to-end shard wall time. The latter includes CPU stack installation and caches. Do not mix these measures.
- The cgroup peak-memory source returned 0 and is not treated as a measured peak. Available/total RAM snapshots and disk-used values are the valid observations.

### Console logging contract

- The first inference run exposed 428 raw Arabic codepoints across the three generation logs because the upstream TTS library prints each input text chunk to stdout. This is a recorded logging-policy breach, not an audio-QA failure.
- `scripts/silma_episode.py` now configures stdout and stderr with ASCII `backslashreplace` before parsing/inference, and a unit test protects the behavior. The checkpoint-resume run used the same ASCII mode and its job log contained 0 Arabic codepoints. Do not claim historical logs have been rewritten.
- QA must scan both GitHub job logs and uploaded generation log files; source text and generated WAV/MP3 remain unchanged by this console-encoding safeguard.

### Main CI and production isolation

- Main commit `bd82cf726fe9cbc97df2cb1e30920b2a59671759` has two verified push runs: letter-card-checks #186 (`46499006078`) and unified-episode-validation #90 (`46499006175`), both success on the exact same SHA.
- The separate `letter-card-pipeline` production workflow remains at 8 total runs; latest Run #8 is `46130035251` and succeeded. No production dispatch, publication, deployment, spend, secret change, or QA-threshold modification occurred in this trial.
