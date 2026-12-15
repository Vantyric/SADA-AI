"""Development speech only. No microphone, no remote service, no participant data."""

import wave
from ctypes import CFUNCTYPE, POINTER, c_int, c_short, c_void_p, create_string_buffer, string_at
from io import BytesIO

import av
import espeakng_loader as loader
import numpy as np

SENTENCES = [
    "شلونك عيني",
    "شكو ماكو",
    "باچر تعال يمي",
    "شكد حساب هاي",
    "دير بالك",
    "ما أگدر أجي",
    "السلام عليكم",
    "شكرا جزيلا",
    "صباح الخير",
    "أريد ماء",
    "الساعة خمسة",
    "أين المستشفى",
]


def synth(text, speed=140):
    lib = loader.load_library()
    rate = lib.espeak_Initialize(2, 0, loader.get_data_path().encode(), 0)
    if rate <= 0 or lib.espeak_SetVoiceByName(b"ar") != 0:
        raise RuntimeError("Arabic eSpeak NG missing")
    chunks = []

    @CFUNCTYPE(c_int, POINTER(c_short), c_int, c_void_p)
    def receive(p, n, events):
        if p and n:
            chunks.append(string_at(p, n * 2))
        return 0

    lib.espeak_SetSynthCallback(receive)
    lib.espeak_SetParameter(1, speed, 0)
    data = create_string_buffer(text.encode())
    code = lib.espeak_Synth(data, len(data), 0, 1, 0, 1, None, None)
    lib.espeak_Terminate()
    if code or not chunks:
        raise RuntimeError("Speech synthesis failed")
    samples = np.frombuffer(b"".join(chunks), dtype="<i2").reshape(1, -1)
    frame = av.AudioFrame.from_ndarray(samples, format="s16", layout="mono")
    frame.sample_rate = rate
    convert = av.AudioResampler(format="s16", layout="mono", rate=16000)
    return (
        np.concatenate(
            [f.to_ndarray().flatten() for f in convert.resample(frame) + convert.resample(None)]
        ).astype("float32")
        / 32768
    )


def wav(samples):
    buf = BytesIO()
    with wave.open(buf, "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        f.writeframes(np.clip(samples * 32768, -32768, 32767).astype("<i2").tobytes())
    return buf.getvalue()
