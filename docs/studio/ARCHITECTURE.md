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

## SILMA 3.7 cleanup and measurement gate — 2026-11-30

A temporary push workflow is permitted only when both creation and cleanup are demonstrably supported. Before any inference, the exact branch/ref deletion path and workflow-file removal path must be known. After execution, verify the deleted branch/ref and workflow return HTTP 404. If the approved GitHub operation set cannot delete a branch/ref, do not create the temporary branch or workflow; do not expand permissions to work around the gap.

The PR #31 adapter tests establish schema conversion, chunk ordering, ALIF byte parity, fixed persona mapping, reference-manifest validation and checkpoint logic under tests. They are not live inference measurements. Until a 12-segment trial completes with verified SILMA/Vocos weights and PCM references in each shard, shard wall time, cache behavior, resume behavior, deterministic output parity and any 48-segment serial/parallel estimate remain UNKNOWN.

PR #31 merged at `a8fdaf72831ee17e484c123973c5cd13d1c53918`. Its final PR head passed 141 tests, Ruff and Actionlint on 8 workflows; direct Unit/Syntax and preflight job logs each had zero Arabic codepoints. Post-merge main CI status must be recorded only when a main-run/check result is directly available; PR checks alone do not prove a distinct post-merge main run.
