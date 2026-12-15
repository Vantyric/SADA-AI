"""One loopback origin. Stateless text and single-flight local inference."""

import asyncio
import os
import re
import threading
from pathlib import Path
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ai.dialect import analyze, examples
from ai.review import eligible, glossary, suggest
from ai.speech import MAX_BYTES, AudioError, Engine, decode

app = FastAPI(title="SADA AI", version="0.1.0", docs_url=None, redoc_url=None)
engine = Engine(os.getenv("SADA_MODEL", "small"))
slot = threading.Lock()
WEB = Path(__file__).resolve().parents[1] / "apps" / "web"


class Phrase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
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
        "ready": engine.ready,
        "model": ("whisper.cpp Small" if engine.name == "cpp" else f"Whisper {engine.name.title()}")
        + " · "
        + engine.precision.upper(),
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
    return analyze(phrase.text)


def infer(samples, final):
    if not slot.acquire(timeout=6):
        raise HTTPException(429, "المحرك مشغول حالياً. أعد المحاولة.")
    try:
        text, ms = engine.transcribe(samples)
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
