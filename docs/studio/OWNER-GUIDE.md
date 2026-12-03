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

## b-mini evidence finalization (2026-12-03)

The b-mini source run is `47043375547`. It rendered a 63.291667-second MP4 and passed Audio/Video and Frame Visual QA, but its local package step failed with `P900`. The failure was a packaging-policy mismatch, not a QA failure. The measured source media are immutable: MP4 SHA-256 `0504fb8943676bd08ccd3bb076b9c6525ed43bcbb922ef31ff41a91bc32fa75a`; MP3 SHA-256 `16d49686ddbbd2f10f8074f236301fd2a42cc365e7373145c8a7229dc001f514`. Their durations are 63.291667s and 63.336000s respectively (0.044333s difference, under the unchanged 0.15s limit).

The new evidence-only finalization workflow has two modes. `dry_run` verifies the ZIP hash, source run, media and frame fingerprints, and QA reports without creating a publish package or consuming a finalize counter. `execute` reuses the same existing files, creates the owner-review package, runs the launch gate, and sends an archive-only request. It must never call a renderer or SILMA inference job. The separate finalize cap is two execute attempts; it does not increase the render or inference budget.

The original run record must remain a failure with the factual explanation “render and QA passed; package creation failed.” The original run-evidence field `frameVisualQaPassed=null` is preserved; the separate Frame Visual QA report records pass (1,519 frames, flash events 0/s, contrast ratio 9.531). A supplemental seal report may point to that report but must not mutate it.

The Release and `artifacts/letter-b-mini-20261130` branch are owner-review assets only. Verify both archive roundtrips. Keep `approved_by_owner=false`, `publishAuthorized=false`, `externalUpload=false`, and zero spend. No external publishing is allowed by this guide.
