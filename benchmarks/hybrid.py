"""Plan or run a paired, consent-gated speech evaluation. Default only plans cost."""

import argparse
import asyncio
import hashlib
import json
import os
import statistics
import sys
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from ai.cost_policy import ZERO_COST
from ai.dialect import analyze
from ai.hybrid.budget import Ledger
from ai.hybrid.config import ROOT, load_settings
from ai.hybrid.engine import CLOUD, Hybrid, Policy
from ai.hybrid.providers import Providers, estimate
from ai.quantities import polarity_count, quantities
from ai.speech import MAX_BYTES, decode
from benchmarks.iq import normalize, score
from datasets.validate_manifest import _parse, _read, validate

OUTPUT = ROOT / "private" / "hybrid" / "comparison.json"
SYSTEMS = ("local", *CLOUD, "hybrid")
MIN_SPEAKERS = 3


@dataclass(frozen=True)
class Clip:
    audio: bytes
    seconds: float
    reference: str


def json_read(file):
    if file.is_symlink():
        raise ValueError("Use regular inventory files")
    return json.loads(file.read_text(encoding="utf-8"), object_pairs_hook=_parse)


def load_clips(directory, split):
    directory = directory.resolve()
    if directory.is_relative_to(ROOT):
        raise ValueError("Use a protected directory outside the repository")
    inventory = directory / "inventory.jsonl"
    if inventory.is_symlink():
        raise ValueError("Invalid inventory")
    with inventory.open(encoding="utf-8") as stream:
        rows = list(_read(stream))
    validate(rows)
    refs = json_read(directory / "references.json")
    grants = json_read(directory / "cloud-permissions.json")
    selected = [r for r in rows if r["split"] == split and r["modality"] == "speech"]
    speakers = len({r["participant_id"] for r in selected})
    if not selected:
        raise ValueError("No clips in split")
    clips = []
    for row in selected:
        sample_id = row["sample_id"]
        grant = grants[sample_id]
        if (
            grant["consent_id"] != row["consent_id"]
            or grant["sha256"] != row["sha256"]
            or grant["purpose"] != "cloud_speech_evaluation"
            or set(grant["providers"]) != set(CLOUD)
            or not date.today()
            <= date.fromisoformat(grant["expires"])
            <= date.fromisoformat(row["expires"])
        ):
            raise ValueError("Missing, expired or mismatched provider-specific grant")
        file = directory / (sample_id + ".wav")
        ref = refs[sample_id]
        if file.is_symlink() or not file.is_file() or file.stat().st_size > MAX_BYTES:
            raise ValueError("Invalid audio")
        if not isinstance(ref, str) or not 1 <= len(ref.strip()) <= 400:
            raise ValueError("Invalid transcript")
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("Digest mismatch")
        clips.append(Clip(data, len(decode(data)) / 16_000, ref))
    return clips, speakers


def plan(durations, models):
    durations = list(durations)
    costs = {p: sum(estimate(p, "asr", models[p], seconds=d) for d in durations) for p in CLOUD}
    return {
        "clips": len(durations),
        "duration_seconds": round(sum(durations), 3),
        "requests": len(durations) * len(CLOUD),
        "reserve_by_provider_micro_usd": costs,
        "total_reserve_micro_usd": sum(costs.values()),
        "hybrid_extra_provider_requests": 0,
    }


def evaluate(rows, provider):
    pairs = [(r["ref"], r["text"]) for r in rows]
    out = score(pairs, "normalized")
    raw = score(pairs, "raw")
    supported = []
    for ref, hyp in pairs:
        expected, parsed = analyze(ref), analyze(hyp) if hyp else {}
        if expected.get("rule") and expected["status"] == "matched":
            supported.append(
                expected["rule"] == parsed.get("rule")
                and normalize(expected["simplified"]) == normalize(parsed.get("simplified", ""))
            )
    samples = [r["ms"] for r in rows]
    out.update(
        clips=len(rows),
        raw_wer=raw["wer"],
        raw_cer=raw["cer"],
        semantic_matches=sum(supported),
        semantic_total=len(supported),
        semantic_accuracy=sum(supported) / len(supported) if supported else None,
        p50_ms=round(statistics.median(samples), 2),
        p95_ms=round(sorted(samples)[max(0, (len(samples) * 95 + 99) // 100 - 1)], 2),
        cost_micro_usd=sum(r["cost"] for r in rows),
        failures=sum(not r["text"] for r in rows),
        failure_rate=sum(not r["text"] for r in rows) / len(rows),
        review_required=sum(bool(r.get("review")) for r in rows),
        timing="measured_requests_replayed_in_sequence" if provider == "hybrid" else "measured",
    )
    for field, signal in (("number", quantities), ("negation", polarity_count)):
        partitions = [(signal(ref), signal(hyp)) for ref, hyp in pairs]
        checks = [gold == parsed for gold, parsed in partitions if gold]
        out[field + "_introduced"] = sum(not gold and bool(parsed) for gold, parsed in partitions)
        out[field + "_match"] = sum(checks)
        out[field + "_total"] = len(checks)
        out[field + "_preservation"] = sum(checks) / len(checks) if checks else None
    return out


class OfflineReplay(Hybrid):
    def __init__(self, settings, providers, observations):
        super().__init__(settings, providers, self)
        self.observations = observations

    def last(self, task=None):
        return {}

    async def _call(self, policy, provider, task, attempts, **_kwargs):
        result, attempt, _cost = self.observations[provider]
        attempts.append(attempt)
        return result


async def run(clips, models, hybrid, local, session, comparison):
    rows = {p: [] for p in SYSTEMS}
    # Identical bytes sent once to each named provider. The route replay never uses network.
    for clip in clips:
        start = perf_counter()
        transcript = await local(clip.audio)
        local_ms = (perf_counter() - start) * 1000
        rows["local"].append(
            {"ref": clip.reference, "text": transcript or "", "cost": 0, "ms": local_ms}
        )
        observations = {}
        for provider in CLOUD:
            attempts = []
            policy = Policy(provider, session, (provider,))
            result = await hybrid._call(
                policy, provider, "asr", attempts, audio=clip.audio, seconds=clip.seconds
            )
            attempt = attempts[-1]
            if attempt["status"] in ("limit", "ledger_unavailable"):
                raise ValueError("Limits stopped the benchmark")
            amount = (
                result.cost
                if result and result.cost is not None
                else estimate(provider, "asr", models[provider], seconds=clip.seconds)
            )
            observations[provider] = result, attempt, amount
            rows[provider].append(
                {
                    "ref": clip.reference,
                    "text": result.value if result else "",
                    "cost": amount,
                    "ms": attempt["ms"],
                }
            )
        replay = OfflineReplay(hybrid.settings, hybrid.providers, observations)

        async def local_once(transcript=transcript):
            return analyze(transcript) if transcript else None

        output = await replay.speech(
            clip.audio, clip.seconds, Policy("hybrid", session, CLOUD, comparison), local_once
        )
        used = output["routing"]["attempts"] if output else None
        # If both local and cloud fail, the router attempts only its first provider.
        if used is None:
            attempted = (
                await replay._order(Policy("hybrid", session, CLOUD), "asr", seconds=clip.seconds)
            )[:1]
            used = [observations[p][1] for p in attempted]
        rows["hybrid"].append(
            {
                "ref": clip.reference,
                "text": output["original"] if output else "",
                "ms": local_ms + sum(a["ms"] for a in used),
                "cost": sum(observations[a["provider"]][2] for a in used),
                "review": bool(output and output.get("needs_confirmation")),
            }
        )
    return {p: evaluate(rows[p], p) for p in SYSTEMS}


def read_comparison(path=OUTPUT):
    """Return only allowlisted numeric aggregate fields to the browser."""
    try:
        if not path.is_file() or path.stat().st_size > 64_000:
            return None
        data = json_read(path)
        if data.get("dataset") != "natural_cloud_scoped" or data.get("speakers", 0) < MIN_SPEAKERS:
            return None
        models = {}
        for p in SYSTEMS:
            row = data["models"][p]
            if not isinstance(row["clips"], int) or row["clips"] < 1:
                return None
            fields = (
                "wer",
                "cer",
                "p50_ms",
                "p95_ms",
                "cost_micro_usd",
                "failure_rate",
                "semantic_accuracy",
                "number_preservation",
                "negation_preservation",
            )
            if not all(row[k] is None or type(row[k]) in (float, int) for k in fields):
                return None
            models[p] = {k: row[k] for k in (*fields, "clips")}
        return {"models": models}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path)
    parser.add_argument(
        "--example", action="store_true", help="Plan for 36 clips of 5 seconds, no calls"
    )
    parser.add_argument("--split", default="validation", choices=("validation", "test"))
    parser.add_argument("--frozen", action="store_true")
    parser.add_argument("--custodian-cleared", action="store_true")
    parser.add_argument("--execute", action="store_true", help="Actually send audio to both providers")
    parser.add_argument("--approved-micro-usd", type=int)
    parser.add_argument("--compare-on-conflict", action="store_true")
    args = parser.parse_args()
    if ZERO_COST and args.execute:
        parser.error("Paid or free-tier inference is disabled in v0.5.0")
    settings = load_settings()
    providers = Providers(settings)
    models = {p: providers.model(p, "asr") for p in CLOUD}
    if args.example:
        if args.execute:
            parser.error("Example is a price plan only")
        print(json.dumps(plan([5] * 36, models), indent=2))
        return
    if not args.directory or not args.custodian_cleared or (args.split == "test" and not args.frozen):
        parser.error("Provide a protected directory, custodian clearance and freeze the test protocol")
    try:
        clips, speakers = load_clips(args.directory, args.split)
        quote = plan((clip.seconds for clip in clips), models)
        print(json.dumps(quote, indent=2), flush=True)
        if not args.execute:
            return
        if (
            not settings.enabled
            or not settings.gemini_paid_project
            or not all(settings.keys.get(p) for p in CLOUD)
            or not args.approved_micro_usd
            or quote["total_reserve_micro_usd"] > args.approved_micro_usd
        ):
            raise ValueError(
                "Execution requires both keys, cloud enabled, approved cost, and a paid Gemini project"
            )
        from services.api import build_engine

        engine = build_engine()
        ledger = Ledger(OUTPUT.parent / "usage.db", settings.limits)
        used = ledger.totals("")["day"]
        if (
            quote["total_reserve_micro_usd"] > settings.limits.chat
            or quote["total_reserve_micro_usd"] + used[1] > settings.limits.daily
            or quote["requests"] > settings.limits.chat_calls
            or quote["requests"] + used[0] > settings.limits.daily_calls
        ):
            raise ValueError("Configured spending limits are below this plan")
        # Bind the study session independently to the authorized quote.
        ledger = Ledger(
            OUTPUT.parent / "usage.db",
            replace(settings.limits, chat=min(settings.limits.chat, args.approved_micro_usd)),
        )
        engine.load()

        async def local(audio):
            try:
                return (await asyncio.to_thread(engine.transcribe, decode(audio)))[0]
            except RuntimeError:
                return None

        result = asyncio.run(
            run(
                clips,
                models,
                Hybrid(settings, providers, ledger),
                local,
                uuid4().hex,
                args.compare_on_conflict,
            )
        )
        out = {
            "dataset": "natural_cloud_scoped",
            "date": date.today().isoformat(),
            "split": args.split,
            "speakers": speakers,
            "models": result,
            "providers": models,
            "local_profile": engine.profile,
            "compare": args.compare_on_conflict,
        }
        OUTPUT.parent.mkdir(mode=0o700, exist_ok=True)
        temp = OUTPUT.with_name(f".comparison-{uuid4().hex}.tmp")
        fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(out, f, indent=2)
        temp.replace(OUTPUT)
        print(json.dumps(out, indent=2))
    except Exception:
        print(
            "Study stopped. Verify consent, hashes, configuration, approved spend and remaining limits.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
