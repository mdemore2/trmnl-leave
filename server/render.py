"""Deterministic monochrome canvas and the device wire format."""

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .model import Layout

WIDTH, HEIGHT = 800, 480
FONT_FILE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
MARGIN = 52


@lru_cache(maxsize=3)
def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_FILE), size)


def wrap(draw: ImageDraw.ImageDraw, text: str, face: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Wrap words and hard-break single words that exceed the available width."""
    lines: list[str] = []
    for paragraph in text.expandtabs(4).split("\n"):
        if not paragraph.strip():
            lines.append("")
            continue
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}" if line else word
            if draw.textlength(candidate, font=face) <= max_width:
                line = candidate
                continue
            if line:
                lines.append(line)
                line = ""
            for char in word:
                if line and draw.textlength(line + char, font=face) > max_width:
                    lines.append(line)
                    line = ""
                line += char
        lines.append(line)
    return lines


def render(layout: Layout) -> Image.Image:
    image = Image.new("1", (WIDTH, HEIGHT), 1)  # Pillow: 1 means white
    draw = ImageDraw.Draw(image)
    center = layout.alignment == "center"
    anchor = "mt" if center else "lt"
    x = WIDTH // 2 if center else MARGIN

    def block(text: str, size: int, top: int, bottom: int, step: int) -> None:
        face = font(size)
        for index, line in enumerate(wrap(draw, text, face, WIDTH - 2 * MARGIN)):
            y = top + index * step
            if y + step > bottom:
                break
            draw.text((x, y), line, fill=0, font=face, anchor=anchor)

    # Reserved bands keep the footer separate even with long body text.
    block(layout.title, 44, 48, 156, 54)
    draw.line((MARGIN, 170, WIDTH - MARGIN, 170), fill=0, width=2)
    block(layout.body, 27, 196, 407, 38)
    draw.line((MARGIN, 424, WIDTH - MARGIN, 424), fill=0, width=1)
    block(layout.footer, 19, 438, HEIGHT, 25)
    return image


def encode_raw(image: Image.Image) -> bytes:
    """800x480 row-major; MSB is left pixel; 1 is black, 0 white."""
    if image.size != (WIDTH, HEIGHT):
        raise ValueError("Expected an 800x480 image")
    # Pillow mode 1 uses 1 for white, so invert each packed byte.
    return bytes(value ^ 0xFF for value in image.convert("1").tobytes())
