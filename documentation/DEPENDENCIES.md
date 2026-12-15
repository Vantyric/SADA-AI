# الاعتماديات والحقوق

الرخصة في الجذر تخص المواد الأصلية التي يملكها المشروع. يبقى المستودع خاصاً. لا يعيد المستودع توزيع أوزان أو مكتبات ثنائية أو تسجيلات. التثبيت من [القفل](../uv.lock) و[بصمات النموذج](../models/manifest.json). فُحصت بيانات الحزم المثبتة والبطاقات، وهذا جرد مباشر يحتاج مراجعة إضافية عند تجميع تطبيق ثنائي.

| الاستخدام | الاعتمادية | الرخصة أو الملاحظة |
|---|---|---|
| HTTP | [FastAPI 0.168.1](https://fastapi.tiangolo.com/deployment/versions/) وUvicorn 0.57.0 | MIT وBSD-3-Clause |
| استدلال | [faster-whisper 1.2.1](https://github.com/SYSTRAN/faster-whisper)، CTranslate2 4.9.3، ONNX Runtime 1.32.0 و[Silero VAD](https://github.com/snakers4/silero-vad) | MIT |
| مقارنة | [pywhispercpp 1.5.1](https://github.com/absadiki/pywhispercpp) و[whisper.cpp](https://github.com/ggml-org/whisper.cpp) | MIT |
| أوزان | [Base](https://huggingface.co/Systran/faster-whisper-base)، [Small](https://huggingface.co/Systran/faster-whisper-small)، [GGML](https://huggingface.co/ggerganov/whisper.cpp) | MIT وفق بطاقات المصادر و[Whisper](https://github.com/openai/whisper#license) |
| مصفوفات وصوت | NumPy 2.5.5 وPyAV 19.1.0 | BSD-3-Clause وإشعارات إضافية في NumPy. راجع شروط FFmpeg المرفق مع PyAV قبل إعادة حزمه |
| بيئة | huggingface-hub 1.33.0، [Playwright 1.66.0](https://playwright.dev/python/docs/browsers) | Apache-2.0، متصفحات الاختبار مستقلة |
| اختبارات | pytest 9.2.0 وRuff 0.17.7 وHTTPX/HTTPX2 | MIT للأولين وBSD-3-Clause لعميل HTTP |
| توليد اختباري منفصل | [eSpeak NG](https://github.com/espeak-ng/espeak-ng) و[espeakng-loader 0.2.4](https://pypi.org/project/espeakng-loader/) | نواة GPL-3.0 أو لاحقاً. لم يذكر وصف حزمة التحميل المثبتة ترخيصاً صريحاً. لا نضمّن ثنائياتها أو الصوت في Git. افحص إشعارات كل ملف قبل أي إعادة توزيع |

لا يحتاج متصفح المستخدم إلى CDN. استُخدمت الوحدات القياسية عوضاً عن أداة بناء. راجع [وثائق القفل والمزامنة](https://docs.astral.sh/uv/concepts/projects/sync/) و[سجل مصادر البيانات](../research/DATA-SOURCES.md).
