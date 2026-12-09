import pytest

from shuddh import check, fix, has_errors, load_font
from shuddh.checker import RULES, _font_issues

VALID = [
    "नमस्ते",
    "क्षत्रिय",
    "श्रीमद्भगवद्गीता",
    "प्रवचन",
    "ज्ञान",
    "कर्म",
    "आत्मा",
    "स्वाध्याय",
    "द्रव्य",
    "हिन्दी",
    "हिंदी",
    "चाँद",
    "दुःख",
    "ॐ नमः सिद्धेभ्यः",
    "राम। सीता॥",
    "१२३",
    "क्\u200dष",  # ZWJ after halant: half form
    "क्\u200cष",  # ZWNJ after halant: visible halant
    "क\u093cिला",  # क़िला with nukta as a mark
    "\u095bिंदगी",  # ज़िंदगी with the one-character ज़
    "ऑफ\u093cिस",  # ऑफ़िस
    "डॉक्टर",
    "Episode 16: प्रवचन",
    "a | b",
]


@pytest.mark.parametrize("text", VALID)
def test_valid_text_has_no_issues(text):
    assert check(text) == []


@pytest.mark.parametrize(
    ("text", "code", "severity"),
    [
        ("िकताब", "orphan-vowel-sign", "error"),
        (" ा", "orphan-vowel-sign", "error"),
        ("क्ा", "vowel-sign-after-virama", "error"),
        ("कंि", "sign-before-vowel-sign", "error"),
        ("्क", "orphan-virama", "error"),
        ("क््ष", "double-virama", "error"),
        ("\u093cक", "orphan-nukta", "error"),
        ("कि\u093c", "nukta-after-vowel-sign", "error"),
        ("ं", "orphan-sign", "error"),
        ("डाॅक्टर", "decomposed-vowel-sign", "warning"),
        ("कीे", "multiple-vowel-signs", "warning"),
        ("कँं", "conflicting-signs", "warning"),
        ("काा", "duplicate-sign", "warning"),
        ("\u095b\u093c", "duplicate-sign", "warning"),  # ज़ already has its nukta
        ("अाम", "decomposed-vowel-letter", "warning"),
        ("इि", "vowel-sign-on-vowel-letter", "warning"),
        ("नम\u200bस्ते", "invisible-char", "warning"),
        ("नम\u200dस्ते", "misplaced-joiner", "warning"),
        ("राम|", "pipe-as-danda", "warning"),
        ("कि◌", "dotted-circle", "info"),
        ("\u095bरा ज\u093cरा", "mixed-nukta-forms", "info"),
    ],
)
def test_rules(text, code, severity):
    issues = check(text)
    found = [i for i in issues if i.code == code]
    assert found, f"expected {code} in {[i.code for i in issues]}"
    issue = found[0]
    assert issue.severity == severity == RULES[code][0]
    assert issue.message
    assert issue.message_hi
    assert 0 <= issue.start < issue.end <= len(text)


def test_legacy_i_sign_gets_a_hint_and_a_suggestion():
    (issue,) = check("िकताब")
    assert "Kruti Dev" in issue.message
    assert "कृतिदेव" in issue.message_hi
    assert issue.word == "िकताब"
    assert issue.suggestion == "किताब"


def test_double_pipe_is_one_issue():
    issues = check("राम||")
    assert [i.code for i in issues] == ["pipe-as-danda"]
    assert (issues[0].start, issues[0].end) == (3, 5)
    assert issues[0].suggestion == "राम॥"


def test_issue_positions_point_at_the_problem():
    text = "नमस्ते िकताब"
    (issue,) = check(text)
    assert text[issue.start] == "ि"
    assert issue.word == "िकताब"


def test_issues_are_sorted_and_serialisable():
    issues = check("िकताब अाम \u093cक")
    assert [i.start for i in issues] == sorted(i.start for i in issues)
    assert issues[0].to_dict()["code"] == "orphan-vowel-sign"
    assert has_errors(issues)
    assert not has_errors(check("अाम"))


@pytest.mark.parametrize(
    ("broken", "fixed"),
    [
        ("िकताब", "किताब"),
        ("िक्ष", "क्षि"),  # ि before a conjunct moves after it
        ("िक\u093c", "क\u093cि"),  # and after a nukta
        ("अाम", "आम"),
        ("एेनक", "ऐनक"),
        ("डाॅक्टर", "डॉक्टर"),
        ("कि\u093cला", "क\u093cिला"),  # कि़ला → क़िला
        ("कंि", "किं"),
        ("राम|", "राम।"),
        ("राम ||", "राम ॥"),
        ("नम\u200bस्ते", "नमस्ते"),
        ("नम\u200dस्ते", "नमस्ते"),
        ("\ufeffनमस्ते", "नमस्ते"),
        ("क््ष", "क्ष"),
        ("काा", "का"),
        ("\u095b\u093c", "\u095b"),
        ("क्\u200dष", "क्\u200dष"),  # a joiner that does something stays
        ("a | b", "a | b"),  # pipes in English stay
        ("नमस्ते", "नमस्ते"),
        ("", ""),
    ],
)
def test_fix(broken, fixed):
    assert fix(broken) == fixed


@pytest.mark.parametrize(
    "text",
    ["िकताब कंि कि\u093cला अाम राम||", "डाॅक्टर नम\u200bस्ते क््ष", "िक्ष \u095b\u093c"],
)
def test_fix_is_idempotent_and_leaves_no_fixable_problems(text):
    once = fix(text)
    assert fix(once) == once
    assert check(once) == []


def test_font_check_finds_missing_glyphs():
    issues = check("नमस्ते தமிழ்", font=load_font())
    missing = [i for i in issues if i.code == "missing-glyph"]
    assert missing
    assert all(i.severity == "error" for i in missing)
    assert "U+0BA4" in missing[0].message


def test_font_check_passes_good_text():
    assert check("प्रवचन १६: कारणशुद्धपर्याय", font=load_font()) == []


def test_font_check_does_not_repeat_text_errors():
    codes = [i.code for i in check("ि", font=load_font())]
    assert codes == ["orphan-vowel-sign"]


def test_font_check_reports_dotted_circles():
    issues = _font_issues("ि", load_font())
    assert [i.code for i in issues] == ["broken-cluster"]


def test_font_can_be_given_by_name():
    assert check("தமிழ்", font="Mukta")
