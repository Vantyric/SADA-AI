# إتاحة الوصول | Accessibility

اختبرنا تطبيق صدى في Chromium 160.0.8195.19 بلا واجهة باستخدام Playwright وaxe-core 4.14.1. فحصت أداة axe اثنتي عشرة شاشة عربية وحالة إنجليزية في المظهر الداكن والتباين العالي وتكبير 110%. لم تُرصد مخالفات ضمن قواعد الفحص الآلي المفعّلة من WCAG 2.0 إلى 2.2 AA. تُسرد القواعد التي تحتاج إلى مراجعة بشرية في [النتيجة الخام](../reports/v2/browser.json).

تحقّقنا من استخدام لوحة المفاتيح لإرسال نص، ومن مربع التأكيد، وتدوير الشاشة المشتركة، والتكبير، والتباين، وتبديل اللغة العربية والإنجليزية. لم يتجاوز المحتوى عرض الصفحة في 24 حالة عبر 320 و390 و768 و1320 بكسل. ظل النص متاحاً بعد رفض الميكروفون، وبعد توقف الاتصال عبر ذاكرة PWA. لا يتضمن هذا الاختبار أجهزة فعلية أو قارئات شاشة أو أشخاصاً صماً. تحتاج إتاحة المنتج إلى تحقق يدوي على VoiceOver وTalkBack ومراجعة مستخدمين.

Reproduce the browser scenarios with `make e2e`. To add the recorded axe profile, supply the path to axe-core 4.14.1 with `AXE_PATH`. `SADA_BROWSER_REPORT=1` rewrites the benchmark artifact after a complete run. Synthetic file capture checks the browser audio path without using a hardware microphone.
