"""Price and rehearse v0.4 synthetic validation. No cloud inference entry point."""

import argparse
import hashlib
import json
from time import perf_counter

from ai.dialect import analyze
from ai.hybrid.config import load_settings
from ai.hybrid.providers import Providers, estimate
from ai.speech import decode
from benchmarks.hybrid import evaluate
from benchmarks.synthesis import synth, wav

ASR_REFERENCE = "ما أگدر أجي باچر. موعدي الساعة ثلاثة."
TEXT_SOURCE = "ما أگدر أجي باچر"
TTS_SOURCE = "موعدي الساعة الثالثة."
LOCAL_CEILING = 100_000
RETRY_SLOTS = 2


def fixture():
    return wav(synth(ASR_REFERENCE))


def quote(audio, models):
    duration = len(decode(audio)) / 16000
    items = [
        {
            "provider": provider,
            "task": task,
            "model": model,
            "reserve_micro_usd": estimate(
                provider,
                task,
                model,
                text=TEXT_SOURCE if task == "text" else TTS_SOURCE if task == "tts" else "",
                seconds=duration if task == "asr" else 0,
            ),
        }
        for (provider, task), model in models.items()
    ]
    six = sum(i["reserve_micro_usd"] for i in items)
    with_retries = six + RETRY_SLOTS * max(i["reserve_micro_usd"] for i in items)
    return {
        "scope": "fixed synthetic fixture only",
        "fixture_sha256": hashlib.sha256(audio).hexdigest(),
        "duration_seconds": duration,
        "planned_requests": len(items),
        "retry_slots": RETRY_SLOTS,
        "initial_reserve_micro_usd": six,
        "worst_case_reserve_micro_usd": with_retries,
        "proposed_ceiling_micro_usd": LOCAL_CEILING,
        "fits_proposed_ceiling": with_retries <= LOCAL_CEILING,
        "line_items": items,
        "live_inference_requests": 0,
    }


def local_only(audio):
    from services.api import build_engine

    engine = build_engine().load()
    samples = decode(audio)
    engine.transcribe(samples)
    start = perf_counter()
    transcript, _ = engine.transcribe(samples)
    ms = (perf_counter() - start) * 1000
    result = evaluate([{"ref": ASR_REFERENCE, "text": transcript, "ms": ms, "cost": 0}], "local")
    result.pop("review_required")  # The raw Whisper harness does not exercise UI confirmation.
    return {
        "profile": engine.profile,
        "sample_scope": "one generated eSpeak NG utterance",
        "metrics": result,
        "synthetic_transcript": transcript,
        "local_text_result": analyze(TEXT_SOURCE)["simplified"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="Measure the fixed clip on local Whisper")
    args = parser.parse_args()
    audio = fixture()
    providers = Providers(load_settings())
    models = {
        (p, t): providers.model(p, t) for p in ("openai", "gemini") for t in ("asr", "text", "tts")
    }
    result = quote(audio, models)
    if args.local:
        result["local_smoke"] = local_only(audio)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
