# ARNOB STUDIO — تقرير تقدم الجزء 1 (مراجعة 2026-11-29)

## الحالة

**الحالة النهائية:** اكتمل الجزء 1 ودمج PR #10 عبر Squash. لم يتم تشغيل خط إنتاج الحلقة أثناء التكملة، ولم يتم النشر أو إنشاء مورد خارجي.

- المستودع: hosamhosaam5-ops/arnob-factory.
- main عند بدء هذه التكملة: 2941bbba9ce3b132e1cb8199cbba1984a3cff5c0.
- PR #10: https://github.com/hosamhosaam5-ops/arnob-factory/pull/10
- فرع العمل: feat/studio-part1-qa-asr-20261129.
- رأس PR #10 قبل الدمج: 53395303d3d6fa61f805fa9da31e3e3959f2ecd0.
- PRs #7 و#8 و#9 كانت مدمجة مسبقاً إلى main عند بدء هذه التكملة.
- PR #10 دُمج Squash في 2026-11-29T10:51:09Z؛ الالتزام الناتج: f257269abc39cebdd6d2c911fa13be1058049edc.

## الإنجاز

1. **العقود والوثائق:** توجد ستة JSON Schemas وملفات valid/invalid لكل عقد، مع validator ورسائل رفض واضحة. Request schema يتطلب approved_by_owner كقيمة boolean صريحة ولا يملؤها النظام تلقائياً. اختبار يحافظ على الحد الأقصى لست ثوانٍ لكل segment.
2. **حواجز QA:** كلا Video QA وAudio Mix QA يطبّقان شرط الصمت الصارم <0.50s؛ الحد العددي لم يتغير. اختبارات regression تحمي 0.50s و0.15s و-50dB وحد seed silence <0.45s وpeak <0.95. لم تُخفض عتبة.
3. **بوابات CI:** على رأس PR #10 النهائي 53395303d3d6fa61f805fa9da31e3e3959f2ecd0 اجتازت Unit/Syntax (run 46253989801) وUnified preflight (run 46253989804). Unit/Syntax: 63 اختباراً ناجحاً، Ruff بلا مخالفات، py_compile لكل ملفات Python، Actionlint v1.7.12 على 7 workflows. وبعد الدمج اجتاز main run 46254332484 على SHA f257269abc39cebdd6d2c911fa13be1058049edc: 63 اختباراً ناجحاً، Actionlint على 7 workflows، وRuff/py_compile برمز 0.
4. **ASR:** whisper.cpp مثبت على commit MIT محدد وبُني CPU. تم استدلال واحد مكتمل على المقاطع الثمانية بنموذجي Tiny وBase في Run 46250263612. تفاصيل WER في ASR-CALIBRATION.md؛ النتيجة استشارية وليست Gate.
5. **خصوصية السجل:** في التشغيل الآمن، stdout وstderr لـwhisper-cli موجهان إلى ملفات خاصة في runner temp، ولا يطبع السكربت إلا WER وأرقاماً وصفية. جرى جلب سجل وظيفة الاستدلال المكتمل مباشرة، وكان عدد محارف العربية U+0600–U+06FF فيه = 0. أُضيف في workflow فحص مستقل لنفس النطاق، واختبارات ثابتة تحمي كود التوجيه والفحص. تعثرت محاولتا اختبار تنزيل سجل الوظيفة كـZIP داخل runner: الأولى عبر curl ثم unzip (exit 9)، والثانية عبر gh api --allow-escape-sequences ثم unzip (exit 9). لذلك **نتيجة فحص السجل المباشر مثبتة بصفر، لكن نجاح تنزيل ZIP داخل GitHub Actions غير مثبت**؛ لا يُخفى هذا القيد.
6. **تدقيق ALIF V1:** فُحصت ملفات WAV الثمانية في Artifact تشغيل #8، ثم مكس الصوت وAAC من MP4. لا عينة في WAVs أو المكس أو AAC بلغت 0.999؛ التفاصيل في ALIF-V1-AUDIT.md. لم يجر أي تعديل أو إعادة توليد.
7. **سياسة الترخيص:** حُدث LICENSES.json وDECISIONS.md حسب تصحيح المالك: LGPL/GPL للأدوات المنفصلة فقط، OFL للخطوط، CC0/CC-BY مع الإسناد؛ وحظر AGPL وCC-NC/ND والغموض والمكتبات GPL المربوطة. FFmpeg/eSpeak NG/librsvg لا تزال أدوات مستقلة في المسار. Noto Arabic صار مسموحاً. Calima GPL-2 يبقى مستبعداً، والمعجم اليدوي باقٍ.
8. **موسيقى ومؤثرات:** أضيفت 3 موسيقى هادئة و6 مؤثرات CC0 موثقة في assets/audio/music/ وassets/audio/sfx/. الإجمالي 7,276,007 بايت (أقل من 10 MB). تحفظ LICENSES.json اسم المؤلف والرابط والترخيص وتاريخ القراءة والحجم وSHA-256 لكل ملف. لم تُدمج هذه الأصول في حلقة.
9. **عدد تشغيلات الإنتاج:** workflow_id 432215617 لديه 8 تشغيلات فقط. Run 45918378870 هو #1، باسم المسار القديم .github/workflows/letter-card-pipeline.yml, بتاريخ 2026-11-27 00:43:19Z، وفشل. لا توجد تشغيلات تعويضية. Run #8 هو 46130035251 ونجح. لم تُطلق pipeline أثناء هذه التكملة.

## حادثة إفشاء نص ASR وإزالتها

- في 2026-11-29، التشغيلان 46236215592 و46236300679 من Workflow Studio Arabic ASR smoke كتبا نص التفريغ العربي في سجل Actions؛ أظهر فحص السجل 66 محرفاً عربياً في كلٍ منهما.
- السبب: خرج whisper-cli تسرب إلى سجل الوظيفة رغم الخيار --no-prints؛ لم تكن إعادة توجيه stdout/stderr إلى ملفات خاصة مطبقة على ذلك المسار.
- أذن المالك صراحةً بحذف سجلي هذين التشغيلين، لأن المحتوى كان حوار الحلقة وليس بيانات شخصية.
- محاولة حذف أولى 46249714377 فشلت في خطوة التحقق من الحذف بسبب استخدام GET /logs بطريقة أعادت استجابة نجاح بدلاً من اختبار توفر ملف السجل.
- أُصلحت آلية الحذف؛ التشغيل 46249778081 نجح في حذف سجلي التشغيلين. تنزيل سجلي الوظائف عبر GitHub API بعد الحذف أعاد 404 لكل من job 141262716918 و141263092780. حذف workflow المؤقت وفرعه تم في نهاية التشغيل الناجح. وقت الحذف المسجل: 2026-11-29 نحو 09:55 UTC.
- لا يخفي هذا السجل الواقعة؛ ولم تُحذف سجلات التشغيل نفسه أو سجلات الإنتاج.
- في التشغيل الآمن اللاحق 46250263612, كان عداد المحارف العربية في سجل وظيفة الاستدلال = 0. وظيفة verifier التابعة له تعثرت في تنزيل/فك سجل الوظيفة؛ ومحاولتا التحقق المنفصل الموثقّتان فشلتا عند التحقق من ZIP. لذلك يثبت الفحص المباشر للسجل صفراً، ولا ندعي نجاح بوابة تنزيل ZIP الآلية.

## التراخيص والأصول — سجل التحقق

- صفحة calm theme: https://opengameart.org/content/calm-music-0 — pebonius، CC0.
- Calm Track: https://opengameart.org/content/calm-track — pmiller، CC0.
- Slow Stride: https://opengameart.org/content/slow-stride — isaiah658، CC0.
- Pleasing Bell: https://opengameart.org/content/pleasing-bell-sound-effect — Spring Spring، CC0.
- Tiny creatures sounds: https://opengameart.org/content/tiny-creatures-sounds — fvcalderan، CC0.
- Win Jingle: https://opengameart.org/content/win-jingle — Fupi، CC0.
- Click: https://opengameart.org/content/click — qubodup، CC0.
- Air whoosh: https://opengameart.org/content/air-whoosh — pyranostudios، CC0.
- Well Done: https://opengameart.org/content/well-done — qubodup؛ الصفحة تذكر CC0 منذ 2024-10-05.
- SHA-256 والحجم الدقيق لكل أصل في LICENSES.json.

## ما ثبت وما لم يثبت

| البند | مثبت | غير مثبت |
|---|---|---|
| عقود الاستوديو | ستة schemas، أمثلة صحيحة/خاطئة، validator واختبارات | تشغيل خدمة نشر |
| QA | عتبات strict محمية بالاختبارات | أي تخفيف أو إعادة ضبط عتبة |
| ASR | CPU build، Tiny/Base inference لـ8 مقاطع، WER موثق، سجل الاستدلال المباشر بلا عربية | بوابة ZIP في GitHub Actions، جودة ASR كافية للاعتماد، threshold |
| القص | قياس WAV وmix وAAC لأصول ALIF V1 | فحص استماع بشري أعمى |
| التراخيص | تصحيح السياسة، 9 CC0، أحجام وSHA | دمج الموسيقى/SFX في الحلقة |
| الإنتاج | 8 تشغيلات workflow إنتاجي مثبتة | أي تشغيل إضافي، تشغيل مجدول أو نشر |
| الصوت | بصمات PCM المرجعية وأوزان SILMA/Vocos محفوظة وفق اختبارات الحماية | توليد SILMA إضافي أو تعديل audio المصدر |
| الخدمات | لا أسرار أو إنفاق أو نشر | ربط YouTube/Telegram/Cloudflare |

## الفجوات المتبقية وترتيب الجزء 2

1. P0: تشخيص pilot chunk-07 ذي peak 0.99996948 (هذا ملف episode-pilot-1 وليس ALIF V1) مع عدم التطبيع أو تغيير PCM المرجعي.
2. P0: إعادة قياس internal silence لكل WAV pilot؛ لا تعتمد ملاحظة 0.43–0.44s دون تقرير متجدد.
3. P1: تحسين WER من خلال corpus أكبر ومراجعة بشرية، لا إضافة gate مانع بعد.
4. P1: إعداد lexicon عربي يدوي للتشكيل والنطق ومراجعته لغوياً.
5. P1: إكمال دور Researcher/Writer والتحقق من المصادر والحقائق والملاءمة العمرية.
6. P1: تنفيذ readiness package وYouTube audience/disclosure review، دون نشر أو ربط خارجي.
7. P1: في الجزء 3 فقط، دمج بعض أصول CC0 المختارة ثم Audio Mix QA مع الإبقاء على الصمت/peak gates.
8. P1: تنفيذ قالب vertical 9:16 واختبار قراءة الترجمة والتكوين.
9. P2: قياس LUFS/true-peak والمراقبة التاريخية والجدولة الآمنة؛ لا تفعيل scheduler قبل الاعتماد.

## سجل التنفيذ

- PR #10: feat/studio-part1-qa-asr-20261129; آخر رأس قبل الدمج 53395303d3d6fa61f805fa9da31e3e3959f2ecd0؛ Squash merge f257269abc39cebdd6d2c911fa13be1058049edc.
- PR checks: Unit/Syntax run 46253989801 = success (63 tests، Actionlint 7 workflows، Ruff/py_compile PASS)؛ Unified preflight run 46253989804 = success على الرأس ذاته.
- Main post-merge: run 46254332484 = success على f257269abc39cebdd6d2c911fa13be1058049edc (63 tests، Actionlint 7 workflows، Ruff/py_compile PASS).
- ASR calibration run: 46250263612؛ inference job 141306660791 اكتمل بنجاح لـTiny وBase عبر 8 مقاطع؛ فحص السجل المباشر عبر API = صفر محارف عربية. فشل فحص تنزيل ZIP الآلي ومحاولتان إضافيتان، كما وثّق أعلاه؛ لا ادعاء ببوابة ZIP ناجحة.
- Run #8 artifact: 15257366397; Release alif-episode-v1.
- سجلات ASR الملوثة: أزيلت بإذن المالك في run 46249778081، والتحقق من حذف job logs أعاد 404. الفروع المؤقتة للمعالجات الذاتية حُذفت.
- آخر قراءة للفروع بعد دمج PR #10: صفر tmp/*.
- لا تشغيل إنتاجي جديد؛ العدد بقي 8.


## إغلاق الجزء 1 — تحقق ما بعد الدمج (2026-11-29)

| عنصر الإغلاق | الدليل | النتيجة |
|---|---|---|
| Squash merge | PR #10، merged_at 2026-11-29T10:51:09Z، merge commit f257269abc39cebdd6d2c911fa13be1058049edc | مكتمل |
| CI على PR #10 | Unit/Syntax run 46253989801 وUnified preflight run 46253989804، كلاهما على head 53395303d3d6fa61f805fa9da31e3e3959f2ecd0 | نجاح |
| CI على main | run 46254332484، workflow letter-card unit and syntax checks، SHA f257269abc39cebdd6d2c911fa13be1058049edc | success؛ 63 tests؛ Actionlint v1.7.12 على 7 workflows؛ Ruff exit 0؛ py_compile exit 0 |
| عدد اختبارات CI | سجل job 141319415558: Ran 63 tests in 0.802s; OK | 63/63 |
| تشغيلات خط الإنتاج | workflow_id 432215617، IDs من #1 إلى #8 مثبتة؛ أحدثها 46130035251 | 8 فقط، لم يزد العدد |
| الفروع المؤقتة | قراءة /branches بعد الدمج | tmp/* = 0 |
| النشر والإنفاق | مراجعة الأعمال المنفذة في هذا الجزء | لا نشر، لا موارد مدفوعة، لا مفاتيح/أسرار جديدة |

### حدود إثبات تبقى مفتوحة

- فحص سجل وظيفة ASR الآمن اكتمل مباشرة عبر GitHub API وأظهر 0 محارف من U+0600–U+06FF. لكن تنزيل job log كـZIP داخل GitHub Actions لم ينجح بعد محاولتين بسبب exit code 9 عند اختبار ZIP؛ لا يُعامل هذا كنجاح لبوابة scanner داخل workflow.
- WER ما زال مرتفعاً: Base micro-WER 64.29% وTiny 78.57% على 42 كلمة مرجعية فقط. القياس استشاري، وليس دليلاً على دقة كافية للاعتماد.
- تدقيق waveform لا يعادل اختبار استماع بشري أعمى.
- ملفات الموسيقى والمؤثرات CC0 موجودة وموثقة، لكنها لم تُدمج في أي حلقة؛ الدمج مؤجل للجزء 3.
- مشكلة chunk-07 ذات peak 0.99996948 تخص pilot episode-pilot-1، وليست ALIF V1. لم يتم إصلاحها في هذا الجزء أو إخفاؤها بتطبيع.
