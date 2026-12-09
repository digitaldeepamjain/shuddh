import pytest

from shuddh import aksharas
from shuddh.script import Cat, category, is_devanagari


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("क्षत्रिय", ["क्ष", "त्रि", "य"]),
        ("नमस्ते", ["न", "म", "स्ते"]),
        ("हिंदी", ["हिं", "दी"]),
        ("श्रीमद्भगवद्गीता", ["श्री", "म", "द्भ", "ग", "व", "द्गी", "ता"]),
        ("दुःख", ["दुः", "ख"]),
        ("क\u093cिला", ["क\u093cि", "ला"]),  # क़िला, nukta as a mark
        ("राम।", ["रा", "म", "।"]),
        ("जगत्", ["ज", "ग", "त्"]),
        ("क्\u200dष", ["क्\u200dष"]),  # ZWJ asks for the half form; still one akshara
        ("Hi 16", ["H", "i", " ", "1", "6"]),
        ("", []),
    ],
)
def test_aksharas(text, expected):
    assert aksharas(text) == expected


def test_aksharas_keep_every_character():
    text = "ॐ नमः सिद्धेभ्यः। Episode 16: कारणशुद्धपर्याय ि"
    assert "".join(aksharas(text)) == text


@pytest.mark.parametrize(
    ("ch", "cat"),
    [
        ("क", Cat.CONSONANT),
        ("\u095b", Cat.CONSONANT),  # ज़ as one code point
        ("आ", Cat.VOWEL_LETTER),
        ("ि", Cat.VOWEL_SIGN),
        ("्", Cat.VIRAMA),
        ("\u093c", Cat.NUKTA),
        ("ं", Cat.BINDU),
        ("ँ", Cat.BINDU),
        ("ः", Cat.VISARGA),
        ("\u200d", Cat.JOINER),
        ("।", Cat.OTHER),
        ("A", Cat.OTHER),
    ],
)
def test_category(ch, cat):
    assert category(ch) is cat


def test_is_devanagari():
    assert is_devanagari("क")
    assert is_devanagari("।")
    assert not is_devanagari("A")
    assert not is_devanagari(" ")
