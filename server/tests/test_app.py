from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from server.app import create_app
from server.render import encode_raw


def client_for(path):
    return TestClient(create_app(path))


def test_saved_frame_matches_png_and_survives_restart(tmp_path):
    client = client_for(tmp_path)
    layout = {"title": "Board one", "body": "Line A\nLine B", "footer": "hello", "alignment": "center"}
    assert client.put("/api/layout", json=layout).json() == layout
    assert (tmp_path / "layout.json").is_file()
    restarted = client_for(tmp_path)
    assert restarted.get("/api/layout").json() == layout
    png = restarted.get("/api/frame.png")
    raw = restarted.get("/api/frame.raw")
    assert png.status_code == raw.status_code == 200
    assert png.headers["content-type"] == "image/png"
    assert raw.headers["content-type"] == "application/octet-stream"
    assert png.headers["cache-control"] == raw.headers["cache-control"] == "no-store"
    image = Image.open(BytesIO(png.content))
    assert image.size == (800, 480)
    assert image.mode == "1"
    assert raw.content == encode_raw(image)
    assert len(raw.content) == 48000


def test_preview_does_not_save(tmp_path):
    client = client_for(tmp_path)
    layout = client.get("/api/layout").json()
    changed = {**layout, "title": "Unsaved"}
    preview = client.post("/api/preview.png", json=changed)
    assert preview.status_code == 200
    assert preview.content != client.get("/api/frame.png").content
    assert client.get("/api/layout").json() == layout
    assert not (tmp_path / "layout.json").exists()


def test_invalid_inputs_cannot_replace_saved_layout(tmp_path):
    client = client_for(tmp_path)
    original = client.get("/api/layout").json()
    for changed in (
        {**original, "title": "x" * 121},
        {**original, "body": "x" * 2001},
        {**original, "alignment": "right"},
        {**original, "unknown": "unexpected"},
        {**original, "footer": "\x00"},
        {**original, "title": 123},
    ):
        assert client.put("/api/layout", json=changed).status_code == 422
        assert client.post("/api/preview.png", json=changed).status_code == 422
    assert client.get("/api/layout").json() == original
    assert not (tmp_path / "layout.json").exists()


def test_rejects_oversized_and_non_json_bodies(tmp_path):
    client = client_for(tmp_path)
    assert client.put("/api/layout", content=b" " * 8193, headers={"content-type": "application/json"}).status_code == 413
    assert client.put("/api/layout", content="not json", headers={"content-type": "text/plain"}).status_code == 415
    assert client.post("/api/preview.png", content=b" " * 8193, headers={"content-type": "application/json"}).status_code == 413


def test_corrupt_saved_layout_returns_explanatory_503_without_defaulting(tmp_path):
    saved = tmp_path / "layout.json"
    saved.write_text("{", encoding="utf-8")
    client = client_for(tmp_path)
    for route in ("/api/layout", "/api/frame.raw", "/api/frame.png"):
        response = client.get(route)
        assert response.status_code == 503
        assert "Saved layout unavailable" in response.json()["detail"]
    assert saved.read_text(encoding="utf-8") == "{"



def test_editor_served_with_controls(tmp_path):
    result = client_for(tmp_path).get("/")
    assert result.status_code == 200
    assert "text/html" in result.headers["content-type"]
    for label in ("Title", "Body", "Footer", "Alignment", "Save display", "frame.png"):
        assert label in result.text
