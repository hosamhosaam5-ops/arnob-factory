# ARNOB STUDIO — تعريف الأدوار

| الدور | المسؤولية | المدخلات | المخرجات | شروط الرفض |
|---|---|---|---|---|
| Owner | السلطة الإبداعية والقرار النهائي | request، brief، script، storyboard، QA | موافقة صريحة مسجلة خارج الأتمتة | لا bot أو PR يوقع بالنيابة |
| Producer | إدارة الطابور والحالة وحدود التشغيل | episode-request + queue | episode ID، queue item، run cap، approval reference | لا تداخل، لا إنفاق، لا رفع خارجي، لا تشغيل دون تصريح |
| Researcher | التحقق من الحقائق والمفردات | الموضوع والعمر والهدف | research-brief مع URL/date/license لكل مصدر | كل حقيقة بلا مصدر داعم تستبعد أو توسّم uncertain |
| Writer | كتابة نص مناسب للطفل ومشكول | research-brief + series lexicon | raw/diacritized script، المتحدث، الانفعال، التوقيت | ادعاء بلا مصدر، تشكيل غير محسوم، مقطع >6s |
| Director | تحويل كل مقطع إلى قصة مرئية | validated script | shot-list، storyboard، تعابير وانتقالات وsafe areas | لا لقطة بلا segment؛ لا أصل غير مرخص |
| Audio Engineer | التخطيط والتحقق الصوتي | script + persona map + PCM/model references | audio-plan، seeds، WAV/MP3، RTF، silence/peak/ASR/LUFS diagnostics | لا تغيير hashes/NFE16؛ لا normalization لإخفاء peak؛ لا قص للصمت الداخلي |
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


## Researcher and Writer — per-episode authoring path

1. Read the current queue item, relevant vocabulary band, reviewed pronunciation lexicon, source policy and existing progress record before authoring.
2. The Researcher task is performed manually by the assistant: inspect primary/open sources, record URL, read date and accepted license, write the research brief, distinguish confirmed from uncertain claims, and exclude uncertain claims and blocked categories from episode text.
3. The Writer task is also manually authored by the assistant. There is no free authoring model configured without an API key; do not introduce a service or request a secret to fill that gap. Build the script from the reviewed brief and lexicon, use the character bible and age-band structure, add a visible or licensed-sound interaction cue, and record explicit segment timings.
4. Run the research-brief validator, script validator, JSON contract checks and tests. Validators print only ASCII IDs, numeric measurements and reason codes; test output is checked for U+0600–U+06FF leakage.
5. Recheck factual sources, word forms, age suitability, blocked terms, timing, pauses and asset license references. Any unresolved word or claim is removed rather than guessed.
6. Prepare the episode request/shot-list input only after these validations pass. A successful validator is not authorization to produce or publish. `approved_by_owner` remains unset until a real owner decision; no script or workflow may synthesize owner approval.

This flow is authoring-by-assistant followed by deterministic validation and then an owner-facing episode request. It uses no external free-model service and does not activate any schedule or publishing integration.
