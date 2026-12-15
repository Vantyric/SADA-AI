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
    print("Outbound connection denied, synthetic audio and text passed:", engine.device)
