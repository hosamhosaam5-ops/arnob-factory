# ARNOB STUDIO — المعمارية

## سير الحلقة

\`\`\`mermaid
flowchart TD
  A[Episode request] --> B[Producer]
  B -->|queue + approval reference + zero-spend gate| C[Researcher]
  C -->|facts, sources, dates, licenses, vocabulary| D[Writer]
  D -->|raw text + full tashkeel + speaker + timing| E[Director]
  E -->|shot list + storyboard + safe areas| F[Audio engineer]
  F -->|voice map + audio plan + pinned hashes| G[SILMA bounded seed search]
  G -->|WAV/MP3 + RTF + seed diagnostics| H[Renderer]
  H -->|16:9/9:16 candidate + SRT + manifest| I[QA]
  I -->|all immutable gates pass| J[Archive]
  J --> K[Publish package builder]
  K --> L[Ready for owner review]
  L --> M[Owner decision outside CI]
  M --> N[Manual publication outside ARNOB]
  I -->|failed check| X[Retain evidence; block]
  B -->|missing approval, license, budget| X
\`\`\`

## مراحل ومدخلات ومخرجات وبوابات

| المرحلة | المدخل | المخرج | البوابة |
|---|---|---|---|
| Request | موضوع، سلسلة، عمر، نوع، صيغة، سقف التشغيل | episode-request | schema valid، zero spend، local only، owner approval remains explicit |
| Producer | request + queue | queue item، episode ID، status، approval reference | no duplicate active job؛ run cap؛ no approval synthesized |
| Researcher | الموضوع والعمر والهدف | research brief: facts, sources, dates, licenses, vocabulary | كل fact له مصدر وقراءة حديثة؛ uncertain ليس confirmed |
| Writer | research brief + series lexicon | raw + diacritized script، speaker IDs، emotion، timing | child-safe language، full tashkeel، segment <=6s، total duration matches |
| Director | validated script | shot-list + storyboard preview + transitions | كل segment مرتبط بلقطة؛ safe areas/contrast؛ original assets |
| Audio engineer | script + persona references | audio-plan، seed list، pronunciation/ASR/LUFS diagnostics | immutable PCM/model hashes، NFE16، seed silence <0.45، peak <0.95 |
| SILMA | audio-plan | bounded seed candidates + WAV/MP3 + manifest | max 8 seeds، no retry without approval، pinned hashes |
| Renderer | storyboard + approved WAVs | MP4 16:9/9:16 + SRT + report | no inner-silence removal، no overwrite، format/duration checks |
| QA | rendered files + source hashes | structured report | silence ≤0.5s، A/V ≤0.15s، detector -50dB، peak <0.95، black ≤0.25s |
| Archive | passing or failed evidence | hashes + logs + manifests | retain failure evidence، no external media upload |
| Publish package | passing media + metadata + source licenses | title/description/tags/chapters/thumb/subtitles/disclosures | ready-for-owner-review only، no publish API |
| Owner | complete package | explicit review/decision | merge/CI never counts as content approval |

## قيود النظام

- arnob-factory هو مستودع التنفيذ. arnob-studio الخاص قُرئ كسياق فقط ولم يُعدل.
- Writer/Researcher مهام تأليف بشرية/مساعد، ولا يوجد استدعاء LLM API.
- whisper.cpp مرشح ASR؛ لا WER gate حتى ينجح التثبيت والاستدلال والقياس.
- لا GPU مدفوع، ولا مفاتيح أو خدمات مدفوعة، ولا Cloudflare/Telegram/YouTube.
- schedule 12:00 Riyadh يبقى غير مفعّل.
- QA thresholds وPCM/SILMA/Vocos hashes ثابتة؛ لا قص للصمت الداخلي ولا رفع gain لإخفاء clipping.
