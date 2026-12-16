# Changelog

## v0.6.0 — Visual Sign Preview

- يجعل مسار التسجيل والكتابة ومراجعة التفريغ والمترجم المرئي الواجهة الرئيسية.
- يضيف مكتبة فيديو لعبارات كاملة ومراجعتين مستقلتين وحماية الإذن، ومشغلاً محلياً مع التحكم بالسرعة والإعادة.
- يضيف شخصية WebGL تجريبية مستقلة ومصدّر حركة من Blender.
- يهيئ التثبيت المجاني والنشر العام ودليل الخصوصية وروابط إعادة إنتاج البحث.

## v0.5.0 — Zero Cost & Local Intelligence

- يحظر الإصدار طلبات الاستدلال الحية إلى الخدمات الخارجية ويعمل دون مفاتيح.
- يضيف نطقاً عربياً محلياً عبر eSpeak NG وتجربة محادثة ثنائية مع مراجعة التفريغ.
- يقارن مسارات Whisper على مدخلات صوتية اصطناعية متطابقة، ويختبر نماذج مكمّمة بعتبة نشاط صوتي على Apple Silicon.
- يجرب LoRA نصّياً ويختبر TCN على حركات اصطناعية، مع إبقاء النسخة العامة ضمن نطاق نتائجها الموثقة.
- يسلّم [التقرير العربي](ZERO-COST-REPORT.md) و[حزمة العرض](competition/DEMO-v0.5.0.md) و[الدليل البحثي](research/LOCAL-INTELLIGENCE.md).

## v0.4.0

- Verified catalog access through read-only provider metadata and documented billing and quota visibility.
- Added a fixed synthetic price plan and local-only rehearsal covering both mocked cloud interfaces.
- Separated provider billing and quota failures, honored retry cooldowns, checked ordered numeric quantities, and added sign-study readiness checks.
- Paid inference and the natural-corpus comparison remain unexecuted.

## v0.3.0

- Added optional OpenAI and Gemini adapters with a local-first router, per-call consent, a spend ledger and paired evaluation tools.
- Retained the Iraqi dialect and meaning guard, offline Whisper and the separate sign lab.
- Added model status, consent-scoped audio playback, and simulated browser and provider tests.

## v0.2.0 · 2026-12-15

- Local Small Metal profile, paired synthetic ASR comparison and consent-gated evaluation runner.
- Hybrid Iraqi dialect analysis and conservative meaning validation.
- Offline PWA shell, bilingual shared conversation, optional sound research and study dashboard.
- Isolated sign consent and recognition lab checked on synthetic inputs.
- Competition paper, presentation, poster, Arabic PDF and reproducible source bundle.

## 0.1.0 • 15 كانون الأول 2026

- أُضيفت معالجة محلية للصوت وتحليل 62 قاعدة عراقية مع الحفاظ على الأصل.
- أُضيفت مراجعة اختيارية بقراءة ثانية ومحادثة مؤقتة وقاموس وواجهة ثنائية اللغة.
- أُضيفت مقارنة 4 إعدادات صوتية و3 طرق نصية، وفاحص سجلات الموافقة والتقسيم.
- عولج اختلاف تقريب PCM16 الذي غيّر نتيجة عينة المراجعة في المتصفح. عُطلت قياسات ONNX قبل التحميل. تبقى دقة الكلام الطبيعي مجهولة والإشارة غير متاحة.
