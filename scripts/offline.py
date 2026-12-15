"""Run under a per-process macOS sandbox denying outbound connections."""

import socket
from pathlib import Path

from fastapi.testclient import TestClient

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
    print("Outbound connection denied. Local ASR, dialect text and Arabic TTS passed:", engine.device)
