"""Deterministic monochrome canvas and the device wire format."""

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .model import CoffeeLayout, Layout

WIDTH, HEIGHT = 800, 480
FONT_FILE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
MARGIN = 52


@lru_cache(maxsize=12)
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


def bounded_lines(draw: ImageDraw.ImageDraw, text: str, face: ImageFont.FreeTypeFont,
                  max_width: int, max_lines: int) -> list[str]:
    """Mark clipped text with an ellipsis instead of silently hiding it."""
    lines = wrap(draw, text, face, max_width)
    truncated = len(lines) > max_lines
    visible = lines[:max_lines]
    for index, line in enumerate(visible):
        suffix = "…" if truncated and index == len(visible) - 1 else ""
        while line and draw.textlength(line + suffix, font=face) > max_width:
            line = line[:-1]
        visible[index] = line.rstrip() + suffix
    return visible


def render_text(layout: Layout) -> Image.Image:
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


def render_coffee(layout: CoffeeLayout) -> Image.Image:
    """A glanceable, 1-bit bag card with no placeholders for unknown facts."""
    image = Image.new("1", (WIDTH, HEIGHT), 1)
    draw = ImageDraw.Draw(image)

    def fit(text: str, face: ImageFont.FreeTypeFont, width: int) -> str:
        if draw.textlength(text, font=face) <= width:
            return text
        while text and draw.textlength(text + "…", font=face) > width:
            text = text[:-1]
        return text + "…"

    draw.text((MARGIN, 30), "NOW BREWING", font=font(16), fill=0, anchor="lt")
    if layout.roaster:
        draw.text((WIDTH - MARGIN, 30), fit(layout.roaster, font(17), 320),
                  font=font(17), fill=0, anchor="rt")
    draw.line((MARGIN, 60, WIDTH - MARGIN, 60), fill=0, width=2)

    title = bounded_lines(draw, layout.coffee_name, font(52), WIDTH - 2 * MARGIN, 2)
    for index, line in enumerate(title):
        draw.text((MARGIN, 76 + index * 59), fit(line, font(52), WIDTH - 2 * MARGIN),
                  font=font(52), fill=0, anchor="lt")
    if layout.origin:
        draw.text((MARGIN, 200), fit(layout.origin, font(22), WIDTH - 2 * MARGIN),
                  font=font(22), fill=0, anchor="lt")
    draw.line((MARGIN, 235, WIDTH - MARGIN, 235), fill=0, width=1)

    details = [
        ("PROCESS", layout.process), ("PRODUCER", layout.producer),
        ("VARIETY", layout.variety), ("ROAST", layout.roast_level),
        ("ROAST DATE", layout.roast_date), ("BREW METHOD", layout.brew_method),
    ]
    known = [(label, value) for label, value in details if value.strip()]
    for index, (label, value) in enumerate(known):
        x = MARGIN + index % 3 * 234
        top = 249 + index // 3 * 77
        draw.text((x, top), label, font=font(13), fill=0, anchor="lt")
        face = font(19)
        lines = bounded_lines(draw, value, face, 216, 2)
        for line_index, line in enumerate(lines):
            draw.text((x, top + 22 + line_index * 23), fit(line, face, 216),
                      font=face, fill=0, anchor="lt")

    draw.line((MARGIN, 403, WIDTH - MARGIN, 403), fill=0, width=1)
    if layout.tasting_notes:
        draw.text((MARGIN, 413), "ROASTER NOTES", font=font(13), fill=0, anchor="lt")
        face = font(19)
        lines = bounded_lines(draw, layout.tasting_notes, face, WIDTH - 2 * MARGIN, 2)
        for index, line in enumerate(lines):
            draw.text((MARGIN, 435 + index * 22), fit(line, face, WIDTH - 2 * MARGIN),
                      font=face, fill=0, anchor="lt")
    return image


def render(layout: Layout | CoffeeLayout) -> Image.Image:
    """Compatibility helper for the built-in layouts; the API uses the registry."""
    if isinstance(layout, CoffeeLayout):
        return render_coffee(layout)
    return render_text(layout)


def encode_raw(image: Image.Image) -> bytes:
    """800x480 row-major; MSB is left pixel; 1 is black, 0 white."""
    if image.size != (WIDTH, HEIGHT):
        raise ValueError("Expected an 800x480 image")
    # Pillow mode 1 uses 1 for white, so invert each packed byte.
    return bytes(value ^ 0xFF for value in image.convert("1").tobytes())
