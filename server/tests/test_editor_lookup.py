"""Coffee catalogue lookup controls and same-origin browser wiring."""
from html.parser import HTMLParser
from pathlib import Path


EDITOR = Path(__file__).resolve().parents[1] / "static" / "index.html"


class LookupControls(HTMLParser):
    def __init__(self):
        super().__init__()
        self.controls = {}
        self.labels = set()
        self.stack = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("form", "fieldset"):
            self.stack.append(attrs.get("id"))
        if attrs.get("id"):
            self.controls[attrs["id"]] = (tag, attrs, tuple(self.stack))
        if tag == "label" and attrs.get("for"):
            self.labels.add(attrs["for"])

    def handle_endtag(self, tag):
        if tag in ("form", "fieldset"):
            self.stack.pop()


def test_lookup_has_labeled_search_inside_coffee_layout_without_nested_form():
    controls = LookupControls()
    controls.feed(EDITOR.read_text(encoding="utf-8"))
    tag, attrs, ancestors = controls.controls["coffee-search"]
    assert tag == "input" and attrs.get("type") == "search"
    assert attrs.get("minlength") == "2" and attrs.get("maxlength") == "80"
    assert "coffee-search" in controls.labels
    assert "coffee-layout" in ancestors
    assert controls.controls["coffee-search-button"][1].get("type") == "submit"
    assert controls.controls["coffee-search-results"][0] in ("ul", "ol")
    assert controls.controls["coffee-search-status"][1].get("role") == "status"


def test_lookup_has_its_own_form_not_nested_in_save_form():
    controls = LookupControls()
    controls.feed(EDITOR.read_text(encoding="utf-8"))
    tag, attrs, ancestors = controls.controls["coffee-search-form"]
    assert tag == "form"
    assert "editor" not in ancestors
    assert controls.controls["coffee-search"][1].get("form") == "coffee-search-form"
    assert controls.controls["coffee-search-button"][1].get("form") == "coffee-search-form"


def test_lookup_uses_same_origin_endpoints_and_safe_dom_rendering():
    html = EDITOR.read_text(encoding="utf-8")
    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    assert "'/api/coffee-search?q='" in script
    assert "'/api/coffee-lookup/'" in script
    assert "encodeURIComponent" in script
    assert "textContent" in script
    assert "createElement" in script
    assert "innerHTML" not in script


def test_editor_edits_invalidate_pending_catalogue_requests():
    script = EDITOR.read_text(encoding="utf-8").split("<script>", 1)[1].split("</script>", 1)[0]
    changed = script.split("function changed() {", 1)[1].split("function message(", 1)[0]
    assert "lookupRevision++" in changed
    assert "searchResults.replaceChildren()" in changed


def test_selected_listing_source_remains_available_while_editing_bag_fields():
    script = EDITOR.read_text(encoding="utf-8").split("<script>", 1)[1].split("</script>", 1)[0]
    changed = script.split("function changed() {", 1)[1].split("function message(", 1)[0]
    assert "source.hidden = true" not in changed
    assert "sourceLink.removeAttribute('href')" not in changed


def test_catalogue_fallback_is_not_mislabeled_as_a_roaster_product_page():
    html = EDITOR.read_text(encoding="utf-8")
    script = html.split("<script>", 1)[1].split("</script>", 1)[0]
    assert 'id="coffee-source-label"' in html
    assert "detail.source_kind" in script
    assert "Catalogue record" in script
    assert "Product link (verify with roaster)" in script


def test_empty_coffee_editor_waits_for_a_name_before_requesting_preview():
    script = EDITOR.read_text(encoding="utf-8").split("<script>", 1)[1].split("</script>", 1)[0]
    preview = script.split("async function preview() {", 1)[1].split("form.addEventListener('input'", 1)[0]
    assert "displayType === 'coffee' && !form.elements.coffee_name.value.trim()" in preview
