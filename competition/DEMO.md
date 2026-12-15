# صدى v0.2.0 | Competition Edition

## Live demo

| التوقيت | العرض |
|---|---|
| 0:00–0:35 | قدّم مشكلة سقوط النفي. افتح الصدى المحلي وبيّن أن التشغيل يجري على الجهاز. |
| 0:35–1:25 | اضغط «جرّب صوتاً اصطناعياً». بيّن أن الملف مولّد وأن التفريغ يجري حياً. اعرض «شكو ماكو» وتفسيرها. |
| 1:25–2:15 | اكتب «ما أگدر أجي باچر». أظهر معنى عدم الحضور، ثم شغّل طلب التحقق أدناه لعرض رفض معنى أزيل منه النفي. |
| 2:15–3:05 | راجع العبارة، أكّدها وأرسلها، ودع الطرف الثاني يكتب رداً. اقلب الشاشة واعرض النص. جرّب النطق بصوت عربي محلي بعد التأكيد إن توفر. |
| 3:05–4:00 | اعرض لوحة النتائج. تحدث عن المقاطع الاصطناعية الـ36 وفشل حفظ النفي الصوتي، ثم اعرض وضع الإشارات قيد البحث. |

Prepare using `make doctor` and `make demo`. Label the synthetic fixture as a generated file decoded live. A physical microphone test may be added only with the speaker's consent. If capture fails, use the in-app generated sample or upload `private/demo.wav`. If the ASR process fails, demonstrate typed input and show the backup slide containing the previous measured run. State which output you are replaying. Display the written reply when a local Arabic voice is unavailable. The full deck is optional for the live path.

اختبار التحقق الحي من الطرفية، والخادم المحلي يعمل.

```sh
curl -fsS http://127.0.0.1:8765/api/v2/verify \
  -H 'Content-Type: application/json' -H 'X-Sada: 1' \
  --data '{"text":"ما أگدر أجي باچر","proposed":"أستطيع الحضور غداً."}'
```

The result includes `safe: false` and a `negation` flag.

## Video storyboard

فيديو تعريفي مدته ٩٠ ثانية.

| الزمن | اللقطة والنص |
|---|---|
| 0–15 | عنوان صدى وتعليق مكتوب «سقوط كلمة صغيرة قد يقلب المعنى». Show high-contrast captions. |
| 15–40 | عرض جنباً إلى جنب للتفريغ والمقترح، مع شريط واضح «عينة صوت اصطناعية، معالجة محلية حية». |
| 40–60 | اعرض تصحيح النفي والمحادثة واتجاهي الكتابة. Label any synthetic voice and use a textual fallback. |
| 60–75 | اعرض تغير WER على المواد الاصطناعية وقيود العبارات الأطول. State that natural and sign accuracy remain unmeasured. |
| 75–90 | شعار «التواصل حق للجميع»، والملخص ومكان الوصول لدليل التشغيل المخوّل. |

## Jury questions

| سؤال | الإجابة |
|---|---|
| لماذا لا يكفي انخفاض WER؟ | الـ36 مقطعاً اصطناعياً يشتركون في مصدر وقوالب. بقي قصد الصوت 0/18. نحتاج متحدثين جدد ومراجع مدققة. |
| كيف نعرف أن الحارس يقلل الخطر؟ | حجب 22 تحريفاً مقصوداً، وامتنع عن أربع صيغ صحيحة أيضاً. المستخدم يصحح التفريغ بنفسه إذا فقد النفي قبل أن يصل إلى الحارس. |
| هل الإشارات جاهزة؟ | اختبرنا المختبر على معالم وصور اصطناعية. تتوقف المرحلة الميدانية على اعتماد شركاء صم عراقيين ومواد مأذونة. |
| Can this work offline? | The installed model inferred against an outbound connection deny rule. The cached browser shell supported written chat without the server. Initial installation needs package and model downloads. |
| Why add sound detection? | It tests a possible future accessibility route. YAMNet missed or misclassified all 30 positive proxies. Keep it outside reliable alerts. |
| What comes next? | Freeze a speaker-disjoint test, report regional uncertainty and critical errors, and evaluate assisted communication with the people who will use it. |
