"""One loopback origin. Stateless text and single-flight local inference."""

import asyncio
import json
import os
import re
import threading
from collections import deque
from pathlib import Path
from time import monotonic, perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ai import awareness, local_voice
from ai.cost_policy import ZERO_COST
from ai.dialect import analyze, examples
from ai.hybrid.budget import Ledger
from ai.hybrid.config import Limits, Settings
from ai.hybrid.engine import Hybrid, Policy
from ai.hybrid.providers import ProviderError, Providers
from ai.integrity import verify
from ai.local_engine import LocalText, interpret, speech_backend
from ai.review import eligible, glossary, suggest
from ai.speech import MAX_BYTES, AudioError, decode
from benchmarks.hybrid import read_comparison
from visualsign.routes import mount as mount_visual_sign

app = FastAPI(title="SADA AI", version="0.6.0", docs_url=None, redoc_url=None)


def build_engine():
    return speech_backend()


engine = build_engine()
window = deque()


def available(now):
    while window and window[0] <= now - 60:
        window.popleft()
    if len(window) >= 100:
        return False
    window.append(now)
    return True


slot = threading.Lock()
ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"
settings = Settings(limits=Limits(daily=0, chat=0, daily_calls=0, chat_calls=0))
local_text = LocalText(enabled=os.getenv("SADA_LOCAL_TEXT") == "1")
hybrid = Hybrid(
    settings, Providers(settings), Ledger(ROOT / "private" / "hybrid" / "usage.db", settings.limits)
)


def policy(request):
    try:
        return Policy.from_headers(request.headers)
    except ValueError:
        raise HTTPException(422, "إعداد المحرك غير صالح.") from None


class Phrase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    context: str = Field(default="", max_length=400)
    text: str = Field(min_length=1, max_length=400)


@app.middleware("http")
async def local_only(req: Request, call_next):
    origin = req.headers.get("origin")
    if (origin and origin != "http://" + req.headers["host"]) or req.headers.get("sec-fetch-site") in (
        "cross-site",
        "same-site",
    ):
        return JSONResponse({"detail": "طلب من مصدر آخر."}, 403)
    if req.method == "POST" and req.headers.get("x-sada") != "1":
        return JSONResponse({"detail": "استخدم واجهة صدى المحلية."}, 403)
    if req.method == "POST" and not available(monotonic()):
        return JSONResponse(
            {"detail": "طلبات كثيرة، حاول بعد دقيقة."}, 429, headers={"Retry-After": "60"}
        )
    res = await call_next(req)
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Permissions-Policy": "camera=(), microphone=(self), geolocation=()",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        }
    )
    return res


app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


async def bounded(req, kind, limit):
    if req.headers.get("content-type", "").split(";")[0].lower() != kind:
        raise HTTPException(415, "نوع المحتوى غير مدعوم.")
    length = req.headers.get("content-length")
    if length is not None and (not re.fullmatch(r"[0-9]{1,10}", length) or int(length) > limit):
        raise HTTPException(413, "حجم الطلب يتجاوز الحد.")
    data = bytearray()
    try:
        async with asyncio.timeout(15):
            async for part in req.stream():
                if len(data) + len(part) > limit:
                    raise HTTPException(413, "حجم الطلب يتجاوز الحد.")
                data.extend(part)
    except TimeoutError:
        raise HTTPException(408, "انتهت مهلة الاستلام.") from None
    return bytes(data)


@app.get("/api/health")
async def health():
    return {
        "ready": engine.ready and not engine.failed,
        "sound": awareness.ready(),
        "version": app.version,
        "device": engine.device,
        "loaded": engine.model is not None,
        "profile": engine.profile,
        "model": ("whisper.cpp Small" if engine.name == "cpp" else f"Whisper {engine.name.title()}")
        + " · "
        + engine.precision.upper()
        + " / "
        + engine.device.upper(),
    }


@app.get("/api/examples")
async def dictionary():
    return examples()


@app.post(
    "/api/analyze",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": Phrase.model_json_schema()}},
        }
    },
)
async def translate(request: Request):
    """Return original, simplified, status, rule, entities and review warnings."""
    try:
        phrase = Phrase.model_validate_json(await bounded(request, "application/json", 4096))
    except ValidationError:
        raise HTTPException(422, "أدخل عبارة من ١ إلى ٤٠٠ محرف.") from None
    options = policy(request)
    if local_text.enabled and not hybrid.settings.enabled:
        result = await run_in_threadpool(interpret, local_text, phrase.text, phrase.context)
        return {
            **result,
            "routing": {
                "mode": options.mode,
                "selected": "local",
                "reason": "zero_cost" if options.mode != "local" else None,
            },
        }
    return await hybrid.text(phrase.text, phrase.context, options)


class Review(Phrase):
    proposed: str = Field(min_length=1, max_length=400)


@app.get("/api/v3/engines")
async def engines(request: Request):
    return {
        **await hybrid.status(policy(request).session),
        "local_ready": engine.ready and not engine.failed,
        "zero_cost": ZERO_COST and not hybrid.settings.enabled,
        "local_voice": local_voice.ready(),
        "local_reviewer": local_text.enabled,
        "comparison": await run_in_threadpool(read_comparison),
    }


class Spoken(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=140)


@app.post("/api/v3/tts")
async def tts(request: Request):
    try:
        spoken = Spoken.model_validate_json(await bounded(request, "application/json", 2048))
    except ValidationError:
        raise HTTPException(422, "أدخل نصاً لا يتجاوز ١٤٠ محرفاً للنطق.") from None
    options = policy(request)
    if not hybrid.settings.enabled:
        try:
            audio = await run_in_threadpool(local_voice.speak, spoken.text)
        except ProviderError as error:
            return JSONResponse({"status": str(error)}, status_code=503)
        return Response(audio, media_type="audio/wav", headers={"X-Sada-Provider": local_voice.SOURCE})
    audio, route = await hybrid.tts(spoken.text, options)
    if audio is None:
        return JSONResponse({"status": route}, status_code=503)
    return Response(audio, media_type="audio/wav", headers={"X-Sada-Provider": route})


@app.post("/api/v2/verify")
async def integrity(request: Request):
    try:
        case = Review.model_validate_json(await bounded(request, "application/json", 8192))
    except ValidationError:
        raise HTTPException(422, "بيانات المراجعة غير صالحة.") from None
    return verify(case.text, case.proposed, case.context)


@app.get("/api/v2/results")
def results():
    root = WEB.parents[1] / "reports"
    data = {}
    for path in [root / "language.json", *sorted((root / "v2").glob("*.json"))]:
        if path.stem not in (
            "language",
            "frozen",
            "sound",
            "transfer",
            "quality",
            "language-final",
            "asr-legacy",
            "asr-greedy",
            "asr-neutral",
            "asr-padded",
            "asr-turbo",
            "asr-metal",
            "asr-balanced",
        ):
            continue
        if path.exists():
            obj = json.loads(path.read_text())
            data[path.stem] = {
                key: v
                for key, v in obj.items()
                if key not in {"hybrid_predictions", "error_row_ids_1based"}
                and (key in {"intent", "negation"} or not isinstance(v, list))
            }
            if path.stem == "transfer":
                for value in data[path.stem].values():
                    value.pop("rows", None)
    local = root / "v5" / "summary.json"
    if local.is_file():
        data["local_v5"] = json.loads(local.read_text())
    return data


@app.post("/api/sound")
async def sound(request: Request):
    try:
        audio = decode(await bounded(request, "audio/wav", 132096), allow_silence=True)
        if len(audio) > 64000:
            raise AudioError("مقطع أطول من أربع ثوان.")
        return {"scores": await run_in_threadpool(awareness.scores, audio)}
    except AudioError as e:
        raise HTTPException(422, str(e)) from None
    except Exception:
        raise HTTPException(503, "تعذّر تشغيل مصنف الأصوات.") from None


def infer(samples, final):
    if not slot.acquire(timeout=6):
        raise HTTPException(429, "المحرك مشغول حالياً. أعد المحاولة.")
    try:
        try:
            text, ms = engine.transcribe(samples)
        except (RuntimeError, OSError, ValueError):
            if engine.device not in ("mps", "mlx"):
                raise
            engine.fallback()
            text, ms = engine.transcribe(samples)
        engine.failed = False
        suggestion = None
        if final and engine.name == "small" and eligible(text):
            try:
                second, extra = engine.transcribe(samples, hints=glossary())
                suggestion = suggest(text, second)
                ms = round(ms + extra, 2)
            except RuntimeError:
                pass  # Optional review may fail independently of primary inference.
        return text, ms, suggestion
    except Exception:
        engine.failed = True
        raise HTTPException(
            503, "تعذّر تشغيل المحرك المحلي. استخدم الكتابة أو تحقّق من ملفات النموذج."
        ) from None
    finally:
        slot.release()


@app.post(
    "/api/transcribe",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"audio/wav": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def speech(request: Request):
    """PCM16 mono 16 kHz, 0.25–30 seconds. Review the ASR text before reuse."""
    start = perf_counter()
    try:
        audio = await bounded(request, "audio/wav", MAX_BYTES)
        samples = decode(audio)
    except AudioError as err:
        raise HTTPException(422, str(err)) from None
    choices = policy(request)
    local_failure = None

    async def local():
        nonlocal local_failure
        try:
            text, ms, suggestion = await run_in_threadpool(
                infer, samples, request.headers.get("X-Sada-Review") == "1"
            )
            if not text or len(text) > 400 or re.search(r"(.)\1{9,}", text):
                return None
            return {**analyze(text), "asr_ms": ms, "suggestion": suggestion, "needs_confirmation": True}
        except HTTPException as exc:
            local_failure = exc
            return None

    result = await hybrid.speech(audio, len(samples) / 16_000, choices, local)
    if result is None:
        if local_failure is not None:
            raise local_failure
        raise HTTPException(422, "لم نحصل على عبارة واضحة. حاول مرة ثانية أو اكتب النص.")
    return {**result, "total_ms": round(1000 * (perf_counter() - start), 2), "needs_confirmation": True}


@app.get("/api/sample.wav", response_class=FileResponse)
async def sample(review: bool = False):
    path = WEB.parents[1] / "private" / ("review.wav" if review else "demo.wav")
    if not path.is_file():
        raise HTTPException(404, "شغّل make setup لتوليد عينة الاختبار.")
    return FileResponse(path, media_type="audio/wav")


mount_visual_sign(app, bounded)
app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
