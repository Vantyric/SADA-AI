"""Local-first routing, explicit destination consent, and review-only alternatives."""

import asyncio
import re
import sqlite3
from dataclasses import asdict, dataclass
from time import monotonic, perf_counter

from ai.dialect import analyze
from ai.hybrid.budget import BudgetDenied
from ai.hybrid.errors import ProviderError
from ai.hybrid.providers import estimate
from ai.hybrid.signals import SENSITIVE, ambiguous, details
from ai.integrity import MESSAGES, verify

CLOUD = ("openai", "gemini")
MODES = ("local", "openai", "gemini", "hybrid")
SESSION = re.compile(r"[a-f0-9]{32}")


@dataclass(frozen=True)
class Policy:
    mode: str = "local"
    session: str = ""
    allowed: tuple[str, ...] = ()
    compare: bool = False
    gemini_nonpersonal: bool = False

    @classmethod
    def from_headers(cls, headers):
        mode = headers.get("X-Sada-Mode", "local")
        session = headers.get("X-Sada-Session", "")
        allowed = tuple(x for x in headers.get("X-Sada-Cloud", "").split(",") if x)
        compare = headers.get("X-Sada-Compare", "0")
        nonpersonal = headers.get("X-Sada-Gemini-Nonpersonal", "0")
        if (
            mode not in MODES
            or session
            and not SESSION.fullmatch(session)
            or any(p not in CLOUD for p in allowed)
            or len(allowed) != len(set(allowed))
            or compare not in ("0", "1")
            or nonpersonal not in ("0", "1")
        ):
            raise ValueError("Invalid routing settings")
        return cls(mode, session, allowed, compare == "1", nonpersonal == "1")

    def permits(self, provider):
        return (
            bool(SESSION.fullmatch(self.session))
            and provider in self.allowed
            and (self.mode in (provider, "hybrid"))
        )


def annotate(
    result,
    policy,
    selected="local",
    attempts=(),
    candidates=(),
    flags=(),
    reason=None,
    *,
    confirmation=False,
):
    result = dict(result)
    result["routing"] = {
        "mode": policy.mode,
        "selected": selected,
        "attempts": list(attempts),
        "reason": reason,
    }
    result["alternatives"] = list(candidates)
    if confirmation or flags:
        result["needs_confirmation"] = True
    if flags:
        result["safe"] = False
        result["status"] = "review"
        result["risk"] = "high"
        result["flags"] = list(dict.fromkeys([*result.get("flags", []), *flags]))
        result["issues"] = list(
            dict.fromkeys([*result.get("issues", []), *(MESSAGES[f] for f in flags)])
        )
    return result


class Hybrid:
    def __init__(self, settings, providers, ledger):
        self.settings = settings
        self.providers = providers
        self.ledger = ledger
        self._pause_until = {}

    def _gemini_allowed(self, policy, provider):
        return provider != "gemini" or policy.gemini_nonpersonal or self.settings.gemini_paid_project

    def _ready(self, policy):
        return [
            p
            for p in CLOUD
            if self.settings.enabled
            and self.settings.keys.get(p)
            and policy.permits(p)
            and self._gemini_allowed(policy, p)
        ]

    def _blocked(self, policy):
        if policy.mode == "local":
            return None
        if not self.settings.enabled:
            return self.settings.issue or "disabled"
        if not any(policy.permits(p) for p in CLOUD):
            return "consent_required"
        if policy.permits("gemini") and not self._gemini_allowed(policy, "gemini"):
            return "gemini_nonpersonal_required"
        return "unconfigured"

    def _reserve_cost(self, provider, task, text, context, seconds):
        return estimate(provider, task, self.providers.model(provider, task), text + context, seconds)

    async def _order(self, policy, task, *, text="", context="", seconds=0.0):
        ready = self._ready(policy)
        if len(ready) < 2:
            return ready
        try:
            last = await asyncio.to_thread(self.ledger.last, task)
        except (sqlite3.Error, OSError):
            last = {}

        def preference(provider):
            status = last.get(provider, {})
            # Known recent failures are less useful. Prefer a purpose-built ASR
            # when both are available. A meaningful price difference beats stale timing.
            asr_fit = task == "asr" and provider != "openai"
            price = self._reserve_cost(provider, task, text, context, seconds)
            return (
                self._pause_until.get(provider, 0) > monotonic(),
                status.get("outcome") not in (None, "ok"),
                asr_fit,
                price // 100,
                status.get("ms") if status.get("task") == task and status.get("ms") is not None else 0,
                price,
                provider,
            )

        return sorted(ready, key=preference)

    async def _call(
        self, policy, provider, task, attempts, *, text="", context="", audio=b"", seconds=0.0
    ):
        if (
            not policy.permits(provider)
            or not self.settings.enabled
            or not self.settings.keys.get(provider)
            or not self._gemini_allowed(policy, provider)
        ):
            return None
        if self._pause_until.get(provider, 0) > monotonic():
            attempts.append({"provider": provider, "status": "cooldown"})
            return None
        reserved = self._reserve_cost(provider, task, text, context, seconds)
        if any(key and (key in text or key in context) for key in self.settings.keys.values()):
            attempts.append({"provider": provider, "status": "sensitive"})
            return None
        start = perf_counter()
        try:
            ticket = await asyncio.to_thread(
                self.ledger.reserve, policy.session, provider, task, reserved
            )
        except (BudgetDenied, sqlite3.Error, OSError) as e:
            attempts.append(
                {
                    "provider": provider,
                    "status": "limit" if isinstance(e, BudgetDenied) else "ledger_unavailable",
                }
            )
            return None
        result = None
        outcome = "interrupted"
        try:
            result = await self.providers.call(
                provider, task, text=text, context=context, audio=audio, seconds=seconds
            )
            if isinstance(result.value, str) and any(
                key and key in result.value for key in self.settings.keys.values()
            ):
                result = None
                outcome = "bad_response"
            else:
                outcome = "ok"
        except ProviderError as exc:
            outcome = str(exc)
            if outcome == "rate_limited":
                self._pause_until[provider] = monotonic() + (exc.retry_after or 15)
            elif outcome == "unavailable" and exc.retry_after:
                self._pause_until[provider] = monotonic() + exc.retry_after
        finally:
            ms = round((perf_counter() - start) * 1000)
            try:
                await asyncio.to_thread(
                    self.ledger.complete, ticket, result.cost if result else None, outcome, ms
                )
            except (sqlite3.Error, OSError):
                # The charge remains reserved when reconciliation fails.
                pass
            attempts.append({"provider": provider, "status": outcome, "ms": ms})
        return result

    async def text(self, text, context, policy):
        local = analyze(text, context)
        if policy.mode == "hybrid" and (not ambiguous(local) or SENSITIVE.search(text + " " + context)):
            return annotate(local, policy, reason="local_preferred")
        order = await self._order(policy, "text", text=text, context=context)
        if not order:
            return annotate(local, policy, reason=self._blocked(policy))
        attempts, alternatives, flags = [], [], []
        selected = "local"
        answer = local
        for provider in order[: 2 if policy.compare and policy.mode == "hybrid" else 1]:
            proposed = await self._call(policy, provider, "text", attempts, text=text, context=context)
            if not proposed:
                # A failed request falls back locally. It does not fan out automatically.
                break
            checked = verify(text, proposed.value, context)
            if checked["safe"] and not proposed.uncertain and not alternatives:
                selected, answer = provider, {**local, "simplified": proposed.value}
                break
            flags.extend(checked["flags"])
            if proposed.uncertain:
                flags.append("ambiguity")
            if alternatives:
                flags.extend(details(alternatives[0]["text"], proposed.value))
            alternatives.append({"provider": provider, "task": "text", "text": proposed.value})
        return annotate(
            answer,
            policy,
            selected,
            attempts,
            alternatives,
            flags,
            "local_review" if alternatives else ("fallback" if selected == "local" else None),
            confirmation=selected != "local" or bool(alternatives),
        )

    async def speech(self, audio, seconds, policy, local):
        async def local_result():
            return await local()

        first = None
        if policy.mode in ("local", "hybrid"):
            first = await local_result()
            if policy.mode == "local":
                return annotate(first, policy) if first else None
            if first and (not ambiguous(first) or SENSITIVE.search(first["original"])):
                return annotate(first, policy, reason="local_preferred")
        order = await self._order(policy, "asr", seconds=seconds)
        if not order:
            first = first if first is not None or policy.mode == "hybrid" else await local_result()
            return annotate(first, policy, reason=self._blocked(policy)) if first else None
        attempts, candidates, flags = [], [], []
        answer, selected = first, "local"
        for provider in order[: 2 if policy.compare and policy.mode == "hybrid" else 1]:
            transcript = await self._call(
                policy, provider, "asr", attempts, audio=audio, seconds=seconds
            )
            if not transcript:
                break
            result = analyze(transcript.value)
            if seconds > 1 and not re.search(r"\w", transcript.value):
                break
            checked = details(answer["original"], transcript.value) if answer else []
            if answer and checked:
                flags.extend(checked)
                candidates.append({"provider": provider, "task": "asr", "text": transcript.value})
            if answer is None:
                selected, answer = provider, {**result, "asr_ms": attempts[-1]["ms"], "suggestion": None}
            # A second cloud service is only permitted with separate comparison opt-in
            # and a disputed or unrecognized first cloud transcript.
            if not checked and not ambiguous(result) and not transcript.uncertain:
                break
        if answer is None and policy.mode != "hybrid":
            answer = await local_result()
        if answer is None:
            return None
        return annotate(
            answer,
            policy,
            selected,
            attempts,
            candidates,
            flags,
            "fallback"
            if selected == "local" and not candidates and all(a["status"] != "ok" for a in attempts)
            else None,
            confirmation=True,
        )

    async def tts(self, text, policy):
        order = await self._order(policy, "tts", text=text)
        attempts = []
        if not order:
            return None, self._blocked(policy) or "local"
        result = await self._call(policy, order[0], "tts", attempts, text=text)
        return (result.value, order[0]) if result else (None, attempts[-1]["status"])

    async def status(self, session):
        try:
            usage, last = await asyncio.gather(
                asyncio.to_thread(self.ledger.totals, session), asyncio.to_thread(self.ledger.last)
            )
            ledger_ok = True
        except (sqlite3.Error, OSError):
            usage, last, ledger_ok = {}, {}, False
        return {
            "enabled": self.settings.enabled,
            "gemini_paid_project": self.settings.gemini_paid_project,
            "issue": self.settings.issue,
            "ledger_ok": ledger_ok,
            "limits": asdict(self.settings.limits),
            "usage": {
                k: {"calls": v[0], "reserved_micro_usd": v[1], "estimated_micro_usd": v[2]}
                for k, v in usage.items()
            },
            "providers": {
                p: {
                    "configured": bool(self.settings.keys.get(p)),
                    "models": {t: self.providers.model(p, t) for t in ("text", "asr", "tts")},
                    "last": last.get(p),
                }
                for p in CLOUD
            },
        }
