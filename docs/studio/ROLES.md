# ARNOB STUDIO — تعريف الأدوار

| الدور | المسؤولية | المدخلات | المخرجات | شروط الرفض |
|---|---|---|---|---|
| Owner | السلطة الإبداعية والقرار النهائي | request، brief، script، storyboard، QA | موافقة صريحة مسجلة خارج الأتمتة | لا bot أو PR يوقع بالنيابة |
| Producer | إدارة الطابور والحالة وحدود التشغيل | episode-request + queue | episode ID، queue item، run cap، approval reference | لا تداخل، لا إنفاق، لا رفع خارجي، لا تشغيل دون تصريح |
| Researcher | التحقق من الحقائق والمفردات | الموضوع والعمر والهدف | research-brief مع URL/date/license لكل مصدر | كل حقيقة بلا مصدر داعم تستبعد أو توسّم uncertain |
| Writer | كتابة نص مناسب للطفل ومشكول | research-brief + series lexicon | raw/diacritized script، المتحدث، الانفعال، التوقيت | ادعاء بلا مصدر، تشكيل غير محسوم، مقطع >6s |
| Director | تحويل كل مقطع إلى لقطة ومشهد وتوقيت | validated script + optional post-edge-trim WAVs | deterministic shot-list، timing CSV، storyboard PNGs، 16:9/9:16 | لا لقطة بلا segment؛ لا تعديل للصوت أو حذف للصمت الداخلي؛ لا تجاوز safe-area/contrast |
| Audio Engineer | فحص الصوت الخام ومزج مرجعي بلا إخفاء للعيوب | script + fixed PCM/weights + CC0 assets | voice-only gate، LUFS/peak، gain decision، sidechain mix، seed cache | فحص الصمت قبل الموسيقى؛ لا limiter ولا قص داخلي ولا تغيير fingerprints أو عتبات |
| Render Engineer | إخراج فيديو أفقي/عمودي وبودكاست مرئي | storyboard + approved audio | MP4 16:9/9:16، SRT، report | لا رندر عند ترخيص/QA فاشل؛ لا overwrite |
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


## Seed cache protocol

- Cache identity is SHA-256 over source text, approved reference PCM SHA-256, selected seed, SILMA weight SHA-256, and Vocos weight SHA-256.
- Only candidates that pass the existing evaluator are stored as reusable WAV/MP3 pairs; bytes are hash-verified before reuse.
- Auto-seed QA rejections are memoized per identical identity key so the same failed seed is not inferred again. A changed text, reference, seed, or either weight produces a different key.
- Cache hit/miss and rejection data use segment IDs, numeric metrics, and 12-character digest prefixes only; source text and complete keys never enter workflow logs.
- Cache is an optimization only: seed order, evaluator outputs, thresholds and the generated media bytes must remain unchanged.

## Audio measurement protocol

1. Run silence detection on the standalone voice track before music or SFX.
2. Record integrated LUFS, sample peak, true peak, longest internal silence and A/V delta with source hashes.
3. Measure integrated LUFS-I against the owner-specified advisory band -23 to -14 inclusive. This is warning-only, not a blocking QA gate or YouTube specification.
4. When below -23 LUFS-I, gain may raise the source to -23 only if predicted raw sample peak remains strictly below 0.95. Above -14, do not attenuate; report a warning. If the peak guard rejects gain, preserve 0 dB.
5. Cache only successful WAV/MP3 candidates using hashes of text, PCM reference, seed and both immutable weights.


## Legacy peak exception

The 0.95 raw-source sample-peak gate applies to every newly generated audio source. Only an exact, dated, owner-acknowledged episode ID may carry a historical exception. The raw measurement must remain visible as pass/fail independently of the exception; mixed-track peak cannot override source peak. New episode IDs remain strict.


## Distributed SILMA trial readiness (Part 3.7)

- Monitoring must distinguish measured shard timings from estimates; absent runs are recorded as UNKNOWN, never as zero.
- DevOps may create a temporary push-triggered trial workflow only after the generator accepts the exact writer manifest shape, shard boundaries, checkpoint semantics and reference/model preflight.
- Audio Engineer must verify both persona PCM fingerprints and the exact SILMA/Vocos weight fingerprints inside each shard before inference. Rejections remain memoized by the full content-addressed key.
- A shard is not a successful unit merely because its workflow exits zero: every segment requires the existing unchanged silence, peak and duration evaluation, manifest record and media fingerprint.
- No estimate for 48 segments may be presented as measured throughput until a 12-segment trial provides per-shard wall time and download/cache timing.
- Current scripts/silma_episode.py accepts the ALIF chunks/single-chunk push contract, not the letter-b-mini segments/four-segment shard contract. The 2026-11-30 trial was therefore blocked before inference; no trial artifacts or measurements exist.


## Writer-to-SILMA ownership

- Script Writer owns the approved source schema, segment order, speaker IDs, raw text and diacritized text.
- The adapter owns deterministic conversion to chunk IDs, source script ID and source SHA-256 provenance. It never prints source text in rejection output.
- Audio Engineer owns Method A persona settings: fistak → pistachio / ar+f3 / speed 160 / pitch 68; bondoq → hazelnut / ar+m3 / speed 140 / pitch 43; NFE 16.
- DevOps may shard only with exact chunk ID authorization, model/reference fingerprint preflight, bounded auto-seed, and verified checkpoint restore. Existing audio QA gates are not to be changed.
- QA owns ALIF parity, 24-segment conversion, reference identity and ASCII-only rejection tests. No-inference tests do not certify generated audio quality.


---

## SILMA 3.7 trial stop condition — 2026-11-30

- DevOps must verify a supported cleanup path for both the temporary branch/ref and temporary push workflow before creating either resource. Required post-cleanup evidence is an HTTP 404 for the deleted branch/ref and workflow file.
- If branch/ref deletion cannot be performed through an already-authorized operation, stop before creating the temporary workflow or pushing a trial branch. Do not add permissions or secrets to manufacture cleanup capability.
- QA records the PR #31 no-inference evidence separately from generated-audio evidence. The final PR head passed 141 tests; this does not certify SILMA output, per-shard measurements, cache/resume behavior in live inference or 48-segment throughput.
- Performance estimates for 48 segments require actual serial and parallel 12-segment trial timings. Until those measurements exist, report serial time, parallel time and speedup as UNKNOWN.
