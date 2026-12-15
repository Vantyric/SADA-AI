"""Sensitivity probe on the SAME words with short vowels for the synthesizer.
This changes the input audio, not the recognizer. Do not pool it with primary results.
"""

import json
from pathlib import Path

from benchmarks.speech import SENTENCES, Engine, analyze, decode, metrics, synth, tokens, wav

READINGS = [
    "شْلُونَكْ عَيْنِي",
    "شْكُو مَاكُو",
    "بَاچِرْ تَعَالْ يَمِّي",
    "شْكَدْ حِسَابْ هَايْ",
    "دِيرْ بَالَكْ",
    "مَا أَگْدَرْ أَجِي",
    "السَّلَامُ عَلَيْكُمْ",
    "شُكْرًا جَزِيلًا",
    "صَبَاحُ الْخَيْرِ",
    "أُرِيدُ مَاءً",
    "السَّاعَةُ خَمْسَة",
    "أَيْنَ الْمُسْتَشْفَى",
]


def probe():
    rows = []
    model = Engine("small").load()
    model.transcribe(synth("تهيئة"))
    for ref, reading in zip(SENTENCES, READINGS, strict=True):
        assert tokens(ref) == tokens(reading)
        hyp, ms = model.transcribe(decode(wav(synth(reading))))
        rule = analyze(ref)["rule"]
        rows.append(
            dict(
                ref=ref,
                reading=reading,
                hyp=hyp,
                ms=ms,
                same_rule=(analyze(hyp)["rule"] == rule) if rule else None,
            )
        )
    return dict(
        variant="exploratory synthetic diacritics, includes demo phrase",
        overall=metrics(rows),
        rows=rows,
    )


if __name__ == "__main__":
    result = probe()
    Path("reports/vocalized.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(result["overall"])
