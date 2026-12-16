from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scripts.visual_fixture import approve, make_library, make_video, technical_entry
from services.api import app
from visualsign.engine import translate
from visualsign.library import Library
from visualsign.motion import Motion
from visualsign.schema import Translate


@pytest.fixture
def media(tmp_path):
    path = tmp_path / "geometry.mp4"
    make_video(path)
    return path


def phrase(value="ما أگدر أجي", *, context=None, confirmed=True):
    return Translate(text=value, source="speech", context=context, confirmed=confirmed)


def test_private_release_requires_two_distinct_reviews(tmp_path, media):
    library = Library(tmp_path / "vault")
    clip = library.add(media, technical_entry())
    assert translate(library, phrase(confirmed=False))["status"] == "confirmation_required"
    assert library.get(clip) is None and not library.active()
    with pytest.raises(ValueError, match="independent"):
        library.review(clip, "deaf", "fixture-signer", True)
    library.review(clip, "deaf", "fixture-deaf", True)
    assert library.get(clip) is None
    with pytest.raises(ValueError, match="distinct"):
        library.review(clip, "specialist", "fixture-deaf", True)
    library.review(clip, "specialist", "fixture-specialist", True)
    assert translate(library, phrase())["variants"][0]["id"] == clip
    assert library.get(clip) and library.get(clip, download=True) is None
    with library.connect(write=True) as db:
        db.execute("UPDATE clips SET metadata=replace(metadata,'fixture-rights','different-rights')")
    assert library.get(clip) is None
    approve(library, clip)
    library.retire(clip)
    assert library.get(clip) is None and not (library.media / f"{clip}.mp4").exists()


def test_guard_holds_unsupported_conflicting_and_expires(tmp_path, media):
    library, clip = make_library(tmp_path / "vault", media)
    for unsupported in ("أستطيع الحضور", "لا أستطيع الحضور غداً", "لا أستطيع الحضور؟"):
        assert translate(library, phrase(unsupported))["status"] == "unsupported"
    conflicting = library.add(
        media,
        technical_entry(
            phrase_id="test-number",
            meaning="أريد خمسة كتب",
            aliases=[{"text": "أريد ستة كتب"}],
        ),
    )
    approve(library, conflicting)
    assert translate(library, phrase("أريد ستة كتب")) == {"status": "clarify", "flags": ["number"]}
    expiry = technical_entry().rights.model_copy(update={"expires": date.today() - timedelta(days=1)})
    expired = library.add(media, technical_entry(rights=expiry))
    approve(library, expired)
    assert library.get(expired) is None
    assert library.get(clip)


def test_context_and_variants(tmp_path, media):
    library = Library(tmp_path / "vault")
    for variant in ("baghdad-test", "basra-test"):
        clip = library.add(
            media,
            technical_entry(
                variant=variant,
                category="services",
                aliases=[{"text": "ما أگدر أجي", "context": "services"}],
            ),
        )
        approve(library, clip)
    assert translate(library, phrase())["status"] == "clarify"
    assert translate(library, phrase(context="health"))["status"] == "unsupported"
    assert len(translate(library, phrase(context="services"))["variants"]) == 2
    competing = library.add(media, technical_entry(phrase_id="conflict"))
    approve(library, competing)
    assert translate(library, phrase(context="services"))["status"] == "clarify"


def test_routes_range_download_and_tampering(tmp_path, monkeypatch, media):
    monkeypatch.setenv("SADA_VISUAL_VAULT", str(tmp_path / "vault"))
    library, clip = make_library(tmp_path / "vault", media)
    permitted = technical_entry().rights.model_copy(update={"download": True})
    saved = library.add(media, technical_entry(rights=permitted))
    approve(library, saved)
    with TestClient(app, base_url="http://localhost", headers={"X-Sada": "1"}) as client:
        assert client.get("/api/v4/sign/status").json() == {"phrases": 1, "videos": 2, "camera": False}
        route = "/api/v4/sign/translate"
        response = client.post(route, json=phrase(confirmed=False).model_dump())
        assert response.json() == {"status": "confirmation_required"}
        body = client.post(route, json=phrase().model_dump()).json()
        assert {v["id"] for v in body["variants"]} == {clip, saved}
        assert "fixture-consent" not in str(body)
        url = f"/api/v4/sign/media/{clip}"
        asset = client.get(url, headers={"Range": "bytes=0-63"})
        assert asset.status_code == 206 and len(asset.content) == 64
        assert asset.headers["cache-control"] == "no-store"
        assert client.get(url + "?download=true").status_code == 404
        assert (
            "attachment"
            in client.get(f"/api/v4/sign/media/{saved}?download=true").headers["content-disposition"]
        )
        (library.media / f"{clip}.mp4").write_bytes(b"invalid")
        assert client.get(url).status_code == 404


def test_only_inline_video_and_valid_motion(tmp_path, media):
    library = Library(tmp_path / "vault")
    fake = tmp_path / "fake.mp4"
    fake.write_text("https://example.invalid/remote.mp4")
    with pytest.raises(ValueError, match="decode"):
        library.add(fake, technical_entry())
    assert not library.list_pending()
    assert not list(library.media.iterdir())
    path = Path(media)
    assert path.is_file()
    record = {
        "schema_version": "sada-rig-1",
        "consent_ref": "consent-id",
        "rights_ref": "rights-id",
        "reviewer_ref": "review-id",
        "frames": [
            dict(t=0.0, joints={"L_little3": (0.0, 0.0, 0.0, 1.0)}),
            dict(t=1.0, joints={"R_hand": (0.0, 0.0, 0.0, 1.0)}, face={"blink": 0.2}),
        ],
    }
    assert Motion.model_validate(record).frames[1].face["blink"] == 0.2
    record["frames"][1]["t"] = 0.0
    with pytest.raises(ValueError, match="advance"):
        Motion.model_validate(record)
