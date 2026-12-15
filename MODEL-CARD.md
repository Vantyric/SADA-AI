# بطاقة النموذج وتجربة الصوت 0.1

## الاستخدام المقصود

مساعد كتابة ومراجعة بحثي محلي. دعم العربية في Whisper لا يعني تخصيصه للعراق. لم يُدرّب أي نموذج جديد ولم يحدث ضبط دقيق أو معايرة للثقة. الإعداد الافتراضي مؤقت لاستكمال تطوير الواجهة. لا يُستخدم لتفسير قرار طبي أو قانوني أو لتقديم تنبيه سلامة.

## التصميم

في 15 ديسمبر 2026 استخدمنا macOS 27.2.1 على M4 Pro، 12 نواة وذاكرة 24 GB، Python 3.12.16 وستة خيوط لكل محرك. استُخدمت أوزان منشورة مثبتة بالبصمة في [السجل](models/manifest.json). كل إعداد عملية جديدة. للقياس شغّل make compare. تُحفظ المخرجات حتى عند فشلها، ويُرفض مزج دفعات الصوت المختلفة عند إصدار الملخص.

- في faster-whisper 1.2.1 استخدمنا Base وSmall على CPU بتكميم INT8 وقت التشغيل. اللغة ar، حجم الحزمة 3، الحرارة صفر، دون سياق سابق، مع Silero VAD بعتبة 0.35. يعمل Small الموجّه بالإعدادات نفسها مع أول 24 عبارة من القاموس بما فيها العبارات الست المستهدفة.
- في pywhispercpp 1.5.1 استخدمنا Small Q5_1 على CPU ببحث جشع، حرارة صفر، دون VAD الداخلي. المقارنة بين إعدادات تشغيل كاملة. لا تعزل أثر التكميم وحده. فشلت محاولة تشغيل CTranslate2 على MPS برسالة MPS device not available. لم نختبر MLX Whisper.
- ولّد eSpeak NG بصوت ar اثنتي عشرة عبارة، منها ست عراقية مدعومة وست عامة خارج القاموس. اختبرنا لكل منها السرعة 140، ونفسها مع ضوضاء بيضاء بنسبة إشارة إلى ضوضاء اسمية 10 dB ببذرة 24122026، وسرعة 190. المجموع 36 مقطعاً و81 كلمة و330 محرفاً، والنطق الآلي لا يحاكي متحدثاً عراقياً. لا أصوات بشرية. استعملنا «شْكُو مَاكُو» للتسخين والعرض خارج المقام. يعيد make setup توليد الصوت في عملية جديدة بالترتيب نفسه.
- يحسب WER مجموع تعديلات Levenshtein على الكلمات مقسوماً على عدد الكلمات المرجعية. يُحسب CER على المحارف بعد حذف المسافات. نهمل التشكيل والتطويل والترقيم ونحافظ على اختلافات الحروف. قد تتجاوز النسبة 100% بسبب الإضافات. P50 وP95 في [جدول النتائج](reports/SUMMARY.md) لزمن الاستدلال الدافئ لكل مقطع، ويشمل VAD حيث يتوفر، دون فك WAV أو النقل أو وقت القراءة الثانية. الذاكرة ذروة RSS للعملية بما فيها المولّد. سجل كل نموذج يتضمن زمن التحميل والتسخين.

## النتائج والقرار

بلغ WER في Small العادي 78/81 أي 96.30%، مقابل 100% في Base ونسخة cpp. حقق Base زمناً أقصر وخطأ محارف أقل. غيّرت cpp التوازن نحو ذاكرة أقل مع تكرارات مطوّلة وCER بلغ 186.67%. اختير Small مؤقتاً لأقل خطأ كلمات ولنجاح عينة العرض. لا يكفي فارق ثلاثة تعديلات لإثبات التفوق. أخفق Small في استعادة قاعدة العبارة في جميع الحالات العراقية الثماني عشرة الأساسية، وكانت خمسة مخرجات فارغة ضمن الست والثلاثين. [تغيير التشكيل](reports/vocalized.json) أعطى تطابق قاعدة واحداً من ستة، و25 خطأ كلمة من 27 في 12 مقطعاً.

ارتفع WER بالتوجيه إلى 112.35% رغم تطابق القاعدة في 9 من 18 محاولة مدعومة. من أمثلة الاختلاق ظهور «٩٠٠» عند «شكرا جزيلا». يُمنع الاعتماد التلقائي على القراءة الثانية. في الواجهة يُعرض اقتراح اختياري فقط للعبارات القصيرة غير المطابقة، إذا لم يُرصد نفي أو رقم أو أحرف لاتينية، ولم يحوِ البديل مواضع متغيرة، وطابق قاعدة كاملة وبلغ تشابه المحارف 0.62 باستخدام SequenceMatcher. هذه عتبة استكشافية اختيرت بعد الاطلاع على النتائج، وليست ثقة احتمالية. لا يكشف الحارس كل الأسماء أو الأرقام المكتوبة بالكلمات.

عند [إعادة المقارنة](reports/review.json) على الأزواج ذات البصمات نفسها مرّت ثلاثة اقتراحات من 36 تخص عبارتين. وافقت الثلاثة قاعدة المرجع. لا نعدّها تصحيحات مستخدمين، ولا يعني غياب الاقتراح أن التفريغ صحيح. سجّل اختبار منفرد للمسار المزدوج نحو 1.70 ثانية شاملاً تحميل النموذج في عملية جديدة. يلزم قياس إضافي على بيانات مستقلة لتقدير كلفة المرور الثاني ومخاطر الاقتراح الخاطئ. راجع [خطة التحقق](research/VALIDATION.md).

## v0.2.0

المسار الافتراضي على Apple Silicon هو Whisper Small FP32 مع CTranslate2 Metal التجريبي وموجّه عربي عام. يعيد مسار CPU INT8 العمل عند فشل Metal في وقت التشغيل، ويمكن اختياره يدوياً. مقارنة Turbo INT8 تستهلك زمن استجابة أكبر من Small في هذا الجهاز. لم نضبط أوزان Whisper لهذا المشروع. يحتفظ بيان النماذج بالتجزئات والمراجعات، وينزل الباحث الوزن منفصلاً. [البيان](models/manifest.json) · [النتائج](BENCHMARK-REPORT.md)

| Runtime | Source and rights | Scope |
|---|---|---|
| Whisper Small / base via faster-whisper | [Systran](https://huggingface.co/Systran/faster-whisper-small), MIT | Small runs by default, base is historical |
| Small Q5_1 via whisper.cpp | [ggerganov models](https://huggingface.co/ggerganov/whisper.cpp), MIT | Historical comparison |
| Large v3 Turbo INT8 | [Conversion](https://huggingface.co/mukowaty/faster-whisper-int8), MIT | CPU comparison |
| YAMNet | [Google AudioSet](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet) / [ONNX conversion](https://huggingface.co/mydubber-org/yamnet-onnx), Apache-2.0 | Household-sound experiment, high missed-event rate on synthetic positive proxies |
| MediaPipe models plus DTW / centroid | [Sign references and rights](signlab/SOURCES.md) | Separate geometry and workflow tests, no validated Iraqi classes |
| Concept TF-IDF and curated rules | Local project source | Hand-authored concepts and deterministic integrity checks |

Metal runtime results do not certify ASR accuracy on Iraqi speakers. Neither a preprocessing ablation nor a different decoder should be chosen using the sealed natural test. Compare candidates on validation, freeze profile, normalization and slices, then run the test.
