"""A new display type should need no changes to the frame API or firmware."""

from datetime import date
from io import BytesIO
from typing import Literal

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pydantic import BaseModel, ConfigDict, Field

from server.app import create_app
from server.displays import default_displays
from server.render import encode_raw


class QuoteCard(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    display_type: Literal["quote"] = "quote"
    quote: str = Field(max_length=100)


class DatedCard(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    display_type: Literal["dated"] = "dated"
    day: date


def render_dated(card: DatedCard) -> Image.Image:
    image = Image.new("1", (800, 480), 1)
    ImageDraw.Draw(image).text((30, 30), card.day.isoformat(), fill=0)
    return image


def render_quote(card: QuoteCard) -> Image.Image:
    image = Image.new("1", (800, 480), 1)
    ImageDraw.Draw(image).text((30, 30), card.quote, fill=0)
    return image


def test_registered_display_type_uses_existing_preview_save_and_frame_routes(tmp_path):
    displays = default_displays()
    displays.register("quote", QuoteCard, render_quote)
    client = TestClient(create_app(tmp_path, displays=displays))
    payload = {"display_type": "quote", "quote": "A new purpose"}

    preview = client.post("/api/preview.png", json=payload)
    assert preview.status_code == 200
    assert client.get("/api/layout").json()["title"] == "A quiet moment"
    assert not (tmp_path / "layout.json").exists()

    assert client.put("/api/layout", json=payload).json() == payload
    restarted = TestClient(create_app(tmp_path, displays=displays))
    assert restarted.get("/api/layout").json() == payload
    png = restarted.get("/api/frame.png")
    raw = restarted.get("/api/frame.raw")
    image = Image.open(BytesIO(png.content))
    assert image.size == (800, 480) and image.mode == "1"
    assert preview.content == png.content
    assert raw.status_code == 200 and raw.content == encode_raw(image)
    assert len(raw.content) == 48_000


def test_unknown_type_cannot_replace_a_saved_display(tmp_path):
    client = TestClient(create_app(tmp_path))
    original = client.get("/api/layout").json()
    assert client.put("/api/layout", json=original).status_code == 200
    for route, method in (("/api/layout", client.put), ("/api/preview.png", client.post)):
        assert method(route, json={"display_type": "unregistered", "quote": "Oops"}).status_code == 422
    assert client.get("/api/layout").json() == original


def test_legacy_coffee_payload_without_a_type_still_loads(tmp_path):
    client = TestClient(create_app(tmp_path))
    coffee = client.get("/api/coffee-example").json()
    untagged = {key: value for key, value in coffee.items() if key != "display_type"}
    assert client.put("/api/layout", json=untagged).status_code == 200
    assert client.get("/api/layout").json() == coffee


def test_missing_extension_preserves_saved_data_and_returns_503(tmp_path):
    displays = default_displays()
    displays.register("quote", QuoteCard, render_quote)
    client = TestClient(create_app(tmp_path, displays=displays))
    payload = {"display_type": "quote", "quote": "Keep this"}
    assert client.put("/api/layout", json=payload).status_code == 200
    saved = (tmp_path / "layout.json").read_bytes()

    without_extension = TestClient(create_app(tmp_path))
    for route in ("/api/layout", "/api/frame.png", "/api/frame.raw"):
        assert without_extension.get(route).status_code == 503
    assert (tmp_path / "layout.json").read_bytes() == saved


def test_extension_cannot_break_device_frame_format(tmp_path):
    displays = default_displays()
    displays.register("quote", QuoteCard, lambda _: Image.new("RGB", (20, 20)))
    client = TestClient(create_app(tmp_path, displays=displays), raise_server_exceptions=False)
    payload = {"display_type": "quote", "quote": "Wrong size"}
    assert client.post("/api/preview.png", json=payload).status_code == 500
    assert client.put("/api/layout", json=payload).status_code == 500
    assert not (tmp_path / "layout.json").exists()


def test_registered_date_field_can_save_and_reload(tmp_path):
    displays = default_displays()
    displays.register("dated", DatedCard, render_dated)
    client = TestClient(create_app(tmp_path, displays=displays), raise_server_exceptions=False)
    payload = {"display_type": "dated", "day": "2026-12-30"}
    assert client.post("/api/preview.png", json=payload).status_code == 200
    assert client.put("/api/layout", json=payload).status_code == 200
    assert TestClient(create_app(tmp_path, displays=displays)).get("/api/layout").json() == payload
