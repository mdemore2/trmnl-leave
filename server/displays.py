"""Typed display extension point; the device always receives the same 1-bit frame."""

import json
from collections.abc import Callable
from typing import Any, Literal

from PIL import Image
from pydantic import BaseModel

from .model import CoffeeLayout, Layout
from .render import HEIGHT, WIDTH, render_coffee, render_text

Renderer = Callable[[Any], Image.Image]


class DisplayRegistry:
    def __init__(self) -> None:
        self._types: dict[str, tuple[type[BaseModel], Renderer]] = {}

    def register(self, name: str, model: type[BaseModel], renderer: Renderer) -> None:
        """Register one tagged layout; the legacy text layout is untagged."""
        if not name or name in self._types:
            raise ValueError(f"Display type already registered or empty: {name!r}")
        field = model.model_fields.get("display_type")
        if name == "text":
            if field is not None:
                raise ValueError("Legacy text layouts must remain untagged")
        elif field is None or field.annotation != Literal[name]:
            raise ValueError("Display model must declare its exact display_type Literal")
        self._types[name] = (model, renderer)

    def parse(self, data: bytes) -> BaseModel:
        payload = json.loads(data)
        if not isinstance(payload, dict):
            raise ValueError("Layout must be a JSON object")
        # Older coffee API clients could omit the tag; preserve that one legacy shape.
        name = payload.get("display_type", "coffee" if "coffee_name" in payload else "text")
        if not isinstance(name, str) or name not in self._types:
            raise ValueError("Unknown display type")
        model, _ = self._types[name]
        return model.model_validate_json(data)

    def render(self, layout: BaseModel) -> Image.Image:
        name = getattr(layout, "display_type", "text")
        registered = self._types.get(name)
        if registered is None or type(layout) is not registered[0]:
            raise ValueError("Unregistered display layout")
        image = registered[1](layout)
        if image.size != (WIDTH, HEIGHT) or image.mode != "1":
            raise ValueError("Display renderer must return an 800x480 1-bit image")
        return image


def default_displays() -> DisplayRegistry:
    displays = DisplayRegistry()
    displays.register("text", Layout, render_text)
    displays.register("coffee", CoffeeLayout, render_coffee)
    return displays
