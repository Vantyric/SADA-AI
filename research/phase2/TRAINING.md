# سجل بناء النماذج والتدريب | Model development record

15 كانون الأول 2026 • نطاق النسخة التجريبية 0.2 • [الدراسة](../../RESEARCH-REPORT.md)

**لم تُحدَّث أوزان شبكة عصبية في هذه الدورة.** المقارنة الصوتية تجربة استدلال، وبناء مؤشر اللهجة تقدير أوزان إحصائية من نصوص تطوير، وتجارب الإشارة تمرينات برمجية على إحداثيات مولدة. لا تتوفر عملية تدريب بشرية أو مجموعة اختبار عراقية طبيعية مكتملة الترخيص في هذه الحزمة.

## 1. ما استُخدم فعلياً

| المكوّن | ما بُني أو قيس | كيفية التحقق |
|---|---|---|
| النسخ | سبع سياسات عبر faster-whisper. استُخدم Small بصيغتي INT8 على CPU وfloat32 على MPS، وLarge-v3 Turbo محوّل مسبقاً إلى INT8 على CPU. لا يوجد ضبط دقيق أو LoRA أو تدريب مخصص للعراق | [المحرك](../../ai/speech.py)، [سياسات البحث](../../ai/decoding.py)، [تفاصيل الإصدارات وبصمات الملفات](../../models/manifest.json) |
| الفهرس اللغوي | جمع 62 مثالاً من قواعد الأساس و75 صياغة تمثل 26 نية. تتضمن السمات تعداد المفاهيم وثلاثيات المحارف بوزن 0.18. لكل سمة تظهر في df من N وثيقة يكون IDF مساوياً لـ 1 + ln((1+N)/(1+df)). يُطبّق تطبيع L2 والتشابه الجيبي. لا توجد أوزان عصبونية أو اتصال بخدمة نماذج | [التنفيذ](../../ai/language.py)، [البذور](../../datasets/sada-iq/intent-seeds.json) |
| القرار | تسبق القواعد الأصلية قواعد الحقول الموسعة. القبول المقيد للنية يشترط تطابق ترتيب المفاهيم وتشابهاً لا يقل عن 0.75. الاسترجاع الحر يبدأ عند 0.48 ويبقى اقتراحاً يحتاج تحققاً. تعيد البوابة بناء البديل المقيد دون الاسترجاع الحر، ثم تقارن الحقول والفرق النصي | [الحارس](../../ai/integrity.py). العتبتان هندسيتان، ولا تدلان على احتمال صحة العبارة |
| التنبيه | YAMNet بصيغة ONNX. أعلى تنشيط ضمن الفئات والزمن، ثم عتبة 0.35. لم تُدرَّب فئات منزلية عراقية | [المحوّل](../../ai/awareness.py) و[الاختبار](../../benchmarks/awareness.py)، بذرة 1501 |
| الإشارة | أوزان TFLite المضمّنة في MediaPipe 0.10.21، مع تشغيل OpenCV DNN على CPU. تحسب المقارنة مركز كل فئة ومجموعة قوالب DTW في الذاكرة وتختار عتبة على أمثلة التحقق لتقليل مجموع معدل الخطأ في المعروف ومعدل القبول الخاطئ للمجهول | [مختبر مستقل](../../signlab/README.md). أمثلة الاختبار إحداثيات عددية بحتة، ولا توجد فئات لغوية مدرّبة أو أوزان عراقية محفوظة |

الإصدارات المثبتة في البيان هي [Small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120)، و[تحويل Turbo](https://huggingface.co/mukowaty/faster-whisper-int8/tree/db1cdb5990df067cf53670d86241330c7ea454cf)، و[تحويل YAMNet](https://huggingface.co/mydubber-org/yamnet-onnx/tree/fc1697c7001385c7aead5a7411cf0474a4812a5d). تقارن أداة الجلب SHA-256 أو معرّف كائن Git لكل ملف. التحقق من البصمة لا يحسم شروط الترخيص. لا تُحزم الأوزان في المستودع. راجع [بطاقة النموذج](../../MODEL-CARD.md) و[سجل الحقوق](../DATA-SOURCES.md) قبل إعادة توزيع أي مكوّن.

## 2. مبرر اختيار نطاق التجربة

[جدول Whisper الرسمي](https://github.com/openai/whisper#available-models-and-languages) يعطي ذاكرة فيديو تقريبية 2 و5 و10 و6 GB لأحجام Small وMedium وLarge وTurbo على الترتيب، وهي تختلف عن ذروة العملية في macOS والذاكرة الموحدة. ملفات CTranslate2 المدرجة في بطاقات [Small](https://huggingface.co/Systran/faster-whisper-small/tree/main) و[Medium](https://huggingface.co/Systran/faster-whisper-medium/tree/main) و[Large-v3](https://huggingface.co/Systran/faster-whisper-large-v3/tree/main) تقارب 486 MB و1.53 GB و3.09 GB. تعرض البطاقات ترخيص MIT. كانت الأولوية للأوزان الصغيرة المتاحة وتجربة Turbo المكمّم لقياس تكلفة نموذج أكبر. لا ندعي قياس Medium أو Large-v3 الكامل أو MLX Whisper. نتائج [whisper.cpp وBase](../../reports/SUMMARY.md) من التأسيس.

تبرز بطاقتا [oddadmix Small](https://huggingface.co/oddadmix/whisper-small-arabic-dialectal-v2) و[Medium](https://huggingface.co/oddadmix/whisper-medium-arabic-dialectal-v2) كمرشحتين بترخيص Apache-2.0. تنسبان التدريب إلى [Lahgtna v3-small](https://huggingface.co/datasets/oddadmix/lahgtna-v3-small/blob/main/README.md) التي تسرد 4,000 مقطع تدريب عراقي و200 للاختبار. لم تُثبت المراجعة موافقة صريحة لكل مصدر صوتي. لم تُستورد البيانات أو تُقارن أرقام البطاقات بأرقام صدى. كذلك يميز ناشر [GigaSpeech 3](https://huggingface.co/datasets/speechcolab/gigaspeech3) التدريب ضعيف الوسم عن [GigaSpeechBench](https://huggingface.co/datasets/speechcolab/GigaSpeechBench) للتقييم. بطاقة التقييم تسمي CC BY 4.0، ولا تكفي لإثبات الموافقة المطلوبة من المشروع. تبقى هذه المصادر قيد التحقق.

## 3. إعادة الحساب وحدود التكرار

قبل التكرار تُحفظ اللقطات الأصلية المؤرخة في Git. تُنفذ الأوامر من نسخة عمل منفصلة بعد تجهيز البيئة والأوزان المطابقة. بعض الوحدات تكتب مباشرة فوق تقاريرها، فيما تطبع وحدة اللغة النتيجة إلى المخرج القياسي. تحتاج تجربتا metal وbalanced إلى MPS، وتجربة turbo إلى أوزانها المختلفة.

```sh
.venv/bin/python -m benchmarks.language
.venv/bin/python -m benchmarks.frozen
for profile in legacy greedy padded neutral metal balanced turbo
do
  .venv/bin/python -m benchmarks.iq "$profile" || exit 1
done
.venv/bin/python -m benchmarks.transfer
.venv/bin/python -m benchmarks.awareness
.venv/bin/python -m pytest -q tests/test_signlab.py
```

مرجع البدء a769b66. حفظت 473db7c البصمة النصية، وf6cb3ec تجارب الصوت، وc903ce3 لقطة النص الأولى، و012a484 الإصلاحات. أضيف بعد تجربة النقل حجب لعبارة التوجيه إذا رددها المحرك. لذلك قد تختلف إعادة تشغيل النقل بالشيفرة اللاحقة. للتكرار التاريخي استخدم اللقطة السابقة للحجب، واحتفظ بالتقييم الجديد منفصلاً. طابقت إعادة حساب نصوص النقل المجمدة الملف المتسلسل في JSON، وطابقت إعادة حساب اللغة النهائية الحقول غير الزمنية. لا يُفترض تطابق الأزمنة بتاً ببت.

حساب تشتت فرق WER في الدراسة من جذر المشروع، دون استدلال جديد. يقابل كل تجمّع عبارة واحدة بثلاثة شروط مرتبة كما ولّدها البرنامج. لا تمثل التكرارات متحدثين إضافيين.

```python
import json
from pathlib import Path
import numpy as np
from benchmarks.iq import score

def rows(name):
    return json.loads(Path(f"reports/v2/asr-{name}.json").read_text())["rows"]

a, b = rows("legacy"), rows("balanced")
assert len(a) == len(b) == 36
assert all(x["sha256"] == y["sha256"] for x, y in zip(a, b, strict=True))

def counts(data):
    result = []
    for i in range(0, 36, 3):
        group = data[i:i + 3]
        assert len({row["ref"] for row in group}) == 1
        m = score([(r["ref"], r["hyp"]) for r in group], "normalized")
        result.append((m["word_edits"], m["words"]))
    return np.array(result)

x, y = counts(a), counts(b)
idx = np.random.default_rng(24122026).integers(12, size=(10000, 12))
delta = (y[:, 0] - x[:, 0])[idx].sum(axis=1)
print(np.percentile(100 * delta / x[idx, 1].sum(axis=1), [2.5, 97.5]))
```

## English training statement

No neural weights were updated. The study compared pretrained speech decoders, built a sparse local concept and character index, tested a rule-based consistency gate, and ran a pretrained environmental sound classifier. The sign laboratory fits in-memory centroids, DTW references and a rejection threshold to artificial coordinate fixtures only. No Iraqi sign recognizer was trained on people. All thresholds are engineering choices. The links above distinguish external candidates from actual assets and document consent gaps. Replay commands may overwrite experimental outputs. Preserve the historical snapshots and distinguish any post-filter speech rerun from the original transfer experiment. The paired resampling code quantifies variation across twelve synthetic phrases, with no inference to human speakers.
