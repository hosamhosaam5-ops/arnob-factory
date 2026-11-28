# سجل فجوات ARNOB STUDIO — تدقيق المرحلة 0

- المستودع محل التنفيذ: `hosamhosaam5-ops/arnob-factory`
- مرجع التدقيق: `main @ d9c82ad604e1398df4a6af0826e3408f3ffc959f`
- المستودع المرجعي الخاص: `hosamhosaam5-ops/arnob-studio`، تمت قراءة شجرته وملفاتها ذات الصلة قراءة فقط.
- تاريخ قراءة الحالة والسياسات الرسمية: 2026-11-29.
- تعريف الشدة: P0 مانع إطلاق، P1 مانع اكتمال الوظيفة، P2 نقص جودة/كفاءة، P3 تحسين تشغيلي.
- الجهد تقدير هندسي أولي، وليس زمناً مقاساً.

| الفجوة | الأثر | الخطورة | الدليل (ملف:سطر) | الدور المعالج | الجهد |
|---|---|---:|---|---|---:|
| لا يوجد سجل تراخيص مركزي ولا بوابة تسمح فقط بالتراخيص المعتمدة | لا يمكن إثبات أن سلسلة الإنتاج توافق قائمة MIT/Apache/BSD/CC0/CC-BY | P0 | غياب `LICENSES.json` من شجرة main؛ `.github/workflows/letter-card-pipeline.yml` (اعتماد apt لـFFmpeg وlibrsvg وNoto وPillow) | DevOps + الجودة | 1–2 يوم |
| التعارض بين قائمة التراخيص المسموحة وبين أدوات السلسلة الحالية | FFmpeg الحالي موثق بترخيص LGPL، وlibrsvg بـLGPL، وخط Noto Arabic بـOFL-1.1؛ لا تدخل هذه التراخيص في القائمة الحرفية المسموحة. eSpeak NG بـGPL-3.0-or-later موجود في أداة تثبيت CPU المساعدة، لكنه ليس مولّد المراجع في مسار Method A الحالي الذي يعيد استخدام PCM المعتمد. كما أن بناء FFmpeg الفعلي وخياراته لم يُثبتا ببصمة/قائمة ترخيص في التشغيل | P0 | `scripts/render_character_episode.py:19`؛ `scripts/letter_card_qa.mjs`؛ `docs/studio/LICENSES.json` (سجل هذه المرحلة) | DevOps + الجودة | 1–3 أيام لإيجاد بدائل واختبارها |
| عدد تشغيلات الإنتاج لا يطابق قيمة الطلب | الطلب يذكر 8، لكن استعلام جميع صفحات Actions في 2026-11-29 وجد 7 تشغيلات فقط باسم `letter-card SILMA and render pipeline`; لا يجوز تنفيذ سقف 9 أو المرحلة 9 على أساس عدّ غير محسوم | P0 | GitHub Actions API: `actions/runs?per_page=100&page=1,2`; النتائج: 121 تشغيلًا، 7 باسم workflow | DevOps + المالك | 0.5 يوم لتسوية مصدر الرقم |
| لا يوجد عقد طلب حلقة أو JSON Schema موحد | لا توجد بوابة ثابتة تتحقق من العمر والسلسلة والنوع والصيغة وحد التشغيلات وموافقة المالك | P1 | لا مجلد `schemas/` أو `studio/` في شجرة main؛ `assets/episodes/letter-alif.json:23-81` | المنتج + الجودة | 1–2 يوم |
| لا يوجد طابور إنتاج أو سجل موافقات صريح | لا يمكن معرفة الحلقة التالية أو منع انتقالها إلى الجاهزية دون موافقة يدوية مسجلة | P1 | لا `studio/queue.json` أو `studio/approvals.json` في شجرة main؛ `docs/DAILY_SCHEDULE_DESIGN.md` تصميم موعد فقط | المنتج + المالك | 1 يوم |
| الكاتب والباحث غير موجودين كأدوار منفذة | المخطط الخاص يحوّل النص وملاحظات المشاهد التي يزودها المالك إلى بيانات؛ لا يؤلف قصة ولا يبحث حقائق | P1 | `arnob-studio/src/production/episode-planner.js`؛ `arnob-studio/docs/EPISODE_PLANNER.md` (Purpose and scope) | الباحث + الكاتب | 2–4 أيام |
| لا مذكرات بحث موثقة ولا قاموس مفردات حسب العمر | قد تدخل حقيقة تعليمية بلا مصدر أو مفردة غير مناسبة، ولا توجد قاعدة تمنع الكلمات المحظورة | P1 | لا ملفات vocab/research في شجرة main؛ `arnob-studio/src/production/episode-planner.js` (يعتمد narrationText المدخل) | الباحث + الجودة | 2–3 أيام |
| لا معجم نطق عربي/تشكيل آلي أو يدوي قابل للتحقق | تعتمد حلقات الحروف على نصوص جاهزة بالتشكيل؛ لا توجد بوابة تقارن النص الخام والمشكول وتدقق الحرف الأول والمخرج | P1 | `assets/episodes/letter-alif.json:82-200`؛ `scripts/silma_episode.py:34-55` | الكاتب + مهندس الصوت | 1–3 أيام |
| لا قياس ASR عربي/WER | يظل النطق بحاجة إلى الاستماع؛ فحص جودة WAV لا يثبت مطابقة ما نُطق لما كُتب | P1 | `scripts/evaluate_silma_seed.py` (حقل `pronunciationReview`)؛ `arnob-studio/docs/EPISODE_PILOT_1_RESULTS.md` | مهندس الصوت + الجودة | 1–2 يوم |
| لا shot-list/storyboard مدفوع بالنص | الرندر الحالي ينتج رسوم ومشاهد محددة بالكود من manifest؛ لا توجد لقطة مقابلة لكل سطر أو معاينة storyboard مستقلة موحدة | P1 | `scripts/render_character_episode.py:144-216` و`410-435`؛ لا `shot-list` أو `storyboard` في الشجرة | المخرج | 2–4 أيام |
| لا قالب عمودي رندر 9:16 مع فحص منطقة آمنة | مخطط `arnob-studio` يصف 9:16 كبيانات وصفية فقط؛ رندر المصنع الحالي أفقي 1280×720 | P1 | `scripts/render_character_episode.py`؛ `arnob-studio/src/production/episode-planner.js` (FORMAT_PRESETS) | المخرج + مهندس الرندر | 1–2 يوم |
| الصمت الداخلي قد يفشل QA | مرشح فيديو تجريبي في سجل ARNOB الخاص فشل عند 0.971687 ثانية، بينما الحد 0.5؛ قص الحواف لا يصلح فجوة داخل الكلام | P0 | `src/production/video-qa.js:5-15`؛ `tests/test_letter_card.py:158-214`؛ `arnob-studio/docs/EPISODE_PILOT_1_RESULTS.md` | مهندس الصوت + الجودة | 1–3 أيام، دون تغيير الحد |
| لا موسيقى أو مؤثرات مرخصة مضافة إلى الحلقة | مسار المزج في فحص الشخصيات يستخدم سريراً من الصمت الرقمي وبدون SFX؛ وقفة التفاعل لا ينبغي أن تعتمد على صمت طويل | P1 | `scripts/character_episode_qa.mjs` (`digital-silence-bed`, `soundEffects: []`)؛ `src/production/audio-mixer.js:12-20` | مهندس الصوت | 1–2 يوم بعد تثبيت تراخيص الأصول |
| لا قياس LUFS عبر الحلقات | لا يوجد هدف loudness موثق أو قراءة LUFS في تقرير الحلقة؛ لا يمكن مقارنة المستوى بين المنتجات | P2 | `src/production/audio-mixer.js`؛ لا حقول LUFS في manifest | مهندس الصوت + المراقبة | 1 يوم |
| لا cache لبذور SILMA الناجحة بمفتاح كامل | توجد آلية اختيار بذور/checkpoints، لكن لا يوجد دليل على مخزن إعادة استخدام دائم بمفتاح النص والمرجع والبذرة وإصدار النموذج | P2 | `scripts/silma_episode.py:48-55, 254-259, 423-570` | مهندس الصوت | 1–2 يوم |
| لا تقرير معدل نجاح البذور لكل مقطع | تسجل محاولة التوليد نتائج، لكن لا توجد لوحة مجمعة لنسبة النجاح لكل مقطع/حلقة | P2 | `scripts/evaluate_silma_seed.py`؛ لا `docs/studio/METRICS.md` | المراقبة | 1 يوم |
| الرندر لا يسجل تكلفة إطار/تحسين cache/تقسيم آمن | لا توجد قياسات واضحة لإطار الرندر أو تخزين مؤقت لصور الإطار المتكررة أو استئناف رندر موثق | P2 | `scripts/render_character_episode.py`؛ `docs/QA_PROVENANCE.md` | مهندس الرندر | 2–3 أيام |
| لا قياس Minutes متكامل للـActions | تظهر مدة التشغيل في GitHub، لكن لا يوجد مجمع محلي على مستوى الحلقة/الوظيفة أو تحذير عتبة 70% | P2 | `.github/workflows/letter-card-checks.yml`؛ لا `docs/studio/METRICS.md` | المراقبة + DevOps | 1–2 يوم |
| لا مسار تشغيل دائم موحد للطلبات | يوجد workflow dispatch لحلقة الألف وworkflow تجريبي محدود، لكن لا dispatcher ثابت يقبل طلباً مُدققاً على `run/**` فقط مع allowlist وتجفيف إلزامي | P1 | `.github/workflows/letter-card-pipeline.yml`؛ `.github/workflows/unified-episode-pipeline.yml` | DevOps | 2–3 أيام |
| لا أرشفة دائمة مع إعادة تحقق بعد التنزيل | توجد Artifacts مؤقتة؛ لا يوجد workflow عام يحقق manifest والبصمات ويحتفظ بملف استدلال قابل للتدقيق | P2 | `.github/workflows/letter-card-pipeline.yml` (upload-artifact)؛ لا workflow archive مستقل | DevOps | 1–2 يوم |
| لا تنظيف دائم آمن لفروع run/** وtmp/** | الفروع المؤقتة عولجت تاريخياً عبر workflow مؤقت؛ لا توجد سياسة تنظيف دورية دائمة | P2 | قائمة workflows الحالية؛ لا workflow تنظيف مستقل | DevOps | 0.5–1 يوم |
| حزمة النشر لا توجد | لا SRT موقوت، ولا عنوان/وصف/وسوم/فصول/thumbnail/إقرارات قابلة للتحقق مرتبطة بملف الحلقة | P1 | لا schema أو ملفات `publish-package` في شجرة main؛ `arnob-studio/docs/VIDEO_PIPELINE.md` | ناشر الجاهزية + المنتج | 1–2 يوم |
| لا سجل حالة وطابور يومي فعلي | موعد الظهر موثق كتخطيط؛ لا ملف حالة متولد من الطابور والتشغيلات ولا cron مفعل | P2 | `docs/DAILY_SCHEDULE_DESIGN.md` | المنتج + المراقبة | 1 يوم |
| فحوص workflow لا تستخدم actionlint على جميع ملفات YAML | فحص Ruby YAML لا يفحص خصائص GitHub Actions/contexts/permissions | P2 | `.github/workflows/letter-card-checks.yml` (Workflow YAML syntax)؛ بقية workflows في الشجرة | DevOps + الجودة | 0.5 يوم |
| عدد الاختبارات الحالي لا يغطي عقود الأدوار الجديدة | مجموعة الاختبارات الحالية تركز على الرندر/SILMA/letter-card؛ كل دور لا يملك schema/validator/positive/negative examples | P1 | `tests/test_silma_episode.py`؛ `tests/test_character_renderer.py`؛ `tests/test_letter_card.py`؛ لا مجلد schema | الجودة | 2–4 أيام |
| لا release/readiness checklist موحدة للمالك | لا نقطة تجميع تثبت مدة 300 ثانية ومحتوى كل مشهد والبصمات وQA والموافقات في حزمة واحدة | P1 | لا `studio/publish-package` أو `docs/studio/RUNBOOK.md` في main | المنتج + الجودة | 1–2 يوم |

## ما تحقق وما لم يتحقق

- **مثبت:** شجرة المصنع تحتوي على renderer SVG أصلي، ثمانية WAV معتمدة، manifest، أدوات SILMA بحدود بذور ثابتة، مزج صوتي، Video QA، واختبارات Python/Node.
- **مثبت:** سجل ARNOB الخاص يثبت أن تجربة فيديو 65.54 ثانية فشلت عند الصمت الداخلي 0.971687 ثانية؛ ليست حلقة 5 دقائق ناجحة.
- **مثبت:** المستودع الخاص يملك planner حتمياً لكنه لا يؤلف النص أو يبحث الحقائق.
- **غير مثبت:** إنتاج حلقة 5 دقائق، WER عربي، LUFS، معدل نجاح بذور تاريخي مجمع، أداة ASR مثبتة ومقاسة، Storyboard مستقل، 9:16 مصدّر، حزمة نشر، أو تسليم يومي.
- **مانع المرحلة 9:** التراخيص المتعارضة، وعدم تطابق عدّ تشغيلات الإنتاج (7 مثبتة مقابل 8 في الطلب)، وعدم وجود تصريح يسمح برفع الفيديو إلى التخزين الخارجي/Actions artifact. لا تُطلق مرحلة الإنتاج قبل إغلاق هذه الموانع ضمن القواعد المعتمدة.
