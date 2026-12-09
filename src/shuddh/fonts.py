"""Fonts: shaping with HarfBuzz, rasterising with FreeType, and finding fonts.

shuddh does its own text shaping, so it does not depend on Pillow being built
with libraqm. That is what makes Hindi come out right on Windows and in
minimal Linux images.
"""

from __future__ import annotations

import functools
import math
import os
import sys
import unicodedata
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import freetype
import uharfbuzz as hb
from PIL import Image

from shuddh.script import JOINERS, is_devanagari

BUNDLED_FILES = {
    "regular": "Mukta-Regular.ttf",
    "bold": "Mukta-Bold.ttf",
    "extrabold": "Mukta-ExtraBold.ttf",
}
DEFAULT_WEIGHT = "extrabold"
FONT_SUFFIXES = {".ttf", ".otf", ".ttc", ".otc"}

_LOAD_FLAGS = freetype.FT_LOAD_DEFAULT | freetype.FT_LOAD_NO_BITMAP | freetype.FT_LOAD_NO_HINTING


class FontNotFoundError(LookupError):
    """No font matched the given name or path."""


@dataclass(frozen=True)
class Glyph:
    """One shaped glyph. Advances and offsets are in font units."""

    glyph_id: int
    cluster: int  # index of the first character this glyph came from
    x_advance: int
    y_advance: int
    x_offset: int
    y_offset: int


@dataclass(frozen=True)
class FontInfo:
    """A font face that can draw Devanagari."""

    family: str
    style: str
    path: str
    index: int
    bundled: bool
    has_latin: bool

    @property
    def name(self) -> str:
        return f"{self.family} {self.style}".strip()


def _decode(value: bytes | str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value


class Font:
    """A font face ready for shaping and drawing.

    >>> font = Font("Mukta-Bold.ttf")            # doctest: +SKIP
    >>> [g.glyph_id for g in font.shape("कि")]   # ि comes out first  # doctest: +SKIP
    """

    def __init__(self, path: str | os.PathLike, index: int = 0):
        self.path = os.fspath(path)
        if not os.path.isfile(self.path):
            raise FontNotFoundError(f"Font file not found: {self.path}")
        self.index = index
        self._ft = freetype.Face(self.path, index)
        self._hb_face = hb.Face(hb.Blob.from_file_path(self.path), index)
        self._hb_font = hb.Font(self._hb_face)
        self.upem = self._hb_face.upem
        self.family = _decode(self._ft.family_name)
        self.style = _decode(self._ft.style_name)
        self.ascender = self._ft.ascender  # font units, above the baseline
        self.descender = self._ft.descender  # font units, negative
        self._size: float | None = None
        self._strokers: dict[float, freetype.Stroker] = {}
        self._extents: dict[int, tuple[int, int, int, int]] = {}

    @property
    def name(self) -> str:
        return f"{self.family} {self.style}".strip()

    def __repr__(self) -> str:
        return f"Font({self.name!r}, path={self.path!r})"

    # ------------------------------------------------------------ characters

    def glyph_id(self, ch: str) -> int | None:
        """Glyph id for a character, or None if the font has no glyph for it."""
        gid = self._hb_font.get_nominal_glyph(ord(ch))
        return gid or None

    def has_char(self, ch: str) -> bool:
        return self.glyph_id(ch) is not None

    def extents(self, glyph_id: int) -> tuple[int, int, int, int]:
        """Ink box of a glyph in font units: (x_bearing, y_top, width, height).

        ``y_top`` is above the baseline and ``height`` is negative (downwards),
        as in HarfBuzz. Empty glyphs give zeros.
        """
        found = self._extents.get(glyph_id)
        if found is None:
            ext = self._hb_font.get_glyph_extents(glyph_id)
            found = (ext.x_bearing, ext.y_bearing, ext.width, ext.height) if ext else (0, 0, 0, 0)
            self._extents[glyph_id] = found
        return found

    def scripts(self) -> list[str]:
        """OpenType script tags in the font's GSUB table (e.g. ``dev2``, ``latn``)."""
        getter = getattr(self._hb_face, "get_table_script_tags", None)
        if getter is not None:
            return list(getter("GSUB"))
        return list(hb.ot_layout_table_get_script_tags(self._hb_face, "GSUB"))

    # --------------------------------------------------------------- shaping

    def shape(self, text: str, language: str | None = None) -> list[Glyph]:
        """Shape ``text`` into positioned glyphs, in visual order.

        Devanagari and other runs are shaped separately, so Hindi mixed with
        English or digits still gets the Devanagari rules.
        """
        codepoints = [ord(c) for c in text]
        glyphs: list[Glyph] = []
        for start, end, deva in _script_runs(text):
            buf = hb.Buffer()
            buf.add_codepoints(codepoints, start, end - start)
            if deva:
                buf.direction = "ltr"
                buf.script = "Deva"
            buf.guess_segment_properties()
            if language:
                buf.language = language
            hb.shape(self._hb_font, buf, {})
            for info, pos in zip(buf.glyph_infos, buf.glyph_positions, strict=True):
                glyphs.append(
                    Glyph(info.codepoint, info.cluster, pos.x_advance, pos.y_advance, pos.x_offset, pos.y_offset)
                )
        return glyphs

    def width(self, text: str, language: str | None = None) -> int:
        """Advance width of ``text`` in font units."""
        return sum(g.x_advance for g in self.shape(text, language))

    # ----------------------------------------------------------- rasterising

    def _set_size(self, size: float) -> None:
        if size != self._size:
            self._ft.set_char_size(int(round(size * 64)))
            self._size = size

    def _stroker(self, radius: float) -> freetype.Stroker:
        stroker = self._strokers.get(radius)
        if stroker is None:
            stroker = freetype.Stroker()
            stroker.set(
                int(round(radius * 64)),
                freetype.FT_STROKER_LINECAP_ROUND,
                freetype.FT_STROKER_LINEJOIN_ROUND,
                0,
            )
            self._strokers[radius] = stroker
        return stroker

    def rasterize(
        self, glyph_id: int, size: float, x: float, y: float, stroke: float = 0.0
    ) -> tuple[Image.Image | None, int, int]:
        """Render one glyph with its origin at ``(x, y)`` (image coordinates).

        Returns a coverage mask (mode ``L``) and the image position of its
        top-left corner, or ``(None, 0, 0)`` for empty glyphs such as spaces.
        With ``stroke`` > 0 the glyph outline is stroked with that radius in
        pixels (round joins), which gives a clean text outline.
        """
        self._set_size(size)
        ix, iy = math.floor(x), math.floor(y)
        self._ft.load_glyph(glyph_id, _LOAD_FLAGS)
        glyph = self._ft.glyph.get_glyph()
        if stroke > 0:
            glyph.stroke(self._stroker(stroke), True)
        origin = freetype.Vector(int(round((x - ix) * 64)), int(round(-(y - iy) * 64)))
        bitmap_glyph = glyph.to_bitmap(freetype.FT_RENDER_MODE_NORMAL, origin, True)
        bitmap = bitmap_glyph.bitmap
        if not bitmap.width or not bitmap.rows:
            return None, 0, 0
        data = bytes(bitmap.buffer)
        mask = Image.frombuffer("L", (bitmap.width, bitmap.rows), data, "raw", "L", bitmap.pitch, 1)
        return mask, ix + bitmap_glyph.left, iy - bitmap_glyph.top


def _script_runs(text: str) -> list[tuple[int, int, bool]]:
    """Split text into (start, end, is_devanagari) runs.

    Spaces, digits, punctuation and combining marks join the run they touch,
    so "प्रवचन 16" stays one Devanagari run.
    """
    labels: list[bool | None] = []
    for ch in text:
        if is_devanagari(ch):
            labels.append(True)
        elif ch in JOINERS or unicodedata.category(ch)[0] in "MZNPSC":
            labels.append(None)  # neutral
        else:
            labels.append(False)
    current = next((label for label in labels if label is not None), True)
    for i, label in enumerate(labels):
        if label is None:
            labels[i] = current
        else:
            current = label
    runs: list[tuple[int, int, bool]] = []
    start = 0
    for i in range(1, len(text) + 1):
        if i == len(text) or labels[i] != labels[start]:
            runs.append((start, i, bool(labels[start])))
            start = i
    return runs


# ------------------------------------------------------------- finding fonts


def bundled_font_path(weight: str = DEFAULT_WEIGHT) -> Path:
    """Path of a bundled Mukta font: ``regular``, ``bold`` or ``extrabold``."""
    try:
        filename = BUNDLED_FILES[weight.lower()]
    except KeyError:
        choices = ", ".join(BUNDLED_FILES)
        raise ValueError(f"Unknown weight {weight!r}. Choose one of: {choices}") from None
    return Path(str(resources.files("shuddh").joinpath("fonts", filename)))


def _system_font_dirs() -> list[Path]:
    home = Path.home()
    if sys.platform == "win32":
        windir = os.environ.get("WINDIR", r"C:\Windows")
        local = os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local"))
        dirs = [Path(windir) / "Fonts", Path(local) / "Microsoft" / "Windows" / "Fonts"]
    elif sys.platform == "darwin":
        dirs = [
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
            home / "Library" / "Fonts",
        ]
    else:
        dirs = [
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            home / ".local" / "share" / "fonts",
            home / ".fonts",
        ]
    return [d for d in dirs if d.is_dir()]


def _devanagari_faces(path: Path, bundled: bool) -> list[FontInfo]:
    try:
        first = freetype.Face(str(path), 0)
        count = first.num_faces
    except Exception:  # unreadable or not a font
        return []
    found = []
    for index in range(count):
        try:
            face = first if index == 0 else freetype.Face(str(path), index)
        except Exception:
            continue
        if all(face.get_char_index(ord(ch)) for ch in "\u0915\u093f\u094d"):  # क ि ्
            found.append(
                FontInfo(
                    family=_decode(face.family_name),
                    style=_decode(face.style_name),
                    path=str(path),
                    index=index,
                    bundled=bundled,
                    has_latin=bool(face.get_char_index(ord("A"))),
                )
            )
    return found


@functools.lru_cache(maxsize=1)
def _system_fonts() -> tuple[FontInfo, ...]:
    found: list[FontInfo] = []
    for folder in _system_font_dirs():
        for root, _dirs, files in os.walk(folder):
            for filename in sorted(files):
                if Path(filename).suffix.lower() in FONT_SUFFIXES:
                    found.extend(_devanagari_faces(Path(root) / filename, bundled=False))
    return tuple(sorted(found, key=lambda f: (f.family.casefold(), f.style.casefold())))


def bundled_fonts() -> list[FontInfo]:
    fonts: list[FontInfo] = []
    for weight in BUNDLED_FILES:
        fonts.extend(_devanagari_faces(bundled_font_path(weight), bundled=True))
    return fonts


def find_fonts(system: bool = True) -> list[FontInfo]:
    """Fonts that can draw Devanagari: the bundled ones first, then system fonts."""
    return bundled_fonts() + (list(_system_fonts()) if system else [])


def _norm(name: str) -> str:
    return "".join(name.casefold().replace("-", " ").replace("_", " ").split())


_STYLE_FOR_WEIGHT = {
    "regular": ("regular", "book", "normal"),
    "bold": ("bold",),
    "extrabold": ("extrabold", "black", "heavy", "bold"),
}


def load_font(font: Font | str | os.PathLike | None = None, *, weight: str = DEFAULT_WEIGHT) -> Font:
    """Get a :class:`Font` from a Font, a file path or a font name.

    ``None`` gives the bundled Mukta font in ``weight``. A name such as
    ``"Nirmala UI Bold"`` or ``"Mukta"`` is matched against :func:`find_fonts`.
    """
    if isinstance(font, Font):
        return font
    if font is None:
        return Font(bundled_font_path(weight))
    if os.path.isfile(os.fspath(font)):
        return Font(font)
    name = _norm(str(font))
    candidates = find_fonts()
    exact = [f for f in candidates if _norm(f.name) == name]
    family = [f for f in candidates if _norm(f.family) == name]
    if not exact and family:
        preferred = _STYLE_FOR_WEIGHT.get(weight.lower(), ())
        for style in preferred:
            exact = [f for f in family if _norm(f.style) == style]
            if exact:
                break
        exact = exact or family
    if not exact:
        exact = [f for f in candidates if name in _norm(f.name)]
    if not exact:
        raise FontNotFoundError(
            f"No Devanagari font named {str(font)!r} was found. Run 'shuddh fonts' to list the fonts "
            "you can use, or pass the path to a .ttf/.otf file."
        )
    best = exact[0]
    return Font(best.path, best.index)
