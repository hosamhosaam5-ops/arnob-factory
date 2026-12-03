# دليل المالك — ARNOB STUDIO

## دور الوكيل
ينفذ الوكيل التحضير والإنتاج والفحص والأرشفة الداخلية. لا ينشر الفيديو ولا يربطه بخدمات خارجية ولا يوافق على النشر بدلاً عن المالك.

## طلب الحلقة
يُسجل الطلب في `episode-requests/` ويحتوي معرّف الحلقة والسلسلة والفئة العمرية والصيغة والمدة ومسار النص وسقف التشغيلات والتكلفة صفر. يبقى `approved_by_owner=false`. أما `run_authorization` فيوثق إذن التشغيل المحدد ورقم PR الذي يسجل هذا الإذن. موافقة التشغيل ليست موافقة نشر.

## مراجعة النتيجة
بعد اكتمال الإنتاج، راجع الفيديو النهائي والصوت والترجمة العربية، وأطول صمت داخلي لكل مقطع والبذرة المختارة والذروة، وLUFS قبل/بعد وفرق مدة الصوت/الصورة وزمن كل shard وزمن الرندر، وتقارير Audio QA وVideo QA وفحص الوميض والتباين، وبصمات MP4 وMP3 والإطارات، وتقرير WER الاستشاري، وحزمة النشر.

الحالة `ready-for-owner-review` تعني أن الحزمة أُعدت للفحص. لا تعني أنها نُشرت أو أن المالك وافق عليها. يبقى الإقرار والنشر بيد المالك.

## صفحات YouTube الرسمية
تتضمن الحزمة روابط صفحات الجمهور الموجّه للأطفال، وإفصاح المحتوى الاصطناعي، ومعلومات كيفية صنع المحتوى، مع تاريخ القراءة. يراجع المالك الاختيار النهائي في YouTube Studio بنفسه.

## توصية تحريرية استشارية
في عينة SILMA 3.7، اجتازت 12 مقطعاً اختبارات البذرة من أول اختيار، وأعلى صمت داخلي مقاس كان 0.125167 ثانية. حجم العينة صغير ولا يبرر تعميم النتيجة أو تغيير أي عتبة.

التوصية للكاتب: جمل أقصر، فكرة واحدة في كل جملة، علامات ترقيم أقل، وتجنّب تكرار العبارة. هذه توصية تحريرية وليست شرط QA جديداً.


## تفويض التشغيل رقم 15 — ب-mini فقط

- هذا تفويض تشغيل إنتاجي واحد فقط للحلقة `letter-b-mini-20261130`، وشرطه أن يكون GitHub Actions `run_number=15` و`run_attempt=1` وعدد محاولات التنفيذ السابقة 3.
- سقف الطلب 15 استثناء لمرة واحدة، مربوط بمعرّف التفويض ومرجع الفشل السابق `46733165509`. لا ينتقل هذا السقف إلى طلب أو حلقة أخرى، ويُرفض تلقائياً إذا تغير عداد التنفيذ أو رقم التشغيل المتوقع.
- تُفحص Artifacts السابقة كحزمة واحدة: تنزيل الشظايا الثلاث، مطابقة WAV/MP3 SHA-256 مع CSV وManifest، ثم تمرير manifests الأصلية دون تعديل إلى المدقق الحالي. رفض أي شظية يلغي إعادة الاستخدام كلها ويؤدي إلى إعادة التوليد الكامل بالبذور نفسها؛ لا تُعدل manifest ولا تُتخطى بوابة التحقق.
- لا يبدأ التشغيل الإنتاجي قبل نجاح تكامل references وfinalize الاصطناعي في Unified preflight، ونجاح CI على main، ونجاح dry-run لبصمة الطلب ذاتها على SHA ذاته.
- بعد QA كامل فقط تُنشأ Release وحزمة المراجعة وحالة `ready-for-owner-review`. تبقى `approved_by_owner=false` ولا يحدث نشر خارجي أو موافقة آلية.

---

## نتيجة تفويض التشغيل رقم 15

تم دمج PR #42 ونجح CI على main، كما نجح dry-run proof للـb-mini على SHA `b7d4c50b...` دون inference. لكن محاولة GitHub Actions رقم 15 بدأت على commit قديم بسبب إنشاء الفرع أولاً عند parent SHA؛ فرفضها preflight بالرمز `MAIN_SHA_REJECT` قبل أي توليد. تحديث الفرع بعد ذلك أطلق run رقم 16 خارج التفويض، وكان في مرحلة preflight setup عند آخر قراءة. فرع التشغيل حُذف وتحقق `HTTP 404`.

لم يُنشأ MP4 أو Release أو package جاهز للمراجعة، ولم يحدث نشر أو موافقة آلية. إذن التشغيل رقم 15 مستهلك ولا يمكن استرجاعه. لا تعاد المحاولة إلا بتفويض جديد يحدد run number وattempt والعداد الصحيحين.

**تحذير مدة لم يُحسم:** محاكاة trim للصوت القديم تشير إلى مدة نهائية متوقعة نحو 63.292s مقابل هدف 64.17158s، أي فرق يقارب 0.88s؛ لم يُنتج MP4 جديد للتحقق. لا تُغيّر سماحية الحزمة ±0.15s أو trim أو الفواصل قبل مراجعة المالك واعتماد أي اختلاف عن المعايير الحالية.

**إجراء التشغيل مستقبلاً:** أنشئ فرع `run/...` مباشرةً عند SHA الحالي لـmain بعملية واحدة. لا تنشئه عند parent SHA ثم تحدث المرجع؛ كل عملية push قد تستهلك رقماً مستقلاً.

## Finalize a previously rendered episode without rerendering

For b-mini, the approved evidence source is run `47043375547`, Artifact `15689042617`, ZIP SHA-256 `b2d0fcc47d5e82f608555576c19c5ec5620f7dc64620f3941747036b6f1d8ce9`. The finalizer must reject a different run, artifact, digest, request provenance, media fingerprint, or QA report.

The authoritative duration is the measured duration of the rendered MP4. For b-mini this is 63.291667 seconds. The writer's 64.17158-second value is retained only as `planningTargetDurationSeconds`. Mini episodes must be 30–120 seconds; full episodes must be 240–420 seconds. The measured audio and video durations must remain within 0.15 seconds of one another.

The evidence-only path may verify an existing artifact and create a local `ready-for-owner-review` package. It must not run SILMA, download model weights, regenerate shards, render frames, encode video, or upload to a publishing platform. The archive path may then create the requested GitHub Release and artifact branch after all evidence checks pass.

A successful finalizer does **not** approve the episode. The package must retain `approved_by_owner=false`, `externalUpload=false`, `ownerReviewStatus=awaiting-owner`, and owner-controlled audience / AI-disclosure review fields. The owner still reviews the video, metadata, Made for Kids classification, AI disclosure, and the Release assets before any separate publishing action.

The original source workflow remains recorded as `failure` because package creation failed after QA passed. Keep its `run-evidence.json` untouched; store finalization outcome in the separate `finalization-evidence.json`. Count that historical run as a publish failure after QA, not as a render failure. The evidence-finalization workflow has its own maximum of two runs and does not change the original request's inference or render counters.
