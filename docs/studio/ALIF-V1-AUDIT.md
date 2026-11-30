# تدقيق القص الرقمي — Release alif-episode-v1

**النطاق:** قراءة فقط. لم تُعدّل WAV/MP3/AAC أو الفيديو، ولم يحدث render أو pipeline dispatch.

## مصدر الأصول

- Release: alif-episode-v1، منشور بتاريخ 2026-11-28.
- الفيديو: alif-episode-v1.mp4، SHA-256 2cc2e7b9254beadc908ca62fd1f64d44d0ad89ad2c4b70aead4ed8c8269a8a8d.
- Artifact تشغيل #8: ID 15257366397، name letter-card-alif-007-46130035251، الحجم 103,101,131 بايت.
- manifest داخل Artifact: SHA-256 4f43a2815606e2ae9066f29f855b37cbcf1d563cf2eba02c3e4b7894eb378d14.
- القياس المفضل هنا هو WAV المصدر داخل Artifact: 24,000 Hz، mono، PCM16. MP3 المرفق بالـRelease لم يُستخدم بديلاً عن WAV المتاح.

## معيار القياس

الذروة هي أعلى قيمة مطلقة بعد قسمة PCM16 على 32768. عدد العينات المقاسة هو عدد العينات التي تحقق abs(sample) >= 0.999 من المقياس الكامل. أطول سلسلة هي أطول run متتالٍ من تلك العينات، وليس مجموعها فقط.

| المقطع | ملف WAV | مدة (ث) | Peak | عينات ≥ 0.999 | أطول سلسلة متتالية |
|---:|---|---:|---:|---:|---:|
| 01 | 01-pistachio.wav | 2.099833 | 0.75170898 | 0 | 0 |
| 02 | 02-hazelnut.wav | 3.566292 | 0.73962402 | 0 | 0 |
| 03 | 03-pistachio.wav | 2.420917 | 0.88256836 | 0 | 0 |
| 04 | 04-hazelnut.wav | 2.692292 | 0.99038696 | 0 | 0 |
| 05 | 05-pistachio.wav | 1.928458 | 0.54919434 | 0 | 0 |
| 06 | 06-hazelnut.wav | 1.999750 | 0.51568604 | 0 | 0 |
| 07 | 07-pistachio.wav | 3.356708 | 0.81936646 | 0 | 0 |
| 08 | 08-hazelnut.wav | 3.084417 | 0.58444214 | 0 | 0 |

## الصوت النهائي داخل الفيديو

| المرحلة | القناة/التنسيق | Peak | عينات ≥ 0.999 | أطول سلسلة |
|---|---|---:|---:|---:|
| episode-audio-mix.wav | 48 kHz، stereo، PCM16 | 0.71847534 | 0 | 0 |
| AAC المفكوك من alif-episode-v1.mp4 | 48 kHz، stereo، float32 | 0.71612161 | 0 | 0 |

انخفاض peak في المكس النهائي والفيديو متوافق مع وجود alimiter=limit=0.95 في مرحلة المزج. هذا لم يُستخدم لإخفاء أو تغيير WAV المصدر؛ المقارنة هنا قياس للملفات الموجودة فقط.

## الحكم

- لا توجد في WAVs الثمانية أي عينة تبلغ 0.999 أو تتجاوزه؛ لذلك لا توجد سلسلة clipping متتالية، ولا تجمع عينات قريبة من full scale في أي مقطع.
- المقطع 04 أعلى مقطع في المصدر (0.99038696) لكنه لا يبلغ عتبة الفحص 0.999. هذه ذروة مرتفعة نسبياً وليست وحدها دليلاً على clipping.
- لا تظهر مؤشرات waveform على قص رقمي محتمل السمع في ALIF V1. هذا حكم مبني على عدد العينات وتوزيعها؛ لم يُجر اختبار استماع بشري أعمى.
- القيمة 0.99996948 التي سبق رصدها تخص assets/audio/manifest.json ذي episodeId=episode-pilot-1، وWAV chunk-07 SHA f9b8fa5fc2f10127438347e2b9a98abf2203461d8ae1b0c549852b8b81653315. ليست قيمة ALIF V1: chunk-07 في Artifact ALIF V1 له SHA bb9008b9b268594bc131d6d58cede1a5638a0777c9406adaf60357ca1e9fee53 وpeak 0.81936646. يجب عدم الخلط بين الملفين.
- لا تطبيع، ولا خفض gain، ولا قص، ولا إعادة توليد تمت أو تُقترح لإخفاء المشكلة المنفصلة في pilot.


## Peak exception decision (2026-11-30)

The owner authorized a dated exception for the single historical episode ID `alif-episode-v1`. The audited ALIF V1 segment 04 raw peak is 0.99038696; zero source samples are >=0.999. The mixed track peak is 0.718 and does not change the raw-source result. The raw `voicePeakPass` remains false for this measurement. The exception registry authorizes only this exact episode ID and records its date, name, and owner acknowledgment. Every new audio ID remains subject to the unchanged strict raw-source peak limit `<0.95`; malformed registry entries and unlisted IDs fail closed.
