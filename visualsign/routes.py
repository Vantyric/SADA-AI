"""Same-origin lookups. Participant videos bypass the static service-worker cache."""

import sqlite3

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from .engine import translate
from .library import Library, configured_vault
from .schema import ClipID, Translate


def mount(app, bounded):
    def library():
        return Library(configured_vault())

    def status():
        rows = library().active()
        return {"phrases": len({m.phrase_id for _, m in rows}), "videos": len(rows), "camera": False}

    async def safe_call(function, *args):
        try:
            return await run_in_threadpool(function, *args)
        except (OSError, ValueError, sqlite3.Error):
            raise HTTPException(503, "تعذّر فتح مكتبة الإشارة المحلية.") from None

    @app.get("/api/v4/sign/status")
    async def sign_status():
        return await safe_call(status)

    @app.post("/api/v4/sign/translate")
    async def sign_translate(request: Request):
        try:
            phrase = Translate.model_validate_json(await bounded(request, "application/json", 4096))
        except ValidationError:
            raise HTTPException(422, "أدخل عبارة صالحة وسياقاً معروفاً.") from None
        return await safe_call(translate, library(), phrase)

    @app.get("/api/v4/sign/media/{clip}")
    async def sign_media(clip: ClipID, download: bool = False):
        asset = await safe_call(lambda: library().get(clip, download=download))
        if asset is None:
            raise HTTPException(404, "المقطع غير متاح.")
        path, mime = asset
        return FileResponse(
            path,
            media_type=mime,
            filename=f"sada-{clip}.{path.suffix.lstrip('.')}" if download else None,
            headers={"Cache-Control": "no-store", "Cross-Origin-Resource-Policy": "same-origin"},
        )
