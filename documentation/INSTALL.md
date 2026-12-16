# تثبيت صدى وتشغيله | Installation and troubleshooting

## التجهيز

- macOS Apple Silicon هو المسار المختبر. يعمل الضبط الافتراضي مع Whisper Small وتسريع MPS عند توفره. تُستخدم CPU عند فشل التسريع.
- Linux باستخدام توزيعة تدعم Python 3.12 وحِزم PyAV وCTranslate2 المثبّتة. تتبع الخطوات نفسها مع `SADA_DEVICE=cpu make demo`. مسار التثبيت الميداني لم يُختبر على جهاز Linux في هذا الإصدار.
- Windows عبر WSL 2 باستخدام توزيعة Linux وPython 3.12. شغّل أوامر التثبيت داخل WSL وافتح عنوان loopback من متصفح Windows إذا كانت إعادة توجيه localhost مفعّلة. الميكروفون يمر عبر إذن المتصفح. توافق Windows وWSL يحتاج اختباراً على الجهاز الفعلي.
- يلزم Git وMake وcurl وuv بعد تثبيت Python 3.12. من المفيد تجهيز 2 GiB تقريباً للتبعيات وWhisper Small. النماذج الاختيارية والمتصفحات تحتاج مساحة إضافية. إنشاء المكتبة يتطلب نظام ملفات يدعم الأذونات المحلية، مثل macOS أو نظام ملفات Linux داخل WSL.

```sh
git clone https://github.com/Vantyric/SADA-AI.git
cd SADA-AI
git checkout v0.6.0
make setup
make doctor
make demo
```

يفتح التطبيق على [http://127.0.0.1:8765/](http://127.0.0.1:8765/). أوقف الخادم بـ Control+C. `make setup` يثبّت الاعتماديات من `uv.lock`، ويولّد العينات الاصطناعية، وينزّل وزن Small المثبّت بتجزئته. تشغيله مجدداً يعيد استخدام الملفات المطابقة. لا يُنشئ ملف مفاتيح.

## الأوامر

| الأمر | الاستخدام |
|---|---|
| `make doctor` | فحص وزن التفريغ وتجربته على الصوت الاصطناعي |
| `make demo` | تشغيل الخادم المحلي |
| `make test` | تشغيل Ruff وpytest |
| `make e2e visual-e2e` | تثبيت متصفح اختبار وتشغيل الواجهة. ملف Chromium المطلوب يُنزّل مرةً واحدة |
| `make offline` | فحص التفريغ والنطق والدلالة بعد منع الاتصال الصادر من العملية على macOS |
| `make benchmark` | إرجاع مقارنات اللهجة والتفريغ إلى `private/benchmark` |
| `make release` | بناء أرشيف مصدر متحقق منه من شجرة Git نظيفة |
| `make sound-setup` | اختياري لتنزيل أوزان كشف الأصوات المختبرية |

لتجربة الانقطاع، أكمل الإعداد أولاً ثم افصل اتصال الإنترنت واستخدم متصفح الجهاز نفسه. أعمال المختبر لها [دليل تشغيل منفصل](VISUAL-SIGN.md). واجهة صدى تتجاوب مع شاشة ضيقة، وقد اختُبرت في محاكاة متصفح. تشغيل النماذج على هواتف iOS وAndroid والوصول إلى خادم Mac من هاتف مستقل يقعان خارج الضبط الموثّق. الهاتف يرى loopback الخاص به فقط.

## استكشاف الأخطاء

- إذا ظهر «النموذج غير جاهز»، أعد `make setup` ثم `make doctor`. جرّب `SADA_DEVICE=cpu make demo` إذا واجهت مشكلة أثناء تشغيل Metal.
- إذا رُفض الميكروفون، اسمح به في صفحة صدى بالمتصفح أو استورد WAV أحاديّاً أو ثنائيّ القناة. الحد الأقصى 30 ثانية. راجع التفريغ قبل البحث حتى لو كان قصيراً.
- عند غياب صوت عربي للنظام يحصل المتصفح على WAV محلي من eSpeak NG. الحد 140 محرفاً للطلب. يمكن تقسيم النص الطويل إلى ردود قصيرة.
- المكتبة العامة خالية من مقاطع البشر. وقف ظهور مقطع سبق اعتماده قد ينتج من انتهاء الإذن أو تغيير الملف. راجع سجلات المكتبة مع مشغّلها.
- يحتاج مختبر الشخصية إلى WebGL 2. يبقى عرض النص ومقاطع المكتبة مستقلاً عنه.
- عند انقطاع الخادم بالكامل يبقى هيكل الواجهة المحفوظ وبعض وظائف الكتابة، ويعود التفريغ والبحث والنطق المبني على الخادم بعد إعادة تشغيله.

## English quick reference

Use the shell commands above on the tested macOS path, or try the documented CPU path on Linux and Windows via WSL. First-time setup downloads packages and checks model digests. Open the loopback address in a browser on the same device. Run `make doctor` if weights or acceleration fail. Allow microphone access explicitly or import up to 30 seconds of PCM WAV. The server-based local voice accepts up to 140 characters per request.
