# دليل المالك — ARNOB STUDIO

## دور الوكيل
ينفذ الوكيل التحضير والإنتاج والفحص والأرشفة الداخلية. لا ينشر الفيديو ولا يربطه بخدمات خارجية ولا يوافق على النشر بدلاً عن المالك.

## طلب الحلقة
يُسجل الطلب في `episode-requests/` ويحتوي معرّف الحلقة والسلسلة والفئة العمرية والصيغة والمدة ومسار النص وسقف التشغيلات والتكلفة صفر. يبقى `approved_by_owner=false`. أما `run_authorization` فيوثق إذن التشغيل المحدد ورقم PR الذي يسجل هذا الإذن. موافقة التشغيل ليست موافقة نشر.

النص الذي يقدمه المالك ويعتمده حرفياً لا يُعاد تحريره. حد الخمسة ألفاظ لفئة 3–5 إرشادي، ولا يسمح بتجاوزه إلا سجل محدد في `studio/script-exceptions.json`؛ الحد المطلق 8 ألفاظ للمقطع. يصدر `W002` لمواضع 6–8 ألفاظ. الكلمات التي لا يتوفر لها مصدر نطق مرخّص تُعلّم `unverified` ولا يُخترع لها تشكيل.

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
- بعد QA كامل تُنشأ حزمة مراجعة داخلية فقط وتظل موافقة المالك `false`. لا تُنشأ Release أو branch عام من مسار الأرشفة. النشر العام منفصل ولا يبدأ إلا بعد سجل موافقة مالك صريح ومؤرخ في `studio/approvals.json`.

---

## نتيجة تفويض التشغيل رقم 15

تم دمج PR #42 ونجح CI على main، كما نجح dry-run proof للـb-mini على SHA `b7d4c50b...` دون inference. لكن محاولة GitHub Actions رقم 15 بدأت على commit قديم بسبب إنشاء الفرع أولاً عند parent SHA؛ فرفضها preflight بالرمز `MAIN_SHA_REJECT` قبل أي توليد. تحديث الفرع بعد ذلك أطلق run رقم 16 خارج التفويض، وكان في مرحلة preflight setup عند آخر قراءة. فرع التشغيل حُذف وتحقق `HTTP 404`.

لم يُنشأ MP4 أو Release أو package جاهز للمراجعة، ولم يحدث نشر أو موافقة آلية. إذن التشغيل رقم 15 مستهلك ولا يمكن استرجاعه. لا تعاد المحاولة إلا بتفويض جديد يحدد run number وattempt والعداد الصحيحين.

**تحذير مدة لم يُحسم:** محاكاة trim للصوت القديم تشير إلى مدة نهائية متوقعة نحو 63.292s مقابل هدف 64.17158s، أي فرق يقارب 0.88s؛ لم يُنتج MP4 جديد للتحقق. لا تُغيّر سماحية الحزمة ±0.15s أو trim أو الفواصل قبل مراجعة المالك واعتماد أي اختلاف عن المعايير الحالية.

**إجراء التشغيل مستقبلاً:** أنشئ فرع `run/...` مباشرةً عند SHA الحالي لـmain بعملية واحدة. لا تنشئه عند parent SHA ثم تحدث المرجع؛ كل عملية push قد تستهلك رقماً مستقلاً.

## Finalize a previously rendered episode without rerendering

For b-mini, the approved evidence source is run `47043375547`, Artifact `15689042617`, ZIP SHA-256 `b2d0fcc47d5e82f608555576c19c5ec5620f7dc64620f3941747036b6f1d8ce9`. The finalizer must reject a different run, artifact, digest, request provenance, media fingerprint, or QA report.

The authoritative duration is the measured duration of the rendered MP4. For b-mini this is 63.291667 seconds. The writer's 64.17158-second value is retained only as `planningTargetDurationSeconds`. Mini episodes must be 30–120 seconds; full episodes must be 240–420 seconds. The measured audio and video durations must remain within 0.15 seconds of one another.

The evidence-only path verifies an existing artifact and creates the internal `ready-for-owner-review` package. It must not run SILMA, download model weights, regenerate shards, render frames, encode video, or upload to a publishing platform.

## مشاهدة الحلقة واعتمادها

بعد نجاح الختم والأرشفة، اقرأ `studio/queue.json` للحلقة `arabic-letters-02` ومعرّف الإنتاج `letter-b-mini-20261130`.

- عند نجاح الأرشفة الخاصة، افتح المستودع الخاص `hosamhosaam5-ops/arnob-studio` ثم المسار الدقيق `episodes/letter-b-mini-20261130/episode.mp4`. الصوت النهائي في `episodes/letter-b-mini-20261130/episode-audio-mix.mp3`، والتقارير في مجلد `qa/`، وتقرير الرندر في `render-report.json`، وحزمة المراجعة والترجمة والصورة المصغرة في `publish/`، والبصمات في `SHA256SUMS`.
- إذا كانت قيمة `archive.mode` هي `temporary-actions-artifacts`، استخدم معرّفات التشغيلات والـArtifacts وحقول `expiresAt` المسجلة في `studio/queue.json`. ملف الفيديو موجود داخل Artifact المصدر تحت `qa/episode.mp4`، والصوت تحت `qa/episode-audio-mix.mp3`. حزمة النشر والترجمة والصورة المصغرة في Artifact الـfinalizer تحت `publish/`، وملف SHA256SUMS في Artifact manifest. هذه نسخة مؤقتة وتنتهي عند التاريخ المسجل.
- تحقق من بصمة MP4 المسجلة في الطابور قبل الاعتماد. بصمة النسخة الحالية المتوقعة هي `0504fb8943676bd08ccd3bb076b9c6525ed43bcbb922ef31ff41a91bc32fa75a`.

الحالة `جاهزة للنشر – بانتظار المالك` تعني أن الفحوص والحزمة والأرشيف موثقة، ولا تعني أن المالك وافق أو أن الحلقة نُشرت. راجع الفيديو والصوت والترجمة وتقارير QA وبيانات الجمهور وإفصاح المحتوى الاصطناعي.

## تسجيل موافقة المالك والنشر العام

ملف `studio/approvals.json` خاص بالمالك. لا يكتبه أي Workflow أو Script. عند اتخاذ قرار الموافقة، يعدّل المالك السجل الخاص بمعرّف الحلقة بنفسه عبر مسار المراجعة المعتمد، ويضع `approved_by_owner=true` ووقتاً صريحاً في `approvedAt` بصيغة ISO-8601 مع المنطقة الزمنية. لا يكفي حقل الموافقة وحده أو تاريخ بلا منطقة زمنية.

بعد دمج سجل الموافقة، يمكن للمالك تشغيل المسار العام المنفصل بفرع `publish/<episode-id>` يحتوي ملف `publish-request.json` بالمحتوى:
```json
{"episodeId":"letter-b-mini-20261130"}
```
يتحقق Workflow من سجل المالك الحالي مباشرة قبل أي كتابة عامة، ثم فقط يمكنه إنشاء GitHub Release وفرع `artifacts/<episode-id>`. لا يقوم هذا المسار بالنشر إلى YouTube؛ قرار النشر الفعلي يبقى يدوياً لدى المالك.

لا تنشئ فرع `publish/**` ولا تعدّل سجل الموافقة لمجرد أن الحزمة جاهزة للمراجعة.

The original source workflow remains recorded as `failure` because package creation failed after QA passed. Keep its `run-evidence.json` untouched; store finalization outcome in the separate `finalization-evidence.json`. Count that historical run as a publish failure after QA, not as a render failure. The evidence-finalization workflow has its own maximum of two runs and does not change the original request's inference or render counters.


## b-mini — current review location and state (2026-12-04)

الحالة المسجلة في `studio/queue.json` هي **جاهزة للنشر – بانتظار المالك**. هذه حالة جاهزية للمراجعة فقط؛ `approved_by_owner=false` ولم يحدث نشر أو رفع خارجي.

- **مشاهدة MP4:** افتح تشغيل Actions رقم [47043375547](https://github.com/hosamhosaam5-ops/arnob-factory/actions/runs/47043375547)، ثم Artifact رقم `15689042617` باسم `episode-complete-letter-b-mini-20261130-47043375547`، ثم الملف `qa/episode.mp4`.
- الصوت النهائي في Artifact المصدر نفسه: `qa/episode-audio-mix.mp3`.
- بصمة MP4 المتوقعة: `0504fb8943676bd08ccd3bb076b9c6525ed43bcbb922ef31ff41a91bc32fa75a`. بصمة MP3: `16d49686ddbbd2f10f8074f236301fd2a42cc365e7373145c8a7229dc001f514`.
- Artifact الختم `15757766509` من التشغيل `47166292045` يحتوي `publish/publish-package.json` و`publish/subtitles-ar.srt` و`publish/thumbnail.jpg` و`finalization-evidence.json`، ولا يحتوي MP4.
- Artifact بصمات الأرشيف `15758761427` من التشغيل `47170133710` يحتوي `SHA256SUMS`. تنتهي صلاحية Artifact المصدر في `2027-03-03T05:32:53Z`، وArtifact الختم في `2027-03-03T17:46:50Z`، وArtifact البصمات في `2027-03-03T18:07:09Z`.
- تعذر الأرشيف الخاص لأن رمز Actions لم يستطع قراءة `hosamhosaam5-ops/arnob-studio`؛ لذلك الأرشيف الحالي مؤقت عبر Artifacts وليس مساراً خاصاً دائماً. فشل تشغيل الأرشفة أيضاً أثناء تحديث الطابور برسالة `QUEUE_EPISODE_NOT_UNIQUE`، وتم تسجيل الحالة والأدلة في PR الموثق. لا تعتبر الأرشفة الخاصة مكتملة.
- لم يُنشأ Release أو فرع `artifacts/` عام. لا تعدل `studio/approvals.json` ولا تنشئ موافقة نيابة عن المالك.

 
## رابط تنزيل ومراجعة فيديو b-mini — 2026-12-04

**[تنزيل الفيديو: Artifact b-mini-review-video](https://github.com/hosamhosaam5-ops/arnob-factory/actions/runs/47214577633/artifacts/15777644804)**

- تشغيل تجهيز الحزمة: [47214577633](https://github.com/hosamhosaam5-ops/arnob-factory/actions/runs/47214577633).
- Artifact ID: `15777644804`، الحجم `4,598,926` بايت، انتهاء الصلاحية `2027-02-01T22:10:50Z`.
- داخل الحزمة: `episode.mp4` و`SHA256SUMS` فقط. حجم ملف MP4: `4,598,600` بايت.
- SHA-256: `0504fb8943676bd08ccd3bb076b9c6525ed43bcbb922ef31ff41a91bc32fa75a`.
- تحقق الختم من ZIP المصدر `15689042617` بمقارنة digest وإعادة حساب SHA-256، واستخرج `qa/episode.mp4` وحده وطابق بصمته. ثم نُزّلت Artifact المراجعة الجديدة مستقلاً وطوبق ZIP digest `0221b04ac33b8ca07f2df4d8791edee1166a3b066bb7827219f876b950be90ce` واجتاز `sha256sum --check SHA256SUMS`.
- الأرشفة الخاصة لم تحدث: رغم صلاحية `admin` للاتصال على المستودع الخاص، واجهة GitHub connector المتاحة لا تقبل الملف الثنائي من مسار محلي أو كمرجع ملف؛ `create_blob` يقبل نصاً inline فقط. لم يُنشأ ملف في `arnob-studio` ولا يوجد رابط blob خاص.
- الحالة ما زالت **جاهزة للنشر – بانتظار المالك**. لا موافقة ولا نشر ولا Release ولا فرع `artifacts/` عام، وملف `studio/approvals.json` لم يتغير.


## سياسة Artifact المراجعة العام — قرار 2026-12-04

ملف studio/privacy-policy.json هو مرجع القرار المفوض. يسمح بمراجعة الحلقة عبر Artifacts في المستودع العام لمدة لا تتجاوز 14 يوماً. هذا ليس تخزيناً خاصاً: يستطيع أي مستخدم مسجل الدخول إلى GitHub يملك رابط Actions Artifact الدقيق تنزيل محتواه، بما في ذلك Artifacts المقاطع والأدلة الوسيطة وحزمة المراجعة النهائية. حذف Artifact أو انتهاء صلاحيته يمنع الوصول اللاحق عبر الرابط، لكنه لا يسترجع النسخ التي نُزّلت سابقاً.

القيم الحالية تمنع Release عاماً وفرع artifacts/ عاماً (noPublicRelease=true وnoPublicBranch=true). بوابة النشر المنفصلة تشترط أيضاً approved_by_owner=true من سجل المالك الحالي، ولا يكتب النظام هذا الحقل مطلقاً. الموافقة وحدها لا تتجاوز حظر الخصوصية الحالي؛ يلزم قرار مالك مستقل لتغيير سياسة noPublic قبل أي Release أو فرع عام.


## Legacy unverified-token preservation

The lexicon still labels 55 words as unverified. A limited compatibility list preserves only exact raw/diacritized token pairs already present in seven named legacy writer scripts and at their existing segment positions. It does not mark those words verified, supply new vocalization, or allow the same forms in a new episode. New owner text can pass an unverified token only when the token is left exactly unchanged.
