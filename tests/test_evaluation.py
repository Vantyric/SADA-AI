import hashlib
import json
from types import SimpleNamespace

import numpy as np
import pytest

from ai.decoding import prepare, transcribe
from benchmarks.natural import evaluate
from benchmarks.synthesis import wav


def test_benchmark_privacy(tmp_path):
    rows = []
    for i, split in enumerate(["train", "validation", "test"], 1):
        uid = str(i) * 32
        audio = wav(np.sin(np.arange(16000) * i / 100))
        rows.append(
            dict.fromkeys(["participant_id", "sample_id", "source_id", "session_id", "consent_id"], uid)
            | dict(
                sha256=hashlib.sha256(audio).hexdigest(),
                consent="granted",
                expires="2099-12-01",
                region="central",
                reviewer_id="e" * 32,
                review="transcript_checked",
                modality="speech",
                split=split,
                permission="local_train" if i == 1 else "local_evaluate",
            )
        )
    path = tmp_path / (uid + ".wav")
    path.write_bytes(audio)
    (tmp_path / "inventory.jsonl").write_text("\n".join(map(json.dumps, rows)))
    (tmp_path / "references.json").write_text(json.dumps({uid: "مراجعة"}))
    model = SimpleNamespace(transcribe=lambda *a, **k: ([SimpleNamespace(text="مراجعة")], None))
    result = evaluate(tmp_path, "test", "legacy", load_model=lambda _: model)
    assert result["scores"]["raw"]["wer"] == 0
    assert uid not in str(result) and "مراجعة" not in str(result)
    path.write_bytes(audio + b"x")
    with pytest.raises(ValueError, match="Hash mismatch"):
        evaluate(tmp_path, "test", "legacy", load_model=lambda _: pytest.fail())


def test_prompt_echo():
    model = SimpleNamespace(
        transcribe=lambda *a, **k: ([SimpleNamespace(text="حوار قصير باللهجة العراقية.")], None)
    )
    assert transcribe(model, np.zeros(16000), "balanced") == ""
    assert len(prepare(np.zeros(16000), "padded")) == 25600
    with pytest.raises(ValueError):
        prepare(np.ones(5), "unknown")
