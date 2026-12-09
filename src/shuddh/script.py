"""Devanagari character classes and akshara (syllable) segmentation.

The tables follow the Unicode Indic_Syllabic_Category property for the
Devanagari block (U+0900..U+097F). They are written out by hand so the package
has no dependency on a specific Unicode database version.

Adding another Indic script means adding the same kind of tables for its block;
see CONTRIBUTING.md.
"""

from __future__ import annotations

from enum import Enum


class Cat(Enum):
    """Role of a character inside an Indic syllable."""

    CONSONANT = "consonant"
    VOWEL_LETTER = "vowel_letter"
    VOWEL_SIGN = "vowel_sign"  # matra
    VIRAMA = "virama"  # halant
    NUKTA = "nukta"
    BINDU = "bindu"  # anusvara, candrabindu
    VISARGA = "visarga"
    TONE = "tone"  # Vedic stress marks
    JOINER = "joiner"  # ZWJ / ZWNJ
    OTHER = "other"


def _span(first: int, last: int) -> set[str]:
    return {chr(cp) for cp in range(first, last + 1)}


ZWNJ = "\u200c"
ZWJ = "\u200d"
VIRAMA = "\u094d"
NUKTA = "\u093c"
I_SIGN = "\u093f"  # ि, the one vowel sign that is drawn before its consonant
DOTTED_CIRCLE = "\u25cc"
DANDA = "\u0964"
DOUBLE_DANDA = "\u0965"

CONSONANTS = frozenset(_span(0x0915, 0x0939) | _span(0x0958, 0x095F) | _span(0x0978, 0x097F))
VOWEL_LETTERS = frozenset(_span(0x0904, 0x0914) | _span(0x0960, 0x0961) | _span(0x0972, 0x0977))
VOWEL_SIGNS = frozenset(
    {"\u093a", "\u093b", "\u094e", "\u094f", "\u0962", "\u0963"} | _span(0x093E, 0x094C) | _span(0x0955, 0x0957)
)
BINDUS = frozenset({"\u0900", "\u0901", "\u0902"})
VISARGAS = frozenset({"\u0903"})
TONES = frozenset(_span(0x0951, 0x0954))
JOINERS = frozenset({ZWNJ, ZWJ})

# Letters that already contain a nukta. U+0958..U+095F are excluded from Unicode
# composition, so NFC turns them into consonant + U+093C.
PRECOMPOSED_NUKTA = {
    "\u0958": "\u0915",  # क़
    "\u0959": "\u0916",  # ख़
    "\u095a": "\u0917",  # ग़
    "\u095b": "\u091c",  # ज़
    "\u095c": "\u0921",  # ड़
    "\u095d": "\u0922",  # ढ़
    "\u095e": "\u092b",  # फ़
    "\u095f": "\u092f",  # य़
}
NUKTA_INCLUDED = frozenset(set(PRECOMPOSED_NUKTA) | {"\u0929", "\u0931", "\u0934"})  # + ऩ ऱ ऴ

# Vowel letters that people often type as two characters. Unicode (Table 12-1,
# "Devanagari Vowel Letters") says to use the single code point instead.
DECOMPOSED_VOWELS = {
    ("\u0905", "\u093e"): "\u0906",  # अ + ा → आ
    ("\u0905", "\u0945"): "\u0972",  # अ + ॅ → ॲ
    ("\u0905", "\u0946"): "\u0904",  # अ + ॆ → ऄ
    ("\u0905", "\u0949"): "\u0911",  # अ + ॉ → ऑ
    ("\u0905", "\u094a"): "\u0912",  # अ + ॊ → ऒ
    ("\u0905", "\u094b"): "\u0913",  # अ + ो → ओ
    ("\u0905", "\u094c"): "\u0914",  # अ + ौ → औ
    ("\u0906", "\u0945"): "\u0911",  # आ + ॅ → ऑ
    ("\u0906", "\u0946"): "\u0912",  # आ + ॆ → ऒ
    ("\u0906", "\u0947"): "\u0913",  # आ + े → ओ
    ("\u0906", "\u0948"): "\u0914",  # आ + ै → औ
    ("\u0909", "\u0941"): "\u090a",  # उ + ु → ऊ
    ("\u090b", "\u0943"): "\u0960",  # ऋ + ृ → ॠ
    ("\u090c", "\u0962"): "\u0961",  # ऌ + ॢ → ॡ
    ("\u090f", "\u0945"): "\u090d",  # ए + ॅ → ऍ
    ("\u090f", "\u0946"): "\u090e",  # ए + ॆ → ऎ
    ("\u090f", "\u0947"): "\u0910",  # ए + े → ऐ
}

# Vowel signs typed as two signs. ा + े looks like ो, but it is two code points.
DECOMPOSED_VOWEL_SIGNS = {
    ("\u093e", "\u0945"): "\u0949",  # ा + ॅ → ॉ
    ("\u093e", "\u0946"): "\u094a",  # ा + ॆ → ॊ
    ("\u093e", "\u0947"): "\u094b",  # ा + े → ो
    ("\u093e", "\u0948"): "\u094c",  # ा + ै → ौ
}

# Characters that take no space and are almost always pasted in by accident.
INVISIBLES = {
    "\u00ad": "SOFT HYPHEN",
    "\u180e": "MONGOLIAN VOWEL SEPARATOR",
    "\u200b": "ZERO WIDTH SPACE",
    "\u2060": "WORD JOINER",
    "\ufeff": "ZERO WIDTH NO-BREAK SPACE (BOM)",
}

_CATEGORY: dict[str, Cat] = {}
for _chars, _cat in (
    (CONSONANTS, Cat.CONSONANT),
    (VOWEL_LETTERS, Cat.VOWEL_LETTER),
    (VOWEL_SIGNS, Cat.VOWEL_SIGN),
    ({VIRAMA}, Cat.VIRAMA),
    ({NUKTA}, Cat.NUKTA),
    (BINDUS, Cat.BINDU),
    (VISARGAS, Cat.VISARGA),
    (TONES, Cat.TONE),
    (JOINERS, Cat.JOINER),
):
    for _ch in _chars:
        _CATEGORY[_ch] = _cat

# Marks that attach to the letter before them.
MARKS = frozenset({Cat.VOWEL_SIGN, Cat.VIRAMA, Cat.NUKTA, Cat.BINDU, Cat.VISARGA, Cat.TONE})


def category(ch: str) -> Cat:
    """Return the syllable role of a single character."""
    return _CATEGORY.get(ch, Cat.OTHER)


def is_devanagari(ch: str) -> bool:
    """True for characters in the Devanagari, Devanagari Extended or Vedic blocks."""
    return "\u0900" <= ch <= "\u097f" or "\ua8e0" <= ch <= "\ua8ff" or "\u1cd0" <= ch <= "\u1cff"


def aksharas(text: str) -> list[str]:
    """Split text into aksharas: the units a reader sees as one letter.

    A conjunct stays together with its vowel sign and marks, so
    ``aksharas("क्षत्रिय")`` is ``["क्ष", "त्रि", "य"]``. Other characters
    (spaces, Latin letters, digits, punctuation) come out one per item, with
    any stray marks that follow them.
    """
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        start = i
        cat = category(text[i])
        i += 1
        if cat is Cat.CONSONANT:
            while True:
                if i < n and text[i] == NUKTA:
                    i += 1
                if i < n and text[i] == VIRAMA:
                    j = i + 1
                    if j < n and text[j] in JOINERS:
                        j += 1
                    if j < n and category(text[j]) is Cat.CONSONANT:
                        i = j + 1  # conjunct continues
                        continue
                    i = j  # word-final halant (and joiner)
                break
        while i < n and category(text[i]) in MARKS:
            i += 1
        out.append(text[start:i])
    return out
