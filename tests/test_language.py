"""Regression checks on synthetic development data only."""

import pytest

from ai.dialect import analyze, analyze_legacy
from ai.integrity import verify
from benchmarks.language import MUTATIONS, run


@pytest.mark.parametrize(
    ("text", "rendered"),
    [
        ("عندي ألف دينار", "لدي ألف دينار."),
        ("وياي خمسة آلاف دينار", "لدي خمسة آلاف دينار."),
        ("عندي مليون دينار عراقي", "لدي مليون دينار عراقي."),
        ("ما عندي عشرة دولارات", "ليس لدي عشرة دولارات."),
        ("ما أگدر أجي باچر الساعة خمسة", "لا أستطيع الحضور غداً الساعة خمسة."),
        ("موعدي يوم السبت الساعة ٨", "لدي موعد يوم السبت الساعة ٨."),
        ("موعدي ويا صفاء باچر الساعة ٩", "لدي موعد مع صفاء غداً الساعة ٩."),
        ("أريد أروح للجامعة", "أريد الذهاب إلى الجامعة."),
        ("أريد أروح من الموصل إلى كربلاء", "أريد الذهاب من الموصل إلى كربلاء."),
        ("دزلي ملف pptx", "أرسل لي ملف pptx."),
        ("دير بالك. ما أگدر أجي", "انتبه. لا أستطيع الحضور."),
        ("أحچي وياي", "تحدث معي."),
    ],
)
def test_extended(text, rendered):
    r = analyze(text)
    assert r["safe"] and r["risk"] == "low"
    assert r["original"] == text and r["simplified"] == rendered
    assert verify(text, rendered)["safe"]


@pytest.mark.parametrize(
    "text",
    [
        "مو ما أگدر أجي",
        "ما أگدر ما أجي",
        "موعدي يوم ٢٩/٢/٢٠٢٧ الساعة ٨",
        "عندي ٢٥ لو ٣٠ دينار",
        "ما عندي ألف دينار؟",
        "عندي ألف دينار مو مئة",
        "أريد أروح إلى بغداد أو البصرة",
        "دزلي ملف PDF مو Word",
        "دير بالك. عبارة عشوائية",
        "دير بالك\nما أگدر أجي",
        "شكد؟",
    ],
)
def test_unknown_or_ambiguous(text):
    r = analyze(text)
    assert not r["safe"] and r["status"] != "matched"
    assert r["original"] == r["simplified"] == text
    assert r["issues"] and not r["rule"]


def test_context_is_explicit_and_stateless():
    assert analyze("شكد؟", "شكد الحساب؟")["simplified"] == "كم السعر؟"
    assert analyze("شكد؟", "الوقت")["simplified"] == "كم الساعة؟"
    assert not analyze("شكد؟", "الوقت والسعر")["safe"]
    assert not analyze("شكد؟")["safe"]


@pytest.mark.parametrize(("kind", "source", "control", "corruption"), MUTATIONS)
def test_gate(kind, source, control, corruption):
    assert verify(source, control)["safe"]
    result = verify(source, corruption)
    assert not result["safe"] and result["risk"] == "high"
    assert kind in result["flags"] and result["issues"] and result["fragments"]


def test_unknown_proposals_never_pass_through():
    assert not verify("منو هذا؟", "منو هذا؟")["safe"]
    assert not verify("دير بالك", "")["safe"]
    assert not verify("دير بالك", "انتبه وتوجّه إلى الجامعة.")["safe"]


def test_legacy_ablation():
    assert analyze_legacy("عندي ألف دينار")["status"] != "matched"
    scores = run()["systems"]
    assert scores["legacy"]["exact"] == 94
    assert scores["hybrid"]["exact"] >= 113
    assert scores["hybrid"]["decision_matrix"]["fp"] == 0
    assert scores["hybrid_unguarded"]["decision_matrix"]["fp"] > 0
