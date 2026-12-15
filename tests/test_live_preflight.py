import asyncio
import json
from datetime import UTC, datetime

import httpx
import pytest

from ai.dialect import analyze
from ai.hybrid.budget import Ledger
from ai.hybrid.config import Settings
from ai.hybrid.engine import Hybrid, Policy
from ai.hybrid.errors import classify, retry_seconds
from ai.hybrid.providers import Providers
from ai.hybrid.signals import details
from ai.integrity import verify
from ai.quantities import polarity_count, quantities
from benchmarks.hybrid import evaluate
from scripts.validation_plan import fixture, quote

SESSION = "d" * 32
PROVIDERS = ("openai", "gemini")


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("خمسة آلاف وثلاثمية", ["5300"]),
        ("ثمانية وعشرين", ["28"]),
        ("رقمي ٠٢", ["02"]),
        ("الساعة ٢:٣٠ بتأريخ ١٥/١٢", ["2:30", "15/12"]),
        ("دفعت ١٬٥٠٠ وباقي ٣٫٥", ["1500", "3.5"]),
        ("دفعت خمسة وباقي ٧", ["5", "7"]),
        ("دفعت ٧ وباقي خمسة", ["7", "5"]),
        ("الفرق −٢", ["-2"]),
        ("الفرق +٢", ["+2"]),
        ("مبلغ ألفين وثلاثة", ["2003"]),
        ("اثنعش وخمسة وثلاثين", ["12", "35"]),
        ("٢,٥", ["2,5"]),
    ],
)
def test_quantities(source, expected):
    assert quantities(source) == expected


def test_quantity_and_polarity_metrics():
    assert "number" not in details("دفعت ٥ دينار", "دفعت خمسة دينار")
    assert "number" in details("دفعت خمسة وباقي ستة", "دفعت ٦ وباقي ٥")
    assert polarity_count("ما اسمك؟") == polarity_count("شكو ماكو؟") == 0
    assert polarity_count("ما أگدر أجي") == polarity_count("لن أحضر") == 1
    results = evaluate(
        [
            {"ref": "ما أگدر أجي", "text": "لن أحضر", "ms": 2, "cost": 0},
            {"ref": "دفعت خمسة", "text": "دفعت ٥", "ms": 3, "cost": 0},
            {"ref": "شلونك", "text": "ما أگدر من ٦", "ms": 5, "cost": 0},
        ],
        "local",
    )
    assert results["number_preservation"] == results["negation_preservation"] == 1
    assert results["number_introduced"] == results["negation_introduced"] == 1


@pytest.mark.parametrize(
    ("phrase", "meaning"),
    [
        ("راح أتأخر عن الموعد باچر", "سأتأخر عن الموعد غداً."),
        ("ما راح ألحگ الموعد باچر", "لن أتمكن من اللحاق بالموعد غداً."),
        ("أجّلوا موعدي للخميس الساعة ثلاثة", "تأجل موعدي إلى الخميس الساعة ثلاثة."),
    ],
)
def test_unseen_appointment_patterns(phrase, meaning):
    assert analyze(phrase)["simplified"] == meaning
    assert verify(phrase, meaning)["safe"]


def test_appointment_changes_held():
    denied = verify("أجلوا موعدي للخميس الساعة ثلاثة", "تأجل موعدي إلى الخميس الساعة أربعة.")
    assert not denied["safe"] and "number" in denied["flags"]
    assert not verify("ما راح ألحگ الموعد باچر", "سألحق الموعد غداً.").get("safe")
    assert analyze("راح أتأخر عن الموعد باچر؟")["status"] != "matched"


@pytest.mark.parametrize(
    ("provider", "code", "expected"),
    [
        ("openai", "project_spend_limit_exceeded", "spend_limit"),
        ("openai", "credit_balance_exhausted", "billing_required"),
        ("openai", "insufficient_quota", "quota_or_billing"),
        ("openai", "time_for_secret_not_a_code", "rate_limited"),
        ("gemini", "BILLING_DISABLED", "billing_required"),
        ("gemini", "RATE_LIMIT_EXCEEDED", "rate_limited"),
    ],
)
def test_error_allowlist(provider, code, expected):
    error = {
        "code": code,
        "message": "some private raw diagnostic",
        "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": code}],
    }
    result = classify(provider, 429, json.dumps({"error": error}).encode(), "30")
    assert str(result) == expected and "private" not in repr(result)


def test_retry_after_parse():
    assert retry_seconds("15") == 15
    assert retry_seconds("Mon, 01 Jan 2024 00:01:00 GMT", datetime(2024, 1, 1, tzinfo=UTC)) == 60
    assert retry_seconds("bad or secret") is None
    assert retry_seconds("999999") == 86_400


def test_real_ledger_task_isolation(tmp_path):
    ledger = Ledger(tmp_path / "private" / "usage.db", Settings().limits)
    for task, status in [("asr", "ok"), ("text", "billing_required")]:
        ticket = ledger.reserve(SESSION, "openai", task, 500)
        ledger.complete(ticket, 150, status, 100)
    assert ledger.last()["openai"]["outcome"] == "billing_required"
    assert ledger.last("asr")["openai"]["outcome"] == "ok"
    assert ledger.last("tts") == {}


def test_retry_after_does_not_dispatch_second_provider(tmp_path):
    count = []

    def upstream(req):
        count.append(req.url.host)
        return httpx.Response(
            429, json={"error": {"code": "rate_limit_exceeded"}}, headers={"Retry-After": "60"}
        )

    settings = Settings(
        enabled=True, keys={"openai": "mock-only", "gemini": "mock-g"}, gemini_paid_project=True
    )
    ledger = Ledger(tmp_path / "private" / "usage.db", settings.limits)
    engine = Hybrid(settings, Providers(settings, httpx.MockTransport(upstream)), ledger)

    async def run():
        route = Policy("openai", SESSION, PROVIDERS, True)
        first = await engine.text("شلونك", "", route)
        second = await engine.text("شلونك", "", route)
        assert first["routing"]["attempts"][0]["status"] == "rate_limited"
        assert second["routing"]["attempts"][0]["status"] == "cooldown"
        assert first["simplified"] == second["simplified"]
        assert ledger.totals(SESSION)["session"][0] == 1

    asyncio.run(run())
    assert count == ["api.openai.com"]


def test_synthetic_quote_deterministic_and_no_network():
    providers = Providers(Settings())
    models = {(p, t): providers.model(p, t) for p in PROVIDERS for t in ("asr", "text", "tts")}
    result = quote(fixture(), models)
    assert result["planned_requests"] == 6 and result["retry_slots"] == 2
    assert result["initial_reserve_micro_usd"] == 51341
    assert result["worst_case_reserve_micro_usd"] == 92571
    assert result["fits_proposed_ceiling"] and result["live_inference_requests"] == 0
