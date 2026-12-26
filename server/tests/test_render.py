from PIL import Image, ImageDraw

from server.render import WIDTH, HEIGHT, encode_raw, render
from server.model import Layout


def test_coffee_text_overflow_is_marked_and_kept_inside_its_band():
    from server.render import bounded_lines, font

    draw = ImageDraw.Draw(Image.new("1", (800, 480), 1))
    for text, size, width in (
        ("long coffee name " * 8, 52, 696),
        ("long producer description " * 5, 19, 216),
        ("caramel apricot baking spice " * 6, 19, 696),
    ):
        face = font(size)
        lines = bounded_lines(draw, text, face, width, 2)
        assert len(lines) == 2
        assert lines[-1].endswith("…")
        assert all(draw.textlength(line, font=face) <= width for line in lines)
    assert bounded_lines(draw, "Washed", font(19), 216, 2) == ["Washed"]



def test_raw_bit_order_and_black_polarity():
    image = Image.new("1", (WIDTH, HEIGHT), 1)
    image.putpixel((0, 0), 0)
    image.putpixel((7, 0), 0)
    image.putpixel((8, 0), 0)
    image.putpixel((799, 479), 0)
    raw = encode_raw(image)
    assert len(raw) == 48_000
    assert raw[:3] == bytes((0x81, 0x80, 0x00))
    assert raw[-1] == 0x01
    assert raw[100:200] == bytes(100)


def test_render_is_binary_and_text_stays_on_canvas():
    image = render(Layout(title="LONG HEADING " * 8, body="some words " * 150, footer="END", alignment="center"))
    assert image.size == (800, 480)
    assert image.mode == "1"
    assert 0 in image.get_flattened_data() and 1 in image.get_flattened_data()
    assert len(encode_raw(image)) == 48_000
