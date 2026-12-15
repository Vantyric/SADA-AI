"""One loopback origin. Stateless text and single-flight local inference."""

import asyncio
import json
import os
import platform
import re
import threading
from collections import deque
from pathlib import Path
from time import monotonic, perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ai import awareness
from ai.dialect import analyze, examples
from ai.integrity import verify
from ai.review import eligible, glossary, suggest
from ai.speech import MAX_BYTES, AudioError, Engine, decode

app = FastAPI(title="SADA AI", version="0.2.0", docs_url=None, redoc_url=None)


def build_engine():
    name = os.getenv("SADA_MODEL", "small")
    auto = platform.system() == "Darwin" and platform.machine() == "arm64" and name == "small"
    device = os.getenv("SADA_DEVICE", "mps" if auto else "cpu")
    runtime = Engine(name, device)
    runtime.profile = "balanced" if device == "mps" else "legacy"
    return runtime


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
WEB = Path(__file__).resolve().parents[1] / "apps" / "web"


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
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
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
        "version": "0.2.0",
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
    return analyze(phrase.text, phrase.context)


class Review(Phrase):
    proposed: str = Field(min_length=1, max_length=400)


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
        except RuntimeError:
            if engine.device != "mps":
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
        samples = decode(await bounded(request, "audio/wav", MAX_BYTES))
    except AudioError as err:
        raise HTTPException(422, str(err)) from None
    text, ms, suggestion = await run_in_threadpool(
        infer, samples, request.headers.get("X-Sada-Review") == "1"
    )
    if not text or len(text) > 400 or re.search(r"(.)\1{9,}", text):
        raise HTTPException(422, "لم نحصل على عبارة واضحة. حاول مرة ثانية أو اكتب النص.")
    return {
        **analyze(text),
        "asr_ms": ms,
        "suggestion": suggestion,
        "total_ms": round(1000 * (perf_counter() - start), 2),
        "needs_confirmation": True,
    }


@app.get("/api/sample.wav", response_class=FileResponse)
async def sample(review: bool = False):
    path = WEB.parents[1] / "private" / ("review.wav" if review else "demo.wav")
    if not path.is_file():
        raise HTTPException(404, "شغّل make setup لتوليد عينة الاختبار.")
    return FileResponse(path, media_type="audio/wav")


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
