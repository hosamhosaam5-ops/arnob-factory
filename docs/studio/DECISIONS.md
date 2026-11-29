# ARNOB STUDIO — سجل القرارات والأدلة (2026-11-29)

> تصحيح سياسة المالك بتاريخ 2026-11-29 في القسم أدناه أحدث من القرارات التاريخية، ويحل محل أي رفض سابق لـFFmpeg أو eSpeak NG أو librsvg أو خطوط OFL لمجرد تصنيف الترخيص.

## قرارات التنفيذ

| # | القرار | البدائل المدروسة/المرفوضة | السبب والدليل |
|---:|---|---|---|
| 1 | الكاتب والباحث مهام تأليف ينفذها الوكيل لكل حلقة، لا نموذج API مجاني مفترض | GitHub Models، خدمة inference عبر GITHUB_TOKEN، OpenRouter أو أي API بلا إثبات استخدام مجاني دائم | GitHub Models أُوقف نهائياً في 2026-07-30؛ الإيقاف شمل Playground وCatalog وInference API وBYOK. لهذا لا يوجد API بلا سر في هذا المسار. لكل حلقة يُعد Research Brief بمصادر، ثم Script مشكول، وتودع الملفات بالفرع وتتحقق بالـschemas. لا API ولا Secret. |
| 2 | ASR: whisper.cpp هو مرشح Actions الأول | faster-whisper/PyAV، whisper.cpp من الذاكرة دون pin | whisper.cpp كود C/C++ MIT عند commit c1a24047871444999b79f5e8612828f45881ae12. README يطلب تحويل الصوت إلى WAV 16-bit ويعطي مثال FFmpeg: 16kHz mono PCM16، ثم whisper-cli. نموذج ggerganov/whisper.cpp/ggml-tiny.bin يعلن MIT؛ 77.7MB؛ SHA-256 be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21. الاختبار الحقيقي في CI PR B؛ لا نعتمد WER قبل قياسه. |
| 3 | faster-whisper غير معتمد حالياً | pin av<19 أو البناء من commit إصلاح upstream | issue #1589 يوثق TypeError metadata_errors مع PyAV 19؛ maintainer يشير إلى fix في 2ce7f9d. لا نختار مساراً يعتمد على decoder Python/PyAV عندما يوجد CLI مستقل يستخدم WAV محولاً عبر FFmpeg؛ هذا قرار تقليل تعقيد، لا ادعاء أن المشروع لا يمكن إصلاحه. |
| 4 | التشكيل والنطق يبدأان بمعجم يدوي وتدقيق لغوي | CATT neural diacritizer | CATT repo code يعلن Apache-2.0، لكن checkpoint assets منفصلة ولا نملك license file واضحاً لكل الوزن المراد تنزيله؛ بعض إصدارات release القديمة تظهر CC-BY-NC-SA. لا ننزل الأوزان؛ نعتمد معجماً يدوياً للفظ الحرف/الكلمة ومراجعة لغوية مع فصل raw text عن diacritized text. |
| 5 | الموسيقى والمؤثرات CC0 أو CC-BY 4.0 فقط | CC-BY-NC، Pixabay content license، أصول مجهولة الترخيص | Freesound يحدد الترخيص لكل ملف على حدة: CC0 أو Attribution أو Attribution NonCommercial. يسمح CC0/CC-BY ضمن allowlist؛ يجب حفظ اسم المؤلف والرابط ونص الإسناد وSHA-256. لم يُنتقَ أو يُنزّل أصل صوتي في هذا الجزء. |
| 6 | خطوط OFL لا تُعتمد في ظل قائمة المالك الحالية | Noto Arabic OFL-1.1 | Noto Arabic يعلن SIL OFL 1.1، وهي غير مدرجة في القائمة المسموحة. لم ننزل/نضيف خطوطاً. لا استخدام حتى اختيار بديل MIT/Apache/BSD أو قرار مستقل من المالك بشأن السياسة. |
| 7 | التفاعل يعتمد beat صوتي/حوار قصير ولا يضيف صمتاً ممتداً | ترك فراغ انتظار، أو إضافة موسيقى لإخفاء الصمت | حد البذرة <0.45s وحد الفيديو 0.5s. نكتب prompt قصيراً ثم رد الشخصية ضمن المشهد؛ لا bed موسيقي اصطناعي لإخفاء الصمت. |
| 8 | لا LUFS normalization في هذا الجزء | auto-gain أو normalization لرفع الملف فوق peak failure | لا LUFS baseline/measurement حالي. نقيس لاحقاً كتشخيص فقط ثم نقرر هدفاً بعد مراجعة. لا رفع gain أو تطبيع ولا تغيير لأي WAV أصلي؛ chunk-07 peak 0.99996948 يبقى إخفاقاً ظاهراً. |
| 9 | استمرار عدم وجود موسيقى/SFX حتى اختيار أصل موثق | إضافة مادة صوتية الآن لمجرد تمرير mixer | wrappers الحالية تصنع digital-silence bed لأن mixer يتطلب musicPath، وتمرر soundEffects فارغة؛ لم نضف أصلاً جديداً. |
| 10 | مراجعة Made for Kids لكل فيديو على حدة | تعيين القناة عامة أو افتراض التصنيف | عوامل YouTube تشمل الموضوع، كون المحتوى preschool education، intended audience، الشخصيات المتحركة، اللغة والأنشطة التعليمية. محتوى 3–8 سنوات مرشح قوي لـMade for Kids؛ القرار القانوني/القنوي النهائي للمالك لكل فيديو. |
| 11 | إفصاح GenAI حسب الواقعية ونوع المادة | الإفصاح الآلي لكل رسوم غير واقعية، أو تجاهل الإفصاح دائماً | YouTube يطلب disclosure للمشاهد الواقعية المولدة/المعدلة أو انتحال فعل/قول شخص حقيقي أو تعديل حدث/مكان حقيقي؛ الأنيميشن الخيالي غير الواقعي لا يحتاجه عادة بحسب الأمثلة الرسمية. الموسيقى المولدة بالذكاء الاصطناعي كمحور للفيديو تحتاج إفصاحاً وفق الصفحة الحالية. |
| 12 | عدم تفعيل الجدولة أو ربط خدمات خارجية | cron، Cloudflare D1/Queue/R2، Telegram، YouTube | docs/DAILY_SCHEDULE_DESIGN.md تصميم فقط؛ arnob-studio/wrangler.toml لا يعرّف bindings؛ Worker يرد 503 إذا لم تتوفر API_TOKEN/DB/Queue. لا موارد ولا مفاتيح ولا نشر. |
| 13 | تجميد حدود QA وبصمات الصوت/النماذج | قص الصمت الداخلي، تعديل thresholds، تحديث المرجع أو الأوزان | src/production/video-qa.js:5-15؛ scripts/evaluate_silma_seed.py:14-20؛ scripts/silma_episode.py:25-55؛ PCM hashes فستق 724b5f60… وبندق 22547970…. |
| 14 | الاستعلام الحي عن التشغيلات قبل أي مسار إنتاجي | الاعتماد على الذاكرة أو تاريخ سابق | Actions في 2026-11-29: 131 run على صفحتين، 8 بالضبط باسم letter-card SILMA and render pipeline. الفروع tmp/* = صفر؛ خمسة verify/* تاريخية لم نحذفها. |

## بدائل الأدوات — الاختبار والنتيجة

| الخيار | المصدر/الترخيص | نتيجة Actions الفعلية | القرار |
|---|---|---|---|
| whisper.cpp | ggml-org/whisper.cpp MIT؛ commit c1a24047871444999b79f5e8612828f45881ae12. نموذج ggerganov/whisper.cpp Tiny MIT declarative، SHA-256 be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21 | اختبار build + تحويل WAV + inference الفعلي سيضاف في PR B. لم تُنفذ هذه الخطوة حتى الآن في تاريخ كتابة هذا القرار؛ لا ندعي نجاحاً مسبقاً | المرشح الأول |
| faster-whisper | MIT | لم يثبت install/inference في Actions لهذا المستودع. upstream issue يثبت PyAV metadata_errors؛ توجد إشارة لإصلاح Git لكن الإصدار/التبعيات تحتاج pin وتحقق | غير معتمد حالياً |
| CATT | code Apache-2.0، model assets منفصلة | لم تُنزّل أو تُثبت أوزان | غير معتمد حتى تحقق ترخيص كل checkpoint |
| GitHub Models | خدمة inference متقاعدة رسمياً 2026-07-30 | لا اختبار تشغيل لأن الخدمة لم تعد متاحة | غير متاح |
| Freesound CC0/CC-BY | ترخيص كل ملف مستقل | لا ملف صوت تم تنزيله/فحصه أو إدخاله | مسموح فقط بعد provenance/attribution |
| Noto Arabic | OFL-1.1 | لم يُنزّل أو يثبت | خارج allowlist، مرفوض حالياً |

## صفحات السياسات/التراخيص التي تمت قراءتها في 2026-11-29

- GitHub Models retirement: https://github.blog/changelog/2026-07-30-github-models-is-now-retired/
- whisper.cpp README/build/WAV requirements: https://github.com/ggml-org/whisper.cpp/tree/c1a24047871444999b79f5e8612828f45881ae12
- whisper.cpp MIT LICENSE at pinned commit: https://github.com/ggml-org/whisper.cpp/blob/c1a24047871444999b79f5e8612828f45881ae12/LICENSE
- model MIT metadata + file SHA: https://huggingface.co/ggerganov/whisper.cpp/blob/fb5ed9369c26eaf08392504d8446da431e0fffb9/ggml-tiny.bin
- faster-whisper PyAV issue/fix: https://github.com/SYSTRAN/faster-whisper/issues/1589
- CATT Arabic diacritization: https://github.com/abjadai/catt
- CC0 deed: https://creativecommons.org/publicdomain/zero/1.0/
- CC-BY 4.0 deed: https://creativecommons.org/licenses/by/4.0/
- Freesound license fields: https://freesound.org/docs/api/resources_apiv2.html
- Noto Arabic OFL: https://github.com/notofonts/arabic
- YouTube Made for Kids factors: https://support.google.com/youtube/answer/9528076
- YouTube audience setting and feature restrictions: https://support.google.com/youtube/answer/9527654
- YouTube AI/altered-content disclosure: https://support.google.com/youtube/answer/14328491

## حدود الإثبات

- اختيار whisper.cpp قرار هندسي مبدئي؛ لا يعتبر ASR معتمداً قبل CI installation/inference test وWER على corpus عربي صغير.
- روابط البحث لا تثبت صحة كل fact؛ كل fact في research brief يحتاج مراجعة المصدر نفسه.
- لم يجر توليد صوت جديد أو تنزيل موسيقى/SFX/Fonts أو نموذج تشكيل.
- لا يسمح هذا السجل بأي سر أو إنفاق أو نشر خارجي.


## تصحيح سياسة التراخيص وإعادة تقييم القرارات — 2026-11-29

### السياسة النافذة

- مسموح: MIT، Apache-2.0، BSD، ISC، CC0، وCC-BY مع الإسناد، وخطوط SIL OFL.
- أدوات LGPL/GPL مسموحة فقط كبرامج منفصلة تُستدعى كعمليات تنفيذ مستقلة. لا ربط لمكتبات GPL داخل شيفرة ARNOB الموزعة، ولا إعادة توزيع برامج النظام تلك داخل المستودع.
- محظور: AGPL، وCC-NC/ND، وأي ترخيص غائب أو ملتبس، وأي مكتبة GPL مربوطة بشيفرة موزعة.
- نموذج CAMeL Calima المعلن GPL-2.0 يبقى مستبعداً بقرار صريح؛ المعجم اليدوي يبقى مسار التشكيل والنطق.

### نتيجة إعادة التقييم

| المكوّن/القرار السابق | الترخيص/طريقة الاستخدام | الحكم بعد تصحيح السياسة | ما الذي تغيّر فعلياً |
|---|---|---|---|
| FFmpeg وffprobe | LGPL-2.1-or-later، مع احتمال تمكين مكونات GPL في بناء النظام؛ برنامج نظام مستقل | مسموح كعملية منفصلة، لا ربط ولا إعادة توزيع | أزيل حظر الترخيص عن التحويل/الترميز/الفحص وعن مسار ASR عند الحاجة. ASR الحالي لا يستدعي FFmpeg لأن whisper.cpp يقرأ WAV المعتمد مباشرة؛ لم تتغير طريقة decoder |
| eSpeak NG | GPL-3.0-or-later، أداة CLI مستقلة | مسموح كعملية منفصلة | يبقى في مسار الأدوات الحالي؛ لا إعادة توليد PCM في هذا الجزء، ولا تعديل أي بصمة صوت |
| librsvg / rsvg-convert | LGPL-2.1-or-later، أمر مستقل | مسموح كعملية منفصلة | لم يعد حاجز ترخيص للرندر؛ يجب استمرار استدعاء rsvg-convert كعملية وليس ربط librsvg |
| Noto Arabic | SIL OFL-1.1، خط | مسموح | أزيل الرفض السابق. لا ملفات خطوط جديدة أضيفت في هذا الجزء؛ وضع الخط أصبح متوافقاً مع سياسة المالك |
| whisper.cpp | MIT، commit c1a24047871444999b79f5e8612828f45881ae12 | مسموح، وتم البناء والاختبار على CPU | تم بناء CLI على Actions ثم قياس Tiny وBase على المقاطع الثمانية؛ نتائج WER في ASR-CALIBRATION.md |
| whisper Tiny/Base weights | نموذج Tiny وBase من snapshot fb5ed9369c26eaf08392504d8446da431e0fffb9؛ SHA موثق في Workflow وASR-CALIBRATION.md | مستخدم للاختبار مع تثبيت SHA | لا تُخزن الأوزان في المستودع ولا تُعاد مشاركتها؛ تنزيلها في runner المؤقت |
| CATT | الشيفرة Apache-2.0؛ رخص checkpoint منفصلة وغير مؤكدة/تتضمن نسخاً غير تجارية | غير معتمد | لا تغيير: غموض رخص الأوزان قائم |
| CAMeL Calima | GPL-2.0 | مستبعد صراحة | لا تنزيل ولا استخدام؛ المعجم اليدوي هو القرار |
| أصول الموسيقى والمؤثرات | تسعة ملفات CC0 من OpenGameArt | مسموحة ومضافة مع provenance | أضيفت 3 موسيقى و6 مؤثرات إلى assets/audio/music وassets/audio/sfx؛ 7,276,007 بايت إجمالاً؛ لم تُدمج في أي حلقة |

### سجل المصادر الصوتية المضافة

جميع الأصول التالية CC0-1.0، واسم المؤلف وصفحة المصدر وتاريخ القراءة وحجم الملف وSHA-256 محفوظة لكل سجل مستقل في LICENSES.json:

| النوع | الملف | الأصل/المؤلف | صفحة المصدر |
|---|---|---|---|
| موسيقى | calm-theme-pebonius.ogg | calm theme — pebonius | https://opengameart.org/content/calm-music-0 |
| موسيقى | calm-track-pmiller.ogg | Calm Track — pmiller | https://opengameart.org/content/calm-track |
| موسيقى | slow-stride-isaiah658.ogg | Slow Stride — isaiah658 | https://opengameart.org/content/slow-stride |
| نجمة/جرس | star-pleasing-bell.wav | Pleasing Bell — Spring Spring (Julie Damsgaard) | https://opengameart.org/content/pleasing-bell-sound-effect |
| ضحك | gentle-creature-laugh.ogg | Tiny creatures sounds — fvcalderan | https://opengameart.org/content/tiny-creatures-sounds |
| نجاح | success-win-jingle.ogg | Win Jingle — Fupi | https://opengameart.org/content/win-jingle |
| نقرة | click-qubodup.wav | Click — qubodup | https://opengameart.org/content/click |
| انتقال | transition-air-whoosh.wav | Air whoosh — pyranostudios | https://opengameart.org/content/air-whoosh |
| تصفيق | applause-well-done.ogg | Well Done — qubodup | https://opengameart.org/content/well-done |

ملاحظة خاصة: اسم ملف Well Done القديم يحتوي CCBY3، لكن صفحة المصدر الحالية تنص على تغييره إلى CC0 بتاريخ 2024-10-05؛ لذلك حفظ الترخيص في LICENSES.json هو CC0، لا CC-BY-3.0. لا يتطلب CC0 إسناداً، مع حفظ المؤلف والمصدر لأغراض provenance.

### مصادر التحقق للسياسة والأدوات

- FFmpeg legal: https://ffmpeg.org/legal.html
- eSpeak NG: https://github.com/espeak-ng/espeak-ng
- librsvg: https://github.com/GNOME/librsvg
- Noto Arabic / OFL: https://github.com/notofonts/arabic
- whisper.cpp pinned source: https://github.com/ggml-org/whisper.cpp/tree/c1a24047871444999b79f5e8612828f45881ae12
- CC0 legal text: https://creativecommons.org/publicdomain/zero/1.0/
- calm theme: https://opengameart.org/content/calm-music-0
- Calm Track: https://opengameart.org/content/calm-track
- Slow Stride: https://opengameart.org/content/slow-stride
- Pleasing Bell: https://opengameart.org/content/pleasing-bell-sound-effect
- Tiny creatures sounds: https://opengameart.org/content/tiny-creatures-sounds
- Win Jingle: https://opengameart.org/content/win-jingle
- Click: https://opengameart.org/content/click
- Air whoosh: https://opengameart.org/content/air-whoosh
- Well Done: https://opengameart.org/content/well-done

### حدود الاستخدام وعدم التغيير

- هذا التصحيح لا يجيز ربط مكتبات GPL/LGPL داخل ARNOB ولا تضمين أدوات النظام في ملفات التوزيع.
- لم تتغير بصمات PCM المرجعية أو أوزان SILMA/Vocos أو NFE=16.
- لم تُجر عملية توليد TTS جديدة أو تشغيل لخط إنتاج الحلقة.
- لم تدمج الموسيقى والمؤثرات في الحلقة؛ مرحلة الدمج مؤجلة إلى الجزء 3.
- بقاء FFmpeg package build flags غير مثبتة pin في كل runners فجوة supply-chain/observability، وليس سبب رفض ترخيص بعد سياسة المالك الجديدة.


## إثبات ترخيص أوزان ASR

تُظهر صفحة المستودع النموذجي ggerganov/whisper.cpp على Hugging Face تصريح الترخيص mit وتضم الملفين ggml-tiny.bin وggml-base.bin ضمن الـsnapshot المثبت fb5ed9369c26eaf08392504d8446da431e0fffb9. حُفظ SHA-256 المنفصل لكل ملف في LICENSES.json، وتم التحقق من البصمتين في Actions قبل inference. الأوزان لم تُخزن داخل المستودع؛ نُزلت إلى مساحة runner المؤقتة فقط.
