from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image, ImageChops, ImageDraw

from server.app import create_app
from server.model import KLATCH_EXAMPLE
from server.render import MARGIN, encode_raw, font, render


def test_coffee_card_header_says_now_brewing():
    actual = render(KLATCH_EXAMPLE)
    expected = Image.new("1", actual.size, 1)
    ImageDraw.Draw(expected).text((MARGIN, 30), "NOW BREWING", font=font(16), fill=0, anchor="lt")
    region = (MARGIN, 25, 270, 55)
    difference = ImageChops.difference(actual.crop(region).convert("L"), expected.crop(region).convert("L"))
    assert difference.getbbox() is None


def test_coffee_example_is_public_bag_metadata_without_invented_dates(tmp_path):
    client = TestClient(create_app(tmp_path))
    response = client.get("/api/coffee-example")
    assert response.status_code == 200
    coffee = response.json()
    assert coffee["display_type"] == "coffee"
    assert coffee["coffee_name"] == "Rio Azul SHB EP"
    assert coffee["roaster"] == "Klatch Coffee"
    assert "Guatemala" in coffee["origin"]
    assert "Huehuetenango" in coffee["origin"]
    assert "Chimaltenango" in coffee["origin"]
    assert coffee["process"] == "Washed"
    assert coffee["producer"] == ""
    assert coffee["variety"] == ""
    assert coffee["roast_level"] == ""
    assert coffee["roast_date"] == ""
    assert coffee["brew_method"] == ""
    assert client.get("/api/layout").json()["title"] == "A quiet moment"
    assert not (tmp_path / "layout.json").exists()


def test_coffee_layout_saves_and_exports_matching_monochrome_frame(tmp_path):
    client = TestClient(create_app(tmp_path))
    coffee = client.get("/api/coffee-example").json()
    preview = client.post("/api/preview.png", json=coffee)
    assert preview.status_code == 200
    assert preview.content != client.get("/api/frame.png").content
    assert not (tmp_path / "layout.json").exists()

    saved = client.put("/api/layout", json=coffee)
    assert saved.status_code == 200
    assert saved.json() == coffee
    restarted = TestClient(create_app(tmp_path))
    assert restarted.get("/api/layout").json() == coffee
    png = restarted.get("/api/frame.png")
    raw = restarted.get("/api/frame.raw")
    assert png.status_code == raw.status_code == 200
    image = Image.open(BytesIO(png.content))
    assert image.size == (800, 480) and image.mode == "1"
    assert len(raw.content) == 48000
    assert raw.headers["content-length"] == "48000"
    assert raw.content == encode_raw(image)
    assert ImageChops.difference(image.convert("L"), Image.new("L", image.size, 255)).getbbox()


def test_changed_bag_fields_change_preview_without_saving(tmp_path):
    client = TestClient(create_app(tmp_path))
    coffee = client.get("/api/coffee-example").json()
    assert client.put("/api/layout", json=coffee).status_code == 200
    changed = {**coffee, "coffee_name": "Another bag", "roast_date": "2026-12-20"}
    preview = client.post("/api/preview.png", json=changed)
    assert preview.status_code == 200
    assert preview.content != client.get("/api/frame.png").content
    assert client.get("/api/layout").json() == coffee


def test_partial_coffee_payload_does_not_silently_gain_klatch_facts(tmp_path):
    client = TestClient(create_app(tmp_path))
    assert client.put("/api/layout", json={"display_type": "coffee"}).status_code == 422
    assert client.get("/api/layout").json()["title"] == "A quiet moment"


def test_empty_coffee_name_is_rejected_for_api_clients(tmp_path):
    client = TestClient(create_app(tmp_path))
    coffee = client.get("/api/coffee-example").json()
    for name in ("", "   "):
        assert client.put("/api/layout", json={**coffee, "coffee_name": name}).status_code == 422
    assert client.get("/api/layout").json()["title"] == "A quiet moment"


def test_invalid_coffee_cannot_replace_saved_layout(tmp_path):
    client = TestClient(create_app(tmp_path))
    coffee = client.get("/api/coffee-example").json()
    assert client.put("/api/layout", json=coffee).status_code == 200
    for changed in (
        {**coffee, "coffee_name": "x" * 121},
        {**coffee, "origin": "bad\x00control"},
        {**coffee, "brew_method": 12},
        {**coffee, "display_type": "other"},
        {**coffee, "unexpected": "x"},
    ):
        assert client.put("/api/layout", json=changed).status_code == 422
        assert client.post("/api/preview.png", json=changed).status_code == 422
    assert client.get("/api/layout").json() == coffee
