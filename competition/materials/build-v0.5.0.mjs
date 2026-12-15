import { readFile } from "node:fs/promises";
import path from "node:path";
import { Presentation, PresentationFile } from "@oai/artifact-tool";

const [root, output] = process.argv.slice(2);
const evidence = JSON.parse(await readFile(path.join(root, "reports/v5/summary.json"), "utf8"));
const screenshot = await readFile(path.join(root, "competition/materials/demo-v0.5.0.png"));
const deck = Presentation.create({ slideSize: { width: 1280, height: 720 } });
const palette = {
  ink: "#112339", night: "#112339", deep: "#152D46", paper: "#F1F5FA",
  white: "#FFFFFF", muted: "#41556B", mist: "#C6D6E5", teal: "#62D8CA", green: "#00665D",
};
const font = "Arial";

function rect(slide, name, left, top, width, height, fill) {
  return slide.shapes.add({ name, geometry: "rect", position: { left, top, width, height }, fill, line: { fill: "none" } });
}

function type(slide, name, value, left, top, width, height, options = {}) {
  const box = slide.shapes.add({
    name, geometry: "textbox", position: { left, top, width, height },
    fill: "none", line: { fill: "none" },
  });
  box.text = value;
  box.text.style = {
    typeface: font, fontSize: `${options.size ?? 21}pt`, color: options.color ?? palette.ink,
    bold: options.bold ?? false, alignment: options.align ?? "right",
    verticalAlignment: options.vertical ?? "middle", wrap: "wrap", insets: 0,
  };
  return box;
}

function slide(background) {
  const item = deck.slides.add();
  item.background.fill = background;
  return item;
}

function header(item, section, title, detail, dark = false) {
  type(item, "Section", section, 62, 42, 1152, 32, { size: 16, color: dark ? palette.teal : palette.green, bold: true });
  type(item, "Title", title, 62, 86, 1152, 77, { size: 38, color: dark ? palette.white : palette.ink, bold: true });
  type(item, "Subtitle", detail, 62, 170, 1152, 52, { size: 21, color: dark ? palette.mist : palette.muted });
}

function footer(item, evidence, dark = false) {
  rect(item, "Footer rule", 62, 638, 1152, 1, dark ? "#496077" : "#AEBECF");
  type(item, "Source", evidence, 62, 650, 1152, 45, { size: 13, color: dark ? palette.mist : palette.muted });
}

const pct = value => `${(100 * value).toFixed(2)}%`;

{
  const item = slide(palette.night);
  item.images.add({
    blob: screenshot.buffer.slice(screenshot.byteOffset, screenshot.byteOffset + screenshot.byteLength),
    contentType: "image/png", alt: "واجهة صدى المحلية تعرض تبسيط عبارة عراقية بعد مراجعتها",
    fit: "contain", position: { left: 56, top: 145, width: 654, height: 409 },
  });
  type(item, "Version", "SADA AI  /  v0.5.0", 744, 125, 468, 58, { size: 20, color: palette.teal, bold: true });
  type(item, "Title", "صدى", 744, 180, 468, 122, { size: 72, color: palette.white, bold: true });
  type(item, "Subtitle", "محادثة باللهجة العراقية\nعلى جهاز واحد", 715, 325, 497, 105, { size: 27, color: palette.white, bold: true });
  type(item, "Cover detail", "معالجة محلية دون رسوم استدلال", 744, 445, 468, 78, { size: 20, color: palette.mist });
  footer(item, "مسابقة مطوري الذكاء الاصطناعي وجائزة التميز  •  جامعة تكنولوجيا المعلومات والاتصالات", true);
  item.speakerNotes.text = "قدّم صدى كتجربة بحثية لمحادثة تدمج النص العراقي والتفريغ المراجع والنطق العربي. مصدر الصورة اختبار المتصفح للنسخة المحلية.";
}

{
  const item = slide(palette.paper);
  header(item, "التجربة الحية", "من عبارة عراقية إلى رد مسموع", "يمكن مراجعة التفريغ والمعنى قبل إرسال الرسالة");
  const steps = [
    ["اكتب أو سجّل", "اكتب «ما أگدر أجي باچر» أو اختر المقطع الصوتي التجريبي."],
    ["راجع المعنى", "اقرأ «لا أستطيع الحضور غداً» وتحقق من بقاء النفي والوقت."],
    ["أرسل واستمع", "أرسل العبارة للمحادثة واستمع إلى الرد بالصوت العربي المحلي."],
  ];
  for (const [i, [title, caption]] of steps.entries()) {
    const x = 842 - i * 390;
    rect(item, "Step panel", x, 255, 372, 260, palette.white);
    rect(item, "Step bar", x + 340, 282, 4, 46, palette.green);
    type(item, "Step title", title, x + 28, 276, 297, 58, { size: 28, bold: true });
    type(item, "Step instructions", caption, x + 28, 357, 316, 104, { size: 21, color: palette.muted, vertical: "top" });
  }
  footer(item, "في اختبار المتصفح اشتغل الصوت المتولد محلياً في مسار المحادثة");
  item.speakerNotes.text = "أطفئ Wi-Fi بعد تنزيل الملفات. افتح المحادثة، أدخل العبارة، اذكر أن المخرجات الصوتية العربية اصطناعية ثم ابحث عن أداة المراجعة وأرسل الرسالة بعد التصحيح.";
}

{
  const item = slide(palette.paper);
  header(item, "نتائج مختبرية", "مقارنة التفريغ الصوتي المحلي", "مجموعتان اصطناعيتان على الشريحة إم فور برو  •  المعدل الأقل أفضل");
  const rows = [
    ["P50 (ms)", "WER (12)", "WER (36)", "المحرك"],
    ...evidence.asr.filter(r => r.profile !== "mlx-q4").map(row => [
      row.paired.p50_ms.toFixed(0), pct(row.transfer.wer), pct(row.paired.wer), row.label,
    ]),
  ];
  const top = 231;
  const widths = [183, 193, 193, 583];
  const table = item.tables.add({
    rows: rows.length, columns: 4, left: 62, top,
    width: 1152, height: rows.length * 41, columnWidths: widths, values: rows,
  });
  for (const [r, row] of rows.entries()) {
    for (const [c] of row.entries()) {
      const cell = table.getCell(r, c);
      cell.fill = r === 0 ? palette.deep : r % 2 ? palette.white : "#DFEBF4";
      cell.text.style = {
        fontSize: "17pt", typeface: font, color: r === 0 ? palette.white : palette.ink,
        alignment: c === 3 ? "right" : "center", bold: r === 0, verticalAlignment: "middle",
      };
    }
  }
  footer(item, "القيم من سجل الاختبار المغلق للشبكة  •  لم تُقس الدقة على أصوات متحدثين عراقيين");
  item.speakerNotes.text = "قدم WER على 36 مقطعاً مطابقاً لمقارنة v0.4.0، ثم وضّح أن 12 عبارة أطول مستقلة نصياً. زمن P50 بعد الإحماء في المجموعة ذات 36 مقطعاً. نتائج وذاكرة كل حالة في reports/v5.";
}

{
  const item = slide(palette.night);
  header(item, "أثر سياسة التكلفة الصفرية", "التفريغ والتبسيط والنطق تعمل دون إنترنت",
    "شغّلنا المسارات الثلاثة بعد حظر اتصال العملية الصادر على نظام ماك", true);
  const columns = [
    ["0", "طلبات الاستدلال الخارجي", "قفل على مستوى الخادم وحاجز داخل محوّلات المزودين"],
    ["0.00 USD", "تكلفة الاستدلال الخارجي", "تثبيت أولي وتنزيل أوزان مرة واحدة"],
  ];
  for (const [i, [number, title, detail]] of columns.entries()) {
    const x = 662 - i * 600;
    type(item, "Measured value", number, x, 260, 552, 99, { size: 51, color: palette.teal, bold: true });
    type(item, "Metric name", title, x, 362, 552, 67, { size: 28, color: palette.white, bold: true });
    type(item, "Measurement scope", detail, x, 441, 552, 79, { size: 20, color: palette.mist, vertical: "top" });
  }
  footer(item, "اختبار نظام التشغيل أكد حظر الخروج  •  اختبار المتصفح سجّل صفراً من الطلبات الخارجية", true);
  item.speakerNotes.text = "تكلفة الاستدلال عبر واجهة خارجية صفر. اذكر أن هذا القياس لا يحسب الكهرباء أو الجهاز المملوك. نجاح محوّلات الاختبار المحاكية لا يستعمل لإثبات اتصال حي.";
}

{
  const item = slide(palette.paper);
  header(item, "نطاق الإصدار", "العرض جاهز والقياس الميداني مطلوب",
    "التوثيق يربط كل نتيجة بنطاق الاختبار الذي أنتجها");
  type(item, "Demonstrated", "ما تعرضه النسخة", 680, 255, 534, 54, { size: 27, color: palette.green, bold: true });
  type(item, "Demonstrated details", "محادثة ثنائية وتبسيط مع مراجعة\nنطق عربي محلي وقاموس عراقي\nلوحة مقارنة صوتية قابلة للتدقيق", 680, 328, 534, 174, { size: 22, vertical: "top" });
  type(item, "Measurement needs", "ما يحتاج تقييماً مستقلاً", 62, 255, 522, 54, { size: 27, color: palette.green, bold: true });
  type(item, "Measurement details", "تفريغ كلام عراقي طبيعي مأذون\nحفظ أسماء وأرقام ونفي عبر متحدثين\nإشارات عراقية مع مراجعة متخصّصين صم", 62, 328, 522, 174, { size: 22, vertical: "top" });
  footer(item, "بروتوكول الموافقة وفصل المتحدثين موثق في البحث");
  item.speakerNotes.text = "اذكر أن تجارب LoRA لم تضف تحسناً فوق قواعد النص في عينة الاحتجاز المؤلفة. مصنف TCN تعلم أنماطاً هندسية اختبارية فقط. لجمع مجموعة عراقية نحتاج موافقة، وفصل المتحدثين والموقّعين، ومراجعة محلية متخصصة.";
}

await (await PresentationFile.exportPptx(deck)).save(output);
