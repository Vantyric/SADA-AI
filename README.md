<div align="center">
<img src="apps/web/mark.svg" width="68" alt="صدى">

# صدى | SADA AI

**التواصل حق للجميع**

Local Validation • v0.4.0
</div>

صدى نموذج بحثي لمحادثة شخصين على جهاز واحد باللغة العربية العراقية. اكتب أو سجّل مقطعاً قصيراً، راجع التفريغ والمعنى، ثم أرسل الرسالة إلى شاشة المحادثة. يمكن للطرف الآخر الرد كتابةً، وقراءة الرد صوتياً عند توفر صوت عربي محلي. تضم النسخة قوالب لستة مواقف وإعدادات للعرض ولوحة نتائج تستند إلى تجارب محفوظة.

## التشغيل | Run locally

يلزم Git وMake وcurl وuv وPython 3.12. يحتاج التنزيل الأول إلى الإنترنت وحساب مخوّل لقراءة المستودع الخاص. وزن Small نحو 484 MB. اختُبر مسار العرض على Apple Silicon.

```sh
gh repo clone Vantyric/SADA-AI
cd SADA-AI
git switch --detach v0.4.0
make setup
make doctor test
make demo
```

افتح [واجهة صدى المحلية](http://127.0.0.1:8765/)، وجرّب المقطع الاصطناعي أو اكتب «ما أگدر أجي باچر». أوقف الخادم بـ Control+C. استخدم `SADA_DEVICE=cpu make demo` لاختيار CPU صراحةً. تشغيل `make sound-setup` اختياري ولاختبار الأصوات في المختبر.

After setup, inference uses local weights. The browser can reopen a previously cached shell and offer written chat if the server is unavailable. Arabic playback depends on an installed local voice. The optional sign lab implements a consent and temporal-model workflow. Public sign recognition, translation and the sign-learning content are pending Iraqi Deaf community review and consent-cleared data.

## أدلة الإصدار | Release evidence

| وثيقة | محتواها |
|---|---|
| [التقرير النهائي](FINAL-REPORT.md) و[تقرير القياس](BENCHMARK-REPORT.md) | نتائج قابلة للتدقيق وحدودها |
| [ورقة البحث](RESEARCH-REPORT.md) و[حزمة المسابقة](competition/README.md) | المنهجية والعرض والملصق والدليل |
| [حالة الجاهزية](COMPETITION-READINESS.md) و[مصفوفة المتطلبات](REQUIREMENTS.md) | القبول والعوائق |
| [المعمارية](ARCHITECTURE.md) و[دليل التشغيل](documentation/GUIDE.md) | تدفق البيانات، الاستعادة، والتطوير |
| [البيانات](DATASET-CARD.md) و[النماذج](MODEL-CARD.md) | النطاق والحقوق ودقة القياس |
| [الخصوصية](PRIVACY.md) و[الحماية](SECURITY.md) و[الإتاحة](documentation/ACCESSIBILITY.md) | ضوابط الإصدار وحدود التحقق |

في 36 مقطعاً اصطناعياً انخفض WER من 96.30% إلى 87.65% وبقي التفريغ ضعيفاً. في 25 عبارة نصية اصطناعية إضافية طابق المحرك 17 من 17 جواباً متوقعاً وامتنع في الحالات الثماني المخصصة للامتناع. دقة الكلام العراقي الطبيعي والإشارات وجاهزية الاستخدام اليومي غير مثبتة. مصنّف الأصوات قيد البحث وتعذّر عليه تصنيف 30 محاكاة موجبة في اختبار التطوير.

## إعداد محركات السحابة | Hybrid AI

بقي الوضع المحلي افتراضياً. أُضيفت أوضاع OpenAI وGemini والهجين مع موافقة لكل عملية وحد يومي وحد للمحادثة. تُعرض إعداداتها في تبويب «محركات الذكاء الاصطناعي». في استنساخ جديد يمكنك إنشاء ملف المفاتيح الفارغ دون استبدال أي ملف سابق.

```sh
(umask 077; set -C; cat .env.example > .env)
make setup
make model-status
make demo
```

أبقِ الاتصال السحابي معطلاً حتى اعتماد التكلفة. [تقرير الدمج والتكلفة والاختبارات](HYBRID-REPORT.md) · [تشغيل المقارنة الطبيعية](documentation/HYBRID-EVALUATION.md)

## التحقق المحلي v0.4.0

تحقّقنا من ظهور خمسة نماذج بطلبات بيانات وصفية للحسابين. الاستدلال المدفوع بقي معطلاً. يمكن إعادة تمرين المسارات محلياً باستخدام `make validation-local validation-e2e` بعد إعداد المشروع والمتصفح. تقدير التكلفة وحده متاح عبر `make validation-plan`. نتائج الواجهة المحاكية لا تمثل اختباراً حياً للمزودين. [تقرير المرحلة الرابعة](LIVE-VALIDATION-REPORT.md)
