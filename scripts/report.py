"""Render a short comparison and check integrity of the saved measurements."""

import json
from pathlib import Path

from benchmarks.speech import metrics


def main():
    folder = Path("reports")
    rows = [
        "# صدى | قياسات التطوير",
        "",
        "مجموعة اصطناعية من مولّد واحد. راجع [منهجية القياس](../MODEL-CARD.md) قبل المقارنة.",
        "",
        "| الإعداد | خطأ الكلمات | خطأ المحارف | وسيط الزمن ms | P95 ms | ذروة العملية MiB | تطابق القاعدة |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    canonical = None
    for name in ["base", "small", "cpp", "hinted"]:
        path = folder / f"{name}.json"
        d = json.loads(path.read_text())
        x = d["overall"]
        hashes = [r["sha256"] for r in d["rows"]]
        if canonical is None:
            canonical = hashes
        if canonical != hashes or metrics(d["rows"]) != x:
            raise ValueError(f"Inconsistent metrics or audio, rerun make compare: {name}")
        rows.append(
            f"| [{name}]({name}.json) | {x['wer']:.2%} | {x['cer']:.2%} | {x['p50_ms']} | {x['p95_ms']} | {d['peak_process_mib']} | {x['supported_intent_hits']}/{x['supported_total']} |"
        )
    dial = json.loads((folder / "dialect.json").read_text())
    rows += [
        "",
        "قيس زمن التفريغ بعد التهيئة. المقارنة الموجّهة hinted تعرض جزءاً من القاموس للنموذج. تُقرأ كتجربة منفصلة.",
        "",
        "## تحليل النص المكتوب",
        "",
        "| النظام | مطابقة المرجع | امتناع صحيح | Macro F1 للقرار |",
        "|---|---:|---:|---:|",
    ]
    for name, d in dial["systems"].items():
        rows.append(
            f"| {name} | {d['exact']}/{d['answerable']} | {d['decision_matrix']['tn']} | {d['decision_macro_f1']} |"
        )
    rows += [
        "",
        "[التفاصيل وحالات الإخفاق](dialect.md) · [نتائج تغيير التشكيل في المولّد](vocalized.json)",
    ]
    content = "\n".join(rows) + "\n"
    (folder / "SUMMARY.md").write_text(content)
    print(content)


if __name__ == "__main__":
    main()
