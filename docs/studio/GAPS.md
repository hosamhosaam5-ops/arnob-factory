# ARNOB STUDIO — سجل الفجوات (الجزء 1)

**مرجع التدقيق:** main @ 2941bbba9ce3b132e1cb8199cbba1984a3cff5c0 (قراءة حية في 2026-11-29).
**المستودع السياقي:** hosamhosaam5-ops/arnob-studio (خاص، تمت القراءة فقط).
**الخطورة:** P0 مانع سلامة/إنتاج؛ P1 مانع وظيفة أساسية؛ P2 نقص قياس/تشغيل؛ P3 تحسين.
**الجهد:** تقدير هندسي بالأيام، وليس زمناً مقاساً.

## جدول الفجوات

| # | الفجوة | الأثر التشغيلي | الخطورة | الدليل (ملف:سطر) | الدور المعالج | الجهد |
|---:|---|---|---:|---|---|---:|
| 1 | تراخيص أدوات الرندر الحالية تتجاوز allowlist | لا يجوز إطلاق الرندر الحالي تحت MIT/Apache/BSD/CC0/CC-BY دون بدائل متوافقة أو قرار سياسة مستقل | P0 | character-episode-v2-render.yml:69-78 يثبت تثبيت FFmpeg/librsvg/Noto؛ LICENSES.json يسجل LGPL لـFFmpeg/librsvg وOFL-1.1 لـNoto؛ scripts/install_cpu_stack.sh:5 يتضمن eSpeak NG GPL-3.0-or-later | DevOps + مسؤول التراخيص | 2–5 أيام |
| 2 | مقطع ملتزم بالمستودع يتجاوز ذروة اختيار البذرة | المقطع لا يجتاز شرط peak <0.95؛ لا يجوز تطبيعه أو إعادة كتابة الأصل لإخفاء ذلك | P0 | assets/audio/manifest.json، chunk-07: peakAmplitude=0.99996948؛ scripts/evaluate_silma_seed.py:18-19؛ scripts/silma_episode.py:53-55 | مهندس الصوت + QA | 0.5–1 يوم تشخيص |
| 3 | صمت داخلي قريب من حافة الفشل في بعض المقاطع وفق ملاحظة المالك، دون تقرير حديث لكل WAV | قد يفشل مقطع عند حد البذرة <0.45s أو الفيديو ≤0.5s؛ manifest لا يحمل أطول صمت داخلي لكل WAV | P0 | ملاحظة المالك عن 0.43–0.44s؛ scripts/evaluate_silma_seed.py:14,23-43,135؛ src/production/video-qa.js:7,15؛ assets/audio/manifest.json | مهندس الصوت + QA | 1–2 يوم |
| 4 | كان ASR العربي/WER غير موجود في بداية التدقيق؛ أضيف whisper.cpp وقيس الآن، لكن الدقة ما زالت ضعيفة | فحص WAV/Video QA لا يثبت تطابق الكلام المنطوق مع النص المشكول | P1 | لا ASR ضمن scripts/ أو tests/؛ docs/QA_PROVENANCE.md:7-11؛ upstream faster-whisper issue #1589 عن PyAV metadata_errors | مهندس الصوت + QA | 1–3 أيام |
| 5 | الكاتب والباحث غير منفذين كخدمتين | النصوص الحالية authored مسبقاً؛ لا بحث مصادر أو تحقق حقائق آلياً ولا تأليف تلقائي | P1 | arnob-studio/docs/EPISODE_PLANNER.md:1-10؛ arnob-studio/src/production/episode-planner.js:170-185 | الباحث + الكاتب | 2–4 أيام لكل قالب |
| 6 | لا تحقق تربوي يثبت صحة الحقائق ومناسبة المفردات | وجود مصدر في schema لا يثبت صحة الادعاء أو ملاءمته العمرية | P1 | scripts/studio/validate_contracts.py؛ arnob-studio/docs/EPISODE_PLANNER.md:1-10 | الباحث + محرر تربوي | 2–3 أيام |
| 7 | لا معجم نطق عربي معتمد/مدقق يربط الكلمة بالحرف والضبط | التشكيل موجود في النصوص، لكن لا توجد بوابة لغوية تثبت دقته أو صحة المخرج الصوتي | P1 | assets/episodes/letter-alif.json:23-80؛ scripts/validate_silma_episode.py:92-125 يراجع التطابق والإعداد لا صحة التشكيل اللغوي | الكاتب + لغوي عربي + مهندس الصوت | 2–3 أيام |
| 8 | لا يزال WER العربي مرتفعاً ولا توجد عتبة اعتماد؛ تشغيل Actions الفعلي أثبت مسار القياس فقط | لا نعرف دقة العربية أو الأداء الفعلي على مقاطع ARNOB؛ الاختيار النظري ليس اعتماداً | P1 | LICENSES.json يدرج whisper.cpp كمرشح؛ لا build/inference step في workflows الحالية | DevOps + مهندس الصوت | 0.5–1 يوم اختبار |
| 9 | وقفات التفاعل لا تملك سياسة صوتية مدروسة مع حد الصمت | انتظار طويل بعد سؤال الطفل قد يفشل QA؛ لا يصح تغطيته بموسيقى | P1 | scripts/render_character_episode.py:33-38؛ src/production/video-qa.js:7؛ scripts/character_episode_qa.mjs:88-123 | الكاتب + المخرج + مهندس الصوت | 1–2 يوم |
| 10 | أضيفت تسعة ملفات صوت CC0 موثقة؛ لم تُدمج بعد في أي حلقة | الخلاط يأخذ سرير صمت رقمي؛ لا يوجد أصل صوتي أو إسناد | P1 | scripts/character_episode_qa.mjs:88-123؛ LICENSES.json يسجل 3 موسيقى + 6 مؤثرات CC0؛ لم تُدمج في أي حلقة | مهندس الصوت + مسؤول التراخيص | 1–2 يوم |
| 11 | لا قالب رندر عمودي 9:16 عامل في factory | planner الخاص يصف 9:16 كبيانات؛ renderer الحالي أفقي 1280×720 | P1 | scripts/render_character_episode.py:20-21؛ arnob-studio/src/production/episode-planner.js:28-45 | المخرج + مهندس الرندر | 2–4 أيام |
| 12 | لا مسار بودكاست كوميدي صوتي مستقل | يوجد fixture بودكاست كوميدي قصير، لكنه ليس pipeline صوتياً مع mix/export/chapters مستقل | P1 | arnob-studio/fixtures/episodes/short-01-cheese-podcast.fixture.json؛ arnob-studio/docs/VIDEO_PIPELINE.md | المنتج + مهندس الصوت | 2–3 أيام |
| 13 | لا storyboard مستقل قبل الرندر | الحركة/الأفعال مربوطة بمؤشرات مشاهد ثابتة في الكود؛ لا ملف storyboard قابل للتعليق والمراجعة قبل الرندر | P1 | scripts/render_character_episode.py:410-455 و658+ | المخرج | 2–4 أيام |
| 14 | حزمة النشر الفعلية غير مكتملة | عقد readiness موجود، لكن لا ملفات حقيقية متولدة لكل title/description/tags/chapters/subtitles/thumb/disclosures مرتبطة بفيديو نهائي | P1 | schemas/studio/publish-package.schema.json؛ arnob-studio/docs/VIDEO_PIPELINE.md | ناشر الجاهزية + QA | 2–3 أيام |
| 15 | لا قياس LUFS/true-peak متكامل | لا نعرف loudness المقارن بين الحلقات؛ لا نعوض النقص بالتطبيع أو رفع gain | P2 | src/production/audio-mixer.js؛ لا حقول LUFS في assets/audio/manifest.json | مهندس الصوت + المراقبة | 1–2 يوم |
| 16 | لا مجمّع معدل نجاح البذور/RTF/زمن الرندر لكل حلقة | يوجد per-chunk manifest، لكن لا لوحة تاريخية لمعدل النجاح لكل chunk والحلقة | P2 | assets/audio/manifest.json؛ scripts/silma_episode.py:225-259؛ لا docs/studio/METRICS.md | Monitoring | 1–2 يوم |
| 17 | لا تقرير runner-minutes شهري جامع | لا يوجد مجمع يربط زمن jobs بكل episode ويقارنه بسقف ARNOB | P2 | .github/workflows/letter-card-checks.yml؛ docs/DAILY_SCHEDULE_DESIGN.md:1-10 | Monitoring + DevOps | 1–2 يوم |
| 18 | لا طابور يومي أو schedule فعال | موعد الظهر تصميم فقط، ولا يوجد queue يمنع التداخل أو يسجل حالة التسليم اليومية | P2 | docs/DAILY_SCHEDULE_DESIGN.md:1-10؛ arnob-studio/wrangler.toml:1-8 لا bindings | المنتج + DevOps | 1–2 يوم |
| 19 | الأرشفة والتنظيف لا يملكان سياسة ثابتة | الاعتماد على artifacts مؤقتة وعمليات cleanup سابقة عبر workflows مؤقتة؛ لا archive/retention/cleanup دائم | P2 | .github/workflows/letter-card-pipeline.yml؛ .github/workflows/unified-episode-pipeline.yml | DevOps | 1–2 يوم |
| 20 | لا dispatcher موحد آمن لكل السلاسل مرتبط بالعقود الجديدة | توجد workflows مخصصة وunified dispatch، لكنها ليست queue لكل سلسلة تربط موافقات وميزانية وsource plan | P2 | .github/workflows/letter-card-pipeline.yml؛ .github/workflows/unified-episode-pipeline.yml | DevOps + المنتج | 2–3 أيام |
| 21 | لا سجل موحد يربط كل إنتاج بموافقة وepisode_id وأثر | عدد التشغيلات الحالي مقروء، لكن لا دفتر رئيسي يربط run/artifact/approval/episode | P2 | GitHub Actions API 2026-11-29؛ لا studio/queue.json أو approvals.json | المنتج + المراقبة | 1–2 يوم |

## الحالة المثبتة في 2026-11-29 — قراءة البداية

- main عند 137dbd70dc9140ff54aff9e0694b5be1402d955f عند بدء التدقيق.
- استعلام جميع صفحات Actions: 8 تشغيلات بالضبط للـworkflow الإنتاجي ذي workflow_id=432215617؛ لا يُستخدم إجمالي Actions المتغير مقياساً لعدد الإنتاج باسم letter-card SILMA and render pipeline. IDs: 46130035251, 46128797561, 46068424765, 46065548795, 46064494956, 45977036193, 45967976431, 45918378870.
- صفر فروع tmp/* في قراءة الفروع الحية. توجد خمسة فروع verify/* تاريخية؛ لم تُحذف لأنها ليست tmp.
- assets/audio/manifest.json يحتوي 8 WAV وقياسات المدة/peak/RMS/RTF لكل مقطع؛ hashes SILMA/Vocos تطابق القيم المعتمدة.
- chunk-07 peak=0.99996948 أعلى من حد البذرة <0.95؛ لم يُعدّل الملف ولم يجر تطبيعه.
- حدود الفيديو: silence 0.5s، A/V 0.15s، detector -50dB؛ حدود البذرة: silence <0.45s، peak <0.95.
- لا schedule فعال، لا نشر فيديو، لا ربط YouTube/Telegram، وarnob-studio قرئ فقط.
- غير مثبت: WER عربي، LUFS، أحدث قياس صمت داخلي لكل مقطع، حلقة 5 دقائق كاملة، رندر 9:16، audio-only podcast export، حزمة نشر فعلية، أو Actions minutes مجمعة.
- ملاحظة المالك عن internal silence 0.43–0.44s في مقاطع متعددة لم تُعد قياسها في هذه اللقطة؛ تبقى owner-supplied وليست قياساً جديداً.

## موانع الإنتاج

1. تراخيص بعض أدوات الرندر الحالية خارج قائمة السماح (FFmpeg/LGPL، librsvg/LGPL، Noto/OFL؛ eSpeak helper/GPL). هذا التعارض أُغلق بتصحيح سياسة المالك: أدوات LGPL/GPL المنفصلة وخطوط OFL مسموحة وفق حدود عدم الربط وعدم إعادة التوزيع.
2. chunk-07 يتجاوز peak gate الحالية. لا normalization ولا رفع gain لإخفاء clipping.
3. لا ASR/WER موثوق حتى تثبيت whisper.cpp واختباره على Actions وتقييم WER.
4. التفاعل لا يترك فراغات طويلة؛ يكتب في الحوار beat صوتي قصير لا صمت ممتد ولا موسيقى لإخفاء الصمت.


## تحديث تصحيحي بعد سياسة الترخيص وقياسات 2026-11-29

| الفجوة القديمة | الحالة الجديدة | المتبقي |
|---|---|---|
| FFmpeg/LGPL وlibrsvg/LGPL وeSpeak/GPL وNoto/OFL خارج القائمة | لم تعد موانع ترخيص؛ الأدوات مسموحة كعمليات منفصلة، وخطوط OFL مسموحة. سجل LICENSES.json يحدد طريقة الاستخدام | pin لإصدارات runner/build provenance، ومراجعة آلية تمنع الربط أو إعادة التوزيع |
| لا ASR أو WER | whisper.cpp بُني على CPU ونُفّذ على مقاطع ALIF الثمانية بنموذجي Tiny وBase | WER ما زال عالياً؛ يبقى قياساً استشارياً ولا يعتمد كتدقيق نطق مانع |
| لا موسيقى/SFX | أضيفت 3 موسيقى + 6 مؤثرات CC0، بإجمالي 7,276,007 بايت | لم تُدمج في الفيديو؛ يجب إجراء تقييم صوتي ومزج QA في الجزء 3 |
| clipping في chunk-07 | القيمة 0.99996948 تخص episode-pilot-1 لا ALIF V1 | مشكلة pilot ما زالت قائمة ويجب تدقيقها منفصلة؛ ALIF V1 آمن قياسياً حسب ALIF-V1-AUDIT.md |
| تدقيق ALIF V1 غير متاح | تم فحص WAV الثمانية في Artifact تشغيل #8 والصوت النهائي AAC | لا توجد عينة >=0.999؛ لا يوجد فحص استماع بشري أعمى |
| سجلات ASR القديمة | أزيلت سجلات التشغيلين اللذين احتويا نص التفريغ بإذن المالك | تم التأكد من 404 لسجلي الوظائف؛ سجل التشغيل الآمن اللاحق عُدّ مباشرة وصفر محارف عربية |

## ترتيب الفجوات المتبقية للجزء 2

1. P0 — pilot chunk-07: peak 0.99996948 في episode-pilot-1، أعلى من حد البذرة <0.95؛ لا تطبيع ولا تعديل مرجعي، ويجب تشخيص سبب clipping من الأصل.
2. P0 — قياس internal silence: ملاحظة المالك عن 0.43–0.44s تحتاج إعادة قياس موثقة لكل WAV في pilot؛ ليست نتيجة جديدة في هذا التدقيق.
3. P1 — دقة ASR: WER Base 64.29% وTiny 78.57% على 42 كلمة؛ يلزم corpus أكبر ومراجعة بشرية قبل أي قرار اعتماد.
4. P1 — معجم/مراجعة لغوية: تثبيت lexicon يدوي مدقق للتشكيل والنطق؛ لا CAMeL Calima.
5. P1 — البحث والتحرير: مهام Researcher/Writer مع إحالات مصدرية ومراجعة facts وملاءمة عمرية.
6. P1 — حزمة نشر الجودة: تهيئة Metadata/chapters/subtitles/disclosures ومراجعة Made for Kids لكل حلقة؛ لا نشر أو ربط خارجي في هذا الجزء.
7. P1 — موسيقى ومؤثرات: اختيار التوقيت والمستوى وmix QA في الجزء 3، دون دمج الآن.
8. P1 — قالب 9:16: renderer واختبارات قص/قراءة subtitles على شورت عمودي.
9. P2 — قياس loudness وTrue Peak: تقرير مرجعي قبل وضع هدف LUFS؛ لا normalization الآن.
10. P2 — المراقبة والجدولة والطوابير: سجل موحد run/artifact/owner approval وقياس runner minutes، دون تفعيل scheduler أو خدمات خارجية.
