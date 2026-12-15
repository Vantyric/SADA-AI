# SADA AI | صدى

**التواصل حق للجميع.**
Communication is a right for everyone.

حزمة العرض البحثي الخاص لمسابقة مطوري الذكاء الاصطناعي وجائزة التميز في جامعة تكنولوجيا المعلومات والاتصالات. ابدأ بـ[العرض](materials/SADA-AI.pptx) و[سيناريو التجربة](DEMO.md). افتح [نسخة الشرائح الثابتة](materials/SADA-AI-slides.pdf) إذا تعذّر تشغيل العرض، واطبع [الملصق العلمي](materials/SADA-AI-poster-A3.pdf) على ورقة A3 عمودية. [التقرير العربي](materials/SADA-AI-Report-AR.pdf) مخصّص للقراءة المفصّلة.

Private research presentation kit for the UoITC AI Developer Competition and Excellence Award. Open the [editable slides](materials/SADA-AI.pptx) with speaker notes, [offline slide PDF](materials/SADA-AI-slides.pdf), [A3 poster](materials/SADA-AI-poster-A3.pdf) or [four-minute rehearsal](DEMO.md). The slides combine Arabic explanations and English summaries. The complete PDF report is in Arabic. This index gives both languages for each topic. It identifies shared documents where several topics use the same evidence.

## Executive summary

يتيح صدى مراجعة رسالة باللهجة العراقية على جهاز واحد، وعرض صياغة أبسط والرد كتابةً أو بنطق محلي عند توفره. في تجربة نصية اصطناعية على ٢٠ عبارة ملتبسة، خفّض التحقق عدد الإجابات غير المرغوبة من ١٢ إلى صفر. رفض كذلك إجابة صحيحة من بين ١١٤ مرجعاً قبل تصحيح خطأ الاستفهام. لا يزال تفريغ الكلام معرضاً لخسارة النفي. العرض المناسب الآن تجربة نصية مدعومة بعينة صوتية اصطناعية معلنة. يتطلب الانتقال إلى الاستخدام اليومي دراسةً مع مستخدمين عراقيين ومراجعة محلية للإشارات.

SADA lets two people review a message on one device and reply by typing or using a local Arabic voice when available. On 20 deliberately ambiguous development prompts, a consistency check reduced unwanted answers from 12 to zero. It also rejected one valid answer among 114 written references before a correction to question handling. The speech recognizer can lose negation. Demonstrate text review and a clearly marked synthetic audio sample. Everyday use requires evidence from Iraqi speakers and Deaf reviewers.

[تفاصيل المقارنة قبل التصحيح / Frozen comparison](../reports/v2/pre-fix-language.json) · [إعادة اختبار التطوير / Development rerun](../reports/v2/language-final.json) · [اختبار الصوت / Speech transfer](../reports/v2/transfer.json)

## Scientific abstract

يختبر المشروع إمكان حماية المعنى في تحويل عبارات عراقية محددة إلى عربية مبسطة. يجمع النموذج بين قوالب ذات حقول مضبوطة واسترجاع أمثلة بحسب المفاهيم والمحارف، ثم يقارن المخرج بصياغة مقيّدة ويطلب المراجعة عند الشك. بعد تثبيت الشفرة واستبعاد سبع عبارات متداخلة من ٣٢، طابق النظام ١٧ مرجعاً وامتنع في ثماني حالات تستدعي الامتناع. قد تتشابه القوالب مع أمثلة التطوير. على ١٢ مقطعاً اصطناعياً إضافياً، بلغ خطأ الكلمات بعد التطبيع ٩٦٫٤٪ للإعداد المتوازن. توضح النتائج ضرورة فصل جودة النص عن جودة التفريغ. لم نقس أداء اللغة الإشارية العراقية أو أثر النظام على مستخدمين فعليين.

We tested whether a constrained consistency check could protect meaning in short Iraqi Arabic paraphrases. A local hybrid system combines typed slots with sparse concept and character retrieval, checks proposed wording against a constrained rendering, and asks for review when uncertain. After code freeze, seven overlapping examples were excluded from 32 synthetic prompts. The system matched 17 references and correctly withheld eight answers. Similar templates may remain. On 12 additional synthetic clips, balanced decoding yielded 96.4% normalized word error. Text results therefore cannot establish speech performance. We have no measured Iraqi sign-language accuracy or evidence of benefit in everyday use.

[اختبار النص بعد التجميد / Frozen text evaluation](../reports/v2/frozen.json) · [نقل الأداء الصوتي / Speech transfer](../reports/v2/transfer.json)

## Problem and solution

في «ما أگدر أجي باچر» يتوقف قرار انتظار الزائر على «ما». قد يحذف التفريغ هذه الكلمة، وقد يتغيّر القصد عند تبسيط النص. يعرض صدى الأصل والصياغة جنباً إلى جنب. يفحص النفي والأوقات والأسماء والأرقام ولا يرسل اقتراحاً تلقائياً. إذا سقطت الكلمة قبل وصول النص إلى الفاحص، تبقى مراجعة المتحدث ضرورية.

In “ما أگدر أجي باچر” the first word changes whether the listener should expect a visitor tomorrow. SADA shows the source and paraphrase together and checks polarity, time, names and quantities. The speaker chooses what enters the conversation. A text check cannot reliably restore negation that disappeared upstream.

## Package index

| رقم | البند العربي | English item | الدليل المتاح / Evidence |
|---:|---|---|---|
| 1 | البحث العلمي | Research paper | [الدراسة / Paper](../RESEARCH-REPORT.md) |
| 2 | الملخص العلمي | Scientific abstract | [العربية والإنجليزية / Both languages](#scientific-abstract) |
| 3 | الملخص التنفيذي | Executive summary | [القرار وحدوده / Decision and limits](#executive-summary) |
| 4 | المشكلة | Problem | [أثر النفي / Missing negation](#problem-and-solution) |
| 5 | الحل | Solution | [مراجعة الرسالة / Message review](#problem-and-solution) |
| 6 | الدراسات والمنافسون | Prior work and competitors | [مراجعة الأدلة / Review](../research/README.md) |
| 7 | الابتكار | Research contribution | [المقارنة وحذف طبقة الفحص / Ablation](../reports/language.md) |
| 8 | الأثر المجتمعي | Social impact | [خطة التحقق / Impact study](../research/phase2/IMPACT.md) |
| 9 | معمارية النظام | Architecture | [المكونات / Components](../ARCHITECTURE.md) |
| 10 | تدفق البيانات | Data flows | [مخطط المسارات / Flow diagrams](../ARCHITECTURE.md) |
| 11 | مجموعة البيانات | Dataset report | [بطاقة البيانات / Dataset card](../DATASET-CARD.md) |
| 12 | النماذج | Model cards | [النطاق والقيود / Models and limits](../MODEL-CARD.md) |
| 13 | التدريب | Training | [التجارب وقيود التدريب / Training evidence](../research/phase2/TRAINING.md) |
| 14 | الاختبارات | Testing | [تقرير التحقق / Validation](../BENCHMARK-REPORT.md) |
| 15 | الأداء | Performance | [السرعة والخطأ / Runtime and error](../BENCHMARK-REPORT.md) |
| 16 | الأمان | Security | [المخاطر والضوابط / Threats and controls](../SECURITY.md) |
| 17 | الخصوصية | Privacy | [دورة حياة البيانات / Data handling](../PRIVACY.md) |
| 18 | إتاحة الوصول | Accessibility | [الاختبارات والثغرات / Checks and gaps](../documentation/ACCESSIBILITY.md) |
| 19 | دليل المستخدم | User guide | [استخدام التطبيق / Operation](../documentation/GUIDE.md) |
| 20 | التثبيت والتشغيل | Installation and startup | [التهيئة / Setup](../README.md) |
| 21 | دليل المطور | Developer guide | [المساهمة / Contributing](../CONTRIBUTING.md) · [API](../documentation/GUIDE.md) |
| 22 | العرض | PowerPoint | [PPTX](materials/SADA-AI.pptx) · [PDF](materials/SADA-AI-slides.pdf) |
| 23 | العرض المباشر | Live demonstration | [أربع دقائق / Four minutes](DEMO.md#live-demo) |
| 24 | سيناريو الفيديو | Video storyboard | [تسعون ثانية / 90 seconds](DEMO.md#video-storyboard) |
| 25 | أسئلة اللجنة | Jury questions | [الأسئلة / Questions](DEMO.md#jury-questions) |
| 26 | الإجابات العلمية | Technical answers | [الإجابات مع الأدلة / Evidence and answers](DEMO.md#jury-questions) |
| 27 | التطوير اللاحق | Future development | [خريطة الطريق / Roadmap](../ROADMAP.md) |
| 28 | تقييم الجاهزية | Readiness | [القبول / Acceptance](../COMPETITION-READINESS.md) · [التقرير / Final report](../FINAL-REPORT.md) · [PDF عربي](materials/SADA-AI-Report-AR.pdf) |

## Competition and registration

حدّد [إعلان الجامعة](https://uoitc.edu.iq/2026/the-national-ai-developer-competition-and-excellence-award/) يوم ٢٥ كانون الأول ٢٠٢٦ نهاية التسجيل. هدف ٢٤ كانون الأول داخلي لتجهيز النسخة. لا يوجد في الإعلان توقيت دقيق للإغلاق أو مدة ملزمة للعرض. راجع [شروط الجائزة](https://ai.uoitc.edu.iq/prize.html) و[مذكرة المسابقة](../research/phase2/COMPETITION.md) قبل التقديم. توضح التجربة عمل النظام، وتشرح المعمارية قابلية التوسع، وتوثّق خطة البيانات الموافقة والمراجعة. لا تُدرج بيانات المتسابق أو استمارة التسجيل في المستودع.

[UoITC](https://uoitc.edu.iq/2026/the-national-ai-developer-competition-and-excellence-award/) lists 25 December 2026 as the registration deadline. The 24 December build goal is internal. The [award page](https://ai.uoitc.edu.iq/prize.html) calls for a clearly specified and sustainable system, scalability, consistency with state policies and professional ethics. Confirm the current category before entry. The [competition memo](../research/phase2/COMPETITION.md) records unresolved details. Keep personal fields and the registration receipt private. This package does not constitute a submitted entry.

## Visual identity

**الاسم البحثي المقترح / Proposed research title**

*A Context-Aware, Uncertainty-Aware, Bidirectional AI Communication System for Iraqi Arabic and Sign Language*

يصف العنوان هدف البحث الواسع. حافظ في العرض على تسمية «مساعد محادثة باللهجة العراقية» إلى أن تتوفر إشارات موثقة. استخدم [علامة الموجة الأصلية](../apps/web/mark.svg) دون تغيير نسبها. الغلاف هو الشريحة الأولى. اختر الاتجاه من اليمين للعربية واترك المصطلحات الإنجليزية والأرقام المقارنة في حقول مستقلة عند الحاجة. اربط كل تنبيه بكلمات واضحة، ولا تعتمد على اللون وحده.

The research title describes the intended scope. Use “Local conversation support for Iraqi Arabic” for the current prototype. Keep the [wave icon](../apps/web/icon-512.png) square with clear space. Use cobalt `#234DE1` with white and mint `#73F1DF` on the cover, navy `#112554` on pale `#F7FAFF` in the deck, and Arial for slides. The [interface styles](../apps/web/style.css) use system fonts and provide dark and high-contrast variants. Reuse the [icon set](../apps/web/icons.js) with visible labels or accessible names. Present at 16:9 and keep the [poster](materials/SADA-AI-poster-A3.pdf) in portrait orientation.
