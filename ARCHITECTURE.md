# بنية صدى 0.1

```mermaid
flowchart TD
  A[Microphone with permission] --> W[AudioWorklet and endpointing]
  B[PCM16 WAV] --> P[Mono PCM16 16 kHz]
  W --> P
  P --> L[Loopback FastAPI limits]
  L --> V[Energy checks and Silero VAD]
  V --> S[Whisper Small INT8]
  S --> D[Iraqi whole-turn rules]
  T[Typed correction] --> D
  D --> C{Slots, negation, question and number checks}
  C -->|supported| J[Original and proposed meaning]
  C -->|uncertain| K[Keep original and request review]
  K -->|eligible final speech| H[Second decode with glossary]
  H --> F[Filter and show editable suggestion]
  F -->|explicit edit| T
  J --> U[User confirmation]
  K --> U
  U --> M[In-memory chat]
  U --> R[Optional local Arabic voice]
```

## حدود المكوّنات

- في `apps/web` وحدات JavaScript مباشرة. يسجّل المتصفح دون كاميرا ويطلب تقليل الضوضاء والصدى إن دعمهما الجهاز. يكتشف نشاطاً بطاقة RMS ثم يتوقف بعد صمت يقارب 1.5 ثانية أو 30 ثانية. القراءتان المؤقتتان عند 4 و12 ثانية تعيدان تفريغ المتاح. قد تُتخطى إحداهما إن ظل الخادم مشغولاً. لا يوجد بث كلمة بكلمة.
- يقيّد `services/api.py` الاستقبال، ثم يحيل الاستدلال لخيط عمل بقفل واحد، كي لا يُحمّل النموذج مرتين. الانتظار ست ثوانٍ قبل رفض الازدحام. المحرك محلي لكل عملية. تُحرّر القناة عند الاستثناء وتظل الكتابة ممكنة. يراجع الفحص بصمات الملفات عند إنشاء المحرك ويؤجّل التحميل لأول طلب.
- في `ai/speech.py` محوّلان لمنصتين. يستخدم المسار الافتراضي VAD المضمّن في faster-whisper. للمقارنة يستخدم whisper.cpp فحص الطاقة الأولي فقط. يُمنع تمرير اسم مستودع إلى المشغّل. التنزيل مهمة منفصلة.
- تعالج `ai/dialect.py` عبارة واحدة مع مواضع أسماء وأوقات محدودة. تفحص `ai/review.py` اقتراحاً مستقلاً من تمرير آخر لنفس النموذج. لا يجري دمج إشارة أو تذكّر أدوار سابقة في التحليل. المناقشة العلمية للإطار في [بروتوكول التحقق](research/VALIDATION.md).
- يملك العميل المسودة والرسائل والإعدادات حتى حذفها أو إعادة تحميل الصفحة. لا حاجة لقاعدة بيانات أو حساب. طلبات HTTP مستقلة عن واجهة الويب ويمكن لاحقاً استدعاء المحركات من عميل محمول بتكييف حدود الثقة والصلاحيات. لا تفتح المنفذ على الشبكة.

## تحديث v0.2.0 | Component and data flow

```mermaid
flowchart TD
    A["Browser text or synthetic microphone"] --> B["Localhost API: bounded WAV or JSON"]
    B --> C["Local Whisper Small on Metal or CPU"]
    B --> D["Iraqi rules and concept retrieval"]
    C --> D
    D --> E["Meaning integrity check"]
    E --> F["Side-by-side review and explicit confirmation"]
    F --> G["In-memory shared-device chat"]
    G --> H["Optional local voice and confirmed text export"]
    I["Synthetic experiment reports"] --> J["Research dashboard"]
    K["Separate consent-gated sign lab"] --> L["Private vault outside Git"]
```

YAMNet runs separately on short PCM segments only during an explicitly enabled sound session. The service worker caches the application shell. The browser chat remains usable if loopback fails. Offline classification still requires its local backend. [Operational guide](documentation/GUIDE.md)
