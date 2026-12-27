"""Coffee lookup is optional, never changes the saved frame until Save."""
import io
import json
from unittest import TestCase

from fastapi.testclient import TestClient

from server.app import create_app
from server import coffee_lookup

RIO_ID = "4607dc3b-3d97-4414-a061-98e2e1ecda17"


def test_search_endpoint_returns_catalogue_results_without_saving(tmp_path, monkeypatch):
    def listing(path, params=None):
        assert path == "/coffees"
        assert params == {"q": "Rio Azul", "limit": 8}
        return {"results": [{
            "id": "4607dc3b-3d97-4414-a061-98e2e1ecda17",
            "title": "Guatemala Huehuetenango Rio Azul SHB EP",
            "roaster": "Klatch Coffee", "origin": "GT", "region": "Huehuetenango",
            "details_url": "https://oaztfhjtlfauzsnbwwde.supabase.co/functions/v1/agent-api/coffees/4607dc3b-3d97-4414-a061-98e2e1ecda17",
        }]}

    from server import coffee_lookup
    monkeypatch.setattr(coffee_lookup, "_request_json", listing)
    client = TestClient(create_app(tmp_path))
    response = client.get("/api/coffee-search", params={"q": "Rio Azul"})
    assert response.status_code == 200
    assert response.json() == {"results": [{
        "id": "4607dc3b-3d97-4414-a061-98e2e1ecda17",
        "coffee_name": "Guatemala Huehuetenango Rio Azul SHB EP",
        "roaster": "Klatch Coffee", "origin": "Guatemala · Huehuetenango",
        "source_url": "https://oaztfhjtlfauzsnbwwde.supabase.co/functions/v1/agent-api/coffees/4607dc3b-3d97-4414-a061-98e2e1ecda17",
    }]}
    assert response.headers["cache-control"] == "no-store"
    assert client.get("/api/layout").json()["title"] == "A quiet moment"
    assert not (tmp_path / "layout.json").exists()


def test_selected_listing_populates_only_catalogue_facts_and_never_the_bag_date(tmp_path, monkeypatch):
    def detail(path, params=None):
        assert path == f"/coffees/{RIO_ID}"
        assert params is None
        return {"id": RIO_ID, "title": "Guatemala Huehuetenango Rio Azul SHB EP",
                "roaster": {"name": "Klatch Coffee"},
                "origin": {"country": "GT", "region": "Huehuetenango", "producer": "Co-Op",
                           "variety": ["Bourbon", "Caturra"], "process": "washed"},
                "roast_level": "medium", "brew_target": "filter",
                "tasting_notes": ["caramel", "apricot", "baking spice"],
                "product_url": "https://klatchroasting.com/products/guatemala-huehuetenango-rio-azul-shb-ep"}

    monkeypatch.setattr(coffee_lookup, "_request_json", detail)
    client = TestClient(create_app(tmp_path))
    response = client.get(f"/api/coffee-lookup/{RIO_ID}")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    assert data["source_url"] == "https://klatchroasting.com/products/guatemala-huehuetenango-rio-azul-shb-ep"
    coffee = data["coffee"]
    assert coffee["coffee_name"] == "Guatemala Huehuetenango Rio Azul SHB EP"
    assert coffee["roaster"] == "Klatch Coffee"
    assert coffee["origin"] == "Guatemala · Huehuetenango"
    assert coffee["process"] == "washed"
    assert coffee["tasting_notes"] == "caramel · apricot · baking spice"
    assert all(coffee[field] == "" for field in ("producer", "variety", "roast_level", "roast_date", "brew_method"))
    assert client.get("/api/layout").json()["title"] == "A quiet moment"


def test_invalid_search_and_id_do_not_contact_provider(tmp_path, monkeypatch):
    monkeypatch.setattr(coffee_lookup, "_request_json", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("not called")))
    client = TestClient(create_app(tmp_path))
    for params in ({}, {"q": " "}, {"q": "x"}, {"q": "x" * 81}):
        assert client.get("/api/coffee-search", params=params).status_code == 422
    assert client.get("/api/coffee-lookup/not-an-id").status_code == 422


def test_unavailable_catalogue_returns_safe_error_without_changing_layout(tmp_path, monkeypatch):
    def down(*args, **kwargs):
        raise coffee_lookup.LookupUnavailable("private provider diagnostic")
    monkeypatch.setattr(coffee_lookup, "_request_json", down)
    client = TestClient(create_app(tmp_path))
    response = client.get("/api/coffee-search", params={"q": "Rio"})
    assert response.status_code == 502
    assert "private provider diagnostic" not in response.text
    assert client.get("/api/coffee-lookup/" + RIO_ID).status_code == 502
    assert not (tmp_path / "layout.json").exists()


def test_missing_or_unusable_detail_is_not_a_server_error(tmp_path, monkeypatch):
    client = TestClient(create_app(tmp_path))
    monkeypatch.setattr(coffee_lookup, "_request_json", lambda *args: {"id": RIO_ID, "title": ""})
    assert client.get("/api/coffee-lookup/" + RIO_ID).status_code == 502
    monkeypatch.setattr(coffee_lookup, "_request_json", lambda *args: (_ for _ in ()).throw(coffee_lookup.LookupNotFound()))
    assert client.get("/api/coffee-lookup/" + RIO_ID).status_code == 404


def test_missing_catalogue_search_is_an_outage_not_a_server_crash(tmp_path, monkeypatch):
    monkeypatch.setattr(coffee_lookup, "_request_json", lambda *args: (_ for _ in ()).throw(coffee_lookup.LookupNotFound()))
    assert TestClient(create_app(tmp_path)).get("/api/coffee-search", params={"q": "Rio"}).status_code == 502


def test_known_klatch_bag_keeps_verified_blend_and_notes_when_catalogue_lacks_them(tmp_path, monkeypatch):
    monkeypatch.setattr(coffee_lookup, "_request_json", lambda *args: {
        "id": RIO_ID, "title": "Guatemala Huehuetenango Rio Azul SHB EP",
        "roaster": {"name": "Klatch Coffee", "domain": "klatchcoffee.com"},
        "origin": {"country": "GT", "region": "Huehuetenango", "process": "washed"},
        "tasting_notes": None,
        "product_url": "https://klatchcoffee.com/products/guatemala-huehuetenango-rio-azul-shb-ep",
    })
    coffee = TestClient(create_app(tmp_path)).get("/api/coffee-lookup/" + RIO_ID).json()["coffee"]
    assert coffee["origin"] == "Guatemala · Huehuetenango + Chimaltenango"
    assert coffee["tasting_notes"] == "Caramel · Apricot · Baking spice"
    assert coffee["producer"] == coffee["variety"] == coffee["roast_level"] == ""


def test_search_transport_reuses_a_bounded_catalogue_response(monkeypatch):
    calls = []

    class Response(io.BytesIO):
        headers = type("Headers", (), {"get_content_type": lambda self: "application/json"})()

    class Opener:
        def open(self, request, timeout):
            calls.append((request.full_url, timeout))
            return Response(json.dumps({"results": []}).encode())

    monkeypatch.setattr(coffee_lookup.urllib.request, "build_opener", lambda *args: Opener())
    assert coffee_lookup._request_json("/coffees", {"q": "unique-test-search", "limit": 8}) == {"results": []}
    assert coffee_lookup._request_json("/coffees", {"q": "unique-test-search", "limit": 8}) == {"results": []}
    assert calls == [(coffee_lookup.BASE + "/coffees?q=unique-test-search&limit=8", 6)]


def test_transport_rejects_oversized_or_non_json_provider_responses(monkeypatch):
    class Response(io.BytesIO):
        def __init__(self, body, content_type):
            super().__init__(body)
            self.headers = type("Headers", (), {"get_content_type": lambda self: content_type})()

    class Opener:
        def __init__(self, response):
            self.response = response

        def open(self, request, timeout):
            return self.response

    responses = [Response(b"{" + b" " * coffee_lookup.MAX_REPLY + b"}", "application/json"),
                 Response(b"<html>no</html>", "text/html")]
    monkeypatch.setattr(coffee_lookup.urllib.request, "build_opener", lambda *args: Opener(responses.pop(0)))
    for q in ("oversized-unique-query", "html-unique-query"):
        with TestCase().assertRaises(coffee_lookup.LookupUnavailable):
            coffee_lookup._request_json("/coffees", {"q": q})


def test_bad_product_url_falls_back_to_labeled_catalogue_record(tmp_path, monkeypatch):
    monkeypatch.setattr(coffee_lookup, "_request_json", lambda *args: {
        "id": RIO_ID, "title": "Other coffee", "roaster": {"name": "Other roaster"},
        "product_url": "https://[invalid", "origin": {"country": "GT"}})
    result = TestClient(create_app(tmp_path)).get("/api/coffee-lookup/" + RIO_ID)
    assert result.status_code == 200
    assert result.json()["source_kind"] == "catalogue"
    assert result.json()["source_url"] == coffee_lookup.BASE + "/coffees/" + RIO_ID


def test_bad_surrogate_in_catalogue_title_cannot_crash_search(tmp_path, monkeypatch):
    monkeypatch.setattr(coffee_lookup, "_request_json", lambda *args: {
        "results": [{"id": RIO_ID, "title": "Bad \ud800title", "roaster": "Roaster"}]})
    result = TestClient(create_app(tmp_path)).get("/api/coffee-search", params={"q": "Bad"})
    assert result.status_code == 200
    assert result.json()["results"][0]["coffee_name"] == "Bad title"


def test_klatch_override_rejects_record_from_another_roaster(tmp_path, monkeypatch):
    monkeypatch.setattr(coffee_lookup, "_request_json", lambda *args: {
        "id": RIO_ID, "title": "Guatemala Huehuetenango Rio Azul SHB EP",
        "roaster": {"name": "Someone Else", "domain": "other.example"},
        "origin": {"country": "GT", "region": "Huehuetenango"},
        "product_url": "https://klatchcoffee.com/products/guatemala-huehuetenango-rio-azul-shb-ep"})
    result = TestClient(create_app(tmp_path)).get("/api/coffee-lookup/" + RIO_ID)
    assert result.status_code == 200
    assert result.json()["coffee"]["roaster"] == "Someone Else"
    assert result.json()["coffee"]["tasting_notes"] == ""


def test_unverified_https_product_link_is_not_labeled_roaster_page(tmp_path, monkeypatch):
    monkeypatch.setattr(coffee_lookup, "_request_json", lambda *args: {
        "id": RIO_ID, "title": "Other coffee",
        "roaster": {"name": "Other roaster", "domain": "other.example"},
        "product_url": "https://bestcoffeeroaster.com/products/other"})
    result = TestClient(create_app(tmp_path)).get("/api/coffee-lookup/" + RIO_ID)
    assert result.status_code == 200
    assert result.json()["source_kind"] == "product"
