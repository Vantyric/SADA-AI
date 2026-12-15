# صدى | بحث في المحادثة العراقية ومراجعة المعنى محلياً

**A Context-Aware, Uncertainty-Aware, Bidirectional AI Communication System for Iraqi Arabic and Sign Language**
SADA AI contributors • v0.2.0 • 15 December 2026

## الملخص العلمي

قد يغيّر سقوط النفي أو الرقم في تفريغ الكلام معنى رسالة كاملة. يختبر صدى تطبيقاً محلياً يعرض التفريغ بجانب تفسير اللهجة، ويتحقق من العناصر الدلالية، ويترك قرار الإرسال والنطق بعد المراجعة للمستخدم. فحصنا سبعة إعدادات صوتية على 36 مقطعاً اصطناعياً متطابقاً و25 عبارة نصية إضافية ثبتت قبل كشف نتائجها. انخفض WER وفق المقارنة التاريخية من 96.30% إلى 87.65% وبقي تطابق قصد الصوت 0/18. تحسن تطابق النص من 9/17 إلى 17/17 مع امتناع صحيح في 8/8. حجب الحارس 22 تحريفاً مختبرياً، وأوقف أيضاً أربعة بدائل مقبولة من ثمانية. تدعم النتائج جدوى استكشاف التأكيد والامتناع في نطاق محادثة محدد. كلام البشر الطبيعي والإشارات العراقية يحتاجان تقييمين مستقلين على مواد مأذونة.

## Abstract

SADA AI combines local Iraqi Arabic transcription, dialect interpretation, an explicit integrity check and review before sending a message or reading it aloud in a shared-device conversation. A paired diagnostic evaluated seven ASR profiles on 36 artificial clips. Legacy WER fell from 96.30% to 87.65%, while matching any of the 18 supported speech intents remained unsuccessful. In 25 additional authored text cases, exact matching improved from 9/17 to 17/17 and all eight required abstentions were respected. The guard rejected 22 controlled corruptions and four of eight acceptable alternatives. A separate sign lab validates consent workflows, geometric inputs and temporal classification plumbing. The study uses no human recordings and its performance estimates describe the generated fixtures. The experimental household classifier missed or misclassified every positive proxy.

## أسئلة البحث | Research questions

1. Does local model choice or decoding change errors and latency when the audio hashes are held fixed?
2. Can curated Iraqi frames and concept retrieval increase correct answers while retaining abstention?
3. Where does meaning verification reduce hazardous changes, and how often does it block a valid alternative?
4. Which offline workflows and research controls can be checked before data collection with Iraqi speakers and signers?

## المنهجية | Methods

ثبتنا خط الأساس v0.1.0 وجزّأنا الملفات بالتجزئة قبل مقارنة الإعدادات. The audio diagnostic generates 12 sentences in three conditions from one Arabic synthesizer, including speed and additive noise. It compares Small CPU INT8, greedy, padding, generic prompt, Turbo CPU, Small Metal and Small Metal with a generic prompt. Profiles use Arabic transcription, and the cue contains no reference phrase. A 12-sentence transfer proxy was authored separately. Report raw, historical and normalized WER and CER. The normalization removes selected diacritics and normalizes digits while retaining Iraqi consonants, negation and numeric delimiters. A separate sensitivity score folds گ and چ. Timing follows warmup, and RSS is process peak memory.

النص يجمع قواعد وقوالب ومفاهيم TF-IDF مع رفض السياق الناقص. قارنا الاستبدال القاموسي، والقواعد السابقة، والاسترجاع، والهجين مع الحارس وبدونه. The main matrix includes 114 answerable prompts and 20 required abstentions. The additional authored set was frozen before integration and examined after development. Seven of 32 prompts were excluded for overlap. Surviving prompts can share template structure. Report exact-reference match separately from precision, recall and macro F1 of the answer/abstain decision. A controlled stress set mutates names, place, time, questions, number and polarity. Valid paraphrases probe false holds.

Separate workstreams tested local-only interaction using Chromium and an outbound-denied macOS process, and examined geometric and artificial image inputs for the sign lab. All vision inputs were artificial and the camera stayed closed. Model parameters remained fixed in the speech experiments. See the training note for algorithms, consent requirements, thresholds and the next evaluation plan. [Training and evaluation](research/phase2/TRAINING.md) · [Project audit](FULL-PROJECT-AUDIT.md)

## النتائج | Results

| Test | Baseline | v0.2.0 | Interpretation |
|---|---:|---:|---|
| Paired speech, legacy WER | 78/81 errors | 71/81 errors | Little direct conversational value, 0/18 intents both |
| Paired speech warm median | 613.48 ms | 214.17 ms | Metal faster on this M4 Pro, RSS rose from 961.2 to 1610.5 MiB |
| Separate longer synthetic prompts | 101.79% WER | 98.21% WER | CER worsened, number and negation proxy preservation 0/5 each |
| Additional authored text | 9/17 | 17/17 | Both systems abstained on 8/8 |
| Development text exact match | 94/114 | 113/114, then 114/114 | Last measurement follows repair using known failure |
| Answerable decision macro F1, development | 0.7853 | 1.0 after repair | In-sample result with rule and seed overlap |
| Proposed risky outputs | 12/20 without gate | 0/20 with gate | Controlled development cases |
| Altered outputs and acceptable alternatives | 22 corruptions | 22 blocked, 4/8 acceptable variants accepted | Conservative guard |
| Household sound proxies | 20 negatives | 0 false positives and 30/30 missed or wrong positives | Insufficient for reliable alerting |

Metal alone improved warm speed while reproducing Small CPU's legacy WER. Adding a generic prompt to Metal improved WER under the legacy scoring, but the longer held prompts provided weak evidence of transfer. Precision change, device and prompt settings should be picked using natural validation when available. The transfer run revealed one prompt echo, and the final version rejects that prompt unchanged when embedded in an output. [Machine-readable evidence](reports/v2/) · [Benchmark report](BENCHMARK-REPORT.md)

## الأعمال السابقة والابتكار | Related work and contribution

Whisper provides multilingual transcription using weakly supervised pre-training. faster-whisper, whisper.cpp and MLX Whisper offer local runtime options, with different backend and quantization tradeoffs. The measured comparison here includes CTranslate2-based faster-whisper and historical whisper.cpp results. Iraqi-speaker and dialect corpora need independent checks of source rights and explicit study scope. Text evaluation splits cannot prove speech quality. [Whisper paper](https://arxiv.org/abs/2212.04356) · [faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [whisper.cpp](https://github.com/ggml-org/whisper.cpp) · [MLX Whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper) · [source review](research/DATA-SOURCES.md)

من البدائل العملية أنظمة التفريغ العامة مثل Live Transcribe، وتطبيقات الترجمة الإشارية التي تعتمد مفردات ونطاقات مختلفة. تختلف فائدة صدى المقصودة في مواجهة شكوك اللهجة العراقية ضمن المحادثة نفسها، بإظهار النص الناتج والمقترح، وفحص المعنى والامتناع، وقياس الفرضيات منفصلة. لم نقارن أداء منتجات أخرى على البيانات نفسها. MediaPipe وYAMNet مكوّنان معاد استخدامهما. [Live Transcribe](https://www.android.com/accessibility/live-transcribe/) · [Sign lab sources](signlab/SOURCES.md) · [Google YAMNet](https://github.com/tensorflow/models/tree/master/research/audioset/yamnet)

## الصلاحية والأثر | Validity and impact

One generator creates correlated clips and may pronounce dialect-specific graphemes inaccurately. Grouped counts are descriptive on these fixtures. They cannot establish regional differences or meaningful confidence intervals for natural speech. Proposed tests should report paired per-speaker uncertainty, separate near-field and noise strata, code-switching, and the count of semantic errors that survive confirmation. For signs, recruit Iraqi Deaf co-designers, audit consent per recording and modality, test in a signer-disjoint split, include unknown gestures and report false acceptance and macro F1. Distinct regional variants and non-manual features need human review.

التجارب الميدانية المقترحة تقيس عدد محاولات التصحيح، ووقت إكمال المهمة، ونسبة الرسائل التي اكتملت، وتجربة التنقل دون صوت. حالة الاستخدام الأولى حوار يومي منخفض المخاطر. يحفظ التطبيق الأصل والتصحيح، ويستمر في الكتابة عند عطل الصوت. تظل الاستخدامات الحساسة والترجمة المعتمدة بحاجة إلى أدلة قبول وشركاء مؤهلين. [دراسة الأثر في العراق](research/phase2/IMPACT.md) · [بروتوكول الإشارات](signlab/README.md) · [مصفوفة القبول](REQUIREMENTS.md)
