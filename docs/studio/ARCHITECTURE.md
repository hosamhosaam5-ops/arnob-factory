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
| Audio engineer | script + persona references | audio-plan، seed list، pronunciation/ASR/LUFS diagnostics | PCM/model hashes ثابتة، NFE16، seed silence <0.45، peak <0.95 |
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


## Audio integrity rule

Voice-only silence is measured before any music/SFX mix. A mixed track cannot overrule a failed voice-only silence result. The reference mixer has no limiter on the output and no voice normalization. Source PCM/model hashes remain immutable.


## Render execution

The render-shard utility reuses the existing SVG/Arabic-overlay renderer. Frame tasks are keyed by input/text digest and renderer fingerprint; serial, parallel, checkpoint-resume and cache-replay outputs are compared by SHA-256. The five-minute/7200-frame estimate is a linear extrapolation from the fixed 535-frame ALIF reference, not a complete measured production render. The partial-checkpoint exercise restores only hash-verified frames and renders the missing set; parent and worker maximum RSS are recorded separately.


## Run 8 render input gates

The shard workflow verifies the fixed artifact digest, both model-weight SHA-256 values and pre-inference verification flags, the recorded legacy reference manifest, the explicit chunk-03 transition to the approved pistachio v2 reference, and the committed reference WAV file/PCM hashes. The historical Run 8 artifact keeps its legacy reference snapshot for chunks 01/05/07; chunk 03 alone carries the approved v2 transition. No SILMA generation or reference replacement occurs in the render workflow.

All 535 baseline frame files are checked against the pinned frame-hash manifest before the serial or parallel renderer is invoked.
