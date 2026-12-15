# بروتوكول الذكاء المحلي في صدى v0.5.0

## سؤال الدراسة

هل يخفّض تغيير حجم Whisper أو تكميمه أو تخصيصه للعراقية خطأ التفريغ على مدخلات موحدة؟ وهل يضيف المراجع النصي المحلي منفعة قابلة للقياس مع بوابة سلامة المعنى؟ محل الدراسة هو النظام البحثي وتجربة المختبر. ادعاء الدقة مع مستخدمين يتطلب مجموعة بشرية مستقلة.

## مصادر وتجهيز

- مجموعتا الصوت من نصوص صدى وأداة eSpeak NG. الأولى 12 عبارة قصيرة، لكل منها الصوت الأساسي ونسخة بضجيج محسوب ونسخة متضمنة صدى، فيصبح مجموعها 36. الثانية 12 عبارة أخرى أطول بأسماء ومواعيد وأعداد. يطابق سكربت القياس SHA-256 للمجموعة الأولى مع مرجع v0.1.0 ويمنع تكرار نص مطابق بين المجموعتين. لا تُستخدم العبارتان الصامتة والمشوّشة في حساب WER.
- يُفك الصوت إلى PCM أحادي 16 كيلوهرتز. يُختبر تخفيض الطيف بعد تقدير أرضية الضجيج، ويُختبر Silero لاكتشاف وجود الكلام قبل تشغيل MLX. تتشارك النماذج PCM الأصلي، ويعدّ مرشح الضجيج متغيراً تجريبياً. لا يدخل التفريغ في المحادثة قبل مراجعة المستخدم.
- مفاتيح النصوص المطابقة لملف الاحتجاز تُستبعد من التدريب. يُستبعد تعارض التسميات ويُقسم التدريب والتحقق حسب صياغة المعنى المتوقع بعد التطبيع. الاثنان من نصوص المشروع المؤلفة، وقد تتشارك الاحتبارات مفردات وقوالب التعابير.
- مجموعة SADA-IQ البشرية تبدأ من موافقة قابلة للسحب ومعرفات مستعارة وحفظ في خزنة خارج Git. يلزم تسجيل ترخيص وإذن التسجيل والاستخدام، ويفصل التدريب والتحقق والاختبار حسب المتحدث. تتطلب الإشارة فصل الموقّعين والجلسات ومراجعة مختصين صم محليين ووسم النطاق والمجهول. انظر [مصادر البيانات السابقة](DATA-SOURCES.md) و[بطاقة البيانات](../DATASET-CARD.md).
- عُرضت ملفات [ArSyra Iraqi](https://huggingface.co/datasets/ArSyra/arsyra-iraqi) و[Arabic Dialectal Lahgtna](https://huggingface.co/datasets/oddadmix/dialectal-arabic-lahgtna-v2) و[Organic Iraqi Arabic](https://huggingface.co/datasets/MUDU26/organic-iraqi-arabic-dialect-dataset) و[ArabSign](https://arxiv.org/abs/2210.03951). لم تدخل في القياس لعدم توثيق إتاحة نسخة مجانية مأذونة تناسب هذا الاستخدام، أو عدم ثبوت مطابقة مجتمع الإشارة واللغة المستهدفين. وجود بطاقة تنزيل أو تسمية عراقية وحده لا يوثق إذن المشاركين.

## قياسات وإعادة تشغيل

احتسب WER وCER كمجموع تعديلات ليفنشتاين منسوباً إلى عدد كلمات أو حروف المرجع. يمكن أن يتجاوز المعدل 100% مع الإضافات. تعرض ملفات JSON حسابات المعيار القديم والمطبع والنص الخام. المطابقة الدلالية تطابق قصد القواعد في الصفوف ذات المرجع القابل للفحص. حفظ النفي والأعداد محسوب على المقاطع ذات الظاهرة وفي مجموعة النقل تقاس الأسماء بالمطابقة النصية الحرفية للاسم المحدد. P50 وP95 بعد الإحماء، وRTF زمن المعالجة على طول الصوت. RSS ذروة العملية ولا يثبت قمة ذاكرة Metal الشاملة. المقارنة على Apple M4 Pro بذاكرة موحدة 24 GiB. شُغّل القياس بعد تنزيل الأوزان بالـ SHA وفي وضع حظر الخروج.

```sh
make setup mlx-setup mlx-models
uv sync --locked --group mlx --group comparison
.venv/bin/python -m scripts.fetch medium mlx-large-q4 cpp iraqi-small-weights small-tokenizer
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network-outbound)' .venv/bin/python -m scripts.iraqi_convert
mkdir -p private/v5-results
for profile in mps mps-denoise mps-medium mlx-q4 mlx-q4-vad mlx-large-q4 cpu-cpp iraqi-small; do
  /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network-outbound)' .venv/bin/python -m benchmarks.local_asr "$profile" "private/v5-results/$profile.json"
done
make text-lora sign-synthetic
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network-outbound)' .venv/bin/python -m benchmarks.local_text --output private/v5-results/text-base.json
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network-outbound)' .venv/bin/python -m benchmarks.local_text --adapter private/v5-adapter --output private/v5-results/text-lora.json
```

تجربة LoRA تنفذ 24 خطوة في أربع طبقات، ببذرة 17، وتدرّب أوزان التكييف محلياً فوق Qwen 4-bit. مهايئ LoRA ومجموعة JSONL نواتج قابلة للتوليد؛ المستودع يحتوي النصوص الأصلية، الكود، المعاملات، ونتائج القياس. يشغّل فرع الإشارة TCN على CPU لتصنيف حركتين هندسيتين وقياس رفض المجهول. يتم اختيار العتبة في التحقق واستخدام اختبار منفصل. يدعم مختبر الإشارة إطار MediaPipe وOpenCV للاستخراج، وGRU ضمن مسار البحث السابق، وأوامر تصدير ONNX وتجربة TCN داخل الخزنة المعتمدة؛ انظر `python -m signlab --help`.

## قابلية استخدام النماذج

- [Whisper](https://github.com/openai/whisper/blob/main/LICENSE) و[Whisper Medium المحوّل](https://huggingface.co/Systran/faster-whisper-medium) بترخيص MIT. استُخدمت أوزان مكمّمة من MLX لـ [Turbo](https://huggingface.co/mlx-community/whisper-large-v3-turbo-q4) و[Large-v3](https://huggingface.co/mlx-community/whisper-large-v3-mlx-4bit)، مع الرجوع إلى ترخيص Whisper الأصلي. محرك [whisper.cpp](https://github.com/ggml-org/whisper.cpp) بترخيص MIT.
- يعلن ناشر [otozz/whisper-small-finetune_iraqi](https://huggingface.co/otozz/whisper-small-finetune_iraqi) Apache-2.0. عُوِّض ملف المفردات الغائب بنسخة Whisper Small الأصلية، وحُوّلت الأوزان محلياً دون تنزيل ملفات pickle. تفاصيل الإذن بالبيانات التدريبية غير موثقة بما يكفي لإعادة التوزيع اعتماداً على هذه التجربة. [النقطة البديلة](https://huggingface.co/otozz/whisper-small-dialect_iraqi) مرشحة للمتابعة.
- اختُبر [Qwen2.5 1.5B Instruct 4-bit](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit) بـ Apache-2.0. روجعت بطاقات [Gemma 3 1B](https://huggingface.co/google/gemma-3-1b-it) و[Llama 3.2 1B](https://huggingface.co/meta-llama/Llama-3.2-1B-Instruct) بموجب شروط إتاحة خاصة بالمزود، و[Ministral 3 3B](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512) بـ Apache-2.0، و[Jais 1.3B](https://huggingface.co/inception42/jais-family-1p3b-chat) بـ Apache-2.0 مع كود تحميل مخصص حسب بطاقته. هذه مرشحات ورقية خارج نتائج المقارنة العددية.
- [eSpeak NG](https://github.com/espeak-ng/espeak-ng/blob/master/COPYING) مكوّن GPL-3.0-or-later يجلبه مدير التبعيات. لم يُرفع الملف الثنائي أو وزن صوت إلى مستودع صدى. [Piper](https://github.com/OHF-Voice/piper1-gpl) خيار مستقبلي مع اشتراط مراجعة ترخيص كل صوت وملابسات بياناته.
