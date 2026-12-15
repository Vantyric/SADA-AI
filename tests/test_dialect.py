from datetime import date
from io import StringIO

import pytest

from ai.dialect import analyze, examples
from benchmarks.dialect import challenge, contextual, normalized, run
from datasets.validate_manifest import InvalidManifest, _read, validate


@pytest.mark.parametrize(
    "source,expected",
    [
        ("شلونك عيني؟", "كيف حالك؟"),
        ("شكو ماكو؟", "هل هناك أخبار جديدة؟"),
        ("باچر تعال يمي", "تعال إليّ غداً."),
        ("شكد حساب هاي؟", "كم سعر هذا الشيء؟"),
        ("دير بالك", "انتبه."),
        ("ما أگدر أجي", "لا أستطيع الحضور."),
        ("آني مو زين", "أنا لست بخير."),
        ("آني في أربيل", "أنا في أربيل."),
        ("ما أگدر أجي الساعة 09:12 صباحاً", "لا أستطيع الحضور الساعة 09:12 صباحاً."),
        ("وياي ۱٬۲۵۰ دينار", "لدي ۱٬۲۵۰ دينار."),
        ("موعدي يوم ٢٩/٢/٢٠٢٨", "موعدي بتاريخ ٢٩/٢/٢٠٢٨."),
        ("دزلي ملف PDF", "أرسل لي ملف PDF."),
        ("شلونك يا عَبّاس؟", "كيف حالك يا عَبّاس؟"),
    ],
)
def test_meaning(source, expected):
    output = analyze(source)
    assert output["original"] == source
    assert output["simplified"] == expected
    assert output["status"] == "matched"
    assert not output["warnings"]


def test_each_example_round_trips():
    for example in examples():
        assert contextual(example["original"]) == example["simplified"]


def test_context_flags():
    assert analyze("أكو مي؟")["question"] and not analyze("أكو مي")["question"]
    assert analyze("ماكو مي")["negated"] and not analyze("شكو ماكو؟")["negated"]
    assert analyze("عيني توجعني")["rule"] != analyze("شلونك عيني؟")["rule"]
    assert analyze("عندي ميتنغ Teams الساعة ٩")["entities"] == {
        "service": "Teams",
        "time": "٩",
    }


@pytest.mark.parametrize(
    "input_text",
    [
        "",
        "   ",
        "شلونك عيني؟ وين علي؟",
        "ما أگدر أجي؟",
        "اني ما أگدر أجي إلا الخميس",
        "  عيني ",
        "\u202eعيني",
        "باچر تعال يمي\nباچر لا تجي",
        "وين علي وسارة؟",
        "ABC",
        "موعدي الساعة 00:05 عصراً",
        "ما أگدر أجي الساعة ٢٤:٠٠",
        "وياي ١٢ دينار مو ١٠",
        "موعدي يوم ٢٩/٢/٢٠٢٧",
        "موعدي يوم ٠١/٠١/٠٠٠٠",
        "دزلي ملف PDF مو CSV",
    ],
)
def test_review_preserves_everything(input_text):
    result = analyze(input_text)
    assert result["original"] == result["simplified"] == input_text
    assert result["status"] in {"review", "unknown"}
    assert result["warnings"] and result["rule"] is None


def test_challenge_integrity():
    rows = challenge()
    assert len(rows) >= 100
    assert len({row["original"] for row in rows}) == len(rows)
    assert not {normalized(row["original"]) for row in rows} & {
        normalized(e["original"]) for e in examples()
    }
    assert all(row["reference"] and row["group"] for row in rows)
    for row in rows:
        if row["reference"] == "ABSTAIN":
            assert contextual(row["original"]) == "ABSTAIN"
    scores = run()["systems"]
    assert scores["contextual"]["exact"] >= 94
    assert scores["contextual"]["changed_numbers"] == 0
    assert scores["contextual"]["exact"] > scores["lexical"]["exact"]


def inventory():
    # Synthetic IDs only. These rows do not describe participants or source media.
    rows = []
    for i, split in enumerate(("train", "validation", "test"), 1):
        ids = {
            key: f"{i * 10 + j:032x}"
            for j, key in enumerate(
                (
                    "participant_id",
                    "session_id",
                    "source_id",
                    "sample_id",
                    "consent_id",
                    "reviewer_id",
                )
            )
        }
        rows.append(
            dict(
                ids,
                sha256=f"{i:064x}",
                consent="granted",
                expires="2027-12-10",
                split=split,
                modality="sign",
                permission="local_train" if i == 1 else "local_evaluate",
                review="iraqi_deaf_reviewer",
                region="unspecified",
            )
        )
    return rows


def checked(rows):
    return validate(rows, today=date(2026, 12, 15))


def test_inventory():
    rows = inventory()
    rows[0].update(modality="speech", review="transcript_checked")
    rows[1].update(modality="unknown_sign", review="iraqi_sign_specialist")
    assert checked(rows) == {"train": 1, "validation": 1, "test": 1}


@pytest.mark.parametrize(
    "key",
    ["participant_id", "session_id", "consent_id", "source_id", "sha256", "sample_id"],
)
def test_split_conflict(key):
    rows = inventory()
    rows[-1][key] = rows[0][key]
    with pytest.raises(InvalidManifest):
        checked(rows)


@pytest.mark.parametrize(
    "bad",
    [
        {"name": "PRIVATE"},
        {"consent": "revoked"},
        {"expires": "2020-12-12"},
        {"expires": "PRIVATE"},
        {"permission": "local_evaluate"},
        {"review": "transcript_checked"},
        {"reviewer_id": ""},
        {"modality": "voiceprint"},
        {"review": None},
    ],
)
def test_rejected_metadata(bad):
    rows = inventory()
    rows[0].update(bad)
    with pytest.raises(InvalidManifest) as err:
        checked(rows)
    assert "PRIVATE" not in str(err.value)


def test_incomplete_or_malformed_inventory():
    with pytest.raises(InvalidManifest):
        checked(inventory()[:2])
    with pytest.raises(InvalidManifest):
        checked(_read(StringIO('{"consent":"revoked","consent":"granted"}')))


def test_each_declared_variant():
    from ai.dialect import _RULES

    values = {
        "name": "حسن",
        "time": "١٢:٠٧",
        "date": "١١/١١/٢٠٣٠",
        "side": "اليسرى",
        "number": "٩٨٧",
        "place": "أربيل",
        "service": "Teams",
        "format": "CSV",
    }
    for rule, forms, target in _RULES:
        for form in forms:
            result = analyze(form.format(**values) + ("؟" if target.endswith("؟") else ""))
            assert result["rule"] == rule
            assert result["simplified"] == target.format(**values)


@pytest.mark.parametrize(
    "base,negative",
    [
        ("أكدر أجي", "ما أكدر أجي"),
        ("آني زين", "آني مو زين"),
        ("عيني توجعني", "عيني ما توجعني"),
        ("أكو ماي", "ماكو ماي"),
        ("أريد ماي", "ما أريد ماي"),
        ("فهمت الحجي", "ما فهمت الحجي"),
    ],
)
def test_polarity_pairs(base, negative):
    positive, neg = analyze(base), analyze(negative)
    assert positive["status"] == neg["status"] == "matched"
    assert neg["negated"] and not positive["negated"]
    assert positive["simplified"] != neg["simplified"]


def test_numeric_and_contradictory_variants():
    for hour in range(24):
        for minute in (0, 15, 59):
            time = f"{hour:02}:{minute:02}"
            for alphabet in ("0123456789", "٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹"):
                localized = time.translate(str.maketrans("0123456789", alphabet))
                text = f"ما أگدر أجي الساعة {localized}"
                result = analyze(text)
                assert result["status"] == "matched"
                assert result["entities"] == {"time": localized}
                assert result["simplified"] == f"لا أستطيع الحضور الساعة {localized}."
                assert contextual(text + " أو باچر") == "ABSTAIN"
