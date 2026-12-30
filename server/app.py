"""One saved e-paper layout. No scheduler, account system, or image upload."""

import json
import logging
import os
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ValidationError

from . import coffee_lookup
from .displays import DisplayRegistry, default_displays
from .model import KLATCH_EXAMPLE, Layout
from .render import encode_raw


MAX_BODY = 8192
HERE = Path(__file__).resolve().parent
LOGGER = logging.getLogger(__name__)
NO_CACHE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


def create_app(data_dir: Path | str | None = None, *, displays: DisplayRegistry | None = None) -> FastAPI:
    app = FastAPI(title="One-shot display", docs_url=None, redoc_url=None)
    registry = displays if displays is not None else default_displays()
    folder = Path(data_dir if data_dir is not None else os.environ.get("DATA_DIR", "./data"))
    saved = folder / "layout.json"

    def current() -> BaseModel:
        try:
            if not saved.exists():
                return Layout()
            # Never silently replace a corrupt/inaccessible saved layout with a default.
            return registry.parse(saved.read_bytes())
        except (OSError, ValueError, UnicodeError) as exc:
            LOGGER.error("Cannot read saved layout at %s (%s)", saved, type(exc).__name__)
            raise HTTPException(
                503, "Saved layout unavailable; check server logs and restore data/layout.json"
            ) from exc

    async def submitted(request: Request) -> BaseModel:
        if request.headers.get("content-type", "").split(";", 1)[0].lower() != "application/json":
            raise HTTPException(415, "Expected application/json")
        content = bytearray()
        async for chunk in request.stream():
            if len(chunk) > MAX_BODY - len(content):
                raise HTTPException(413, "JSON body exceeds 8192 bytes")
            content.extend(chunk)
        try:
            return registry.parse(bytes(content))
        except (ValueError, UnicodeError) as exc:
            detail = exc.errors(include_input=False, include_context=False) if isinstance(exc, ValidationError) else "Invalid display layout"
            raise HTTPException(422, detail) from exc

    def png(layout: BaseModel) -> Response:
        buffer = BytesIO()
        registry.render(layout).save(buffer, format="PNG")
        return Response(buffer.getvalue(), media_type="image/png", headers=NO_CACHE)

    @app.get("/")
    def editor() -> FileResponse:
        return FileResponse(HERE / "static" / "index.html", headers=NO_CACHE)

    @app.get("/api/coffee-example")
    def coffee_example() -> Response:
        return Response(KLATCH_EXAMPLE.model_dump_json(), media_type="application/json", headers=NO_CACHE)

    @app.get("/api/coffee-search")
    def coffee_search(q: str = Query(min_length=2, max_length=80)) -> Response:
        if len(q.strip()) < 2:
            raise HTTPException(422, "Enter at least two search characters")
        try:
            result = coffee_lookup.search_coffees(q.strip())
        except (coffee_lookup.LookupUnavailable, coffee_lookup.LookupNotFound) as exc:
            raise HTTPException(502, "Coffee catalogue unavailable; try again later") from exc
        return Response(json.dumps(result, ensure_ascii=False), media_type="application/json", headers=NO_CACHE)

    @app.get("/api/coffee-lookup/{identity}")
    def coffee_detail(identity: UUID) -> Response:
        try:
            result = coffee_lookup.lookup_coffee(identity)
        except coffee_lookup.LookupNotFound as exc:
            raise HTTPException(404, "Coffee listing no longer available") from exc
        except coffee_lookup.LookupUnavailable as exc:
            raise HTTPException(502, "Coffee catalogue unavailable; try again later") from exc
        return Response(json.dumps(result, ensure_ascii=False), media_type="application/json", headers=NO_CACHE)

    @app.get("/api/layout")
    def get_layout() -> Response:
        return Response(current().model_dump_json(), media_type="application/json", headers=NO_CACHE)

    @app.put("/api/layout")
    async def save_layout(request: Request) -> Response:
        layout = await submitted(request)
        # A broken extension must not replace the last frame the device can fetch.
        registry.render(layout)
        folder.mkdir(parents=True, exist_ok=True)
        # Replace atomically: failed writes leave the previous display intact.
        temp_path = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, prefix=".layout-", delete=False) as temp:
                temp_path = Path(temp.name)
                json.dump(layout.model_dump(mode="json"), temp, ensure_ascii=False)
                temp.flush()
                os.fsync(temp.fileno())
            os.replace(temp_path, saved)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
        return Response(layout.model_dump_json(), media_type="application/json", headers=NO_CACHE)

    @app.post("/api/preview.png")
    async def preview(request: Request) -> Response:
        return png(await submitted(request))

    @app.get("/api/frame.png")
    def frame_png() -> Response:
        return png(current())

    @app.get("/api/frame.raw")
    def frame_raw() -> Response:
        return Response(encode_raw(registry.render(current())), media_type="application/octet-stream", headers=NO_CACHE)

    return app


app = create_app()
