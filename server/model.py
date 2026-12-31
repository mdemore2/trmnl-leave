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
