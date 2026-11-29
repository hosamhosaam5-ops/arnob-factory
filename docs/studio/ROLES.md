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
