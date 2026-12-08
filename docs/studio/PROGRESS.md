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


---

# ARNOB STUDIO — تقرير إنجاز الجزء 2 (2026-11-29)

## رأس المستودع ونطاق التنفيذ

- رأس `main` عند بدء المهمة بعد القراءة الأولى لـ`PROGRESS.md`: `000a4b4f4fa6ed140fd97ed4906ee251bf1073b1`؛ لم يُفترض رأس `cefce828`.
- رأس `main` بعد إغلاق الجزء 2: `8b8a1f40b17c33cacccbd87b957237747d9e763e`.
- أُنجزت التغييرات عبر فروع وPRs، ثم Squash بعد نجاح بوابات CI. PR #12 كان مدمجاً قبل بدء هذه التكملة؛ PR #13 كان موجوداً ومفتوحاً ثم اكتمل دمجه أثناء تنفيذ مجموعة الباحث.
- لا نشر، لا ربط YouTube/Telegram/Cloudflare، لا أسرار جديدة، لا إنفاق، ولا تشغيل لـSILMA أو `letter-card-pipeline` أو الرندر. لم تُعدّل ملفات PCM أو أوزان النماذج أو حدود QA.

## PRs والالتزامات

| المجموعة | PR | رأس العمل | Squash commit على main | الحالة |
|---|---:|---|---|---|
| المنتج | #12 | `9d8c58aaad2e411d97e220eef13653563ea6eb46` | `000a4b4f4fa6ed140fd97ed4906ee251bf1073b1` | كان مدمجاً قبل بدء هذه المهمة |
| الباحث | #13 | `90be2cc5afa7baa652d73de83b174e8d6d5bb7c0` | `85a6265f3ea38cfdabffe9b100a429ea6bb648be` | مدمج |
| تدقيق pilot | #14 | `5dda523eb07b9aa3fd1f4efa259de6bfd22e77da` | `f18e01c96075450514e5e747ef5ce238854f079f` | مدمج |
| الكاتب والمؤلف | #15 | `dbe2e7825e350312fe81284aafa8afe29cee0047` | `8391c5f25a14da906225f7e162c438d974c87c09` | مدمج |
| استكمال معجم الألف | #17 | `b8e70e17d4703f5d1d7ff28268cf818cc0025ebf` | `8b8a1f40b17c33cacccbd87b957237747d9e763e` | مدمج |

روابط PRs: [#12](https://github.com/hosamhosaam5-ops/arnob-factory/pull/12)، [#13](https://github.com/hosamhosaam5-ops/arnob-factory/pull/13)، [#14](https://github.com/hosamhosaam5-ops/arnob-factory/pull/14)، [#15](https://github.com/hosamhosaam5-ops/arnob-factory/pull/15)، [#17](https://github.com/hosamhosaam5-ops/arnob-factory/pull/17).

## المنتج — المثبت

- `studio/queue.json`: 76 حلقة مرتبة في ست مجموعات: 28 حرفاً عربياً، 26 حرفاً إنجليزياً، 10 أرقام عربية-هندية، 10 أرقام لاتينية، ثم فهرس الحيوانات والدول.
- الألف هي الحلقة الأولى بحالة `نُفِّذت` ورابط Release `alif-episode-v1`.
- آلة الحالات ترفض القفزات غير المسموحة، وتطلب سجل إقرار مالك صالحاً قبل `جاهزة للنشر` أو `نُشرت يدوياً من المالك`.
- `studio/approvals.json`: كل السجلات `approved_by_owner=false`؛ لم يُملأ هذا الحقل آلياً. أضيف اختبار يراجع ملفات البرامج وسكربتات المستودع وWorkflows.
- `studio/cost-ledger.json`: `budgetLimit=0` و`recordedSpend=0`، ولا توجد entries.
- `studio/free-services.json` وservice guard يرفضان runner/action غير مدرج في allowlist.
- `STATUS.md` أُعيد توليده من `queue.json` ولقطة التشغيلات الثمانية. الألف تُعرض بآخر تشغيل #8 وRelease؛ بقية 75 إدخالاً بلا تشغيل.
- خطة التسليم اليومي وثيقة فقط: 12:00 ظهراً بتوقيت الرياض = 09:00 UTC. لا يوجد schedule/cron مضاف أو مفعل.

## الباحث — المثبت

- قوائم المفردات: 3–5 = 3، و6–8 = 4، و9–12 = 4. كل عنصر يحمل تصنيفاً ومصدر Lexeme مفتوحاً CC0-1.0 ورابطاً وتاريخ قراءة 2026-11-29.
- الألفاظ غير المحققة في فئة 9–12 معلّمة `unverified` ولم تدخل نصوص الحلقات. ترجمة بعض عناصر 6–8 لم تُراجع مستقلاً؛ عُلّمت حدود معناها في القائمة.
- briefs للحروف ب، ت، ث: brief واحد لكل حرف، حقيقة واحدة موثقة ومصدران لكل brief، والفئة العمرية 3–5.
- معجم النطق: 115 مفتاحاً فريداً بعد الإضافة؛ 92 من قائمة pilot القائمة و3 مفردات Wikidata Lexeme و23 مدخلاً ناقصاً من نص حلقة الألف المعتمدة. أصبحت جميع الكلمات الـ30 المميزة في نص الألف مغطاة.
- صيَغ «أرنب» و«أسد» السياقية محفوظة في `diacritizedAlternatives` بدلاً من طمس اختلاف الإعراب.
- مصدر «بيت» هو Wikidata Lexeme الموسوم Palestinian Arabic (apc)، وليس دليلاً على نطق فصيح معياري. ومدخلات الألف منقولة من نص الحلقة الداخلي ببصمته ومعرّفات المقاطع؛ لا ندّعي مراجعة لغوية مستقلة لهذه الصيغ.
- قاعدة التطبيع: حذف الحركات U+064B–U+065F وU+0670 والتطويل U+0640؛ وتحويل أ/إ/آ/ٱ إلى ا، ؤ إلى و، ئ/ى/ي إلى ي. لا تُحذف الحروف ولا تُستنتج الجذور.

## الكاتب والمؤلف — المثبت

- نصوص الحروف ب، ت، ث: 120 مقطعاً و585 كلمة لكل نص، بعمر 3–5، وإشارات بصرية لبطاقة الكلمة المستهدفة عند مواضع التكرار.
- القوالب: قصة 6–8 = 100 مقطع؛ قصة 9–12 = 100 مقطع؛ شورت كوميدي 9:16 = 20 مقطعاً.
- المدقق الدلالي فوق JSON Schema يتحقق من: الحد العمري للكلمات/المقطع، مطابقة النص الخام والمشكول، تغطية المعجم والتشكيل، منع الكلمات المحظورة، تكرار المثال، الوقفة المتوقعة ≤0.35 ثانية، المدة المقدّرة، ووسم بصري أو SFX مرخص للتفاعل.
- مدقق CLI يطبع IDs وأرقاماً ورموز أسباب فقط. اختبارات CLI تفحص stdout وstderr في النجاح والفشل بحثاً عن U+0600–U+06FF؛ النتيجة صفر.
- Series Bible يحدد طباع فستق وبندق، أصوات eSpeak NG ar+f3/ar+m3 وإعداداتها المرجعية، اللهجة الخفيفة، نبرات الأعمار وبنية الحلقة. لا يوجد نموذج مجاني نصي بلا مفتاح؛ الباحث والكاتب مهمة تأليف يدوية ينفذها الوكيل، ثم المدققات، ثم يرفع طلب الحلقة دون أي موافقة تلقائية.

## تقدير المدة

نموذج انحدار خطي من معامل واحد عبر الأصل، `seconds = word_count × seconds_per_word`، مع فصل مجموعتين:

| العينة | n | أساس القياس | ثانية/كلمة | MAE | MAPE |
|---|---:|---|---:|---:|---:|
| ALIF V1 | 8 | WAV بعد القص | 0.504843 | 0.323221s | 12.52% |
| episode-pilot-1 | 8 | مدة WAV المصدرية في manifest، لا بعد القص | 0.626810 | 0.740608s | 9.63% |

هذه عينات من حلقة واحدة لكل مجموعة؛ ليست ضماناً للدقة أو فاصل تنبؤ. لم تُدمج القياسات المصدرية للـpilot مع قياسات الألف بعد القص.

## انحدار الألف

- 8 مقاطع قديمة مقابل 8 سجلات Writer؛ 8 مطابقة للنص و0 مختلفة.
- مجموع WAV بعد القص: 21.148667 ثانية؛ تقدير النموذج: 21.203418 ثانية؛ فرق مطلق إجمالي: 0.054751 ثانية.
- هذا round-trip بنيوي يعيد مَثْل نص الألف المعتمد إلى سجل الكاتب؛ ليس إعادة تأليف مستقلة ولا شهادة نطق بشرية.

## تدقيق pilot — قراءة فقط

- `chunk-07`: peak = 0.99996948، عينتان فقط ≥0.999، وأطول سلسلة متصلة عينة واحدة (0.000042s عند 24kHz).
- أعلى سلسلة داخلية عند/دون −50dBFS = 0.873333s في `chunk-06`؛ تتجاوز حد 0.5 ثانية. قياس المستوى المنخفض ليس بحد ذاته إثبات صمت رقمي مطلق، لكنه لا يسمح بإعلان اجتياز Gate الصمت.
- صمت الحافة الخلفية يصل إلى 0.970333s في `chunk-03` و0.968667s في `chunk-08`.
- لم يحدث تطبيع أو قص أو تغيير أو إعادة توليد أو كتابة إلى أي ملف WAV.

## Actions والحد المجاني

- قراءة API الحالية: 233 تشغيلًا فريداً عبر 20 Workflow؛ 128 نجاحاً، 94 فشلاً، 11 إلغاءً؛ المجموع 550.51 دقيقة زمن جدار API (وليس billable runner minutes).
- Workflow الإنتاج `432215617` بقي 8 تشغيلات بالضبط: #1–#7 فشل و#8 نجح.
- المستودع عام (`private=false`)، ووثائق GitHub الرسمية المقروءة في 2026-11-29 تقرر مجانية standard hosted runners للمستودعات العامة؛ لذا عتبة 70% غير منطبقة الآن. حد GitHub Free الخاص بالمستودعات الخاصة مشروط بخطة المالك، وهي غير معروفة من API هذا المستودع.
- سجل التكلفة النقدية = صفر. لم يُعدّل إعداد فوترة أو ميزانية.

## بوابات CI وسلامة السجلات

| PR/Commit | Unit/Syntax | Preflight | الاختبارات | نتيجة سجلّ التشغيل |
|---|---|---|---:|---|
| #14 / `5dda523` | run #118 = نجاح | run #39 = نجاح | 80 | 0 محرف عربي |
| #15 / `dbe2e78` | run #123 = نجاح | run #43 = نجاح | 96 | 0 محرف عربي |
| #15 على main / `8391c5f` | run #126 = نجاح | — | 96 | 0 محرف عربي |
| #17 / `b8e70e1` | run #128 = نجاح | run #47 = نجاح | 98 | 0 محرف عربي |
| #17 على main / `8b8a1f4` | run #129 = نجاح | — | 98 | 0 محرف عربي |

Actionlint v1.7.12 اجتاز جميع Workflows السبعة في تشغيلات الوحدة المذكورة؛ Ruff و`py_compile` وNode وBash وYAML syntax ناجحة. فشل تشغيل #127/#46 الأول لـPR #17 بسبب backslash مزدوج في Regex اختبار التغطية؛ أُصلح الاختبار دون تعديل العتبات أو بيانات الحلقة، ثم نجح #128/#47. سجل الفشل نفسه خالٍ من العربية.

## ما ثبت وما لم يثبت

| المجال | مثبت | غير مثبت / حدود الإثبات |
|---|---|---|
| Producer | queue 76، release الألف، آلة الحالات، owner guard، cost=0، STATUS generator | approval بشري لحلقة لاحقة؛ تشغيل فعل إنتاجي جديد |
| Researcher | قوائم 3/4/4، 3 briefs، 115 lexicon keys، مصادر وروابط وتواريخ | مراجعة لغوية بشرية مستقلة لجميع الحركات؛ اعتماد الكلمات غير المحققة |
| Writer | 6 نصوص/قوالب اجتازت المدقق، اختبارات حدود وUnicode، Series Bible | جودة الأداء الطبيعي والـprosody واللهجة تتطلب مراجعاً بشرياً |
| Duration | MAE/MAPE محسوبان على 8+8 | دقة عامة على حلقات أخرى أو تنبؤ مضمون |
| Pilot | عينات الذروة والصمت الداخلي والحواف الثمانية مفحوصة | لا يمكن اعتبار pilot صوتاً مجتازاً لشرط الصمت؛ لا اختبار استماع بشري أعمى |
| Actions | 233 سجلاً و20 Workflow محسوبة؛ 8 تشغيلات إنتاجية فقط | زمن API ليس فواتير billable؛ خطة المالك الخاصة غير ظاهرة |
| ASR | استدلال CPU وWER موثق في الجزء 1 | بوابة تنزيل ZIP لسجل ASR لا تزال غير مثبتة بعد محاولتي فشل موثقتين؛ WER لا يثبت دقة كافية |
| تشغيل خارجي | لا نشر أو ربط خدمات أو أسرار جديدة | لا يوجد إثبات نشر أو قناة جاهزة |

## مخاطر الجزء 3 ومدخلاته

1. يحافظ الجزء 3 على الصمت الداخلي الطويل في pilot كحالة QA مفتوحة؛ لا تطبيع ولا خفض لعتبة 0.5 ثانية.
2. يلزم مراجع لغوي بشري لمراجعة تشكيل الألف ولفظ «بيت» ومفردات اللهجة قبل إنتاج أصوات جديدة.
3. يحتاج المخرج والمهندسون إلى: queue وbrief وscript وبصمات الأصول وSeries Bible وlaunch gate، مع الحفاظ على 8 تشغيلات الإنتاج الحالية.
4. الألفاظ في قائمة 9–12 التي تحمل `unverified` تبقى خارج النصوص حتى يتحقق معناها من مصدر مناسب.
5. المعايرة صغيرة ولا تُستخدم لإلغاء QA الصوتي المقاس.

**القرار:** الجزء 2 مكتمل من ناحية المنتج/الباحث/الكاتب والتدقيق التوثيقي؛ لا يعني ذلك أن أي نص جديد أصبح معتمداً للإنتاج أو النشر. الجزء 3 يمكن أن يبدأ على الأصول والقيود الحالية، دون تنفيذ إنتاج تلقائي.


---

# بدء الجزء 3 — الكاتب والمخرج (2026-11-30)

- أُعيدت قراءة رأس main `925cf3628f3801189880845ed72056a89b28ca4d` وPROGRESS.md قبل الكتابة.
- PR المجموعة الأولى تضيف كاشف كتل مكررة، إعادة نص ب ونسخة mini، وأدوات Director للقطات والتوقيت والـstoryboard.
- نصا ت وث لم يعاد تأليفهما؛ المدقق الجديد يرفض كتل التكرار فيهما إلى أن يعاد تحريرهما.
- لم يحدث توليد SILMA أو رندر فيديو أو dispatch إنتاجي في مجموعة الكاتب/المخرج. لا تغيير لبصمات PCM أو الأوزان أو حدود QA أو الخدمات/الأسرار/النشر.


---

# الجزء 3 — المهندس الصوتي (تحديث 2026-11-30)

- PR #19 (كاتب/مخرج) دُمج Squash: `6f1b6be8fafc675268fd59e277bc92a023b72ca1`; CI: 103 اختبارات، Ruff=0، py_compile=0، Actionlint=7، و0 محرف عربي في سجلات الوظائف.
- قبل مجموعة الصوت أُعيدت قراءة main وPROGRESS. رأس main عند بدء المجموعة: `6f1b6be8fafc675268fd59e277bc92a023b72ca1`.
- بيانات seed المثبتة محصورة بالمقطع chunk-03: المرشح 4250 هو الوحيد الناجح بين 5 محاولات 4246–4250، و7 بذور أخرى في Run #8 غير مسجلة في manifest. لا يتم تخمين بذورها.
- أضيفت دراسة ربط النص بالصمت بوصفها وصفية فقط؛ لا سببية ولا تغيير لأي حد.
- تجربة المكس تستخدم artifact Run #8 الثابت وموسيقى CC0 الموجودة في المستودع. صوت المتحدث يُفحص وحده قبل المكس؛ ملف المكس الناتج artifact تشخيصي مؤقت، لا إنتاج ولا نشر.


### Audio reference measurement — 2026-11-30

- PR #20 head `d90c7cd0bd6e41bea9fd442f903de4890b0dbfca` passed 109 tests, Ruff 0 diagnostics, py_compile=0 and Actionlint on 8 workflows; job stdout/stderr contained 0 Arabic codepoints.
- Reference-mix job 46314019551 uploaded Artifact 15330763997. Voice-only: -20.2 LUFS-I, peak 0.99038696 (FAIL <0.95), longest internal silence 0.444875 s (PASS <0.5). Requested gain +4.2 dB would predict peak 1.60621957, so applied gain was 0 dB.
- Mixed CC0 sidechain track: -20.3 LUFS-I, peak 0.71008301, duration delta 0.000 s. Mixed peak alone passes, but source voice peak does not; overall source-and-mix peak readiness remains FAIL. No limiter, voice compression or trimming used.
- Seed cache helper verifies content-addressed successful WAV/MP3 files but is not yet integrated into the SILMA generator; this remains open for Part 3.7/DevOps integration.


---

# الجزء 3 — DevOps (تحديث 2026-11-30)

- أُعيدت قراءة main بعد دمج الصوت وقبل هذه المجموعة: 2579c4cb890c0a3431b3063b2b5249fc568afd7b.
- PR #22 الخاص بحراسة Workflows دُمج Squash من الرأس 4cc6aa952626a6eae6002f27e22323b5b8525476d إلى a13fb05b3baaa5fd56520ee8f11b48ecba94d455.
- المدقق scripts/studio/workflow_policy.py يفحص جميع Workflows الثمانية مقابل studio/free-services.json: allowlist للإجراءات والـrunners، permissions صريحة بلا write، منع schedule، ومنع المحارف العربية في ملفات Workflow. الاختبار السلبي يغطي صيغتي uses:، بما فيها صيغة القائمة - uses:.
- بوابات PR #22 النهائية: run #146 = نجاح (114 اختباراً، Ruff بلا تشخيصات، py_compile، Node/Bash/YAML، Actionlint=8)؛ run #61 preflight = نجاح؛ نتيجة المدقق PASS workflows=8؛ سجلات الوظائف النهائية = 0 محرف عربي. فشل تشغيل أولي واحد كشف عيباً في regex للمدقق، ثم أصلح واختُبر على الرأس الجديد؛ لم تُخفّف أي بوابة.
- فحص main بعد الدمج run #147 (ID 46352590695) = نجاح.
- PR #21 للرندر/الشظايا بقي مفتوحاً؛ لم تُنفّذ مقارنة serial/parallel أو cache/resume. محاولته الأولى توقفت قبل التجربة عند Ruff E402 وتنزيل artifact بسبب expressions مهروبة حرفياً في Workflow. تُعالج هذه العيوب بعد مجموعة الجودة وبوابات بصمات الأوزان والمراجع؛ لا يُعاد تشغيل التجربة قبل ذلك.

## الجودة والمراقبة — تحديث 2026-11-30

- اختبار الصوت الخام قبل المزج موجود ضمن tests/test_audio_engineer.py: فجوة اصطناعية 0.6 ثانية تفشل على الصوت الخام حتى عندما يخفض الموسيقى قياس الفجوة في المكس إلى أقل من 0.5 ثانية؛ قيمة voiceOnlySilencePass لا تُستبدل بنتيجة المكس.
- القياس الثابت من Run 8: ذروة الصوت الخام 0.99038696 = FAIL مقابل <0.95؛ أطول هدوء داخلي 0.444875s = PASS مقابل <0.5s. الذروة في المكس 0.71008301 لا تجعل المصدر جاهزاً؛ الجاهزية الإجمالية FAIL، والكسب المطبق 0dB.
- حدود الفيديو/الصوت لم تتغير: صمت الفيديو 0.5s، فارق مدة A/V = 0.15s، كاشف -50dB، وبذرة SILMA أقل من 0.45s وذروة أقل من 0.95.
- ملخص Actions المحدث في docs/studio/METRICS.md: 269 تشغيلًا فريداً عبر 22 Workflow؛ 144 نجاحاً، 112 فشلاً، 13 إلغاءً؛ 571.24 دقيقة زمن جدار تراكمي للتشغيلات المكتملة (ليس billable minutes). Workflow الإنتاج 432215617 بقي عند 8 تشغيلات.


---

## اكتمال مجموعة الجودة/المراقبة — 2026-11-30

- PR #23 دُمج Squash بعد نجاح CI وPreflight على الرأس النهائي e1c3c7fa781ac7145e7ec1b3d9de220c78a872ad؛ commit الدمج: c12a13067ac44aa797b19f3a2e26df41f250d7cf.
- تشغيلات PR #23: Unit/Syntax run 46353052774 (114 اختباراً؛ Actionlint على 8 Workflows؛ Ruff وpy_compile وNode/Bash/YAML ناجحة؛ workflow policy PASS)، وPreflight run 46353052750 (10 خطوات ناجحة، تتضمن فحص artifact/reference/audio ومحاكاة اصطناعية دون SILMA أو رندر).
- سجلات الوظائف على الرأس النهائي e1c3c7f خالية من محارف U+0600–U+06FF.
- جرد Actions أُعيد قراءته من الصفحات الثلاث: 269 ID فريداً عبر 22 Workflow؛ 144 نجاحاً، 112 فشلاً، 13 إلغاءً؛ 571.24 دقيقة elapsed wall time للتشغيلات المكتملة، لا billable minutes.
- اختبار الصوت الخام قبل الموسيقى لا يزال يرفض فجوة 0.6 ثانية حتى عندما تُخفي الموسيقى أثرها في قياس المكس. القياس الفعلي من Run 8 يبقى: raw peak 0.99038696 = FAIL مقابل <0.95؛ silence 0.444875s = PASS مقابل <0.5s. لم تُغيّر العتبات.
- تبقى تجربة shards آخر خطوة؛ لا تبدأ قبل تثبيت بصمة artifact ورموز الوزن والمراجع والبوابات التمهيدية في PR #21. لم يحدث تشغيل renderer أو إنتاج أثناء هذه المجموعة.


---

## نتيجة فحص shards بعد بوابات البصمات — 2026-11-30

- PR #21 ما زال مفتوحاً وغير مدمج؛ الرأس المقروء بعد آخر تحديث هو `13b3731805c67021ad10482a5fad2694ce0e5ca5`، وقاعدته `fd381171c7d3b12900253ef6b3a012e7445d92dc`. حُفظ الرأس الأصلي السابق في الفرع `evidence/render-shards-initial-20261130`.
- بوابة مدخلات Run 8 في التشغيل `46355043324` اجتازت: `RUN8_INPUT_FINGERPRINT_RESULT status=PASS chunks=8 frames=535 weights=2 references=2`. يعني ذلك تطابق بصمتي SILMA وVocos، والتحقق من مراجع الصوت مع انتقال فستق chunk-03 المعتمد، وفحص ملفات الإطارات الـ535.
- تشغيل Unit/Syntax `46355043371` نجح، وPreflight `46355043294` نجح على الرأس نفسه. سجلات الوظائف المفحوصة لم تتضمن محارف عربية في نطاق U+0600–U+06FF.
- خطوة الرندر نفسها فشلت في مرحلة `frame_tasks` مع `RENDER_SHARDS_FAIL code=RENDER_OR_INPUT_ERROR stage=frame_tasks error_type=RuntimeError`. لذلك لم يبدأ إخراج إطارات serial، ولم يبدأ عمال shards الثلاثة أو ملء/إعادة تشغيل cache أو استئناف checkpoint؛ رفع الأثر أبلغ أنه لا توجد ملفات ناتجة.
- تجربة أولية سابقة أظهرت أن مجلد المقاطع يجمع WAV وMP3، بينما مدقق المصدر الأصلي يطلب قائمة WAV فقط. أُضيف staging بروابط رمزية لملفات WAV المعتمدة دون نسخ أو تعديل PCM؛ لكن هذا لم يكفِ وحده لحل فشل مرحلة `frame_tasks`.
- توجد فرضية غير مثبتة بأن عدد الإطارات الطبيعي المحسوب من مدة الصوت المشتقة لا يطابق 535 إطار الأساس. القياس المحلي باستخدام FFmpeg 7.1.5 ليس قياساً لبيئة GitHub Actions؛ ولم يُسجّل عدد الإطارات الطبيعي من الوظيفة الفاشلة. لا تُعامل الفرضية كسبب مثبت.
- لا توجد قياسات صالحة لزمن serial/parallel أو parity أو cache hit/miss أو resume أو RSS/disk أو تقدير 7200 إطار؛ لا يوجد artifact رندر ناتج. لم يحدث SILMA inference أو إنتاج أو نشر. PR #21 باقٍ مفتوحاً، ولا يُدمج قبل إعادة تصميم هذه النقطة واجتياز كل بواباته دون تخفيف حدود A/V (0.15s) أو أي QA آخر.


---

## ALIF V1 peak audit and PR #21 deferral — 2026-11-30

- PR #21 was closed without merge after a comment documented deferral: the owner-provided planning estimate for a 300-second episode is about 22 minutes on one task; this is not a newly measured full-length benchmark, and the owner judged it sufficient for the current workload. No shard speedup, cache, resume, parity, memory, or disk metrics were measured because the previous renderer attempt failed at frame_tasks.
- The frame-count mismatch remains a hypothesis only. The fingerprint gate passed (8 chunks, 535 baseline frames, 2 weights, 2 references); renderer failed with RuntimeError at frame_tasks. The evidence branch evidence/render-shards-initial-20261130 remains retained.
- PR #25 logs were re-fetched: preflight job 141638489524 (110,798 bytes) and unit/syntax job 141638489332 (108,437 bytes). Both complete log bodies were scanned and each contained 0 characters in U+0600–U+06FF.
- ALIF V1 segment 04 raw peak is 0.99038696, with zero samples >=0.999; mixed track peak is 0.718. Raw source remains a failed `<0.95` measurement. The exact-ID exception is documented for alif-episode-v1 only; all new audio remains strict.
- SILMA distributed trial 3.7 was not run because the prior hard boundary prohibited new SILMA inference beyond the fixed approved Run #8, and the present request retained all previous constraints. No new inference, temporary push workflow, or TTS artifact was created. No measured shard times, per-segment silence results, failure counts, or actual speedup exist.
- The available 300-second episode reference remains approximately 22 minutes on one task. This is an estimate based on the available measured reference, not a new full-length benchmark. No production workflow invocation was made.


---

## إغلاق تكامل Seed Cache — 2026-11-30

- بدأ التنفيذ من main 808b8c46db0fa330af46ccd1b2442a4598a22259 بعد إعادة قراءة الرأس وملف التقدم.
- أُضيف تكامل cache محتوى-العنوان للمولّد: SHA-256 للنص، PCM reference، seed، SILMA weights، وVocos weights. ملفات WAV/MP3 الناجحة تُتحقق بصماتها قبل إعادة استخدامها؛ ونتائج رفض auto-seed تُخزن لتجاوز إعادة تجربة المفتاح ذاته.
- سجل المقطع يتضمن cacheHit؛ Manifest يسجل hit/rejection مع 12 خانة من المفتاح فقط. المخرجات التشغيلية لا تحتوي نص المصدر أو المفتاح الكامل أو المحارف العربية.
- اختبارات cache تشمل اختلاف كل مكون من المفتاح، سلامة الملفات، تخطي دالة التوليد عند hit، تخزين/استعادة الرفض، وASCII في سجل/ملف metadata. أثبت CI في PR #28 عدد 123 اختباراً ناجحاً؛ Ruff=0 وpy_compile=0 وActionlint=8 workflows.
- مسار التوليد وترتيب البذور وحدود الصمت/الذروة/المدة لم تتغير؛ لا توجد توليدات SILMA في PR البرمجي هذا.
- هذا تحديث حالة تنفيذ الفرع؛ يظل الدمج مشروطاً ببوابات PR الخضراء.


---

## سياسة LUFS — 2026-11-30

- بناء على طلب المالك، استُبدل الهدف الثابت -16 LUFS-I بنطاق قياس وقبول استشاري من -23 إلى -14 LUFS-I inclusive. خارج النطاق يصدر تحذير فقط؛ لا يفشل QA بسببه.
- قراءة صفحة YouTube الرسمية لإعدادات الترميز والرفع بتاريخ 2026-11-30: توضح الترميزات ومعدل 48kHz ومعدلات البت الموصى بها ولا تحدد LUFS-I مستهدفاً. صفحة إعدادات المشاهدة تصف Stable volume بوصفه ضبطاً أثناء التشغيل للموازنة بين الهادئ والعالي؛ لا يُعامل كضمان لرفع مستوى ملف المصدر.
- عندما يكون المصدر أقل من -23 LUFS-I، يمكن طلب كسب حتى الحد -23 فقط إذا ظلت الذروة الخام المتوقعة أقل بصرامة من 0.95. إذا خالف ذلك، يظل الكسب 0dB. لا خفض تلقائياً للمصدر فوق -14.
- حواجز الذروة الخام <0.95 والصمت الخام <0.5s وصمت seed <0.45s وفارق A/V ≤0.15s لم تتغير.
- PR #29 مخصص لهذه السياسة؛ لا تُعلن اكتمالها حتى نجاح CI ودمجها.


---

# إغلاق الجزء 3 — 2026-11-30 (نتيجة التنفيذ الفعلية)

## نقطة البداية والدمج

- أُعيدت قراءة main وdocs/studio/PROGRESS.md قبل التعديل. رأس البدء كان 808b8c46db0fa330af46ccd1b2442a4598a22259.
- تكامل Seed Cache كان PR #28، ودُمج Squash بالفعل إلى main في e0afbe5054f79e653b068d30e07f30f94b718105. لا حاجة إلى PR كاش مكرر.
- سياسة LUFS كانت PR #29 على الرأس 571f5f1d2b3b3b036b518e8640b691fb14fb766a؛ بوابات PR الثلاث (Unit/Syntax، Unified preflight، Audio reference mix) اكتملت بنجاح، ثم دُمج Squash إلى main في 3a5d4600819cee1e2fa8cc963e81670f91a9a33a.
- اختبارات PR #29: 127 اختباراً ناجحاً. Actionlint v1.7.12 فحص 8 Workflows بنجاح. سجل وظيفة CI للـPR: 0 محرف عربي ضمن U+0600–U+06FF.
- تشغيل CI على main بعد الدمج (run 46420244552) فشل في المحاولة الأولى حصراً عند تنزيل Actionlint بسبب HTTP 500 من GitHub release endpoint (curl: (22) The requested URL returned error: 500)، لا بسبب اختبار أو عتبة. أُعيد تشغيل الوظيفة الفاشلة مرة واحدة (attempt 2)؛ كانت queued عند آخر قراءة، لذلك لا أصف main بأنه أخضر حتى تثبت نتيجة المحاولة الثانية.
- لا PR مفتوح بعد دمج #29. لم يُنشأ فرع التجربة tmp/shard-trial-20261130 ولا Workflow مؤقت، ولم يُشغّل letter-card-pipeline.

## تجربة SILMA الموزعة 3.7 — متوقفة قبل التشغيل

لم يبدأ أي inference؛ لذلك لا توجد قياسات shard أو تنزيل أوزان أو بذور أو صمت أو ذروة أو cache hits أو مخرجات Artifact لهذه التجربة. السبب تقني مثبت من قراءة واجهة المولّد والمدخل:

1. studio/writer/letter-b-mini.json يعرّف episodeId=letter-b-mini-20261130 ويستخدم segments وsegmentId وspeakerId.
2. scripts/silma_episode.py الحالي يثبت EPISODE_ID=letter-alif، ويقرأ بنية chunks وchunkId، وحارس حدث push يسمح بطلب push لمقطع واحد فقط مع seed صريح. الواجهة الحالية لا تقبل تشغيل 4 segments في shard واحد ولا تحويل بنية letter-b-mini إلى صيغة التنفيذ دون تعديل مسار المولّد.
3. المرجعان PCM موجودان في assets/references/hazelnut-reference.wav وassets/references/pistachio-reference.wav، لكن ملف التحقق الذي يقرأه المولّد هو reference-manifest.json داخل --references-dir؛ لا يوجد ملف بهذا المسار في جذر assets/references. يلزم preflight يطابق manifests الفعلية ومرجعَي PCM قبل أي inference.
4. بناء workflow تجريبي حول هذه الواجهة دون تكييف واختبارات يعرّض احتمال تنفيذ مقاطع خاطئة أو كسر حارس التشغيل. لم أغيّر المولّد أو عتباته ولم أنشئ workflow أو فرعاً تجريبياً لمجرد تمرير تشغيل غير مطابق.

بالتالي، جميع حقول القياس المطلوبة في 3.7 = غير مقاسة / غير متاحة، وليست أصفاراً. لا يمكن حساب speedup فعلي أو زمن حلقة 48 segment بالتوازي أو التسلسل اعتماداً على هذه التجربة. لا أستبدل القياس بتخمين. التوصية: بناء adapter مستقل يترجم segments إلى طلبات المولّد، مع تنفيذ shard متسلسل داخلياً لأربعة مقاطع، checkpoint واستئناف، وفحص PCM/SILMA/Vocos داخل كل shard؛ ثم اختبارات parity قبل تشغيل تجريبي مستقل. يلزم لاحقاً قياس كامل 12 segment قبل extrapolation إلى 48.

## الضوابط بعد المحاولة

- letter-card-pipeline لم يُشغّل؛ آخر تشغيل معروف ما زال Run #8 (46130035251) بنجاح.
- سجل Run #8 المباشر: 0 محرف عربي ضمن U+0600–U+06FF. سجل CI الخاص بـPR #29: 0 محرف عربي.
- قراءة الفروع أظهرت tmp/* = 0. لا نشر، لا إنفاق، لا أسرار أو صلاحيات جديدة، ولا حفظ أصوات تجربة.
- لم تتغير عتبات الصمت أو الذروة أو المدة. LUFS-I -23 إلى -14 نطاق قياس وتحذير فقط؛ الذروة الخام <0.95 بقيت كما هي.
- رأس main بعد دمج #29 هو 3a5d4600819cee1e2fa8cc963e81670f91a9a33a. حالة CI النهائية على main تبقى غير محسومة حتى اكتمال attempt 2.


---

## Adapter work — 2026-11-30

- PR #30 was merged by Squash at \`b3520c8c3cb6f9cc56f941d0f7aff2191692df54\`; all three PR checks were green before merge.
- Main CI run \`46420244552\`, attempt 2, finished \`completed/success\`. Attempt 1 failed at the Actionlint download endpoint with HTTP 500; attempt 2 completed successfully.
- The adapter branch \`feat/studio-script-adapter-20261130\` adds the ALIF-compatible legacy chunks pass-through and deterministic writer-segment conversion.
- The verified SILMA input for ALIF is the stored diacritized \`chunk["text"]\`, passed directly as \`gen_text\` with \`force_tashkeel=False\`. The source has 8 chunks.
- The reference manifest is built only from committed WAV files and pinned file/PCM fingerprints; no eSpeak generation has occurred.
- SILMA 3.7 has not been run. No trial workflow or trial branch has been created. The requested experiment remains gated until the full branch/workflow deletion path can be verified; no disposable test will be started without a proven cleanup mechanism.
- \`letter-card-pipeline\` remains uninvoked; production run count remains 8. No spend, deployment, secret, or permission changes occurred.


---

## PR #31 merge and SILMA 3.7 execution boundary — 2026-11-30

### PR #31 — verified before squash

- PR #31 final head: `5237e0539b669d574c09ce5e0aa3e5d7c91363d5`.
- Unit/Syntax run `46495901169`, job `142120622055`: success. Direct job log: 113,449 bytes; 0 characters in U+0600–U+06FF; `Ran 141 tests in 4.065s`; Ruff diagnostics = 0; Actionlint v1.7.12 = PASS for 8 workflows.
- Unified preflight run `46495901190`, job `142120652086`: success. Direct job log: 115,275 bytes; 0 characters in U+0600–U+06FF; 141 tests; Ruff diagnostics = 0; all preflight and synthetic no-inference dry-run steps succeeded.
- The initial test on the preceding head was exactly 127 and therefore did not satisfy the required `>127` gate. A dynamic ALIF source-fingerprint regression test was added. Its first run exposed Ruff F821 at the new test; the undefined variable and Git blob NUL separator were corrected. Only the final successful head above is eligible evidence.
- PR #31 was squash-merged as `a8fdaf72831ee17e484c123973c5cd13d1c53918`.

### ALIF source identity versus historical Release identity

- The current generator source is `assets/episodes/letter-alif.json`; its current Git blob SHA-1 is `49553cc0215afabcb6ac39b1d0fff2537d860709`.
- The regression fixture `studio/writer/alif-regression.json` stores that Git blob identifier, and CI recomputes the Git blob object ID from the exact current source bytes before comparing it. The same bytes are independently SHA-256 hashed by the adapter into `source.inputSha256`; the regression test verifies the generated provenance and byte-preserving legacy chunk pass-through.
- The historical `alif-episode-v1/manifest.json` Release asset SHA-256 remains `4f43a2815606e2ae9066f29f855b37cbcf1d563cf2eba02c3e4b7894eb378d14`. It identifies a different immutable Release asset and is not substituted for the current source Git blob SHA-1 or runtime source-input SHA-256.

### SILMA 3.7 — not executed

- The adapter was merged, but no `tmp/shard-trial-20261130` branch or temporary push workflow was created; no SILMA inference or model-weight download was started.
- The available GitHub operations did not expose a safe delete-ref/branch operation. Since the requested cleanup requires deleting both the temporary branch and workflow and verifying HTTP 404, creating a disposable push-triggered workflow without a supported cleanup path would risk leaving an active workflow or branch behind. The trial was therefore stopped before resource creation rather than bypassing cleanup or changing permissions.
- `studio/writer/letter-b-mini.json` contains 24 ordered source segments. The unit suite verifies deterministic conversion of all 24 through the adapter and generator preflight; it does not establish that 12 live segments were synthesized.
- For trial 3.7, shards, selected segment outputs, SILMA/Vocos downloads, per-shard PCM/weight checks, seed outcomes, cache hit/miss, resume, repeated-run determinism and shard wall times are all **UNMEASURED**. No trial artifacts exist.
- A measurement-only serial or parallel estimate for 48 segments cannot be computed without the 12-segment per-shard measurements. The historical ~22-minute / 300-second figure elsewhere in this file is a planning estimate, not a new benchmark and not valid evidence of 3.7 throughput. Do not extrapolate it as a measured result.

### Post-merge boundaries

- The post-merge commit is `a8fdaf72831ee17e484c123973c5cd13d1c53918`. The combined-status query returned no status entries, and the available workflow-run lookup exposes PR-triggered runs only. Consequently, PR gates are proven green, but a separate post-merge `main` CI-green result is **not verified** here.
- The latest progress record still states 8 production `letter-card-pipeline` runs; no production dispatch was made in this task. Branch search for `tmp` returned 0 branches after merge. No publish, deployment, spend, secret/permission change or QA-threshold change occurred.


---

## إغلاق تجربة SILMA 3.7 وتفعيل CI على main — 2026-11-30

### تصحيح الحالة السابقة

هذا القسم يحدّث الحالة المسجلة سابقاً تحت عنوان `SILMA 3.7 — not executed`: مسار حذف refs كان متاحاً عبر `gh api -X DELETE repos/{repo}/git/refs/heads/{branch}` مع تحقق GET 404. تم إثباته في تشغيل التجربة رقم 3؛ لذلك لم يعد غياب عملية حذف الفرع مانعاً قائماً.

### PR #33 — التنظيف الدائم وpush CI

- PR #33: https://github.com/hosamhosaam5-ops/arnob-factory/pull/33
- دُمج Squash إلى main بالالتزام `bd82cf726fe9cbc97df2cb1e30920b2a59671759`.
- أضيف `.github/workflows/_cleanup-tmp-branches.yml`: `workflow_dispatch` و`push` على `cleanup/**` فقط، مع `contents: write` و`pull-requests: read`؛ لا يوجد `schedule`.
- ينظف السكربت فقط `tmp/**` و`run/**` الأقدم من ساعة، ويستبعد الفروع ذات PR مفتوح. يعتمد وقت الإنشاء على أحدث `CreateEvent` للفرع؛ إذا لم تتوفر واقعة موثوقة يتخطى الفرع ولا يستنتج عمره من تاريخ commit. بعد الحذف يتحقق من HTTP 404.
- أضيفت اختبارات للعمر وحد الساعة وPR المفتوح وغياب/تجدد حدث الإنشاء. استثناء صلاحية الكتابة محصور بالاسم الدقيق للـWorkflow وبالـtriggers والنطاق المحددين.
- أضيف `push` إلى main في `unified-episode-validation.yml` دون تعديل خطوات الفحص. كان `letter-card-checks.yml` يملك push على main بالفعل.
- بوابات PR #33 على الرأس النهائي `500bdaeea426488e96e5166923fb52b1f0a1eedf`: Unit/Syntax run `46498678953` وUnified preflight run `46498678805` نجحا؛ 148 اختباراً، Ruff=0، وActionlint v1.7.12 فحص 9 workflows بنجاح. سجلا الوظائف: 0 محرف عربي لكل منهما.
- إثبات push بعد الدمج على SHA أعلاه: `letter-card-checks` run #186 / ID `46499006078` = success؛ `unified-episode-validation` run #90 / ID `46499006175` = success. كلاهما شغّل 148 اختباراً؛ Ruff=0؛ سجل كل منهما 0 محرف عربي. Unified preflight سجّل `SOURCE_ARTIFACTS_AND_READY_AUDIO=PASS` و`PR_DRY_RUN=PASS` و`SILMA_INFERENCE=NOT_INVOKED`.
- تشغيل `letter-card-checks` رقم 183 / ID `46496968016` كان أخضر على main السابق كما هو مسجل. بعد PR #33 أصبح التشغيل #186 هو إثبات الرأس الحالي.

### SILMA 3.7 — التنفيذ والقياسات المثبتة

المصدر `studio/writer/letter-b-mini.json` يحتوي 24 segment؛ حُوّل بالمحوّل الحالي ثم حُددت أول 12 فقط، بترتيب `chunk-01..chunk-12`، في 3 shards ×4. التشغيل استخدم Python 3.12 وCPU، `--auto-seed --max-seeds 8 --chunk-ids`، ولم يغيّر أي عتبة.

- تشغيل إعداد أول رقم 1 / ID `46504718392` فشل قبل إنشاء Jobs بسبب شرط matrix غير صالح؛ jobs=0 ولم يحدث تنزيل أوزان أو inference. صُحح تكوين matrix من request outputs.
- التشغيل الأول الفعلي رقم 2 / ID `46505043332` انتهى success على الفروع الثلاثة، مع 4 مقاطع مكتملة في كل shard.
- تشغيل الاستئناف رقم 3 / ID `46506434628` أعاد shard-01 وحده من artifact التشغيل رقم 2. ظهرت `RESUME_COMPLETED` للمقاطع الأربعة. Manifest الاستئناف سجل `modelInferenceInvoked=false` و`resumedCompletedSegmentCount=4`، وبصمة WAV وMP3 لكل مقطع مطابقة للأصل (`resumeFingerprintParity=true` للأربعة).
- ملفات artifacts: shard-01 ID `15418274840`، shard-02 ID `15420003955`، shard-03 ID `15421261016`، bootstrap ID `15419328881`، وresume shard-01 ID `15420477762`.

بصمات الأوزان التي تم التحقق منها قبل inference في كل shard:
- SILMA SHA-256: `f43256d0b78b8803c638aed0875da5a4b372b4a784690a0156e5baff14f7336c`.
- Vocos SHA-256: `97ec976ad1fd67a33ab2682d29c0ac7df85234fae875aefcc5fb215681a91b2a`.

بصمات PCM المرجعية:
- Pistachio: `724b5f6020aef1f87d0942d15cb2f6aa78a70fbbfbf86d2800cd2b99972a49cb`.
- Hazelnut: `225479707276b3947c1e453da4074798b968183a2a969ceae0869ca69e14e9da`.

#### نتيجة كل مقطع

كل مقطع اجتاز المدة والصمت والذروة وRMS من أول seed مجرّبة. `cacheHit=false` في جميع المقاطع على التشغيل الأول؛ لم تُستخدم نتيجة seed مخزنة لإنتاج أي مقطع.

| المقطع | seed المختارة | أطول صمت داخلي (s) | peak amplitude | رفض seeds |
|---|---:|---:|---:|---:|
| chunk-01 | 4243 | 0.076458 | 0.73263550 | 0 |
| chunk-02 | 4244 | 0.073042 | 0.78515625 | 0 |
| chunk-03 | 4245 | 0.079958 | 0.66589355 | 0 |
| chunk-04 | 4246 | 0.100333 | 0.73431396 | 0 |
| chunk-05 | 4247 | 0.125167 | 0.64755249 | 0 |
| chunk-06 | 4248 | 0.077000 | 0.55191040 | 0 |
| chunk-07 | 4249 | 0.024583 | 0.79702759 | 0 |
| chunk-08 | 4250 | 0.059250 | 0.66781616 | 0 |
| chunk-09 | 4251 | 0.107625 | 0.79898071 | 0 |
| chunk-10 | 4252 | 0.048583 | 0.56274414 | 0 |
| chunk-11 | 4253 | 0.053167 | 0.65704346 | 0 |
| chunk-12 | 4254 | 0.039042 | 0.78051758 | 0 |

- النجاح: 12/12 = 100%.
- البذور المرفوضة: 0. أسباب الرفض: duration=0، internal silence=0، peak amplitude=0، RMS=0.
- المقاطع التي لم تجتز أي seed: 0؛ المقاطع التي استنفدت الثماني بذور: 0. لذلك لا توجد توصية بتعديل كتابة النص بناءً على QA لهذه العينة، ولا تغيير للعتبات.

#### تنزيل الأوزان وcache والأزمنة

| القياس | shard-01 | shard-02 | shard-03 |
|---|---:|---:|---:|
| shard wall time (s) | 235.598203 | 223.512829 | 345.761060 |
| cold weight download (s، قياس prepare المشترك) | 11.433583 | 11.433583 | 11.433583 |
| weight cache restore (s) | 17.027008 | 17.697735 | 19.025244 |
| warm `cached_path` lookup (s) | 0.075280 | 0.077793 | 0.230819 |
| weight cache hit | true | true | true |
| seed cache restore (s) | 0.195718 | 0.213948 | 0.330931 |
| seed cache hit | false | false | false |

حجم cache الأوزان المقاس نحو 7,972,904,224 bytes. في تشغيل الاستئناف كان seed cache hit=true، وزمن استرجاعه 1.713895s؛ وحصل استئناف المقاطع الأربعة من artifact دون inference جديد. سجل الاستئناف وprepare سجلا 0 محرف عربي.

#### الذاكرة والقرص

| القياس | shard-01 | shard-02 | shard-03 |
|---|---:|---:|---:|
| RAM المستخدمة في لقطة القياس (total - available) | 1.018 GB | 1.023 GB | 1.037 GB |
| RAM الكلية | 16.463 GB | 16.463 GB | 16.759 GB |
| disk used | 63.844 GB | 63.844 GB | 67.626 GB |
| disk total | 154.994 GB | 154.994 GB | 154.994 GB |
| output bytes | 1,183,370 | 1,342,005 | 1,294,496 |

حقل cgroup `memory.peak` أعاد 0 في المقاييس الثلاثة؛ لذلك ذروة الذاكرة **غير متاحة/غير مقاسة**، ولا تُسجل كأنها صفر فعلي.

### تقدير 48 مقطعاً من القياس

التقدير end-to-end يستخدم shard wall time الفعلي (يشمل restore/cache/install والتحويل والاستدلال وإنتاج المقاييس) ويعامل 48 مقطعاً كـ12 shard من أربعة مقاطع:
- تسلسلياً: `4 × (235.598203 + 223.512829 + 345.761060) + 11.433583` = 3,230.922s ≈ **53m 51s**.
- بالتوازي على 3 runners (أربع موجات): `4 × max(235.598203, 223.512829, 345.761060) + 11.433583` = 1,394.478s ≈ **23m 14s**.

وللاستدلال الصوتي وحده، مجموع أزمنة `timing.wallSeconds` المقاسة للمقاطع الـ12 = 357.140s؛ وعليه التقدير inference-only لـ48 هو نحو **23m 49s تسلسلياً** و**12m 54s بالتوازي** على 3 lanes. لا تشمل هذه الأرقام إعداد runner أو cache restore؛ لذلك أرقام end-to-end أعلاه هي تقدير التشغيل الكامل الأقرب.

هذه استقراءات وليست تشغيل 48 مقطعاً فعلياً: تفترض بقاء تكلفة shards وتوافر 3 runners في كل موجة، ولا تثبت حدود GitHub concurrency أو أثر اختلاف طول النصوص أو ازدحام CPU أو throttling. لم يتم تشغيل 48 مقطعاً.

### السجلات والخصوصية التشغيلية

- سجلات توليد التشغيل الأول احتوت نصوص `Text chunk #0` المطبوعة بواسطة مكتبة SILMA: shard-01=132، shard-02=148، shard-03=148 من محارف U+0600–U+06FF (المجموع 428). هذا **إخفاق مثبت** لشرط عدم كتابة العربية في السجلات؛ مصدره stdout الخاص بالمكتبة، لا ملفات الصوت أو مقاييس QA.
- سجل الاستئناف رقم 3 كان 0 محرف عربي بعد ضبط `PYTHONIOENCODING=ascii:backslashreplace`. أضيف الآن أيضاً ضبط ASCII داخل مولّد SILMA نفسه واختبار وحدة لحماية هذا السلوك في التشغيلات المقبلة. لا يزيل ذلك المحارف من السجلات التاريخية ولا يعيد كتابتها.
- محاولة CI جانبية على فرع التجربة (run #187 / ID `46505227755`) فشلت في Workflow YAML syntax لأن دفعة وسيطة من الفرع أزالت `_shard-trial.yml` بينما ظل فحص YAML يشير إليه. السبب `ENOENT` على الملف المؤقت؛ لم يؤثر على main، وسجلها 0 محرف عربي. أُعيد `letter-card-checks.yml` على الفرع إلى نسخة main.

### التنظيف وحدود الإنتاج

- التشغيل رقم 3 طبع `TEMP_BRANCH_DELETE=HTTP_404` بعد حذف `tmp/shard-trial-20261130`. تحقق GET مباشر أعاد 404.
- `.github/workflows/_shard-trial.yml` غير موجود على main (GET 404)؛ بقي ملف التجربة على الفرع المؤقت وحُذف مع ref.
- قائمة الفروع المباشرة بعد التنظيف: `tmp/**=0` و`run/**=0`.
- `letter-card-pipeline` بقي عند 8 تشغيلات بالضبط؛ آخرها Run #8 / ID `46130035251` = success. لم يتم dispatch للإنتاج أو نشر أو إنفاق أو تغيير أسرار/صلاحيات/عتبات.
- رأس main الذي بُنيت عليه هذه الوثيقة بعد PR #33 وقبل PR الإغلاق المستندي هو `bd82cf726fe9cbc97df2cb1e30920b2a59671759`. على هذا الرأس: `letter-card-checks` #186 و`unified-episode-validation` #90 كلاهما push/success.


---

## استكمال الجزء 4 — تشخيص مدة ب-mini والضوابط (2026-12-01)

- رأس main عند إعادة القراءة: `e3f1ffb1520ed4c74d63d61f1d222e0995ab58b3`. فرع الجزء الرابع السابق `8ca4e0a24b07b28f1b32da7758335997a40b91ad` ومتقدم 44 التزاماً. لم يكن هناك PR مفتوح.
- CI على main: run `46508298982` و`46508299035` = success.
- incident run `46505043332` احتوى 428 محرف U+0600–U+06FF: 132/148/148 حسب shard. Workflow التنظيف `46509659894` / job `142169228674` حذف السجلات وأثبت HTTP 404، وحذف ملف Workflow وفرعه المؤقتين بأكواد 404. لم تُحذف artifacts أو تشغيلات الإنتاج. سجل الحذف وسجل استئناف shard-01 من run `46506434628` = 0 محارف عربية. لم يُفحص كل سجل تشغيل مؤقت آخر؛ لا تعميم للصفر.
- b-mini failure source: الطلب السابق 16:9/300s والمصدر 9:16/61.65158s. النتيجتان الفعليتان SCRIPT_FORMAT_MISMATCH وSCRIPT_DURATION_MISMATCH. 24 مقطعاً كان عدداً صحيحاً.
- معايرة ALIF: 8 عينات، 0.50484329646s/word، MAE=0.323221s. b-mini 118 كلمة: speech estimate=59.571509s +23×0.20s=4.6s gaps -> render estimate=64.171509s. الشورت 120 كلمة: speech estimate=60.581196s +19×0.20s=3.8s ->64.381196s.
- ستوضع metadata للصيغة/المدة فقط بما يطابق الرندر والطلب؛ لا تغيير rawText أو diacritizedText أو PAUSE_SECONDS أو QA thresholds.
- فرع الإصلاح `fix/studio-part4-contracts-20261201`. تنفيذ الحلقة يظل gated إلى نجاح التجفيفين لنفس SHA/request hashes وCI main الأخضر. لا دليل بعد على dry-run فعلي أو تنفيذ إنتاجي أو أرشفة.


### تصحيح توافق العقد مع فاصل الرندر — 2026-12-01

- حُفظت جميع كائنات المقاطع في `letter-b-mini.json` كما هي تماماً بمقارنتها مع أول 24 مقطعاً من `letter-b.json`؛ لم تتغير حقول `pauseAfterSeconds` أو نصوص raw/diacritized. تمت إضافة `renderPauseSeconds=0.20` كبيان منفصل عن توقيت الكاتب.
- أضيف نفس حقل renderPauseSeconds إلى قالب الشورت. هدف b-mini هو مجموع مدة المقاطع 59.57158s زائد 23 فجوة ×0.20s =64.17158s. هدف الشورت هو 60.0s زائد 19 فجوة ×0.20s =63.8s.
- حقل `pauseAfterSeconds` يظل جزءاً من توقيت النص التأليفي؛ الرندر والمدير يستخدمان renderPauseSeconds عندما يكون الحقل موجوداً. النصوص الأخرى التي لا تملك الحقل تستمر في سلوكها السابق.
- معايرة الكلمات بقيت قياساً استشارياً: b-mini=59.571509s والشورت=60.581196s. لا تُستبدل مدد المقاطع بها، ولا تتغير عتبات جودة.


---

## 4.5 — أول محاولة تجفيف b-mini (2026-12-01)

- رأس main وقت التشغيل: `fb52cb93cb135ebd21867cc0f4adce730583ad03`، وهو SHA نفسه لفرع `run/dry-run/b-mini`.
- Run `46656476341`، attempt=1، trigger=push؛ preflight نجح، وArtifact `15491018607` باسم `episode-dry-run-46656476341` رفع بنجاح.
- طبقات request identity/allowlist/cap وpipeline dry-run نجحت. jobs weights/shards/finalize كانت skipped، وبالتالي لا تنزيل SILMA ولا inference ولا رندر.
- فشل workflow النهائي عند `verify-logs` قبل فحص المحتوى، بسبب تنزيل log لوظيفة غير مكتملة/متخطاة؛ الخطأ الحرفي: `curl: (22) The requested URL returned error: 404`. سجل job نفسه (id `142674372998`) = 0 محرف عربي.
- Job cleanup (`142674434868`) نجح؛ حذف فرع `run/dry-run/b-mini` وتم إثبات GET HTTP 404. Artifact الدليل لم يُحذف.
- لذلك هذه المحاولة ليست dry-run ناجحاً كاملاً، ولا تدخل في شرط 4.6. يجري تصحيح log-job selection كي يقتصر التنزيل على jobs مكتملة وغير متخطاة، مع اختبار regression مستقل.


### محاولة b-mini الثانية — تصحيح سبب فشل verify-logs (2026-12-01)

- Run `46657919274` على SHA `0a8fe24854fd14802d26a1d9e3044c4245d76c44`، attempt=1. preflight نجح ورفع Artifact `15490534863` باسم `episode-dry-run-46657919274`. weights/shards/finalize كانت skipped؛ inference والرندر لم يُستدعيا.
- فشل Job `verify-logs` (`142679406959`) لأن وظيفة التحقق لم تكن تعمل checkout للمستودع؛ الخطأ الحرفي: `python: can't open file '/home/runner/work/arnob-factory/arnob-factory/scripts/studio/log_privacy.py': [Errno 2] No such file or directory`. هذه مشكلة إعداد للمسح، وليست نتيجة كشف نص عربي.
- سجل preflight المباشر `/actions/jobs/142679289133/logs` =0 محرف عربي. سجل verify-logs المباشر =0 محرف عربي. هذا لا يعوّض فشل تشغيل scanner نفسه.
- Cleanup job `142679473284` = success؛ فرع `run/dry-run/b-mini` أعاد GET HTTP 404. لم يُحذف Artifact.
- أضيف checkout محدود إلى SHA `github.sha` في verify-logs مع `persist-credentials=false`، واختبار regression. النتيجة الكاملة لا تزال pending.


---

## 4.6 — محاولة التشغيل الإنتاجي الأولى توقفت قبل الاستدلال (2026-12-01)

- رأس main عند إطلاق التنفيذ: `37de486077a6b12aa6cb0e058eac749175ac0c71`. Unit/Syntax push `46658675724` وUnified push `46658675633` كلاهما success على SHA نفسه.
- تجفيفا الطلبين على SHA نفسه: b-mini run `46658815557` (24 مقطعاً، request SHA يبدأ `71dd91fc`) والشورت run `46659283513` (20 مقطعاً، request SHA يبدأ `22c2d630`) كلاهما success.
- تنفيذ واحد: run `46659747357`، branch `run/execute/b-mini`، push، SHA نفسه، `run_attempt=1`، workflow run_number=5. فشل في preflight فقط قبل أي تنزيل أوزان أو shards أو استدلال؛ jobs weights/shards/finalize = skipped.
- الخطأ الحرفي: `ModuleNotFoundError: No module named 'studio'` داخل `scripts/studio/episode_policy.py` عند `from studio.validate_contracts import validate_document`. السبب أن Python عند تشغيل ملف من `scripts/studio/` لا يضيف جذر `scripts/` إلى module search path. هذه مشكلة إعداد لمسار الاستيراد، وليست فشل QA أو رفض طلب أو إخفاق محتوى.
- verify-logs نجح، وسجل preflight المباشر job `142685754202` =0 محرف عربي. cleanup job `142686092724` نجح وأثبت حذف فرع التنفيذ بـHTTP 404. لم يُنشأ Artifact إنتاجي مكتمل؛ لا inference ولا render.
- لا تُعاد المحاولة بسبب QA؛ لم يبدأ QA أصلًا. الإصلاح المقترح يضيف `scripts/` إلى sys.path في نقطتي الدخول المباشرتين `episode_policy.py` و`publish_package.py`، مع اختبار CLI يزيل `PYTHONPATH` عمدًا لإثبات الاستقلال. لا تغيير لعتبات أو إعدادات نموذج أو نص الكاتب.
- بعد دمج الإصلاح ونجاح CI، يسمح هذا العطل الإعدادي بمحاولة إعداد جديدة واحدة وفق حد المالك (حتى 3 محاولات إعداد فقط). يجب أن يكون workflow run الجديد `run_attempt=1`؛ ولا يُسمح بأي إعادة لتجاوز فشل QA.


---

## استكمال الجزء 4 — مهلة CI وإعادة محاولات APT (2026-12-01)

- إعادة قراءة main قبل التغيير: c54f538bcf15a1eeacf0c6016148f7268cd7f726؛ تشغيل Unit/Syntax رقم 46678763403 اكتمل success على SHA نفسه بعد 8m54s، وتشغيل Unified preflight رقم 46678763227 اكتمل success. لم يصل التشغيل الأول إلى 20 دقيقة معلّقاً؛ لم يُلغَ ولم يُعَد.
- لا توجد PRs مفتوحة عند القراءة السابقة للتغيير. التشغيلان التجريبيان على SHA الحالي c54f538bcf15a1eeacf0c6016148f7268cd7f726: b-mini 46679209569 وshort 46679230730، وكلاهما success، attempt=1.
- تشغيل 46673279271 (SHA 75d0f98c50f0aa35271a1df36f2efa01214bd378) فشل في وظائف shards الثلاث. سجل shard-01، job 142734978189، يحدد الخطوة السادسة Install CPU runtime and verify Method A references، والرسالة المتاحة حرفياً Process completed with exit code 100. أوامر الاستدلال وكتابة manifest كانت skipped.
- في شجرة التشغيل، scripts/install_cpu_stack.sh يبدأ بأمر sudo apt-get update ثم sudo apt-get install؛ تثبيت pip يأتي بعدهما. stdout/stderr للسكربت كانا محوّلين إلى $RUNNER_TEMP/install.log ولم يرفع التشغيل هذا الملف؛ لذلك لا يتوفر نص apt الداخلي. تشخيص APT هو استنتاج متوافق مع رمز 100 وترتيب الأوامر، وليس سبباً فرعياً مثبتاً مثل DNS أو mirror أو package-not-found.
- في هذا PR أضيف -o Acquire::Retries=3 إلى أمري apt-get في سكربت CPU، وأضيف timeout-minutes: 10 وإعادة المحاولة نفسها إلى خطوة Install FFmpeg في Unit/Syntax. لا يتغير مسار التوليد، أو إصدارات الاعتمادات، أو أي فحص/عتبة QA.
- لم يُعد تشغيل فشل shard السابق ولم يُحسب نجاحاً؛ إثبات الإصلاح المطلوب هو CI على PR ثم CI على main. لم يحدث تشغيل إنتاجي جديد أو نشر أو إنفاق في هذه الخطوة.



---

## استكمال الجزء 4 — نتيجة تشغيل b-mini الفعلي (2026-12-01)

- التشغيل الفعلي الوحيد لهذا الطلب هو `46733165509`، workflow run #14، `run_attempt=1`، على SHA `cdf6af2e02b3a6d7b89d135c6c8150bea0b60167`. نتيجة التشغيل النهائية `failure`؛ لا توجد إعادة تشغيل لهذا التشغيل.
- نجح preflight ووزن SILMA/Vocos، واكتمل توليد المقاطع الثمانية في كل shard (24 مقطعاً إجمالاً). كل ملفات WAV/MP3 ومظاهر القياس رُفعت كـArtifacts: shard-01 `15534252682`، shard-02 `15533538548`، shard-03 `15534921855`.
- فشلت خطوة التحقق `validate_silma_episode.py` في الشظايا الثلاث بالرسالة الدقيقة `Reference verification mode mismatch: pistachio`، exit code 1. سببها أن مولّد manifest كان يضع `sha256-and-pcm-sha256` في حقل `verification` بينما المدقق يشترط سياسة الاعتماد `pcm-sha256-only`. تحقق SHA للملف وPCM لم يُحذف ولم يُخفّف؛ الإصلاح يسجل سياسة PCM الأصلية في `verification` ويضع تحقق SHA الإضافي في حقل مستقل.
- سجل التحقق من الخصوصية لكل shard أعطى `SHARD_LOG_ARABIC_COUNT=0`، وVerify Logs نجح؛ Cleanup نجح وحذف فرع التشغيل. لا توجد فروع `run/*` أو `tmp/*` بعد التنظيف.
- تخطت finalize عمداً بسبب فشل التحقق؛ لذلك لم يبدأ الرندر، ولم تُشغّل Audio/Video QA أو WER/LUFS، ولم ينتج MP4 أو إطارات، ولم يُنفذ archive-episode أو publish_package. لا توجد حزمة بحالة جاهزة للنشر، ولم يتم أي نشر خارجي أو إقرار مالك آلي.
- لا يُعاد هذا التشغيل: الفشل تحقق منطقي بعد inference، وليس خطأ إعداد؛ تعالج PR مستقلة تعارض بيانات المرجع مع اختبار انحدار دون تغيير أي عتبة أو إعادة تشغيل إنتاجية.


---

## 4.6 — تكامل finalize واستئناف الصوت والتفويض المقيد للتشغيل 15 (2026-12-01)

- التفويض الجديد: تشغيل واحد للحلقة `letter-b-mini-20261130`، المتوقع run_number=15 وrun_attempt=1؛ سقف 15 لهذا الطلب فقط، بعد 3 محاولات تنفيذ سابقة، مع توثيق التفويض ومعرّف التشغيل الفاشل السابق `46733165509`. يبقى owner approval=false، delivery local-only، spend=0.
- Artifacts المرجع السابق: shard-01 `15534252682`، shard-02 `15533538548`، shard-03 `15534921855`. فحص محلي لكل 24 WAV/MP3 أكد تطابق SHA-256 مع manifests وCSV، كما تطابقت البذور المختارة مع CSV. لكن manifests الثلاثة تحمل `verification=sha256-and-pcm-sha256`، وهي لا تطابق سياسة المدقق الحالي `pcm-sha256-only`; لذلك لا يجوز إعادة استخدامها، ويجب تسجيل رفض إعادة الاستخدام وإعادة توليد الشظايا الثلاث كاملة بالبذور نفسها.
- تمت إضافة اختبار تكامل في Unified preflight: manifest مراجع Method A منشأ فعلياً عبر `prepare_silma_method_a.sh` و`silma_episode.py` يُمرر إلى المدقق لكل من pistachio وhazelnut، مع اختبارات رفض mismatch. كما يُنفذ finalize اصطناعي بثلاثة مقاطع بلا SILMA: merge ثم render smoke ثم Audio/Video QA وframe QA.
- سقف 15 لا يعمل إلا إذا بقي request/episode والتفويض المحدد وعدّاد المحاولات السابقة ورقم التشغيل المتوقع متطابقة؛ أي تشغيل تالٍ أو عداد مختلف يُرفض. لا تتغير العتبات أو إعدادات SILMA.
- هذا السجل يصف الخطة المقيدة فقط؛ لا يثبت نجاح CI أو dry-run أو التشغيل الجديد أو الرندر أو Release قبل توفر أرقام GitHub الفعلية.

---

## إغلاق 4.6 — نتائج CI وdry-run وتعذر بدء inference (2026-12-02)

- دُمج PR #42 بـSquash في `main` عند `b7d4c50b301fc9f8b6415cce5638360c460dfabf`. نجح push Unit/Syntax رقم `46755646817` وUnified رقم `46755646813` على SHA الدمج نفسه.
- نجح Unified في إثبات إعادة الاستخدام المرفوضة: الشظايا الثلاث السابقة نُزّلت، وتطابقت بصمات WAV/MP3 الـ24 والبذور مع CSV/JSON، ثم رفض validator manifests الأصلية الثلاثة بعلامة التحقق القديمة. لم تُعدّل manifests. قرار المسار كان `regenerate_all_shards=true`، لكن هذا القرار لم يصل إلى توليد إنتاجي فعلي.
- نجح تكامل Method A لكل من pistachio وhazelnut، بما في ذلك رفض markers غير الصحيحة. نجح finalize الاصطناعي بثلاثة مقاطع دون SILMA: merge، رندر كامل، Audio/Video QA وFrame QA. دليل frame QA: 298 إطاراً، وميض 0/ثانية، تباين 9.531:1، ومنطقة النص الآمنة PASS. نجح dry-run الاصطناعي أيضاً.
- نجح dry-run proof المعزول على SHA `b7d4c50b...`: b-mini run `46756200397`، request SHA-256 `2102c5f8b6b68f4f344a3e0fb72789a8b3135ab5554859f68846e8687ac27d20`، prior execute count=3، cap=15؛ short-template run `46756259183`، request SHA-256 `22c2d6302facb43b0617131fed7f31073411b2b8336fa266f0c7c17acb6ce728`، cap=9. كلاهما passed مع inference=false وrenderer=false وspend=0 وexternalUpload=false وownerApproval=false وArabic log codepoints=0.
- **محاولة التنفيذ #15 لم تبدأ inference:** إنشاء branch `run/execute/b-mini` من parent SHA القديم `d7810973...` أطلق push فوراً قبل تحديثه إلى main. سجل GitHub run `46756715433`، run_number=15، attempt=1، على SHA القديم، وفشل preflight بالرسالة `MAIN_SHA_REJECT`. كل من `weights` و`shards` و`finalize` كان `skipped`. نجح `verify-logs`، ونجح cleanup في حذف فرع التشغيل والتحقق من `HTTP 404`.
- تحديث الفرع لاحقاً إلى SHA `b7d4c50b...` أطلق push ثانياً، فأنشأ run `46756738907` برقم 16. هذا الرقم خارج التفويض. عند آخر قراءة ظل في preflight setup قبل policy check؛ لم تبدأ weights أو shards. يجب أن يرفضه `RUN_NUMBER_REJECT` قبل inference. لا تتوفر أداة cancel في اتصال GitHub المتاح، لذا يُسجل كتشغيل زائد لا كإنتاج.
- لا يوجد تشغيل SILMA جديد، ولا MP4 أو إطارات إنتاجية أو final Audio/Video QA أو WER/LUFS إنتاجي، ولا archive Release أو artifacts branch أو publish_package. Release tag `letter-b-mini-20261130` وفرع `artifacts/letter-b-mini-20261130` لم يُنشآ.
- سجل الإنفاق ما زال `recordedSpend=0` و`entries=[]`. لا يُستنتج من ذلك أن GitHub-hosted compute مجاني؛ تظل حدود الخطة قائمة.
- محاكاة trim للمقاطع القديمة: raw speech `60.767541s`، بعد trim `58.655043s`، إزالة `2.112498s`، ثم 23 فاصل ×0.20=`4.600000s`؛ المتوقع للصوت المركّب `63.255043s`، وفيديو 24fps نحو `63.292s`، مقابل هدف `64.17158s` (فارق نحو `0.88s`). هذه محاكاة على Artifacts القديمة وليست قياس MP4 جديداً. لم تُغيّر أي عتبة أو مدة أو مرشح أو فاصل.
- **الحالة النهائية:** لا توجد حلقة جاهزة للنشر. التفويض المحدد لـrun_number=15 لم ينتج محاولة inference قابلة للاستخدام، ولا يمكن استهلاك الرقم 15 ثانية. أي تشغيل لاحق يتطلب تفويضاً جديداً من المالك مع رقم التشغيل المتوقع وعدّاد المحاولات محدثين، وبعد حسم خطر مدة الحزمة دون تخفيف بوابات الجودة.

---

## متابعة توثيقية — الإغلاق الفعلي لتشغيل #16 (2026-12-02)

- إعادة القراءة: رأس main عند `79f45fc55635fd20b9ab6340edfff9b926287452`، ولا توجد PR مفتوحة قبل هذا التحديث. PR #42 مدمجة عند `b7d4c50b301fc9f8b6415cce5638360c460dfabf`، وPR #43 التوثيقية مدمجة عند رأس main الحالي.
- Run #15، ID `46756715433`، `run_attempt=1`، فشل في preflight عند فحص تطابق SHA برسالة `MAIN_SHA_REJECT` لأن الفرع أُنشئ من `d7810973...` قبل أن يكون على رأس main المعتمد. لم يبدأ dry-run proof ولا الأوزان أو shards أو finalize؛ جميعها skipped. نجح verify-logs ونجح cleanup مع إثبات `RUN_BRANCH_DELETE=HTTP_404`.
- تحديث ref إلى SHA المعتمد أطلق Run #16، ID `46756738907`. اكتمل preflight بالفشل عند الحارس `RUN_NUMBER_REJECT expected=15 actual=16`. الأوزان والشظايا وfinalize كلها skipped؛ لا inference ولا رندر. لا توجد Artifacts تشغيل إنتاجي لهذا التشغيل.
- فشل cleanup الخاص بـ#16 برسالة GitHub `Reference does not exist (HTTP 422)` عند محاولة حذف الفرع بعد أن كان قد حُذف في cleanup الخاص بـ#15. القراءة الجديدة لقائمة الفروع أكدت عدم وجود أي فرع `run/*` أو `tmp/*`؛ إذن لم يبق فرع تشغيل. لا يُحسب هذا كفشل QA أو كتوليد.
- آخر CI على رأس main الحالي: Unit/Syntax run `46757784646` = success، وUnified preflight `46757784697` = success. Dry-run المنفصل على SHA الدمج السابق `b7d4c50b...`: b-mini `46756200397` = success، short `46756259183` = success، دون inference أو rendering.
- سجل التكلفة `studio/cost-ledger.json`: `budgetLimit=0`، `recordedSpend=0`، و`entries=[]`. لا يستنتج من ذلك أن GitHub-hosted compute أو تخزين Artifacts مجاني.
- لا يوجد MP4 إنتاجي أو Audio/Video QA أو WER/LUFS إنتاجي أو Release/حزمة أرشيف للحلقة. تبقى الحالة غير جاهزة للنشر. موافقة النشر `approved_by_owner=false`، و`externalUpload=false`.
- التفويض المحدد للرقم 15 انتهى ولا يجوز إعادة استخدامه؛ #16 رُفض قبل inference. لا يبدأ أي تشغيل جديد ولا تُعدّل قيمة `maxRuns` أو مرجع التفويض إلا بعد تفويض مالك جديد محدد برقم متوقع وعدّاد تشغيلات محدث. كما لا تُعدّل عتبات QA أو manifests ولا يُتجاوز المدقق.

## b-mini evidence finalization — 2026-12-03 (implementation on PR branch)

- Source remains immutable: run `47043375547` on main SHA `3192c8b9eed257c8b62709669655dc832f130921` completed with overall workflow conclusion `failure`; its shard merge, render, Audio/Video QA, and Frame Visual QA steps all succeeded. Its `publish_package` step emitted `PUBLISH_PACKAGE_FAIL code=P900`. The original run logs, artifacts, and `run-evidence.json` are not rewritten.
- Source artifact: `15689042617`, name `episode-complete-letter-b-mini-20261130-47043375547`, 287,162,328 bytes, ZIP SHA-256 `b2d0fcc47d5e82f608555576c19c5ec5620f7dc64620f3941747036b6f1d8ce9`.
- Measured output: 24 segments, 24 WAV + 24 MP3, 1,519 rendered frames, duration 63.291667 s. MP4 SHA-256 `0504fb8943676bd08ccd3bb076b9c6525ed43bcbb922ef31ff41a91bc32fa75a`. Source QA: Audio/Video PASS; Frame Visual PASS; A/V delta 0.000667 s; LUFS -19.90 before / -19.50 after; raw/mixed silence 0.259500 / 0.263771 s; raw/mixed peak 0.936522 / 0.697073; flash events/s 0; contrast 9.531.
- Corrective contract: `targetDurationSeconds` now records measured rendered video duration; `planningTargetDurationSeconds` retains the writer estimate 64.17158 s for planning and script-plan comparison only. Episode type is `mini` (30–120 s) or `full` (240–420 s). The measured audio/video difference is still limited to 0.15 s. No existing QA thresholds were relaxed.
- Revised b-mini request digest is `495418160d15b622c16502346a633e1a0fa99dd3117f345e43165298f1e9ef4c`. The previous digest `fc11a710a6d9af89fb4fb5e838da44ad0e7810fbe28b304d21064c1576c08189` is retained explicitly as a history alias; counters must include both digests. This is an accounting bridge, not a mutation of historical run records.
- History classification is now explicit: source shard/render failure `46860759664` remains a render failure. Run `47043375547` is recognized as a publish-package failure after both media QA PASS markers, not as a render failure. It remains a consumed request run and an attempted render; therefore the ordinary render workflow must not be re-run. The independent evidence-finalization workflow has its own `maxFinalizeRuns=2` budget.
- New `finalize_from_evidence` verifier downloads only artifact `15689042617`, verifies the source ZIP digest, all 24 WAV/24 MP3 fingerprints, all 1,519 frame fingerprints against both QA reports, the MP4/MP3 digests, measured durations, and QA PASS reports. It contains no SILMA, shard-generation, FFmpeg render, or video-encode step.
- Archive is a separate branch-triggered workflow. It retains original `run-evidence.json` unchanged and adds `finalization-evidence.json` independently. Release and `artifacts/letter-b-mini-20261130` are only created after evidence verification and a valid owner-review package. `approved_by_owner=false`; `externalUpload=false`.
- This section records the implementation on branch `fix/b-mini-finalize-from-evidence-20261203`; PR, CI, main merge, dry-run, finalizer run, release, and artifact-branch round-trip remain pending until each has direct evidence.

## b-mini evidence-only finalization — verified dry-run (2026-12-03)

- PR #56 `fix(ci): provision ffprobe for evidence verification` was squash-merged as `bd3d128580448a711433e4830817ce828a5053c2`. It installs `ffmpeg`/`ffprobe` in the evidence-only dry-run before verification and records only the exception class for fail-closed `F900` diagnostics. PR #57 was closed unmerged as a duplicate; it is not part of `main`.
- Post-merge `main` CI on exact SHA `bd3d128580448a711433e4830817ce828a5053c2`: Unit/Syntax run `47104057316` = success; Unified preflight run `47104057366` = success. All listed steps passed, including Method A checks, synthetic three-shard merge/render/Audio-Video-Frame QA, and the synthetic dry-run. The synthetic test made no SILMA inference.
- Evidence-finalization dry-run run `47104786959` (run #3, attempt 1) completed `success` on the same SHA. It validated the source run `47043375547`, artifact `15689042617`, ZIP SHA-256 `b2d0fcc47d5e82f608555576c19c5ec5620f7dc64620f3941747036b6f1d8ce9`, request digest `495418160d15b622c16502346a633e1a0fa99dd3117f345e43165298f1e9ef4c`, all 24 WAV + 24 MP3 fingerprints, all 1,519 frame fingerprints, both canonical frame/audio/video QA reports and measured media durations.
- The dry-run package inspection and launch-gate inspection both passed. No publish package was built, no archive request was created, no finalizer production workflow was run, and no Release or artifact branch was created. The proof artifact `15718245294` (`episode-finalize-dry-run-47104786959`) uploaded successfully: 646 bytes, ZIP SHA-256 `21b228830d88731d95ac57687d3644d58c07a0c15da35f3134d954c5c7dfa3b7`. The workflow's proof-record and upload steps are both success; local ZIP extraction was not independently completed because the container tool returned an internal error.
- No new SILMA inference or production rendering occurred in this phase. Owner approval remains false; external upload remains false. `studio/cost-ledger.json` still records `budgetLimit=0`, `recordedSpend=0`, `entries=[]`; GitHub-hosted compute and artifact storage remain plan-limited and are not assumed free.
- Repository visibility was re-read as `public`. No `letter-b-mini-20261130` Release or `artifacts/letter-b-mini-20261130` branch exists. **Stop boundary:** `.github/workflows/finalize-from-evidence.yml` automatically creates an archive-request branch after a successful finalization; `.github/workflows/archive-episode.yml` then creates a GitHub Release and artifact branch. Because these are publicly visible repository writes, no `finalize/**` branch was pushed and no archive/release workflow was triggered. Continue beyond dry-run only with explicit owner approval for that public archive action, or a separately approved workflow change that prevents automatic archive creation.
- Final state: technical contracts and evidence-only dry-run are green on main SHA `bd3d128...`; no owner-review package or new production MP4 was created by the finalizer. The existing measured source render remains immutable and is not re-rendered.


## قرار المالك: الأرشفة الخاصة أولاً وفصل النشر العام — 2026-12-03

- هذا القرار يحدّث حاجز الإيقاف الوارد في قسم dry-run السابق: **لا Release ولا فرع `artifacts/<episode-id>` عام من مسار الختم أو الأرشفة الافتراضي**، حتى لو نجح QA و`publish_package`. السجل السابق يبقى تاريخياً؛ السياسة الجديدة هي المعتمدة من هذا القسم فصاعداً.
- تصميم الأرشفة الافتراضية في PR الخاص بهذا القرار يبدأ بعد نجاح `Finalize b-mini from verified render evidence` عبر `workflow_run`. يتحقق أولاً من تشغيل المصدر وArtifact الثابت، ZIP digest، MP4/MP3، WAV/MP3 للمقاطع، كل بصمات الإطارات وتقارير QA والحزمة النهائية. لا يوجد استدلال أو رندر جديد.
- الوجهة الافتراضية `hosamhosaam5-ops/arnob-studio/episodes/letter-b-mini-20261130/`. يفحص Workflow صلاحية `GITHUB_TOKEN` ذاته على المستودع الخاص، لا صلاحية اتصال المطور. يرفض استبدال مسار موجود، ويعيد استخدام الموجود فقط إذا تطابقت `SHA256SUMS` بالكامل. عند عدم توافر القراءة/الكتابة أو فشل clone/push أو وجود تعارض/حد حجم Git، يعتمد Artifacts القائمة (المصدر + finalizer) مؤقتاً ويرفع ملف SHA256SUMS صغيراً؛ ثم يسجل أرقام التشغيلات وIDs وdigests و`expiresAt` في `studio/queue.json`.
- المسار العام منفصل في `.github/workflows/publish-episode.yml` على `publish/**` فقط. يقرأ `studio/approvals.json` من main مباشرة قبل الكتابة، ويشترط سجلاً وحيداً للحلقة به `approved_by_owner=true` و`approvedAt` صالح مع منطقة زمنية. لا يكتب أي Workflow أو Script ملف الموافقات. لا يوجد حالياً سجل b-mini في ملف الموافقات؛ لا تُنشأ الموافقة آلياً.
- الحالة المقصودة بعد نجاح الأرشفة هي `جاهزة للنشر – بانتظار المالك` مع `approvalState=awaiting-owner`، وليست موافقة نشر. لم تُحدّث حالة الحلقة نفسها إلى هذه الحالة في هذا الفرع قبل اكتمال الختم والأرشفة.
- مسار MP4 عند نجاح الأرشفة الخاصة هو `arnob-studio:episodes/letter-b-mini-20261130/episode.mp4`. عند fallback، مكان MP4 في Artifact المصدر `15689042617` تحت `qa/episode.mp4`؛ ويجب استخدام IDs/digests/expiry المسجلة في الطابور.
- هذه PR تغيّر السياسات والـWorkflows والاختبارات ودليل المالك فقط. قبل دمجها، يظل تنفيذ finalizer والأرشفة الخاصة **غير منفّذ**؛ لا Release أو فرع artifacts عام، ولا تعديل `studio/approvals.json`. CI ومخرجات التشغيل الفعلية ستُسجل لاحقاً بأرقامها بعد التحقق.


---

## b-mini seal closure and temporary archive record — 2026-12-04

- Re-read main before work: `e0bd681a29a03ec6f571fd107a30aef3a7b89fac`. The requested `docs/studio/PROGRESS.md` is the repository's progress file; there is no root-level `PROGRESS.md`.
- Evidence finalizer run `47166292045` completed `success` (attempt 1). Job `144467178970` completed all steps. It verified source run `47043375547`, source Artifact `15689042617`, ZIP SHA-256 `b2d0fcc47d5e82f608555576c19c5ec5620f7dc64620f3941747036b6f1d8ce9`, 24 WAV/24 MP3 segments, 1,519 frame fingerprints and source QA reports.
- Final media remains unchanged: MP4 SHA-256 `0504fb8943676bd08ccd3bb076b9c6525ed43bcbb922ef31ff41a91bc32fa75a`; MP3 SHA-256 `16d49686ddbbd2f10f8074f236301fd2a42cc365e7373145c8a7229dc001f514`; 63.291667 seconds, 1,519 frames, measured A/V delta 0.000000 seconds. No new inference or render was invoked.
- `publish_package` produced `ready-for-owner-review`; `approved_by_owner=false`, `external_upload=false`. Finalization Artifact `15757766509`, ZIP digest `6fbc05f26c5668debd9a8db85201780f0558ac0e40f03718f873f76aa3214d3a`, expires `2027-03-03T17:46:50Z`.
- Archive workflow run `47170133710` did not complete. Bundle checks passed, including matching MP4/MP3 hashes to finalization evidence. The workflow runner token returned `PRIVATE_ARCHIVE_FALLBACK code=TOKEN_READ_UNAVAILABLE` for `hosamhosaam5-ops/arnob-studio`. It uploaded fallback checksum Artifact `15758761427` (ZIP digest `282d4569721cc2858525d84e944f565200b51609039e3ff6d19e0ce6dc5d39f9`, expiry `2027-03-03T18:07:09Z`). Its subsequent queue-record step failed with `QUEUE_EPISODE_NOT_UNIQUE`; current main queue was re-read and contained exactly one `arabic-letters-02` row. The run-time mismatch cause is not established. This PR records the fallback artifacts directly in that row; the automatic archive run remains reported as failed.
- Source Artifact `15689042617` remains available through `2027-03-03T05:32:53Z`; exact MP4 location inside it is `qa/episode.mp4`, and audio is `qa/episode-audio-mix.mp3`. Finalization package Artifact `15757766509` contains the review metadata, Arabic subtitles, thumbnail and `finalization-evidence.json`, not the MP4. Checksum Artifact `15758761427` contains `SHA256SUMS`; its uncompressed file SHA-256 is `1e86c9271d3b2e144f72708301909435ba8f4f4fdce8bb6409dc7b5e79648f7b`.
- The queue row `arabic-letters-02` now records production episode `letter-b-mini-20261130`, status `جاهزة للنشر – بانتظار المالك`, `approvalState=awaiting-owner`, all three run IDs, artifact IDs, digests and expiries. No owner approval was written.
- No public Release or `artifacts/` branch was created. The finalizer cleanup already deleted `finalize/b-mini-request-01` and verified HTTP 404; a fresh branch search also returned no match.
- Install hardening in this change splits apt update, apt install and pip install into individual 8-minute steps for the evidence finalizer and its dry-run, and the unified preflight. apt uses `Acquire::Retries=3` plus 300-second HTTP/HTTPS timeouts; pip uses `--retries 5 --timeout 60`. Built-in `setup-python` pip caching is enabled for the finalizer and dry-run. Unified preflight does not add `actions/cache`: that action is not in the repository allowlist, and no source allowlist was changed. Validation commands and QA thresholds are unchanged.
- Private archive write is not claimed: only the Actions runner token was tested by the archive workflow, and it could not read the target. A separate linked GitHub connector identity reports admin permission, but that does not grant the workflow runner token access or establish that the full binary archive was written.

 
## رابط مراجعة الفيديو — b-mini (2026-12-04)

- **تنزيل الفيديو:** [Artifact المراجعة b-mini-review-video](https://github.com/hosamhosaam5-ops/arnob-factory/actions/runs/47214577633/artifacts/15777644804)
- تشغيل إعداد الحزمة: [47214577633](https://github.com/hosamhosaam5-ops/arnob-factory/actions/runs/47214577633). Artifact ID: `15777644804`، الحجم `4,598,926` بايت، وينتهي في `2027-02-01T22:10:50Z`.
- الحزمة تحتوي ملفين فقط: `episode.mp4` و`SHA256SUMS`. حجم MP4 هو `4,598,600` بايت.
- بصمة MP4 SHA-256: `0504fb8943676bd08ccd3bb076b9c6525ed43bcbb922ef31ff41a91bc32fa75a`.
- طريقة التحقق: فُحص digest للـArtifact المصدر `15689042617` ثم أُعيد حساب SHA-256 لـZIP المصدر قبل الاستخراج؛ استُخرج `qa/episode.mp4` وحده، وطوبقت بصمته أعلاه. رُفع MP4 مع `SHA256SUMS` فقط. ثم نُزّلت حزمة المراجعة الجديدة مستقلاً، وطوبق ZIP digest `0221b04ac33b8ca07f2df4d8791edee1166a3b066bb7827219f876b950be90ce`، واجتاز `sha256sum --check SHA256SUMS`.
- Workflow المؤقت `47214577633` اكتمل `success`؛ خطوة حذف فرع `tmp/review-video-20261204` والتحقق من عدم وجوده اجتازت. لا Release ولا فرع `artifacts/` عام ولا نشر، ولا inference أو render.
- **الأرشفة الخاصة لم تُنفّذ:** اتصال GitHub أكد أن `hosamhosaam5-ops/arnob-studio` خاص وأن صلاحية الاتصال `admin`. لكن موصل GitHub المتاح لا يوفّر رفع ملف ثنائي من مسار محلي أو مرجع ملف: `create_blob` يقبل `content: string` فقط، و`fetch` نصّي وليس تنزيل/رفعاً ثنائياً. لذلك لم يُنشأ Blob أو ملف في المستودع الخاص؛ لا يوجد رابط blob خاص. لم تُجر محاولة بديلة أو إعادة محاولة.
- تظل حالة `studio/queue.json` **جاهزة للنشر – بانتظار المالك** مع `approvalState=awaiting-owner`. تمت قراءة `studio/approvals.json` قبل هذا التوثيق وبقي `approved_by_owner=false`؛ لم يُعدّل هذا الملف.

---

## Owner-provided Letter B lesson — implementation and execution boundary (2026-12-04)

- Request/script: `letter-b-lesson-20261204`; PR #62 was merged via Squash as `08e58ac1a79da2fe678c0361eaf64e91c4cd1b6d`. The owner-provided `rawText` values remain verbatim across 20 segments; the script contains 99 words. Planning duration is `53.779483` seconds and is an estimate only, not a measured render duration.
- Soft word-count handling: only this episode is covered by the exact owner exception in `studio/script-exceptions.json`. `W002` applies to segment indexes `2,5,6,9,12,20` (6–7 words); the absolute eight-word limit remains hard. Other 3–5 scripts above five words still reject; nine words reject. The exception file is read-only to validators and workflows.
- Letter linkage data: six segment roles are assigned; examples are explicitly listed and must begin with ب. The validator requires at least 70% linked segments, rejects repeated blocks, and emits numeric indexes/codes only.
- Lexicon: eight owner-supplied vocalizations are recorded with source `owner-approved 2026-12-04`. Three other forms are cited to Wikidata lexical entries and the CC0 policy. Remaining unsupported tokens are marked `unverified` with no invented vocalization: `55` entries after reclassifying 11 legacy forms without a readable licensed source.
- Queue: a unique row for `letter-b-lesson-20261204` is added in `مخططة`; the old `arabic-letters-02` / `letter-b-mini-20261130` row is retained and marked `superseded`, with its prior run and artifact evidence preserved. No duplicate episode IDs remain in the proposed queue.
- Pipeline: request ID and segment count drive the workflow; the three-shard plan is balanced (`20 -> 7,7,6`). The legacy b-mini seed-fidelity CSV is scoped to b-mini only. Execute preflight requires the matching request digest's dry-run proof and enforces limits of 3 pre-inference failures, 4 runs, 1 new inference run, and 1 render failure. Audio/video QA thresholds were not changed.
- Execution boundary: the repository remains `public`. Per `studio/privacy-policy.json`, review Artifacts are allowed with a 14-day maximum retention; any signed-in GitHub user who obtains an exact Actions Artifact URL can download the file. Deletion/expiry revokes future URL access but cannot recall downloaded copies. The policy still prohibits public Releases and public `artifacts/` branches. No repository-visibility change or external publication is made.
- Execution attempt `47312380498` failed pre-inference at the authorized cap guard because `MAX_PRE_FAILURES` was not exported to the step environment. The preceding counters in that run were `pre=0/3`, `request runs=0/4`, `new inference=0/1`, `render failures=0/1`; no SILMA inference, shard generation or renderer ran. This is one pre-inference failure, not a QA failure. A one-line environment/output wiring fix is in PR review; retry remains within the original `3/4/1/1` limits. Seeds, silence, LUFS, measured duration and production QA values remain unavailable.
- `studio/approvals.json` remains unchanged (Git blob SHA `15302b984af819480a9b49b0af67813ab23b91b4`); `approved_by_owner=false` is preserved in the request. This implementation state is not a publish approval.
- CI: PR #62 final head `1ada8808b6a0324cc120dd0ff3dfcb79b92dcbb0` passed Unit/Syntax run `47310805114` and Unified run `47310805019`; post-merge `main` SHA `08e58ac1a79da2fe678c0361eaf64e91c4cd1b6d` passed Unit/Syntax run `47311461836` and Unified run `47311461848`. The same-SHA dry-run on `preflight/dry-run/letter-b-lesson-20261204` passed in run `47312146548` with the exact request digest. All these CI log checks returned zero Arabic codepoints.


## Privacy policy amendment — owner decision 2026-12-04

- studio/privacy-policy.json records reviewArtifactsOnPublicRepo=true, retentionDays=14, noPublicRelease=true and noPublicBranch=true.
- Repository visibility remains public. Any signed-in GitHub user with an exact Actions Artifact URL can download its contents, including temporary shard/media evidence and the curated review bundle. Deletion or expiry revokes future URL access; downloaded copies cannot be recalled.
- All execution Artifacts are capped at 14 days. The workflow validates this policy before inference and before media Artifact uploads. The current policy prohibits public Releases and artifacts/ branches; the separate public-write workflow also requires a current owner approval record and refuses while the corresponding noPublic flag remains true.
- studio/approvals.json is unchanged. No workflow or script writes approved_by_owner; owner approval remains a separate owner decision.
- No repository-visibility change, public Release, public artifacts/ branch or external publication is part of this decision.


## CI follow-up — exact historical unverified token scope

- The original PR checks exposed regression failures caused by 55 lexemes remaining unverified while legacy scripts already contained fixed vocalized forms. Seven of those lexemes have 30 exact legacy allowlist entries, each bound to a fixed episode ID, source script path and segment order; the raw and vocalized token pair must match exactly. The lexicon status remains unverified and no new vocalization is inferred. All other new unverified tokens must pass through unchanged.
- The owner-approval publication gate now consumes the success boolean of the live owner-record validation step; it does not write an approved_by_owner field or synthesize a record.


## Production preflight correction — 2026-12-04

- Run `47312380498` stopped in the pre-inference cap-validation step with shell error `MAX_PRE_FAILURES: unbound variable`. The history step had read `maxPreInferenceFailures=3` from the owner authorization but omitted it from its declared outputs and from the next step's environment.
- The corrective PR exports the already-authorized value and passes it explicitly; the numerical limit is unchanged. A regression test asserts both the output and environment binding.
- No inference or rendering occurred in failed run `47312380498`; its attempted counters before running were `0` pre-inference failures, `0` matching execution runs, `0` new inference runs and `0` render failures. This failed pre-inference attempt consumes one of the three authorized pre-inference failures and one of four request runs.


## Letter B lesson — duration calibration and shard-02 diagnosis (2026-12-04)

- Latest execution: run 47314717547 on main SHA ae98f266a8615c2766fe362db637c5605866cac5. Shards 01 and 03 passed with 13 chunks; shard-02 stopped at chunk-08. The failed job log contains zero Arabic code points.
- chunk-08 is 4 words / 16 normalized orthographic characters. Previous nominal interval 0.64–1.92 s, actual lower clamp 0.80 s; all 8 candidates exceeded 1.92 s.
- 53-sample character OLS RMSE 0.454404 s vs word OLS 0.532277 s; residual sigma 0.463228 s. Character normalization preserves harakat after NFC and strips tatweel only. Corrected chunk-08 interval 0.814891–3.426913 s.
- Seed 4245 is the first qualifying candidate: 2.301833 s; silence 0.142083 s; peak 0.54541016; RMS 0.06396221. ALIF 8/8, b-mini 24/24 and current Letter B 13/13 pass the candidate duration filter (45/45).
- Candidate files existed in run 47314717547, so no new inference was used. Chunks 09–14 remain missing; current resume requires all three shards and is scoped to the b-mini request. A complete render/review cannot be generated without inference for those missing chunks. No LUFS/AV/visual QA, review artifact, ready-to-publish state, or review link is claimed.
- Calibration code/tests tracked by PR #64; owner script, request authorization, manifests and all QA thresholds remain unchanged.


## General partial-shard resume — implementation under review (2026-12-05)

- PR #64 duration calibration was merged into main at `cbb0671c1614296db64fa3f33676caabfe46a32a` after Unit/Syntax and Unified passed.
- The failed Letter B source run is `47314717547`. Its artifacts contain complete shard-01 (7/7), complete shard-03 (6/6), and a failed shard-02 with no completed chunks plus the eight cached chunk-08 candidates. Seed 4245 files are present and their recorded SHA-256 values are preserved; no new chunk-08 inference is authorized or needed.
- A new PR implements request-agnostic partial resume: source artifact identity, references, model weights, selected IDs, media sizes and SHA-256 are verified; only the request-authorized missing IDs are scheduled for inference. Candidate seed 4245 is re-evaluated with the merged duration calibration and its current silence/peak/RMS checks; historical source trial records remain preserved except the selected candidate's recalibrated evidence.
- The one-time request authorization records maxRuns=6, maxPreInferenceFailures=3, and maxNewInferenceRuns=2. The source run is explicitly counted as one consumed inference run; only chunk-09 through chunk-14 may be generated by the next inference run.
- This section is implementation state only. CI, execution, episode render, LUFS and audio/video/flicker/contrast QA, review artifact and branch cleanup are not yet claimed.


## Permanent release verification and preserved Letter B source — 2026-12-05

- The original 7-day ALIF calibration and Run 8 Actions artifacts expired. Unified validation now uses the pre-existing owner-published Release `alif-episode-v1` as a permanent source contract. Required MP3, MP4, manifest, timeline, silence, audio-mix, audio-video, video, frame-hash and 535-frame archive assets are pinned by full SHA-256 and byte size; CI downloads and verifies the MP3s and frame archive, checks the SHA256SUMS entries, and re-runs MP3 silence, seed, PCM, frame-fingerprint, flicker and contrast checks.
- The original Release does not contain source WAVs. Chunk 03 is decoded from its pinned MP3 to PCM and measured with the existing duration, silence, peak and RMS gates; no silence removal, loudness normalization or limiter is applied. MP3 durations for chunks 04, 07 and 08 differ from visual timeline segment durations, so diagnostic voice-track reconstruction is deliberately not used. Audio QA is instead referenced from the pinned original Release report and independently rechecked at the MP3 level; no new composite mix is claimed.
- Permanent calibration sources are committed under `studio/calibration/`: Release asset contract, exact 53-sample duration JSON with SHA-256/source provenance, model weight fingerprints and 30-day external artifact retention contract. PCM reference file/PCM hashes are committed under `assets/references/pcm-fingerprints.json`.
- Added a permanent test rejecting references to the expired artifact IDs and requiring at least 30-day retention for reusable CI evidence. Unified preflight/pipeline and Audio Release verification artifacts are set to 30 days; episode-run reusable shards and preflight evidence are set to 30 days; the owner-review artifact remains 14 days.
- The three original Letter B source shards from run `47314717547` were downloaded and independently checked for archive, media, PCM, reference and model fingerprints, then preserved as private Actions artifact `b-lesson-shards-preserved` (artifact ID `15941970200`, 7,558,919 bytes, SHA-256 `51918dfe07ea0af51bf4a3b625255ed5041d83ba06345001dd65af68b96c90a8`, expires 2027-03-05 16:19:59Z). The source run remains unchanged; b-mini source run `46860759664` also remains the authorized source.
- PR #65 was Squash-merged at `14d61fa405c6049c379202998cf3f5f957bb2c1b` on 2026-12-05 17:02:34Z after Unit/Syntax, Unified and ALIF Release Audio verification passed on PR head `22c15527dbcf8e62a54a3776ceed91737837fe8e`. Main push checks also passed: Unit/Syntax run `47545491274` (354 tests) and Unified run `47545491293`.
- The temporary preservation branch `tmp/review-video-docs-20261204` was reused rather than creating a new branch. Its deletion has not been verified; the available GitHub connector currently exposes no branch-delete operation, and no permission was added to the preservation workflow to force cleanup.


## Main verification and execution boundary — 2026-12-06

- Fresh main head: `14d61fa405c6049c379202998cf3f5f957bb2c1b`. PR #65 is merged. Push Unit/Syntax run `47545491274` passed 354 tests; its Actions log contains zero Arabic code points. Push Unified run `47545491293` passed; its Actions log contains zero Arabic code points.
- Unified main proof: permanent ALIF Release verification passed with 8 MP3s and 535 pinned frames; the source b-mini run `46860759664` passed validation for all 3 shards / 24 chunks / 24 WAV / 24 MP3 files / 48 unique media paths and fingerprints; Method A positive and negative reference validators passed; synthetic 3-shard merge and render QA passed (9 chunks, 903 frames, 0 flash events/sec, contrast 9.531, safe-area PASS); the final dry run explicitly recorded `SILMA_INFERENCE=NOT_INVOKED` and `RENDERER=NOT_INVOKED`.
- Main Unified preflight artifact: `unified-episode-pr-preflight-`, artifact ID `15943382220`, 703,656 bytes, SHA-256 `832169e85875a84de616d341e17fcce3169cbcff2d59eb2c8fe1b96723e1db6d`, expires 2027-01-04 17:06:05Z. PR ALIF Release verification artifact: `alif-release-audio-verification-47545100141`, artifact ID `15943047582`, 2,624 bytes, SHA-256 `6f337c2cbceca5f7bc90c989d844d709cfa6ead9d324ecd934ba42135954680e`, expires 2027-01-04 16:59:44Z.
- The current Letter B request hash was recomputed from canonical JSON after removing only `run_authorization`: `27c5c4525e1dd859ba16155dfd54ed5dcc50cc10516605783f80d883a8aad9c8` (matches the authorization). Bounds remain maxRuns=6, maxPreInferenceFailures=3, maxNewInferenceRuns=2, maxRenderFailures=1, source run `47314717547` counted as inference, only chunks 09–14 authorized, chunk-08 seed 4245. Historical runs `47312380498` and `47314717547` are the two recorded request runs; the latter is the authorized inference source. The preserved checkpoint remains artifact `15941970200`, 7,558,919 bytes, SHA-256 `51918dfe07ea0af51bf4a3b625255ed5041d83ba06345001dd65af68b96c90a8`, expires 2027-03-05 16:19:59Z.
- Production inference was not started. The current production workflow `.github/workflows/run-episode.yml` triggers only on `push` to `run/**`; the repository currently has no `run/**` execution branch and the workflow has no `workflow_dispatch` trigger. Triggering it therefore requires creating a new public execution branch, which is explicitly disallowed by the current owner constraints. No alternate trigger is present in the connected GitHub actions.
- Consequently, chunks 09–14 were not generated; no 20-chunk merge, Director, production render, episode duration, LUFS, production Audio/Video QA, flicker/contrast QA, review artifact, or ready-to-publish status is claimed. Owner approval remains false; no external upload, release, schedule, or spend occurred.
- The preservation branch `tmp/review-video-docs-20261204` still exists. Repository `delete_branch_on_merge` is false. The available cleanup workflow is bulk-scoped to stale `tmp/**` and `run/**` branches and requires `contents: write`; it was not run because it could delete unrelated branches. The connected GitHub actions expose no direct branch-delete or workflow-dispatch operation, so deletion was not verified.


## Partial-resume recovery and completed-chunk inference accounting — 2026-12-07

- Fresh main head at start: `0f2a9f5b6e540164beda119594cc61c0563dc6c5`.
- Run `47574955143` restored the source shards and passed the restored-reference file size/SHA checks, but its partial-resume reference folder did not contain `reference-manifest.json`. The generator emitted `EPISODE_PILOT_FAILURE=RuntimeError: REFERENCE_MANIFEST_MISSING` and `COMPLETED_CHUNKS=0/6`; no new chunk was emitted. The shard log contained zero Arabic code points. The run cleanup job verified the temporary run branch was absent.
- The inference counter must not treat `INFERENCE_STARTED` alone as consumed inference. A run consumes an inference slot only when it proves at least one completed generator chunk. New runs emit `COMPLETED_CHUNKS=n/total`; historical output from run `47314717547` is recognized through its per-chunk checkpoint records. That source produced 13 accepted chunks across shard-01 and shard-03 and remains one consumed inference run.
- Method A recovery uses `prepare_silma_method_a.sh` against the restored committed WAV files and the pinned approval manifest. The script verifies file/PCM hashes and the speaker settings, writes the missing manifest, and does not invoke eSpeak or regenerate reference audio. PCM fingerprints remain unchanged.
- The request authorization window is scoped to this request only. `requestSha256` remains `27c5c4525e1dd859ba16155dfd54ed5dcc50cc10516605783f80d883a8aad9c8`; bounds are 8 pre-inference failures, 10 request runs, 3 new inference runs (counted only after a completed chunk), and 1 render failure. The authorization base SHA and designated source-run reference remain unchanged so the historical source remains discoverable.
- A deterministic local-media integration test exercises three two-chunk shards with one partial shard, the actual generator CLI through a local TTS stub, the real WAV/MP3 encoder, validator, partial-shard assembler, unique-path merge, Director, and a three-second render. The stub does not download or invoke SILMA weights or perform external publication.
- This section records the implementation and validation gates only. No production inference, production render, owner-review Artifact, or publication-ready status is claimed until the updated PR checks and a new same-main dry-run proof pass.


## PR #70 merge and post-merge dry-run gate — 2026-12-07

### Repair implementation and merge evidence

- Fresh main before the repair PR was 0f2a9f5b6e540164beda119594cc61c0563dc6c5. PR #70 (fix(studio): repair Method A partial resume and count completed inference) was reviewed at head a2a3d171be084bbf255bedd877a7afe69f4120d4 and Squash-merged successfully. GitHub returned merged=true; resulting main SHA: d9fa5afbcde255713a5266ce9af5480cb98dafb8.
- Partial restore now regenerates only the Method A reference-manifest.json from the already restored committed WAV references plus the pinned approval manifest. The recovery path validates file and PCM fingerprints; it does not invoke eSpeak or rewrite the accepted PCM. Regression tests verify both restored-WAV and committed-WAV fallback paths.
- Generator output now reports COMPLETED_CHUNKS=n/total per invocation. The history guard treats a run as consuming an inference slot only when at least one completed chunk is evidenced; INFERENCE_STARTED alone no longer consumes one. Historical checkpoint JSON is supported for source run 47314717547, whose verified fixture contains 13 completed chunks (chunks 01–07 and 15–20).
- The historical run 47574955143 is recorded as a pre-inference failure: REFERENCE_MANIFEST_MISSING, COMPLETED_CHUNKS=0/6; it produced no completed new chunk and does not increment the completed-inference count.
- The one-time authorization remains bound to this request: requestSha256=27c5c4525e1dd859ba16155dfd54ed5dcc50cc10516605783f80d883a8aad9c8; authorizationBaseSha=b837e05bae77c63fadbff436d636433c73dfbd3a; limits are maxPreInferenceFailures=8, maxRuns=10, maxNewInferenceRuns=3 (a run counts only if at least one chunk is produced), and maxRenderFailures=1. Only chunks 09–14 are authorized for new inference. The request's approved_by_owner remains false, spend remains zero, and external upload remains false.
- The new local deterministic integration smoke creates three two-chunk source shards, leaves one shard partial, restores its Method A manifest, runs the actual generator CLI through a local TTS stub for the missing test chunk, validates media, assembles the partial shard, merges unique media, runs Director and performs a three-second synthetic render. It does not call SILMA weights or production inference.

### CI and log privacy evidence

- Both required PR checks passed on the exact PR head a2a3d171be084bbf255bedd877a7afe69f4120d4: Unit/Syntax run https://github.com/hosamhosaam5-ops/arnob-factory/actions/runs/47710599280 and Unified preflight run https://github.com/hosamhosaam5-ops/arnob-factory/actions/runs/47710599165.
- Unit/Syntax job 146275115543 passed 366 tests, static Python checks, Bash/Node/YAML checks, and Actionlint v1.7.12 across 15 workflows. Unified job 146275114883 passed the permanent ALIF Release checks, the retained source-shard checks, Method A restore checks, the deterministic partial-resume integration and the synthetic dry run.
- Both downloaded latest job logs were scanned directly for U+0600–U+06FF: count = 0 in each. The inspected earlier failed PR-check job logs on this repair branch also contained zero Arabic code points. No contaminated test-run log was found, so no log deletion workflow was needed. Earlier failed test attempts were superseded by the passing checks on the final PR head.
- No validation install step hung; the cancellation/retry exception rule was not invoked.

### Post-merge execution boundary

- Fresh main after PR #70 merge was read as d9fa5afbcde255713a5266ce9af5480cb98dafb8. The existing dry-run branch was advanced to this exact SHA and its ref was checked. No workflow run was created by that ref update.
- The existing dry-run branch, preflight/dry-run/letter-b-lesson-20261204, was advanced to the exact main SHA d9fa5afbcde255713a5266ce9af5480cb98dafb8. Actions run 47900715781 was subsequently created on this existing branch with the same head SHA; its latest observed status is queued, with no job started and no dry-run success proof yet. A separate nested branch, preflight/dry-run/20261207/letter-b-lesson-20261204, was also created at the same SHA; no Actions run is associated with that nested branch.
- The current .github/workflows/episode-dry-run.yml listens only to push on preflight/dry-run/**; it has no workflow_dispatch trigger. The connected GitHub Actions interface available for this task exposes no workflow-dispatch operation. Creating or updating a Git ref through the repository API did not emit the required push run. Adding a commit would change GITHUB_SHA and fail the existing exact-main-SHA guard; changing the workflow trigger would be an unrequested behavior change. Neither workaround was applied.
- Therefore no successful same-main post-merge dry-run proof exists yet; run 47900715781 on the existing dry-run branch remains queued at the latest live read. No run/** execution branch was created, no production inference was started, and no new production chunk was generated. No production merge, Director, render, measured episode duration, LUFS, production Audio/Video or visual QA, review artifact, or publication-ready status is claimed. The owner-review state remains pending owner action; there was no automatic approval, external upload, Release, publication, spend, or schedule activation.
- The review bundle contract remains configured in .github/workflows/run-episode.yml: review-letter-b-lesson-20261204, 14-day retention, episode MP4, SHA256SUMS, and MP3 chunks 04, 09, 11 and 15. No artifact with that name has been created in this execution.
- The temporary nested dry-run branch remains present because the available GitHub connector does not expose a direct branch-delete action. No production run/** branch exists to clean up. The older preservation branch noted in the prior section was not modified.

### Current verified state

| Item | Verified | Not verified |
|---|---|---|
| PR #70 | Squash-merged at d9fa5afbcde255713a5266ce9af5480cb98dafb8 | — |
| Required PR CI | Unit/Syntax 366 tests and Unified preflight passed on exact PR head | Main push CI after merge |
| CI log privacy | 0 Arabic code points in both final PR job logs and the inspected earlier repair-branch logs | Every historical Actions log in the repository |
| Method A partial restore | Manifest rebuild and fingerprint-preserving recovery tests passed | Production shard restore during a new run |
| Inference accounting | Explicit completed-chunk marker and historical 13-chunk source fixture tested | New production inference |
| Authorization | Request hash and base SHA unchanged; limits 8 / 10 / 3 / 1; only 09–14 authorized | Any production use of this window |
| Dry run | Existing dry-run branch advanced to main SHA; run 47900715781 created at that SHA | Completion and passing dry-run proof; nested branch has no run |
| Production episode | No production inference or rendering started | New chunks, runtime, LUFS, QA, review artifact, readiness |

## GitHub Actions incident and queue diagnosis — 2026-12-07

- Fresh repository main was confirmed at d9fa5afbcde255713a5266ce9af5480cb98dafb8. The dry-run workflow metadata reports state=active. Its trigger is push on preflight/dry-run/**; the workflow has no workflow_dispatch trigger. Its declared token permissions are actions:read and contents:read.
- Actions run 47900984629 was created at 2026-12-07T19:31:41Z on the exact main SHA and ended with conclusion=startup_failure at 19:31:44Z. The run API body contains no failure message or annotation payload. The attempt jobs endpoint returned total_count=0 and jobs=[], and the attempt logs endpoint returned HTTP 404; therefore no job-level logs or annotations exist to inspect for this startup failure.
- GitHub Status API snapshot: status=major / Partial System Outage, last updated 2026-12-07T19:29:21.379Z. The unresolved incident 53t083fsgv4t reported a critical Actions disruption beginning at 19:29:21Z. The 19:42:18Z incident update said mitigations had been applied while recovery/backlog observation continued; Actions remained major_outage. This timing is consistent with run 47900984629 starting ten seconds after the incident began and failing shortly afterward.
- episode-dry-run.yml concurrency group includes github.repository and github.ref_name, with cancel-in-progress=false. This is branch-scoped; the two dry-run branches use distinct groups. The Unit/Syntax, Unified validation, and production workflow groups are also independently keyed by workflow/commit or branch. No repository-defined shared concurrency group was found that would reserve the queue for these runs.
- The current dry-run run 47900715781 is queued on preflight/dry-run/letter-b-lesson-20261204 at the exact main SHA. It was created at 19:28:44Z and still had 0 jobs at the 22:48:00+03:00 local read (about 19 minutes elapsed, below the 30-minute cancellation threshold). It was not cancelled or retried at that read.
- Main push workflow run listing for d9fa5afbcde255713a5266ce9af5480cb98dafb8 contained only runs 47900715781 and 47900984629; the combined commit status endpoint returned an empty statuses array. Thus letter-card-checks and unified-episode-validation have not yet passed as push checks on this post-merge main SHA.
- The Actions cache usage endpoint GET /repos/hosamhosaam5-ops/arnob-factory/actions/cache/usage was rejected by the connected GitHub read interface as an unsupported URL; account cache usage/quota and percentage consumed remain unverified. The public repository Artifacts inventory returned 254 records totaling 486,334,852 bytes (463.81 MiB) across the listed artifacts; this is repository artifact inventory, not the account storage quota. The four named b-mini draft artifacts total 291,839,983 bytes: 15689042617 (287,162,328 bytes), 15757766509 (75,762), 15758761427 (2,967), and 15777644804 (4,598,926). Another named b-mini artifact was found: 15595735952 (1,610,754 bytes, run 46860759664). Supporting artifacts from run 47043375547 also exist (shard-01/02/03, resume-check, run-evidence, and dry-run).
- No artifact deletion was made: the evidence points to a GitHub Actions service outage rather than storage exhaustion or an account limit. The protected b-lesson-shards-preserved artifact 15941970200 remains present (7,558,919 bytes; expires 2027-03-05T16:19:59Z). No attempt was made to delete source-run 47314717547 artifacts or Release alif-episode-v1.
- Repository workflow state and YAML were readable; the dry-run workflow is active and its local permissions are read-only as intended. The repository-level Actions policy, account-level concurrent-job ceiling, and cache usage could not be independently read through the available endpoint surface, so no conclusion about those account/org controls is asserted.
- Production remains blocked by missing same-main push checks and dry-run success. No production branch, inference for chunks 09–14, render, measured media QA, review artifact, or owner-ready status has been created. No spending, external upload, release, or publication occurred.

## Actions service recovery check and stale-run cancellation blocker — 2026-12-08

- GitHub Status was freshly read from the public Status API: updated_at=2026-12-08T06:15:00.099Z, indicator=none, description=All Systems Operational. The status page lists Actions as Operational, shows no incidents for Dec 8, and marks the Dec 7 "Disruption with GitHub Actions" incident Resolved. Its timeline records mitigation at 19:56 UTC, return to normal at 19:58 UTC, and resolution at 20:09 UTC on Dec 7.
- The new PR Actions executions confirm runner availability: on PR head 03a3db9faaade47a4d91d74b761329120860526b, Unit/Syntax run 47904283071 and Unified run 47904283062 both completed successfully with jobs. On the latest PR head 58c31f8a41bca01ab201be9b27f789a65426f844, Unit/Syntax run 47904683467 completed successfully (job 146926116652; 366 tests), while Unified run 47904683246 failed because job 146926115109 hit the existing 8-minute timeout in "Install validation OS dependencies". The log says exactly: "The action 'Install validation OS dependencies' has timed out after 8 minutes." This is an install timeout, not a logical episode QA failure. The inspected job logs contained 0 Arabic U+0600–U+06FF characters.
- A temporary recovery workflow was created on a verified branch based on main SHA d9fa5afbcde255713a5266ce9af5480cb98dafb8. It ran as Actions run 48004628387 and received Actions:write and Contents:write token permissions. The script POSTed /repos/hosamhosaam5-ops/arnob-factory/actions/runs/47900715781/cancel; GitHub returned HTTP 409. The workflow then polled the old run 24 times; its status remained queued for every poll, so the script stopped before issuing the PR Unified rerun. No rerun of run 47904683246 was requested.
- The temporary workflow branch cleanup succeeded: DELETE returned HTTP 204 and a subsequent GET of the branch ref returned HTTP 404. The temporary workflow is therefore removed with its branch. Its run 48004628387 ended failure because the cancellation did not transition the stale run out of queued status; this was not an Actions startup failure.
- The original dry-run run 47900715781 remains queued with 0 jobs, created 2026-12-07T19:28:44Z on branch preflight/dry-run/letter-b-lesson-20261204 at SHA d9fa5afbcde255713a5266ce9af5480cb98dafb8. At the latest check it had not updated since creation. The separate earlier run 47900984629 remains startup_failure with 0 jobs.
- The service status and recent PR jobs indicate that GitHub Actions recovered generally. However, the request's explicit stop condition still applies to the old no-job run: it remains queued and the required cancel endpoint returned HTTP 409. No additional cancel workaround, retry workflow, main push test, PR merge, dry-run replacement, or production run was initiated after that failed cancellation attempt.
- PR #71 remains open and unmerged. Its latest head is 58c31f8a41bca01ab201be9b27f789a65426f844. Unit/Syntax passed; Unified failed at the 8-minute OS dependency install timeout. No PR rerun was attempted because the single temporary recovery workflow stopped at the failed cancellation gate.
- Main remains d9fa5afbcde255713a5266ce9af5480cb98dafb8 and has no successful post-merge push runs for letter-card-checks.yml or unified-episode-validation.yml on that exact SHA. No production branch or new chunks 09–14 were created; no production render, duration/LUFS or QA numbers, review artifact, branch cleanup, or owner-ready status is claimed. Existing source artifacts and Release alif-episode-v1 were left unchanged. No spending, publishing, external upload, or schedule activation occurred.

## Letter B production run 48010589225 — render metadata blocker — 2026-12-08

- The production run was launched from the verified main SHA `04d8e791607d677f6a86f7e21f8bf268bfb89d2d`. Preflight, authorization, both same-main push checks, the exact-name dry-run gate, source-resume verification, and pinned model fingerprints passed. The request identity remained `27c5c4525e1dd859ba16155dfd54ed5dcc50cc10516605783f80d883a8aad9c8`; no request or authorization field was changed.
- Run `48010589225` restored the 13 source chunks from run `47314717547`, retained chunk-08 candidate seed 4245, and generated only the six allowlisted IDs 09–14 in shard-02. The resume report showed 14 preserved chunks, six missing IDs, all existing media/reference fingerprints verified, and `reasonCodes=[]`.
- Accepted new chunks and measured seed QA:
  - chunk-09: seed 4252; duration 2.647417s; longest internal silence 0.230000s; peak 0.50335693; RMS 0.08141040. Seed 4251 was rejected only for 0.473125s internal silence (duration, peak and RMS passed).
  - chunk-10: seed 4252; duration 2.282042s; longest internal silence 0.371500s; peak 0.50073242; RMS 0.05909746.
  - chunk-11: seed 4256; duration 2.244458s; longest internal silence 0.366042s; peak 0.61846924; RMS 0.07284145. Seeds 4253, 4254 and 4255 were rejected only for internal silence of 0.679000s, 1.120875s and 0.645458s respectively; their duration, peak and RMS checks passed.
  - chunk-12: seed 4254; duration 2.903458s; longest internal silence 0.275000s; peak 0.83264160; RMS 0.08268812.
  - chunk-13: seed 4255; duration 2.317458s; longest internal silence 0.315875s; peak 0.81201172; RMS 0.09121332.
  - chunk-14: seed 4256; duration 2.393625s; longest internal silence 0.055375s; peak 0.70254517; RMS 0.11022982.
- Chunk-08 seed 4245 remained unchanged and passed resume validation: duration 2.301833s, longest internal silence 0.142083s, peak 0.54541016, RMS 0.06396221. No other source chunk was regenerated. Generator output recorded `COMPLETED_CHUNKS=6/6`; shard-02 assembly passed with one preserved and six generated chunks. Shard-01 and shard-03 both passed restore-only without inference. All three shard logs were scanned; Arabic code point count was zero.
- Final shard merge passed: 20 segments, three shards, 20 WAV and 20 MP3, 40/40 SHA-256 checks and 40/40 size checks. The accumulated measured inference wall-time subtotal in the merged manifest was 818.797979s; timing for source chunk-08 was not recorded, so full-episode inference timing remained partial. The sum of source speech durations across the 20 chunks was 46.959290s; this is not a rendered episode duration.
- Director passed with 20 shots in four scenes, 16:9, 1280x720, contrast 9.531 and flash limit 3. No rendered frames were produced.
- Render then failed with `KeyError: 'speakerArabic'` at `scripts/render_character_episode.py:679`. Inspection of the merged manifest confirmed that 19/20 completed chunk records had this display label; the resumed chunk-08 record from the older candidate artifact had `speakerId=hazelnut` but no `speakerArabic`. The renderer reads this field directly. This is a metadata-hydration defect in the shard merge path, not a measured audio/video QA failure.
- This PR adds an integrity-preserving repair in `scripts/studio/merge_silma_shards.py`: display-only `speakerArabic` is hydrated from the approved full-script adapter manifest when absent; an inconsistent speaker ID, missing canonical label, or conflicting existing label is rejected. WAV/MP3 bytes, fingerprints, PCM, inference, request identity, QA thresholds and authorization guards are not changed. New regression tests cover successful metadata restoration and rejection of mismatched metadata.
- The first production render attempt has been consumed. The current request-history guard rejects another execution with the same resume source after a render attempt (`RESUME_EXECUTION_ALREADY_ATTEMPTED`); no second production run was started and no guard or authorization was weakened.
- Finalize job skipped Audio/Video QA, LUFS measurement for the episode mix, flicker/contrast frame QA, safe-area frame QA, and owner-review bundle creation. No final `episode.mp4`, `SHA256SUMS`, or `review-letter-b-lesson-20261204` artifact exists. The complete intermediate evidence archive is artifact `16145803908` (6,470,032 bytes; SHA-256 `b692e1db986a5a0d11bd03b8305b392a75ca93c88ec77bc6f68f004561498acb`; expires 2027-01-07T07:38:08Z): https://github.com/hosamhosaam5-ops/arnob-factory/actions/runs/48010589225/artifacts/16145803908. It is diagnostic evidence, not a final review package or rendered episode.
- The execution branch cleanup job completed successfully and verified HTTP 404. The run evidence records `renderCompleted=false`, `publicationStatus=not-ready`, `ownerApproval=false`, `externalUpload=false`, and `spendUsd=0`. No publish-ready status is claimed.


## Evidence-based Letter B render repair — implementation under CI review (2026-12-08)

- Freshly read main at `d8fb29f5174e328efb580b659241640aa986a2db`, `PROGRESS.md`, Actions runs, and source artifact metadata before changes.
- Source run `48010589225` artifact `16145803908` was downloaded and its ZIP SHA-256 independently verified as `b692e1db986a5a0d11bd03b8305b392a75ca93c88ec77bc6f68f004561498acb`; its recorded size is 6,470,032 bytes and expiry is 2027-01-07T07:38:08Z.
- The artifact contains 20 completed chunk records, 20 WAV files and 20 MP3 files. The merged manifest has 19 display labels; chunk-08 has no `speakerArabic`. Its embedded approved source manifest contains a matching chunk-08 entry with the same speaker identity and a non-empty canonical label. The original archive and its media files remain unchanged.
- The repair adds an in-memory renderer preflight: before audio timeline preparation, it verifies each available canonical speaker identity/label against the embedded approved source manifest, hydrates missing display-only labels, and rejects a missing canonical label or any conflict. No label is written back into the source artifact or its manifest.
- A new evidence validator binds the request identity to `27c5c4525e1dd859ba16155dfd54ed5dcc50cc10516605783f80d883a8aad9c8`, verifies artifact identity/size/digest and all 40 WAV/MP3 file hashes and sizes, checks all 20 source labels, and rejects any request to invoke new inference.
- The owner-authorized window is limited to `maxRenderFailures=2` and `maxFinalizeRuns=3`. `maxNewInferenceRuns=3`, `maxRuns=10`, `maxPreInferenceFailures=8`, `authorizationBaseSha`, the request digest, model fingerprints, source audio bytes and all quality thresholds remain unchanged. The workflow runs no model/TTS inference; the existing inference counter is read and guarded before render.
- Added a synthetic 20-segment evidence fixture and a renderer integration stub. The stub is reached only after renderer input loading has restored chunk-08's missing display label in memory; the test also verifies that the on-disk source manifest remains untouched. Separate tests cover absent canonical labels, speaker identity conflict, ZIP digest mismatch, inference rejection, render-failure budget and finalize-run budget.
- The existing dry-run-finalize-from-evidence and finalize-from-evidence workflows are extended with a separate Letter B evidence-only path. The dry-run must run from a branch whose parent is the live main SHA. The Letter B finalize job likewise verifies its main parent, live Actions request history, finalize-run budget, source artifact metadata and SHA before Director/render/QA. The owner review artifact contract remains MP4 + SHA256SUMS + MP3 chunks 04, 09, 11 and 15 with 14-day retention. No automatic approval or external publish is permitted.
- At this implementation checkpoint, no replacement render or final media QA has run. Episode duration, LUFS, raw/mixed silence, peak, audio/video sync, flicker, contrast, text-safe-area QA, final MP4 digest and review artifact URL/size/expiry are not yet measured or claimed.
