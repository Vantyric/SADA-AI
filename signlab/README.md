# مختبر صدى للإشارات المنفردة | SADA Sign Lab

أداة بحث محلية لمشغّل مدرّب. **لا تتوفر هنا أي فئة عراقية معتمدة أو ترجمة إشارة جاهزة.** لا تستدعيها خدمة الويب. الكاميرا لا تعمل عند تشغيل التطبيق أو الاختبارات. لا تُفتح إلا بأمر الجمع وتأكيد صريح. لا يُلتقط الصوت.

## تثبيت منفصل واختبار دون كاميرا

من جذر المستودع على Mac بمعالج Apple Silicon وPython 3.12، ثبّت بيئة منفصلة لاختلاف قيود NumPy واعتماديات MediaPipe عن الخادم.

```sh
uv venv ../sign-env --python 3.12
uv pip sync --python ../sign-env/bin/python signlab/requirements.lock
../sign-env/bin/python -m signlab smoke
../sign-env/bin/python -m pytest -q tests/test_signlab.py
```

تتحقق اختبارات الهندسة من المنع قبل الكاميرا، وصلاحيات المجلد، والتوقيت، وغياب اليد، والتقسيم، ورفض التباس الفئات، وضبط العتبة، والحذف، باستخدام إحداثيات هندسية مولّدة فقط. يفحص smoke صورتين مصطنعتين، واحدة سوداء والأخرى لدائرة بيضاء، عبر OpenCV DNN وأوزان TFLite المحلية في MediaPipe. في تجربة macOS بتاريخ 15 كانون الأول 2026 مرّ الفحص على CPU. في التجربة الأولية أعطى مقدّر الوضعية وحده نقاطاً للجسم على الدائرة لأنه يفترض وجود شخص. صار المسار يحجب الجسم والوجه إذا لم يؤكد ظهور كفّ ويد. ما زال احتمال الخطأ قائماً عند وجود يد.

فشل المسار الاختياري `--backend holistic smoke` في إنشاء NSOpenGLPixelFormat في الجلسة. لم يُجر اختبار إيجابي على شخص أو كاميرا أو نافذة مراجعة حقيقية. لا يوجد قياس دقة على إشارات. لا تجعل نجاح اختبار الصور السالبة موافقة على جمع بشري.

## قبل أي تصوير

1. يختار شركاء صم عراقيون وخبير باللغة قائمة المعاني والتنويعات والسياقات المستبعدة. يراجعون الحقوق لكل مصدر ويعتمدون الطريقة واللغة. القاموس المرجعي وحده لا يجيز النسخ. استخدم [نموذج الموافقة](CONSENT.md). لا تدخل أسماء أو أرقام اتصال أو أمثلة شخصية في أي حقل.
2. يختار المشغل قرصاً محلياً مشفراً خارج Git وغير متزامن سحابياً. حدد متغير البيئة SADA_VAULT بمسار مطلق لمجلد مخصص جديد. الأداة تنشئه بصلاحية 700 وملف SQLite بصلاحية 600. قاعدة البيانات لا توفر تشفيراً مستقلاً. تظل المعالم ومعرّفات المراجعة معلومات حساسة حتى بعد استبدال الاسم.
3. ولّد معرّفاً عشوائياً باستخدام `../sign-env/bin/python -m signlab id` لكل شخص ولكل وثيقة. ثبّت معرّف الشخص نفسه لجميع جلساته. يحدد باقي قسمة المعرّف الست عشري على عشرة التقسيم، 0–5 للتدريب، 6–7 للتحقق، 8–9 للاختبار. الاختيار للتقييم فقط يتطلب معرّف اختبار منذ البداية. لا تعد تعيين مؤدٍّ بعد جمع بياناته. قارن سجل الهويات المشار إليه خارج الأداة لتجنب تكرار الشخص بمعرفين.
4. أنشئ ملف JSON خاصاً خارج Git. المثال أدناه **غير صالح للجمع** عمداً. استبدل الحقول بالمعلومات التي تحقق منها الفريق في السجلات الخاصة، وحوّل consent إلى true فقط عند توثيق الموافقة. raw يبقى false إلا عند وجود إذن مرئي مستقل.

```json
{
  "signer": "", "consent_ref": "", "rights_ref": "",
  "label": "", "meaning": "", "variant": "",
  "permission": "evaluation", "light": "daylight",
  "angle": "front", "consent": false, "raw": false
}
```

يأخذ label رمزاً لاتينياً كبيراً من سجل المعاني، أو UNKNOWN للمجهول في التحقق والاختبار فقط. يحدد meaning معنى العبارة الكامل وvariant التنويع المحلي. permission إما evaluation للاختبار أو research عند شمول الإذن للتطوير. light ضمن low/daylight/artificial/mixed وangle ضمن front/left/right/above. افصل الأنواع المجهولة بين التحقق والاختبار يدوياً، واحتفظ بالمواصفات والإصدار ثابتين في كل مجموعة. لا يتعرف المدقق تلقائياً على اسم شخص مكتوب في حقل المعنى أو على مستند منتهي المدة.

## جلسة مصرح بها

ضع مسار الملف الخاص في SADA_META. كل أمر مستقل. الأوامر ذات المتغيرات تتطلب تعبئتها أولاً من السجل الخاص.

```sh
../sign-env/bin/python -m signlab --vault "$SADA_VAULT" capture "$SADA_META"
../sign-env/bin/python -m signlab --vault "$SADA_VAULT" list
../sign-env/bin/python -m signlab --vault "$SADA_VAULT" review "$CLIP" deaf "$REVIEWER"
../sign-env/bin/python -m signlab --vault "$SADA_VAULT" review "$CLIP" specialist "$SPECIALIST"
../sign-env/bin/python -m signlab --vault "$SADA_VAULT" benchmark
```

- اختر مشهداً بلا أشخاص آخرين ولا وثائق شخصية، كاميرا غير معكوسة وشخصاً واحداً في الوسط. تحقق من المعنى قبل الالتقاط. اكتب CAPTURE للبدء، واضغط المسافة للانتهاء أو ESC للإلغاء، ثم SAVE للاحتفاظ فقط. ينتهي الالتقاط تلقائياً عند حد الزمن أو عدد الإطارات. حُددت محاولة واحدة في كل أمر. يقتصر حفظ الصورة المرئية على تطابق raw=true مع إضافة --allow-video لأمر الجمع، ويحفظ تسلسل JPEG مؤقتاً في الذاكرة قبل القرار ثم داخل القاعدة عند القبول.
- يراجع شخص أصم من المجتمع المستهدف ومختص مختلف كل مقطع باستخدام معرّفين مستقلين عن المؤدي. تعرض الأداة إطارات الفيديو المأذون بها أو نقاط الحركة، ثم تكشف المعنى. سجّل تفسير كل طرف منفصلاً قبل كشف الإجابة. عند الغموض أو ضعف الرؤية لا تعتمد المقطع. APPROVE للموافقة وREJECT للاستبعاد. لا تصبح العينة مؤهلة إلا بالقرارين. الروابط بالوثائق ومعرّفات المراجعين إقرارات المشغّل، ولا تقوم مقام التحقق من الهوية.
- للسحب شغّل `../sign-env/bin/python -m signlab --vault "$SADA_VAULT" withdraw "$SIGNER"` بعد التحقق من الطلب والمعرّف. تأكيد DELETE يحذف اللقطات ومعالمها وإطاراتها ومراجعاتها لهذا المؤدي في القاعدة. نفّذ بقية إجراءات [السحب](CONSENT.md) خارجها. لا يضمن حذف SQLite محو النسخ الاحتياطية أو آثار القرص.

## What the experiment measures

CPU mode uses bundled palm detection and hand, face and pose landmark networks. It estimates up to 21 points per hand, 33 body and 468 face points with frame timestamps. Cropping, sidedness, missing detections and angle estimates require human verification. Face landmarks are recorded for review and excluded from the classifier. No facial expression interpretation is claimed.

Each isolated sequence retains a hand-presence mask, normalized finger positions, wrist location, palm normals and upper-body joints. Frames without either hand drop out. If fewer than three or fewer than half are usable, the sample is unusable for training and rejected at prediction time. The temporal baseline uses nearest-example dynamic time warping, capped at 32 frames. A competing class centroid uses time-averaged features. Development data set a distance threshold by equally weighting known classification error and unknown false acceptance. Equal distances abstain. The held-out set reports a confusion matrix with true rows, per-class precision, recall, F1, known-class macro F1 and unknown rejection. Inference timing excludes extraction and setup. Distances are not probabilities.

Require two or more reviewed known classes, every class in all splits, unseen people and unknowns in both development and test. Freeze the protocol before testing. The banks are built in memory each run. No weights, identifiable material, or training corpus are shipped. Neither continuous translation nor production sign-to-speech is enabled. The system does not authenticate reviewers, validate the legal basis, or replace independent linguistic review.


## فحص الجاهزية قبل المقارنة | v0.4.0

`python -m signlab --vault /absolute/private/folder preflight` يحصي المواد المراجعة والمعلقة، والتغطية بحسب التقسيم، والمعالم غير الصالحة، والتطابق عبر تقسيمين، وتعارض المعاني. التقرير مجمّع ولا يحتوي على أسماء الفئات أو معرفات المشاركين أو المعالم. الفحص لا يفتح الكاميرا ولا يدرب نموذجاً. لا يبدأ القياس إذا كانت فئات الاختبار غير ممثلة في التدريب أو غابت حالات المجهول عن التحقق والاختبار.
