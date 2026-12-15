<div align="center">

<img src="apps/web/mark.svg" width="68" alt="صدى">

# صدى • SADA AI

**التواصل حق للجميع**

Context-Aware Bidirectional Iraqi Arabic and Sign Language Communication System

</div>

نسخة التأسيس 0.1 على جهاز واحد. تحدّث باللهجة العراقية أو اكتب رسالة، ثم راجع التفريغ والمعنى قبل إرسالهما إلى محادثة محلية لشخصين. الاسم العلمي يصف الهدف البعيد. **لا تتوفر ترجمة الإشارة أو الكاميرا في هذه النسخة** ولا ينبغي الاعتماد على التفريغ في القرارات المهمة.

## التشغيل السريع على Apple Silicon

من Terminal مع Git وMake وcurl و[uv](https://docs.astral.sh/uv/getting-started/installation/) وPython 3.12 وصلاحية قراءة المستودع الخاص. يحتاج الإعداد الأول إلى الإنترنت، ويجلب نموذج Small بوزن نحو 484 ميغابايت إضافة للاعتماديات.

```sh
gh repo clone Vantyric/SADA-AI
cd SADA-AI
make setup
make doctor test
make demo
```

افتح [صدى على جهازك](http://127.0.0.1:8765/). اضغط **جرّب صوتًا اصطناعيًا**. يرسل المتصفح WAV محليًا إلى النموذج فعليًا. في «عن المشروع» توجد تجربة أصعب توضّح اقتراح التصحيح. الزر «تأكيد وإرسال للمحادثة» يعرض العبارة على الجهاز نفسه. أوقف الخادم باستخدام Control+C. في التشغيل التالي يكفي `make demo`. لا يوجد موقع عام.

## أدلة الإصدار

- [الجاهزية وحدود القبول](PROJECT-STATUS.md) و[التقرير التنفيذي](FINAL-REPORT.md)
- [دليل المستخدم والمطوّر](documentation/GUIDE.md) و[الهندسة](ARCHITECTURE.md) و[القرارات](DECISIONS.md)
- [مقارنة النماذج](reports/SUMMARY.md) و[المنهجية ومواطن الإخفاق](MODEL-CARD.md) و[تجربة النص](reports/dialect.md)
- [بطاقة البيانات](DATASET-CARD.md) و[المراجعة البحثية](research/README.md) و[حقوق المصادر](research/DATA-SOURCES.md)
- [الخصوصية](PRIVACY.md) و[الحماية](SECURITY.md) و[الاعتماديات](documentation/DEPENDENCIES.md)
- [عرض التأسيس](competition/DEMO.md) و[حالة الموعد](research/COMPETITION.md) و[المراحل التالية](ROADMAP.md)

## قراءة النتائج

طابق المحرك النصي 94 من 114 صياغة مرجعية اصطناعية. اختُبرت 20 حالة أخرى تستلزم الامتناع. في الصوت الاصطناعي بلغ خطأ الكلمات للنموذج الافتراضي 96.30% على 36 مقطعًا. هذه نتيجة ضعيفة. نجاح عينة العرض المنتقاة لا يتنبأ بأداء لهجات العراق. لا توجد بيانات بشرية في هذه القياسات أو نماذج دُرّبت للمشروع.
