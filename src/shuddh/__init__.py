"""shuddh (शुद्ध): correct Hindi (Devanagari) text on images, and a checker for broken Hindi text.

>>> from shuddh import render, check, fix
>>> fix("िकताब")
'किताब'
"""

__version__ = "0.1.0"

from shuddh.checker import Issue, check, fix, has_errors
from shuddh.fonts import Font, FontInfo, FontNotFoundError, find_fonts, load_font
from shuddh.render import PRESETS, Shadow, TextLayout, canvas, draw_text, image_size, render
from shuddh.script import aksharas

__all__ = [
    "PRESETS",
    "Font",
    "FontInfo",
    "FontNotFoundError",
    "Issue",
    "Shadow",
    "TextLayout",
    "__version__",
    "aksharas",
    "canvas",
    "check",
    "draw_text",
    "find_fonts",
    "fix",
    "has_errors",
    "image_size",
    "load_font",
    "render",
]
