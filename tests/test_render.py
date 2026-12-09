import pytest
from PIL import Image, ImageChops

from shuddh import Shadow, canvas, draw_text, image_size, render


def ink_box(image, background):
    return ImageChops.difference(image.convert("RGB"), Image.new("RGB", image.size, background)).getbbox()


def colors(image):
    return {c for _, c in image.convert("RGB").getcolors(maxcolors=1 << 22)}


def test_render_makes_the_right_size_and_stays_in_the_padding():
    image = render("नमस्ते दुनिया", size="youtube", background="#000000", padding=0.1)
    assert image.size == (1280, 720)
    left, top, right, bottom = ink_box(image, "#000000")
    assert left >= 127 and top >= 71 and right <= 1153 and bottom <= 649


def test_draw_text_fills_the_box_and_reports_layout():
    image = Image.new("RGB", (800, 400))
    layout = draw_text(image, "शुद्ध हिंदी", (50, 50, 700, 300))
    assert layout.fits
    assert layout.font_size > 50
    left, top, right, bottom = layout.bbox
    assert 50 <= left and 50 <= top and right <= 750 and bottom <= 350
    # Fills the box in at least one direction.
    assert right - left > 600 or bottom - top > 250


def test_long_text_shrinks_and_wraps():
    box = (0, 0, 800, 400)
    short = draw_text(Image.new("RGB", (800, 400)), "शुद्ध", box)
    long = draw_text(Image.new("RGB", (800, 400)), "शुद्ध हिंदी हर इमेज पर सही दिखनी चाहिए", box)
    assert long.font_size < short.font_size
    assert len(long.lines) > 1


def test_wrapping_never_splits_a_word():
    text = "स्वाध्याय प्रवचन श्रीमद्भगवद्गीता कारणशुद्धपर्याय"
    layout = draw_text(Image.new("RGB", (500, 800)), text, (0, 0, 500, 800))
    assert len(layout.lines) > 1
    assert [w for line in layout.lines for w in line.split()] == text.split()


def test_lines_are_balanced():
    layout = draw_text(Image.new("RGB", (1000, 600)), "एक दो तीन चार पाँच छह सात", (0, 0, 1000, 600))
    counts = [len(line.split()) for line in layout.lines]
    assert max(counts) - min(counts) <= 2


def test_newlines_are_kept():
    layout = draw_text(Image.new("RGB", (800, 600)), "पहली\nदूसरी", (0, 0, 800, 600))
    assert layout.lines == ["पहली", "दूसरी"]


def test_danda_never_starts_a_line():
    layout = draw_text(Image.new("RGB", (300, 600)), "राम । सीता", (0, 0, 200, 600), font_size=100)
    assert layout.lines[0] == "राम ।"
    assert not any(line.startswith("।") for line in layout.lines)


def test_highlight_and_text_colours():
    image = render("*शुद्ध* हिंदी", background="#000000", color="#00FF00", highlight_color="#FF0000")
    found = colors(image)
    assert (255, 0, 0) in found
    assert (0, 255, 0) in found


def test_stars_are_literal_without_highlight_colour():
    layout = draw_text(Image.new("RGB", (800, 400)), "*शुद्ध*", (0, 0, 800, 400))
    assert layout.lines == ["*शुद्ध*"]


def test_stroke_colour():
    image = render("शुद्ध", background="#000000", color="#FFFFFF", stroke_width=10, stroke_color="#0000FF")
    assert (0, 0, 255) in colors(image)


def test_shadow():
    plain = render("शुद्ध", background="#FFFFFF", color="#FF0000")
    shaded = render("शुद्ध", background="#FFFFFF", color="#FF0000", shadow=True)
    grey = {c for c in colors(shaded) if c[0] == c[1] == c[2] and c[0] < 250}
    assert grey and not {c for c in colors(plain) if c[0] == c[1] == c[2] and c[0] < 250}
    custom = render("शुद्ध", background="#FFFFFF", shadow=Shadow(offset=(10, 10), blur=0, color="#0000FF"))
    assert (0, 0, 255) in colors(custom)


def test_fixed_font_size():
    layout = draw_text(Image.new("RGB", (800, 400)), "शुद्ध", (0, 0, 800, 400), font_size=50)
    assert layout.font_size == 50


def test_text_that_cannot_fit_is_flagged():
    text = "बहुत लंबा टेक्स्ट जो इस छोटे डिब्बे में नहीं आएगा"
    layout = draw_text(Image.new("RGB", (100, 50)), text, (0, 0, 100, 50), min_size=40)
    assert not layout.fits


@pytest.mark.parametrize("align", ["left", "center", "right"])
def test_alignment(align):
    image = Image.new("RGB", (1000, 300))
    layout = draw_text(image, "नमस्ते", (0, 0, 1000, 300), font_size=60, align=align)
    left, _, right, _ = layout.bbox
    if align == "left":
        assert left == 0
    elif align == "right":
        assert right == 1000
    else:
        assert abs((left + right) / 2 - 500) <= 1


def test_bad_arguments():
    image = Image.new("RGB", (100, 100))
    with pytest.raises(ValueError):
        draw_text(image, "क", align="middle")
    with pytest.raises(ValueError):
        draw_text(image, "क", valign="center")
    with pytest.raises(ValueError):
        draw_text(image, "क", (0, 0, 0, 10))


def test_empty_text_draws_nothing():
    image = Image.new("RGB", (100, 100))
    layout = draw_text(image, "  \n ", (0, 0, 100, 100))
    assert layout.bbox is None
    assert image.getbbox() is None


def test_rgba_images_are_supported():
    image = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
    draw_text(image, "नमस्ते", (0, 0, 400, 200))
    assert image.getchannel("A").getbbox()


@pytest.mark.parametrize(
    ("direction", "dark", "light"),
    [("vertical", (50, 0), (50, 49)), ("horizontal", (0, 25), (99, 25)), ("diagonal", (0, 0), (99, 49))],
)
def test_gradients(direction, dark, light):
    image = canvas((100, 50), gradient=("#000000", "#FFFFFF"), gradient_direction=direction)
    assert sum(image.getpixel(dark)) < 60
    assert sum(image.getpixel(light)) > 700


def test_photo_background_is_cropped_to_fill(tmp_path):
    photo = tmp_path / "bg.png"
    Image.new("RGB", (400, 100), "#123456").save(photo)
    image = canvas((200, 200), background=str(photo))
    assert image.size == (200, 200)
    assert image.getpixel((100, 100)) == (0x12, 0x34, 0x56)
    assert canvas((50, 50), background=Image.open(photo)).size == (50, 50)


def test_overlay_darkens():
    assert canvas((10, 10), background="#FFFFFF", overlay=0.5).getpixel((5, 5))[0] < 200


def test_missing_background_file():
    with pytest.raises(FileNotFoundError):
        canvas(background="nope/photo.jpg")


def test_image_size():
    assert image_size("youtube") == (1280, 720)
    assert image_size("youtube-4k") == (3840, 2160)
    assert image_size("800x600") == (800, 600)
    assert image_size((10, 20)) == (10, 20)
    with pytest.raises(ValueError):
        image_size("big")
