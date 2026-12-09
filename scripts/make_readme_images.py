"""Regenerate the images in docs/images/ that README.md shows.

python scripts/make_readme_images.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from shuddh import draw_text, load_font, render
from shuddh.fonts import bundled_font_path

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"
SAMPLE = "किताब क्षत्रिय प्रवचन श्रीमद्भगवद्गीता"


def before_after() -> None:
    width, height = 1600, 520
    image = Image.new("RGB", (width, height), "#0f172a")
    label = load_font(weight="bold")
    draw_text(
        image, "Pillow without libraqm", (60, 28, 1480, 44), font=label, font_size=34, color="#94a3b8", align="left"
    )
    pillow_font = ImageFont.truetype(str(bundled_font_path("bold")), 96, layout_engine=ImageFont.Layout.BASIC)
    ImageDraw.Draw(image).text((60, 84), SAMPLE, font=pillow_font, fill="#f87171")
    draw_text(image, "shuddh", (60, 280, 1480, 44), font=label, font_size=34, color="#94a3b8", align="left")
    draw_text(image, SAMPLE, (60, 340, 1480, 150), font=label, font_size=96, color="#4ade80", align="left")
    image.save(OUT / "before-after.png", optimize=True)


def thumbnails() -> None:
    youtube = render(
        "सिर्फ़ ५ मिनट में *पाइथन* सीखें",
        gradient=("#7c2d12", "#1e1b4b"),
        gradient_direction="diagonal",
        highlight_color="#FFD60A",
        stroke_width=8,
        shadow=True,
    )
    youtube.save(OUT / "example-youtube.jpg", quality=90, optimize=True, subsampling=0)

    square = render(
        "*शुद्ध* हिंदी, हर इमेज पर",
        size=(1080, 1080),
        background="#0f172a",
        highlight_color="#4ade80",
        color="#f8fafc",
        stroke_width=6,
        stroke_color="#e11d48",
        padding=0.1,
    )
    square.save(OUT / "example-square.png", optimize=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    before_after()
    thumbnails()
    print(f"Images written to {OUT}")
