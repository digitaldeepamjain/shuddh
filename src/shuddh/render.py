"""Draw Hindi text on images: correct shaping, safe wrapping and auto-fit.

``draw_text`` writes text into a box on an existing image. ``canvas`` makes a
background (colour, gradient or photo) and ``render`` does both, which is all
a thumbnail needs.

Sizes are fitted to the real ink of the text (from the glyph outlines), not to
the font's line metrics, so the text fills the box as much as it can.
"""

from __future__ import annotations

import math
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageColor, ImageFilter

from shuddh.fonts import Font, Glyph, load_font

PRESETS: dict[str, tuple[int, int]] = {
    "youtube": (1280, 720),
    "youtube-4k": (3840, 2160),
    "square": (1080, 1080),
    "story": (1080, 1920),
    "podcast": (3000, 3000),
}

ALIGNS = ("left", "center", "right")
VALIGNS = ("top", "middle", "bottom")

# Punctuation that must not start a line, so "राम ।" never leaves "।" alone.
_GLUE = set("।॥,.;:!?)]}%”’»")
_BREAK = re.compile(r"[^\S\u00a0\u202f]+")  # whitespace except no-break spaces

Color = str | Sequence[int]


@dataclass(frozen=True)
class Shadow:
    """Drop shadow. ``None`` values scale with the font size."""

    offset: tuple[float, float] | None = None
    blur: float | None = None
    color: Color = (0, 0, 0, 170)


@dataclass(frozen=True)
class TextLayout:
    """What :func:`draw_text` did."""

    font_size: float
    lines: list[str]
    bbox: tuple[int, int, int, int] | None  # ink box in the image (left, top, right, bottom)
    fits: bool  # False if the text did not fit even at ``min_size``


@dataclass
class _Word:
    """A shaped word. All numbers are in font units."""

    text: str
    highlight: bool
    glyphs: list[Glyph]
    width: int  # advance width
    left: int  # ink starts this far right of the pen (negative: overhangs left)
    right: int  # ink ends here, measured from the pen
    top: int  # highest ink above the baseline
    bottom: int  # lowest ink (negative, below the baseline)
    glue: bool  # no line break allowed before this word


@dataclass(frozen=True)
class _Group:
    """Words that must stay on one line (a word and the punctuation glued to it)."""

    words: tuple[_Word, ...]
    width: float
    left: float
    right_gap: float  # advance width minus where the ink ends


def _rgba(color: Color) -> tuple[int, int, int, int]:
    value = ImageColor.getrgb(color) if isinstance(color, str) else tuple(int(c) for c in color)
    if len(value) == 3:
        return (*value, 255)
    if len(value) == 4:
        return tuple(value)  # type: ignore[return-value]
    raise ValueError(f"Not a colour: {color!r}")


def _parse(text: str, markup: bool) -> list[list[tuple[str, bool]]]:
    """Paragraphs of (word, highlighted). ``*like this*`` marks highlighted words."""
    paragraphs = []
    for line in text.replace("\r\n", "\n").split("\n"):
        words: list[tuple[str, bool]] = []
        on = False
        for raw in _BREAK.split(line.strip()):
            if not raw:
                continue
            if not markup:
                words.append((raw, False))
                continue
            if raw == "*":
                on = not on
                continue
            starts, ends = raw.startswith("*"), len(raw) > 1 and raw.endswith("*")
            word = raw.strip("*")
            if starts:
                on = True
            if word:
                words.append((word, on))
            if ends:
                on = False
        paragraphs.append(words)
    return paragraphs


def _shape_word(font: Font, text: str, highlight: bool, glue: bool, language: str | None) -> _Word:
    glyphs = font.shape(text, language)
    pen = 0
    left, right, top, bottom = math.inf, -math.inf, -math.inf, math.inf
    for g in glyphs:
        x_bearing, y_top, width, height = font.extents(g.glyph_id)
        if width or height:
            x0 = pen + g.x_offset + x_bearing
            y0 = g.y_offset + y_top
            left, right = min(left, x0), max(right, x0 + width)
            top, bottom = max(top, y0), min(bottom, y0 + height)
        pen += g.x_advance
    if left == math.inf:  # nothing visible
        left, right, top, bottom = 0, 0, 0, 0
    return _Word(text, highlight, glyphs, pen, int(left), int(right), int(top), int(bottom), glue)


def _measure(font: Font, paragraphs, language) -> list[list[_Word]]:
    out = []
    for para in paragraphs:
        words: list[_Word] = []
        for text, highlight in para:
            words.append(_shape_word(font, text, highlight, glue=bool(words) and text[0] in _GLUE, language=language))
        out.append(words)
    return out


def _groups(words: list[_Word], space: float) -> list[_Group]:
    chunks: list[list[_Word]] = []
    for word in words:
        if word.glue and chunks:
            chunks[-1].append(word)
        else:
            chunks.append([word])
    groups = []
    for chunk in chunks:
        width = sum(w.width for w in chunk) + space * (len(chunk) - 1)
        groups.append(_Group(tuple(chunk), width, chunk[0].left, chunk[-1].width - chunk[-1].right))
    return groups


def _greedy(groups: list[_Group], space: float, max_width: float, overflow: bool) -> list[list[int]] | None:
    """Fill lines left to right. Widths are ink widths, so overhangs count."""
    lines: list[list[int]] = []
    current: list[int] = []
    advance = 0.0
    for gi, group in enumerate(groups):
        alone = group.width - group.left - group.right_gap
        if alone > max_width and not overflow:
            return None
        if current:
            first = groups[current[0]]
            joined = advance + space + group.width - first.left - group.right_gap
            if joined <= max_width:
                current.append(gi)
                advance += space + group.width
                continue
            lines.append(current)
        current, advance = [gi], group.width
    lines.append(current)
    return lines


def _wrap(paragraphs: list[list[_Word]], space: float, max_width: float, overflow: bool, balance: bool):
    """Lines of words, or None if a word is wider than ``max_width`` (unless overflow)."""
    result: list[list[_Word]] = []
    for words in paragraphs:
        if not words:
            result.append([])
            continue
        groups = _groups(words, space)
        lines = _greedy(groups, space, max_width, overflow)
        if lines is None:
            return None
        if balance and len(lines) > 1 and not overflow:
            # The narrowest width that still needs no more lines: evens out line lengths.
            lo, hi = max(g.width - g.left - g.right_gap for g in groups), max_width
            for _ in range(16):
                mid = (lo + hi) / 2
                trial = _greedy(groups, space, mid, overflow)
                if trial is not None and len(trial) <= len(lines):
                    hi = mid
                else:
                    lo = mid
            lines = _greedy(groups, space, hi, overflow) or lines
        for line in lines:
            result.append([w for gi in line for w in groups[gi].words])
    return result


def _advance(line: list[_Word], space: float) -> float:
    return sum(w.width for w in line) + space * max(len(line) - 1, 0)


def _ink_size(lines: list[list[_Word]], space: float, line_advance: float) -> tuple[float, float]:
    """Width and height of the ink of all lines, in font units."""
    width = 0.0
    top, bottom = -math.inf, math.inf
    for i, line in enumerate(lines):
        if not line:
            continue
        width = max(width, _advance(line, space) - line[0].left - (line[-1].width - line[-1].right))
        shift = i * line_advance
        top = max(top, max(w.top for w in line) - shift)
        bottom = min(bottom, min(w.bottom for w in line) - shift)
    return width, (top - bottom if top > -math.inf else 0.0)


def _draw_masks(font: Font, size: float, lines, space: float, line_advance: float, align: str, stroke: float):
    scale = size / font.upem
    widths = [_advance(line, space) * scale for line in lines]
    block_width = max(widths, default=0.0)
    block_height = (font.ascender - font.descender + line_advance * (len(lines) - 1)) * scale
    pad = int(math.ceil(size * 0.6 + stroke * 2 + 4))
    canvas_size = (int(math.ceil(block_width)) + 2 * pad, int(math.ceil(block_height)) + 2 * pad)
    fill = Image.new("L", canvas_size, 0)
    highlight = Image.new("L", canvas_size, 0) if any(w.highlight for line in lines for w in line) else None
    outline = Image.new("L", canvas_size, 0) if stroke > 0 else None

    baseline = pad + font.ascender * scale
    for line, width in zip(lines, widths, strict=True):
        offset = {"left": 0.0, "center": (block_width - width) / 2, "right": block_width - width}[align]
        x = pad + offset
        for wi, word in enumerate(line):
            if wi:
                x += space * scale
            target = highlight if word.highlight and highlight is not None else fill
            pen = x
            for g in word.glyphs:
                gx, gy = pen + g.x_offset * scale, baseline - g.y_offset * scale
                if outline is not None:
                    mask, left, top = font.rasterize(g.glyph_id, size, gx, gy, stroke)
                    if mask is not None:
                        outline.paste(255, (left, top), mask)
                mask, left, top = font.rasterize(g.glyph_id, size, gx, gy)
                if mask is not None:
                    target.paste(255, (left, top), mask)
                pen += g.x_advance * scale
            x += word.width * scale
        baseline += line_advance * scale
    return fill, highlight, outline


def _colored(mask: Image.Image, color: tuple[int, int, int, int]) -> Image.Image:
    r, g, b, a = color
    layer = Image.new("RGBA", mask.size, (r, g, b, 0))
    layer.putalpha(mask if a == 255 else mask.point(lambda v: v * a // 255))
    return layer


def _composite(image: Image.Image, layer: Image.Image, ox: int, oy: int) -> None:
    x0, y0 = max(ox, 0), max(oy, 0)
    x1, y1 = min(ox + layer.width, image.width), min(oy + layer.height, image.height)
    if x0 >= x1 or y0 >= y1:
        return
    part = layer.crop((x0 - ox, y0 - oy, x1 - ox, y1 - oy))
    if image.mode == "RGBA":
        image.alpha_composite(part, (x0, y0))
        return
    region = image.crop((x0, y0, x1, y1)).convert("RGBA")
    region.alpha_composite(part)
    image.paste(region.convert(image.mode), (x0, y0))


def draw_text(
    image: Image.Image,
    text: str,
    box: tuple[int, int, int, int] | None = None,
    *,
    font: Font | str | os.PathLike | None = None,
    font_size: float | None = None,
    max_size: float | None = None,
    min_size: float = 8,
    color: Color = "#FFFFFF",
    highlight_color: Color | None = None,
    stroke_width: float = 0,
    stroke_color: Color = "#000000",
    shadow: bool | Shadow = False,
    align: str = "center",
    valign: str = "middle",
    line_spacing: float = 0.9,
    balance: bool = True,
    language: str | None = None,
) -> TextLayout:
    """Draw ``text`` inside ``box`` (x, y, width, height) on ``image``, in place.

    The text is shaped correctly (matras, conjuncts, nukta), wrapped only
    between words, and made as large as the box allows unless ``font_size`` is
    given. Words wrapped in ``*stars*`` use ``highlight_color`` when it is set.
    ``stroke_width`` and shadow sizes are in pixels. ``line_spacing`` scales
    the font's line height. ``language`` (for example ``"mr"`` for Marathi)
    selects language-specific letter forms in fonts that have them.
    """
    if align not in ALIGNS:
        raise ValueError(f"align must be one of {ALIGNS}, not {align!r}")
    if valign not in VALIGNS:
        raise ValueError(f"valign must be one of {VALIGNS}, not {valign!r}")
    if box is None:
        mx, my = round(image.width * 0.05), round(image.height * 0.05)
        box = (mx, my, image.width - 2 * mx, image.height - 2 * my)
    bx, by, bw, bh = box
    if bw <= 0 or bh <= 0:
        raise ValueError(f"box width and height must be positive, got {box!r}")

    font = load_font(font)
    paragraphs = _measure(font, _parse(text, markup=highlight_color is not None), language)
    if not any(paragraphs):
        return TextLayout(font_size or 0, [], None, True)
    space = font.width(" ")
    line_advance = (font.ascender - font.descender) * line_spacing
    stroke = float(stroke_width)

    def lines_at(size: float, overflow: bool):
        scale = size / font.upem
        max_width = (bw - 2 * stroke) / scale
        if max_width <= 0:
            return None
        lines = _wrap(paragraphs, space, max_width, overflow, balance)
        if lines is None or overflow:
            return lines
        _, height = _ink_size(lines, space, line_advance)
        return lines if height * scale + 2 * stroke <= bh else None

    fits = True
    if font_size is not None:
        size = float(font_size)
        lines = lines_at(size, overflow=True)
    else:
        words = [w for para in paragraphs for w in para]
        one_line_height = max(w.top for w in words) - min(w.bottom for w in words)
        top = max_size or (bh - 2 * stroke) * font.upem / max(one_line_height, 1)
        lo, hi = int(min_size), max(int(top), int(min_size))
        if lines_at(lo, overflow=False) is None:
            fits = False
            size, lines = float(lo), lines_at(lo, overflow=True)
        else:
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if lines_at(mid, overflow=False) is None:
                    hi = mid - 1
                else:
                    lo = mid
            size, lines = float(lo), lines_at(lo, overflow=False)

    for _ in range(8):
        fill, highlight, outline = _draw_masks(font, size, lines, space, line_advance, align, stroke)
        if outline is not None:
            ink = outline
        else:
            ink = ImageChops.lighter(fill, highlight) if highlight is not None else fill
        bbox = ink.getbbox()
        if bbox is None or font_size is not None or not fits:
            break
        if bbox[2] - bbox[0] <= bw and bbox[3] - bbox[1] <= bh:
            break
        # Rasterising can add a pixel or two to the outline maths: step down.
        smaller = max(size - 1, min_size)
        candidate = lines_at(smaller, overflow=False)
        if smaller == size or candidate is None:
            break
        size, lines = smaller, candidate

    line_texts = [" ".join(w.text for w in line) for line in lines]
    if bbox is None:
        return TextLayout(size, line_texts, None, fits)

    ink_w, ink_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    dx = {"left": bx, "center": bx + (bw - ink_w) / 2, "right": bx + bw - ink_w}[align]
    dy = {"top": by, "middle": by + (bh - ink_h) / 2, "bottom": by + bh - ink_h}[valign]
    ox, oy = round(dx - bbox[0]), round(dy - bbox[1])

    layer = Image.new("RGBA", ink.size, (0, 0, 0, 0))
    if shadow:
        spec = shadow if isinstance(shadow, Shadow) else Shadow()
        offset = spec.offset or (size * 0.05, size * 0.05)
        blur = size * 0.06 if spec.blur is None else spec.blur
        moved = Image.new("L", ink.size, 0)
        moved.paste(ink, (round(offset[0]), round(offset[1])))
        if blur > 0:
            moved = moved.filter(ImageFilter.GaussianBlur(blur))
        layer.alpha_composite(_colored(moved, _rgba(spec.color)))
    if outline is not None:
        layer.alpha_composite(_colored(outline, _rgba(stroke_color)))
    layer.alpha_composite(_colored(fill, _rgba(color)))
    if highlight is not None and highlight_color is not None:
        layer.alpha_composite(_colored(highlight, _rgba(highlight_color)))
    _composite(image, layer, ox, oy)

    placed = (bbox[0] + ox, bbox[1] + oy, bbox[2] + ox, bbox[3] + oy)
    return TextLayout(size, line_texts, placed, fits)


def _cover(photo: Image.Image, size: tuple[int, int]) -> Image.Image:
    width, height = size
    scale = max(width / photo.width, height / photo.height)
    resized = photo.resize(
        (max(width, math.ceil(photo.width * scale)), max(height, math.ceil(photo.height * scale))),
        Image.Resampling.LANCZOS,
    )
    left, top = (resized.width - width) // 2, (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def _gradient(size: tuple[int, int], start: Color, end: Color, direction: str) -> Image.Image:
    # linear_gradient runs black (top) to white (bottom); rotated, black is on the left.
    vertical = Image.linear_gradient("L").resize(size, Image.Resampling.BICUBIC)
    horizontal = Image.linear_gradient("L").transpose(Image.Transpose.ROTATE_90).resize(size, Image.Resampling.BICUBIC)
    masks = {
        "vertical": vertical,
        "horizontal": horizontal,
        "diagonal": ImageChops.add(vertical, horizontal, scale=2.0),
    }
    if direction not in masks:
        raise ValueError(f"direction must be one of {tuple(masks)}, not {direction!r}")
    first = Image.new("RGB", size, _rgba(start)[:3])
    second = Image.new("RGB", size, _rgba(end)[:3])
    return Image.composite(second, first, masks[direction])


def image_size(size: str | tuple[int, int]) -> tuple[int, int]:
    """A preset name (``youtube``, ``youtube-4k``, ``square``, ``story``, ``podcast``) or (w, h)."""
    if isinstance(size, str):
        if size in PRESETS:
            return PRESETS[size]
        match = re.fullmatch(r"\s*(\d+)\s*[xX×]\s*(\d+)\s*", size)
        if not match:
            raise ValueError(f"Unknown size {size!r}. Use WIDTHxHEIGHT or one of: {', '.join(PRESETS)}")
        return int(match[1]), int(match[2])
    width, height = size
    return int(width), int(height)


def canvas(
    size: str | tuple[int, int] = "youtube",
    *,
    background: Color | str | os.PathLike | Image.Image = "#101828",
    gradient: tuple[Color, Color] | None = None,
    gradient_direction: str = "vertical",
    overlay: float = 0.0,
) -> Image.Image:
    """Make a background: a colour, a gradient, or a photo cropped to fill.

    ``overlay`` (0 to 1) darkens the background so text on a photo stays
    readable.
    """
    dims = image_size(size)
    if gradient is not None:
        image = _gradient(dims, gradient[0], gradient[1], gradient_direction)
    elif isinstance(background, Image.Image):
        image = _cover(background.convert("RGB"), dims)
    elif isinstance(background, (str, os.PathLike)) and os.path.isfile(os.fspath(background)):
        with Image.open(background) as photo:
            image = _cover(photo.convert("RGB"), dims)
    elif isinstance(background, os.PathLike) or (
        isinstance(background, str) and re.search(r"[\\/]|\.(jpe?g|png|webp|bmp|gif|tiff?)$", background, re.I)
    ):
        raise FileNotFoundError(f"Background image not found: {background}")
    else:
        image = Image.new("RGB", dims, _rgba(background)[:3])  # type: ignore[arg-type]
    if overlay > 0:
        image = Image.blend(image, Image.new("RGB", dims, (0, 0, 0)), min(overlay, 1.0))
    return image


def render(
    text: str,
    *,
    size: str | tuple[int, int] = "youtube",
    background: Color | str | os.PathLike | Image.Image = "#101828",
    gradient: tuple[Color, Color] | None = None,
    gradient_direction: str = "vertical",
    overlay: float = 0.0,
    padding: float = 0.07,
    box: tuple[int, int, int, int] | None = None,
    **text_options,
) -> Image.Image:
    """Make a complete image (for example a YouTube thumbnail) with ``text`` on it.

    ``padding`` is the empty margin as a fraction of the image size. Other
    keyword arguments go to :func:`draw_text`.
    """
    image = canvas(
        size, background=background, gradient=gradient, gradient_direction=gradient_direction, overlay=overlay
    )
    if box is None:
        mx, my = round(image.width * padding), round(image.height * padding)
        box = (mx, my, image.width - 2 * mx, image.height - 2 * my)
    draw_text(image, text, box, **text_options)
    return image
