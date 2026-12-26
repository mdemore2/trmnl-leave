"""The single editable display layout."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Layout(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title: str = Field(default="A quiet moment", max_length=120)
    body: str = Field(default="Your message goes here.", max_length=2000)
    footer: str = Field(default="", max_length=120)
    alignment: Literal["left", "center"] = "left"

    @field_validator("title", "body", "footer")
    @classmethod
    def no_control_chars(cls, text: str) -> str:
        if any(ord(ch) < 32 and ch not in "\n\t" or ord(ch) == 127 for ch in text):
            raise ValueError("Control characters are not allowed")
        return text


class CoffeeLayout(BaseModel):
    """Editable bag facts; blank roast/brew values must come from the owner."""

    model_config = ConfigDict(extra="forbid", strict=True)
    display_type: Literal["coffee"] = "coffee"
    # Public bag metadata is provided only by the explicit example endpoint.
    coffee_name: str = Field(max_length=120)
    roaster: str = Field(max_length=120)
    origin: str = Field(max_length=120)
    producer: str = Field(max_length=120)
    variety: str = Field(max_length=120)
    process: str = Field(max_length=120)
    roast_level: str = Field(max_length=120)
    tasting_notes: str = Field(max_length=180)
    roast_date: str = Field(default="", max_length=20)
    brew_method: str = Field(default="", max_length=120)

    @field_validator("coffee_name")
    @classmethod
    def name_required(cls, text: str) -> str:
        if not text.strip():
            raise ValueError("Coffee name is required")
        return text

    @field_validator("coffee_name", "roaster", "origin", "producer", "variety", "process", "roast_level", "tasting_notes", "roast_date", "brew_method")
    @classmethod
    def no_control_chars(cls, text: str) -> str:
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
            raise ValueError("Control characters are not allowed")
        return text


# Snapshot of public facts, not a live feed or a claim about the user's bag date.
# https://www.klatchcoffee.com/products/guatemala-huehuetenango-rio-azul-shb-ep
KLATCH_EXAMPLE = CoffeeLayout(
    coffee_name="Rio Azul SHB EP",
    roaster="Klatch Coffee",
    origin="Guatemala · Huehuetenango + Chimaltenango",
    producer="",
    variety="",
    process="Washed",
    roast_level="",
    tasting_notes="Caramel · Apricot · Baking spice",
)
