import numpy as np
import pytest
from fastapi.testclient import TestClient

from ai import awareness
from ai.dialect import analyze
from benchmarks.iq import normalize, score
from benchmarks.synthesis import wav
from services import api


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api, "window", type(api.window)())
    with TestClient(api.app, base_url="http://localhost", headers={"X-Sada": "1"}) as c:
        yield c


def test_rate_and_recovery(client):
    for _ in range(100):
        assert client.post("/api/analyze", json={"text": "ما أگدر أجي باچر"}).status_code == 200
    assert client.post("/api/analyze", json={"text": "عيني"}).status_code == 429
    assert client.get("/api/health").status_code == 200
    assert api.available(api.monotonic() + 61)


def test_context_and_guard(client):
    assert (
        client.post("/api/analyze", json={"text": "شكد؟", "context": "الساعة"}).json()["simplified"]
        == "كم الساعة؟"
    )
    check = client.post(
        "/api/v2/verify", json={"text": "ما أگدر أجي باچر", "proposed": "أستطيع الحضور غداً."}
    ).json()
    assert not check["safe"] and "negation" in check["flags"]
    assert client.post("/api/v2/verify", json={"text": "no"}).status_code == 422


def test_measurements(client):
    res = client.get("/api/v2/results").json()
    assert res["asr-balanced"]["intent"] == [0, 18]
    assert "rows" not in res["asr-legacy"]
    assert res["language"]["systems"]["legacy"]["exact"] == 94


def test_normalization():
    assert normalize("گُلت چم؟ ١٥/١٢ ٣٫٢") == "گلت چم 15/12 3٫2"
    assert score([("ما اجيت", "اجيت")], "normalized")["wer"] == 0.5
    assert score([("گلت", "كلت")], "normalized")["wer"] == 1


@pytest.mark.parametrize("s", ["ما أحتاج قهوة", "شلونك عيني. دير بالك؟", "أريد مي. ما أريد مي"])
def test_after_review(s):
    r = analyze(s)
    assert not r["safe"] and r["simplified"] == s


def test_interrogative():
    assert analyze("شنو اسمك؟")["simplified"] == "ما اسمك؟"


def test_sound_route(client):
    def post(x):
        return client.post("/api/sound", content=wav(np.zeros(x)), headers={"content-type": "audio/wav"})

    assert post(65000).status_code == 422
    r = post(32000)
    if awareness.ready():
        assert max(r.json()["scores"].values()) < 0.35
    else:
        assert r.status_code == 503
