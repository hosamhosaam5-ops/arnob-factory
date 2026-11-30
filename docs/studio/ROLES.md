# ARNOB STUDIO — تعريف الأدوار

| الدور | المسؤولية | المدخلات | المخرجات | شروط الرفض |
|---|---|---|---|---|
| Owner | السلطة الإبداعية والقرار النهائي | request، brief، script، storyboard، QA | موافقة صريحة مسجلة خارج الأتمتة | لا bot أو PR يوقع بالنيابة |
| Producer | إدارة الطابور والحالة وحدود التشغيل | episode-request + queue | episode ID، queue item، run cap، approval reference | لا تداخل، لا إنفاق، لا رفع خارجي، لا تشغيل دون تصريح |
| Researcher | التحقق من الحقائق والمفردات | الموضوع والعمر والهدف | research-brief مع URL/date/license لكل مصدر | كل حقيقة بلا مصدر داعم تستبعد أو توسّم uncertain |
| Writer | كتابة نص مناسب للطفل ومشكول | research-brief + series lexicon | raw/diacritized script، المتحدث، الانفعال، التوقيت | ادعاء بلا مصدر، تشكيل غير محسوم، مقطع >6s |
| Director | تحويل كل مقطع إلى لقطة ومشهد وتوقيت | validated script + optional post-edge-trim WAVs | deterministic shot-list، timing CSV، storyboard PNGs، 16:9/9:16 | لا لقطة بلا segment؛ لا تعديل للصوت أو حذف للصمت الداخلي؛ لا تجاوز safe-area/contrast |
| Audio Engineer | فحص الصوت الخام ومزج مرجعي بلا إخفاء للعيوب | script + fixed PCM/weights + CC0 assets | voice-only gate، LUFS/peak، gain decision، sidechain mix، seed cache | فحص الصمت قبل الموسيقى؛ لا limiter ولا قص داخلي ولا تغيير fingerprints أو عتبات |
| Render Engineer | رندر حتمي ومقسّم وقابل للاستئناف | storyboard + approved audio + fixed renderer | 16:9/9:16 frame shards، hashes، checkpoints، cache metrics | لا تغيير PCM أو الأصول؛ لا حذف للصمت الداخلي؛ لا تجاوز black/flash/safe-area gates |
| QA Engineer | فحوص غير قابلة للتجاوز | كل المدخلات والمخرجات | report لكل check مع القيمة والحد | أي failed gate يمنع readiness |
| DevOps | workflows allowlisted واختبارات الثبات | PR/approved pins | CI، logs، Action evidence | لا schedule، لا paid services، no secrets |
| Monitoring | جمع الزمن والمقاييس | Actions runs + seed/render reports | STATUS/METRICS وRTF/pass-rate/minutes | UNKNOWN يظل UNKNOWN؛ estimate ليس measured |
| Archivist | حفظ أدلة الإنتاج | manifests، hashes، failed/passing QA | local manifest and repository artifacts | لا upload خارجي ولا حذف زمني |
| Publish-readiness packager | تجهيز metadata لا نشره | QA pass media + licenses | title/description/tags/chapters/thumb/SRT/audience/disclosure package | لا YouTube/Telegram API؛ owner review required |

## بروتوكول التعاون

1. Researcher يسلّم مصادر وURL وتاريخ قراءة؛ Writer لا يحوّل uncertain إلى confirmed.
2. Writer يسلّم نصاً خاماً ومشكولاً وspeakerId/segment timing؛ Director يربط كل segment بلقطة.
3. Audio Engineer يثبت PCM/model hashes ويصدر قياسات البذور؛ Renderer يحافظ على الصمت الداخلي.
4. QA يطبع القيمة المقاسة والحد لكل فشل؛ لا override.
5. Producer لا يضع ready-for-owner-review إلا بعد نجاح الآليّات؛ موافقة المالك تبقى pending حتى يقرر.
6. Packager يجهز metadata وsubtitles/chapters، ولا يملك صلاحية API نشر أو إرسال.


## Researcher / Writer protocol for every new episode

1. Re-read live `main`, `docs/studio/PROGRESS.md`, queue, run history and approvals before drafting.
2. Researcher reads each source and records stable URL, read date, license, ID and the claim it supports. Unverified material is marked uncertain/excluded and must not enter the script.
3. Validate the brief with `scripts/studio/validate_research_brief.py`; schema and semantic checks reject missing/unknown sources, off-list vocabulary, wrong initials after normalization and blocked categories.
4. Writer manually authors raw and fully marked text from the validated brief and Series Bible. No free LLM API/key is configured; this is a deliberate authored task rather than an assumed unattended model call.
5. Validate with `scripts/studio/validate_script.py` and estimate timing. Checks include age word caps, lexicon coverage and diacritics, target repetition, segment timing, expected pause ceiling and visual/SFX cues. CLI output uses ASCII identifiers and values only.
6. Human proofreading remains necessary for natural dialect, vocalization and child appropriateness. Structural PASS is not linguistic certification.
7. Submit the validated request and script for the owner's separate decision. No workflow or PR may set `approved_by_owner`; this phase does not trigger generation.


## Audio measurement protocol

1. Run silence detection on the standalone voice track before music or SFX.
2. Record integrated LUFS, sample peak, true peak, longest internal silence and A/V delta with source hashes.
3. Use -16 LUFS-I only as an internal ARNOB reference; YouTube's official upload settings do not specify a LUFS target.
4. Apply gain only when the predicted sample peak remains strictly below 0.95. Otherwise preserve 0 dB gain and report a warning.
5. Cache only successful WAV/MP3 candidates using hashes of text, PCM reference, seed and both immutable weights.


## Render integrity protocol

1. Hash every rendered frame and compare serial/parallel output byte-for-byte.
2. Preserve immutable source PCM and renderer inputs in the frame task key.
3. Verify checkpoints and frame cache entries before reuse; regenerate anything whose task key or image SHA differs.
4. Record measured per-frame time, cache hits, worker count, peak memory and free disk; estimates for 7200 frames remain extrapolations, not measured full renders.


## Render input gate

1. Verify the immutable Run 8 artifact digest and weight files before rendering.
2. Validate every chunk's recorded reference fingerprint, including the explicitly approved chunk-03 legacy-to-v2 transition.
3. Verify current approved WAV file and PCM hashes, and all 535 baseline frame hashes.
4. Only then run serial, three-process rendering, cache replay and partial checkpoint resume. The workflow never invokes SILMA or alters source PCM.
