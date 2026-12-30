"""Coffee editor surface regression checks; backend behavior is covered separately."""
from html.parser import HTMLParser
from pathlib import Path


EDITOR = Path(__file__).resolve().parents[1] / "static" / "index.html"
COFFEE_FIELDS = (
    "coffee_name", "roaster", "origin", "producer", "variety", "process",
    "roast_level", "tasting_notes", "roast_date", "brew_method",
)


class Controls(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inputs = {}
        self.input_tags = {}
        self.labels = set()
        self.buttons = {}
        self.sections = {}
        self.current_label = None
        self.label_text = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("input", "textarea", "select") and a.get("name"):
            self.inputs[a["name"]] = a
            self.input_tags[a["name"]] = tag
        if tag == "label" and a.get("for"):
            self.labels.add(a["for"])
            self.current_label = a["for"]
            self.label_text[self.current_label] = ""
        if tag == "button" and a.get("id"):
            self.buttons[a["id"]] = a
        if tag == "fieldset" and a.get("id"):
            self.sections[a["id"]] = a

    def handle_endtag(self, tag):
        if tag == "label":
            self.current_label = None

    def handle_data(self, data):
        if self.current_label:
            self.label_text[self.current_label] += data


def test_coffee_layout_has_editable_labeled_fields_and_switch():
    controls = Controls()
    controls.feed(EDITOR.read_text())
    for field in COFFEE_FIELDS:
        assert field in controls.inputs
        assert controls.inputs[field]["id"] in controls.labels
    assert controls.inputs["roast_date"].get("type") != "date"  # Optional free-text date; no invented value.
    assert "text-layout" in controls.sections
    assert "coffee-layout" in controls.sections
    assert "text-switch" in controls.buttons
    assert "coffee-switch" in controls.buttons
    assert "load-example" in controls.buttons
    assert controls.buttons["load-example"].get("type") == "button"
    assert "title" in controls.inputs  # Keep the original editor.


def test_unknown_saved_display_is_not_silently_loaded_as_text():
    editor = EDITOR.read_text()
    assert "Unsupported saved display type" in editor
    assert "displayType = 'unsupported'" in editor
    assert "save.disabled = true" in editor


def test_failed_layout_load_requires_explicit_choice_before_save():
    editor = EDITOR.read_text()
    assert "displayType = 'unavailable'" in editor
    assert "Could not load saved display" in editor
    assert "if (displayType !== 'text' && displayType !== 'coffee')" in editor
    assert 'id="save" disabled' in editor


def test_text_title_has_a_restorable_default_after_loading_coffee():
    controls = Controls()
    controls.feed(EDITOR.read_text())
    assert controls.inputs["title"].get("value") == "A quiet moment"


def test_coffee_notes_label_identifies_the_source_not_inferred_facts():
    controls = Controls()
    controls.feed(EDITOR.read_text())
    assert controls.label_text["tasting_notes"] == "Roaster notes"
    assert not controls.inputs["producer"].get("placeholder")
    assert not controls.inputs["variety"].get("placeholder")


def test_coffee_controls_respect_backend_limits_and_single_line_notes():
    controls = Controls()
    controls.feed(EDITOR.read_text())
    for field in COFFEE_FIELDS:
        limit = 180 if field == "tasting_notes" else 20 if field == "roast_date" else 120
        assert controls.inputs[field].get("maxlength") == str(limit)
    assert controls.input_tags["tasting_notes"] == "input"
