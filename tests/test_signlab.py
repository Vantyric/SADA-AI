"""Artificial coordinates only. No camera, human data or signs."""

import json
from contextlib import closing

import numpy as np
import pytest

from signlab.store import approved_rows, review, save, split, validate, vault, withdraw
from signlab.temporal import Bank, benchmark, dtw, features, metrics
from signlab.vision import capture


def token(n):
    return f"{n:032x}"


def metadata(n=0):
    return dict(
        signer=token(n),
        label="SYNTH_A",
        meaning="synthetic",
        variant="test",
        consent=True,
        raw=False,
        consent_ref=token(21),
        rights_ref=token(22),
        light="daylight",
        angle="front",
        permission="research",
    )


def frames(offset=0.1):
    return [
        dict(
            ms=i * 100,
            left=[[offset + 0.01 * j, 0.1 * i, 0.001 * j] for j in range(21)],
            right=None,
            face=None,
            body=None,
        )
        for i in range(5)
    ]


@pytest.fixture
def con(tmp_path):
    with closing(vault(tmp_path / "private")) as connection:
        yield connection


@pytest.mark.parametrize(
    "bad",
    [
        {"signer": "person"},
        {"license": True},
        {"consent": False},
        {"consent": 1},
        {"permission": "evaluation"},
        {"raw": "false"},
        {"rights_ref": ""},
        {"meaning": "mail@domain"},
        {"label": "UNKNOWN"},
    ],
)
def test_refuse_before_camera(bad):
    with pytest.raises(ValueError):
        capture(None, metadata() | bad, confirm=True)


def test_no_implicit_raw(con):
    with pytest.raises(PermissionError):
        capture(con, metadata())
    with pytest.raises(PermissionError):
        capture(con, metadata(), raw_ok=True, confirm=True)
    with pytest.raises(ValueError):
        save(con, metadata(), frames(), [b"synth"] * 5)
    with pytest.raises(ValueError):
        save(con, metadata() | {"raw": True}, frames())


def test_private_vault(tmp_path):
    with pytest.raises(ValueError):
        vault("relative")
    p = tmp_path / "dir"
    p.mkdir()
    p.chmod(0o755)
    with pytest.raises(PermissionError):
        vault(p)
    symlink = tmp_path / "other"
    symlink.symlink_to(p)
    with pytest.raises(ValueError):
        vault(symlink)


def test_reviewer_gate_and_deletion(con):
    clip = save(con, metadata() | {"raw": True}, frames(), [b"test"] * 5)
    other = save(con, metadata(2), frames())
    review(con, clip, "deaf", token(41), True)
    assert list(approved_rows(con)) == []
    with pytest.raises(ValueError):
        review(con, clip, "specialist", token(41), True)
    review(con, clip, "specialist", token(42), True)
    review(con, other, "specialist", token(42), False)
    with pytest.raises(ValueError):
        review(con, other, "deaf", token(41), True)
    assert len(list(approved_rows(con))) == 1
    assert withdraw(con, token(0)) == 1
    assert not con.execute("SELECT * FROM preview").fetchall()
    assert con.execute("SELECT id FROM clips").fetchall() == [(other,)]
    assert list(approved_rows(con)) == []


def test_splits():
    assert [split(token(i)) for i in [0, 5, 6, 7, 8, 9]] == [
        "train",
        "train",
        "dev",
        "dev",
        "test",
        "test",
    ]
    validate(metadata(8) | {"permission": "evaluation"})


def test_frame_validation(con):
    seq = frames()
    seq[2]["ms"] = 2
    with pytest.raises(ValueError):
        save(con, metadata(), seq)
    seq = frames()
    seq[3]["left"][0][0] = np.nan
    with pytest.raises(ValueError):
        save(con, metadata(), seq)
    seq = frames()
    seq[2]["left"] = None
    assert features(seq).shape == (4, 158)
    for f in seq:
        f["left"] = None
    assert features(seq) is None
    with pytest.raises(ValueError):
        save(con, metadata(), seq)


def test_temporal_order():
    x = features(frames())
    y = x[::-1]
    assert dtw(x, y) > dtw(x, x) == 0
    c = Bank([("A", x), ("B", y)], "centroid")
    assert c.nearest(x)[0] == "UNKNOWN"
    assert Bank([("A", x), ("B", y)], "dtw").nearest(x)[0] == "A"


def test_synthetic_engineering(con):
    with pytest.raises(ValueError):
        benchmark(con)
    for signer in [0, 6, 8]:
        for label, offset in [("SYNTH_A", 0.1), ("SYNTH_B", 0.3), ("UNKNOWN", 0.7)]:
            if signer == 0 and label == "UNKNOWN":
                continue
            clip = save(con, metadata(signer) | {"label": label}, frames(offset + signer * 0.0001))
            review(con, clip, "deaf", token(41), True)
            review(con, clip, "specialist", token(42), True)
    result = benchmark(con)
    assert json.dumps(result, allow_nan=False)
    assert result["signers"] == dict(train=1, dev=1, test=1)
    for method in ["centroid", "dtw"]:
        assert result[method]["unknown_rejection"] == 1
        assert result[method]["confusion"] == np.eye(3).tolist()


def test_metrics_denominators():
    report = metrics([("A", "A"), ("B", "A"), ("UNKNOWN", "B"), ("UNKNOWN", "UNKNOWN")], {"A", "B"})
    assert report["precision"][0] == 0.5 and report["unknown_rejection"] == 0.5
    assert report["macro_f1_known"] == pytest.approx(1 / 3)


def test_duplicate_across_signers_rejected(con):
    for i in (0, 8):
        clip = save(con, metadata(i), frames())
        review(con, clip, "deaf", token(31), True)
        review(con, clip, "specialist", token(32), True)
    with pytest.raises(ValueError, match="Duplicate"):
        benchmark(con)


def test_conflicting_gloss_rejected(con):
    for meaning in ("one", "another"):
        clip = save(con, metadata() | {"meaning": meaning}, frames())
        review(con, clip, "deaf", token(31), True)
        review(con, clip, "specialist", token(32), True)
    with pytest.raises(ValueError, match="Conflict"):
        benchmark(con)


def test_preflight_data_readiness_is_aggregate(con):
    from signlab.temporal import preflight

    empty = preflight(con)
    assert empty["samples"] == {"train": 0, "dev": 0, "test": 0}
    assert not empty["ready_for_comparison"]
    pending = save(con, metadata(), frames())
    result = preflight(con)
    assert result["pending_review"] == 1 and pending not in json.dumps(result)
    assert metadata()["signer"] not in json.dumps(result)
    review(con, pending, "deaf", token(41), True)
    review(con, pending, "specialist", token(42), True)
    result = preflight(con)
    assert result["known_train_classes"] == result["coverage_gaps"]["dev"]["missing_known"] == 1
    cross_split = save(con, metadata(8), frames())
    review(con, cross_split, "deaf", token(41), True)
    review(con, cross_split, "specialist", token(42), True)
    assert preflight(con)["cross_split_duplicates"] == 1
    with pytest.raises(ValueError, match="Duplicate features"):
        benchmark(con)
