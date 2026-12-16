"""Run under a per-process macOS sandbox denying outbound connections."""

import os
import socket
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from scripts.visual_fixture import make_library, make_video
from services.api import app, engine

try:
    socket.create_connection(("127.0.0.1", 9), timeout=1).close()
except PermissionError:
    pass
else:
    raise RuntimeError("Outbound block was not enforced")

with TestClient(app, base_url="http://localhost", headers={"X-Sada": "1"}) as client:
    response = client.post(
        "/api/transcribe",
        content=Path("private/demo.wav").read_bytes(),
        headers={"content-type": "audio/wav"},
    )
    assert response.status_code == 200, response.status_code
    assert response.json()["simplified"] == "هل هناك أخبار جديدة؟"
    assert client.post("/api/analyze", json={"text": "ما أگدر أجي"}).json()["safe"]
    status = client.get("/api/v3/engines").json()
    assert status["zero_cost"] and not status["enabled"]
    voice = client.post(
        "/api/v3/tts", json={"text": "الساعة الثالثة"}, headers={"X-Sada-Mode": "gemini"}
    )
    assert voice.status_code == 200 and voice.headers["X-Sada-Provider"] == "espeak-ng-ar"
    assert voice.content.startswith(b"RIFF")
    with TemporaryDirectory(prefix="sada-offline-") as folder:
        temp = Path(folder)
        source = temp / "synthetic.mp4"
        make_video(source)
        _, clip = make_library(temp / "vault", source)
        previous = os.environ.get("SADA_VISUAL_VAULT")
        os.environ["SADA_VISUAL_VAULT"] = str(temp / "vault")
        try:
            found = client.post(
                "/api/v4/sign/translate", json={"text": "ما أگدر أجي", "confirmed": True}
            )
            assert found.json()["variants"][0]["id"] == clip
            assert client.get(f"/api/v4/sign/media/{clip}").status_code == 200
        finally:
            if previous is None:
                os.environ.pop("SADA_VISUAL_VAULT", None)
            else:
                os.environ["SADA_VISUAL_VAULT"] = previous
    print(
        "Outbound denied. Local ASR, Iraqi text, Arabic TTS and visual sign fixture passed:",
        engine.device,
    )
