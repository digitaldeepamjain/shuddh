"""Find and fix Hindi (Devanagari) text that will render wrong.

``check`` reports problems such as a vowel sign with no letter before it,
marks typed in the wrong order, invisible characters and, when a font is
given, characters the font cannot draw. ``fix`` repairs the problems that
have only one sensible fix.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import asdict, dataclass

from shuddh.script import (
    BINDUS,
    DECOMPOSED_VOWEL_SIGNS,
    DECOMPOSED_VOWELS,
    DOTTED_CIRCLE,
    I_SIGN,
    INVISIBLES,
    JOINERS,
    NUKTA,
    NUKTA_INCLUDED,
    PRECOMPOSED_NUKTA,
    VIRAMA,
    Cat,
    category,
    is_devanagari,
)

ERROR = "error"
WARNING = "warning"
INFO = "info"

# code: (severity, English message, Hindi message). In the messages {c} is the
# character, {p} the character before it, {v} the suggested replacement and
# {n} a Unicode name.
RULES: dict[str, tuple[str, str, str]] = {
    "orphan-vowel-sign": (
        ERROR,
        "Vowel sign {c} has no letter before it.",
        "मात्रा {c} से पहले कोई अक्षर नहीं है।",
    ),
    "vowel-sign-after-virama": (
        ERROR,
        "Vowel sign {c} comes right after a halant (्).",
        "मात्रा {c} हलंत (्) के ठीक बाद आई है।",
    ),
    "sign-before-vowel-sign": (
        ERROR,
        "{p} is typed before the vowel sign {c}. Type the vowel sign first.",
        "{p} मात्रा {c} से पहले टाइप हुआ है। पहले मात्रा लगाएँ।",
    ),
    "orphan-virama": (
        ERROR,
        "Halant (्) has no consonant before it.",
        "हलंत (्) से पहले कोई व्यंजन नहीं है।",
    ),
    "double-virama": (
        ERROR,
        "Halant (्) is typed twice.",
        "हलंत (्) दो बार लगा है।",
    ),
    "orphan-nukta": (
        ERROR,
        "Nukta (़) has no consonant before it.",
        "नुक़्ता (़) से पहले कोई व्यंजन नहीं है।",
    ),
    "nukta-after-vowel-sign": (
        ERROR,
        "Nukta (़) is typed after the vowel sign {p}. Type it right after the consonant.",
        "नुक़्ता (़) मात्रा {p} के बाद टाइप हुआ है। इसे व्यंजन के ठीक बाद लगाएँ।",
    ),
    "orphan-sign": (
        ERROR,
        "{c} has no letter before it.",
        "{c} से पहले कोई अक्षर नहीं है।",
    ),
    "decomposed-vowel-sign": (
        WARNING,
        "{p} + {c} looks like {v} but is typed as two vowel signs. Use {v}.",
        "{p} + {c} देखने में {v} जैसा है पर दो मात्राओं से बना है। {v} लगाएँ।",
    ),
    "multiple-vowel-signs": (
        WARNING,
        "One letter has two vowel signs ({p} and {c}).",
        "एक अक्षर पर दो मात्राएँ हैं ({p} और {c})।",
    ),
    "conflicting-signs": (
        WARNING,
        "One letter has both {p} and {c}. Keep only one.",
        "एक अक्षर पर {p} और {c} दोनों हैं। एक ही रखें।",
    ),
    "duplicate-sign": (
        WARNING,
        "{c} is typed twice.",
        "{c} दो बार लगा है।",
    ),
    "decomposed-vowel-letter": (
        WARNING,
        "{p} + {c} looks like {v} but is typed as two characters. Use {v}.",
        "{p} + {c} देखने में {v} जैसा है पर दो कैरेक्टर से बना है। {v} लगाएँ।",
    ),
    "vowel-sign-on-vowel-letter": (
        WARNING,
        "Vowel sign {c} is attached to the vowel letter {p}.",
        "मात्रा {c} स्वर {p} पर लगी है।",
    ),
    "invisible-char": (
        WARNING,
        "Invisible character {n} found.",
        "अदृश्य कैरेक्टर {n} मिला।",
    ),
    "misplaced-joiner": (
        WARNING,
        "{n} only has an effect right after a halant (्). Here it does nothing.",
        "{n} सिर्फ़ हलंत (्) के बाद काम करता है। यहाँ इसका कोई असर नहीं।",
    ),
    "pipe-as-danda": (
        WARNING,
        "'|' is used as a danda. Use । (and ॥ for ||) instead.",
        "'|' को दंड की तरह लगाया है। इसकी जगह । (और || की जगह ॥) लगाएँ।",
    ),
    "dotted-circle": (
        INFO,
        "Dotted circle ◌ found. Text copied from a broken rendering often contains it.",
        "◌ (डॉटेड सर्कल) मिला। यह अक्सर टूटे हुए टेक्स्ट को कॉपी करने से आता है।",
    ),
    "mixed-nukta-forms": (
        INFO,
        "Nukta letters are typed two ways (one character, and letter + ़). They look "
        "the same, but search and sorting treat them as different.",
        "नुक़्ता वाले अक्षर दो तरह से टाइप हुए हैं (एक कैरेक्टर, और अक्षर + ़)। दिखते एक जैसे हैं, पर सर्च और सॉर्टिंग में अलग माने जाते हैं।",
    ),
    "missing-glyph": (
        ERROR,
        "The font has no glyph for {c} ({n}). It will show as an empty box.",
        "फ़ॉन्ट में {c} ({n}) नहीं है। यह खाली डिब्बे जैसा दिखेगा।",
    ),
    "broken-cluster": (
        ERROR,
        "The font draws a dotted circle ◌ here, so this part will look broken.",
        "फ़ॉन्ट यहाँ ◌ (डॉटेड सर्कल) बनाएगा, इसलिए यह हिस्सा टूटा दिखेगा।",
    ),
}

_LEGACY_HINT_EN = (
    " In Unicode, ि is typed after its consonant. This often happens when text is "
    "converted from Kruti Dev or another legacy font."
)
_LEGACY_HINT_HI = " यूनिकोड में ि व्यंजन के बाद टाइप होती है। यह अक्सर कृतिदेव जैसे पुराने फ़ॉन्ट से बदले गए टेक्स्ट में होता है।"

_ATTACHING = (Cat.VOWEL_SIGN, Cat.VIRAMA, Cat.NUKTA, Cat.BINDU, Cat.VISARGA)


@dataclass(frozen=True)
class Issue:
    """One problem found in the text.

    ``start`` and ``end`` are indexes into the checked string. ``word`` is the
    whitespace-separated word that contains the problem, and ``suggestion`` is
    that word after :func:`fix`, when fixing changes it.
    """

    code: str
    severity: str
    start: int
    end: int
    message: str
    message_hi: str
    word: str
    suggestion: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _char_label(ch: str) -> str:
    return f"U+{ord(ch):04X} {unicodedata.name(ch, 'UNKNOWN')}"


def _word_at(text: str, start: int, end: int) -> str:
    left = start
    while left > 0 and not text[left - 1].isspace():
        left -= 1
    right = max(end, start + 1)
    while right < len(text) and not text[right].isspace():
        right += 1
    return text[left:right]


def _make(text: str, code: str, start: int, end: int, hint: tuple[str, str] = ("", ""), **fmt) -> Issue:
    severity, en, hi = RULES[code]
    word = _word_at(text, start, end)
    fixed = fix(word)
    return Issue(
        code=code,
        severity=severity,
        start=start,
        end=end,
        message=en.format(**fmt) + hint[0],
        message_hi=hi.format(**fmt) + hint[1],
        word=word,
        suggestion=fixed if fixed != word else None,
    )


def _prev_visible_is_devanagari(text: str, i: int) -> bool:
    j = i - 1
    while j >= 0 and text[j] in " \t|":
        j -= 1
    return j >= 0 and is_devanagari(text[j])


def _vowel_sign_issue(text: str, i: int) -> Issue | None:
    ch, prev = text[i], text[i - 1] if i else ""
    pcat = category(prev) if prev else None
    before = category(text[i - 2]) if i >= 2 else None
    if pcat is Cat.CONSONANT or (pcat is Cat.NUKTA and before is Cat.CONSONANT):
        return None
    if pcat is Cat.VOWEL_SIGN:
        if prev == ch:
            return _make(text, "duplicate-sign", i - 1, i + 1, c=ch)
        if (prev, ch) in DECOMPOSED_VOWEL_SIGNS:
            v = DECOMPOSED_VOWEL_SIGNS[(prev, ch)]
            return _make(text, "decomposed-vowel-sign", i - 1, i + 1, c=ch, p=prev, v=v)
        return _make(text, "multiple-vowel-signs", i - 1, i + 1, c=ch, p=prev)
    if pcat is Cat.VIRAMA:
        return _make(text, "vowel-sign-after-virama", i, i + 1, c=ch)
    if pcat in (Cat.BINDU, Cat.VISARGA) and before in (Cat.CONSONANT, Cat.NUKTA):
        return _make(text, "sign-before-vowel-sign", i - 1, i + 1, c=ch, p=prev)
    if pcat is Cat.VOWEL_LETTER:
        if (prev, ch) in DECOMPOSED_VOWELS:
            v = DECOMPOSED_VOWELS[(prev, ch)]
            return _make(text, "decomposed-vowel-letter", i - 1, i + 1, c=ch, p=prev, v=v)
        return _make(text, "vowel-sign-on-vowel-letter", i - 1, i + 1, c=ch, p=prev)
    legacy = ch == I_SIGN and i + 1 < len(text) and category(text[i + 1]) is Cat.CONSONANT
    hint = (_LEGACY_HINT_EN, _LEGACY_HINT_HI) if legacy else ("", "")
    return _make(text, "orphan-vowel-sign", i, i + 1, hint, c=ch)


def _mark_issue(text: str, i: int) -> Issue | None:
    """Issues for halant, nukta, anusvara/candrabindu and visarga."""
    ch, prev = text[i], text[i - 1] if i else ""
    cat = category(ch)
    pcat = category(prev) if prev else None
    before = category(text[i - 2]) if i >= 2 else None

    if cat is Cat.VIRAMA:
        if pcat is Cat.CONSONANT or (pcat is Cat.NUKTA and before is Cat.CONSONANT):
            return None
        if pcat is Cat.VIRAMA:
            return _make(text, "double-virama", i - 1, i + 1)
        return _make(text, "orphan-virama", i, i + 1)

    if cat is Cat.NUKTA:
        if pcat is Cat.CONSONANT and prev not in NUKTA_INCLUDED:
            return None
        if pcat is Cat.NUKTA or prev in NUKTA_INCLUDED:
            return _make(text, "duplicate-sign", i - 1, i + 1, c=ch)
        if pcat is Cat.VOWEL_SIGN and before is Cat.CONSONANT:
            return _make(text, "nukta-after-vowel-sign", i - 1, i + 1, p=prev)
        return _make(text, "orphan-nukta", i, i + 1)

    # anusvara, candrabindu, visarga
    if pcat in (Cat.CONSONANT, Cat.NUKTA, Cat.VOWEL_SIGN, Cat.VOWEL_LETTER):
        return None
    if cat is Cat.VISARGA and pcat is Cat.BINDU:
        return None
    if prev == ch:
        return _make(text, "duplicate-sign", i - 1, i + 1, c=ch)
    if pcat in (Cat.BINDU, Cat.VISARGA):
        return _make(text, "conflicting-signs", i - 1, i + 1, c=ch, p=prev)
    return _make(text, "orphan-sign", i, i + 1, c=ch)


def _text_issues(text: str) -> list[Issue]:
    issues: list[Issue] = []
    for i, ch in enumerate(text):
        cat = category(ch)
        issue: Issue | None = None
        if cat is Cat.VOWEL_SIGN:
            issue = _vowel_sign_issue(text, i)
        elif cat in (Cat.VIRAMA, Cat.NUKTA, Cat.BINDU, Cat.VISARGA):
            issue = _mark_issue(text, i)
        elif cat is Cat.JOINER:
            if not i or text[i - 1] != VIRAMA:
                issue = _make(text, "misplaced-joiner", i, i + 1, n=_char_label(ch))
        elif ch in INVISIBLES:
            issue = _make(text, "invisible-char", i, i + 1, n=f"U+{ord(ch):04X} {INVISIBLES[ch]}")
        elif ch == "|" and (not i or text[i - 1] != "|") and _prev_visible_is_devanagari(text, i):
            issue = _make(text, "pipe-as-danda", i, i + 2 if text[i + 1 : i + 2] == "|" else i + 1)
        elif ch == DOTTED_CIRCLE:
            issue = _make(text, "dotted-circle", i, i + 1)
        if issue:
            issues.append(issue)

    precomposed = [i for i, ch in enumerate(text) if ch in PRECOMPOSED_NUKTA]
    bases = set(PRECOMPOSED_NUKTA.values())
    decomposed = [i for i, ch in enumerate(text) if ch in bases and text[i + 1 : i + 2] == NUKTA]
    if precomposed and decomposed:
        first = min(precomposed[0], decomposed[0])
        issues.append(_make(text, "mixed-nukta-forms", first, first + 1))
    return issues


def _font_issues(text: str, font) -> list[Issue]:
    issues: list[Issue] = []
    seen: set[str] = set()
    for i, ch in enumerate(text):
        if ch in seen:
            continue
        seen.add(ch)
        if ch.isspace() or unicodedata.category(ch) in ("Cc", "Cf"):
            continue
        if not font.has_char(ch):
            issues.append(_make(text, "missing-glyph", i, i + 1, c=ch, n=_char_label(ch)))

    dotted = font.glyph_id(DOTTED_CIRCLE)
    if dotted is None:
        return issues
    clusters = sorted({g.cluster for g in font.shape(text) if g.glyph_id == dotted})
    for start in clusters:
        if text[start] == DOTTED_CIRCLE:
            continue
        end = start + 1
        while end < len(text) and category(text[end]) in _ATTACHING:
            end += 1
        issues.append(_make(text, "broken-cluster", start, end))
    return issues


def check(text: str, font=None) -> list[Issue]:
    """Return the problems found in ``text``, in the order they appear.

    Pass ``font`` (a :class:`shuddh.Font`, a font file path or a font name) to
    also find characters that font cannot draw and places where it would show
    a dotted circle.
    """
    issues = _text_issues(text)
    if font is not None:
        from shuddh.fonts import load_font

        covered = {k for x in issues if x.severity == ERROR for k in range(x.start, x.end)}
        for issue in _font_issues(text, load_font(font)):
            # A text error at the same spot already explains the dotted circle.
            if issue.code == "broken-cluster" and covered & set(range(issue.start, issue.end)):
                continue
            issues.append(issue)
    order = {ERROR: 0, WARNING: 1, INFO: 2}
    return sorted(issues, key=lambda x: (x.start, order[x.severity], x.code))


def has_errors(issues: Iterable[Issue]) -> bool:
    """True if any issue has severity ``"error"``."""
    return any(issue.severity == ERROR for issue in issues)


# --------------------------------------------------------------------- fixing


def _drop_invisibles(chars: list[str]) -> list[str]:
    out: list[str] = []
    for ch in chars:
        if ch in INVISIBLES:
            continue
        if ch in JOINERS and (not out or out[-1] != VIRAMA):
            continue
        out.append(ch)
    return out


def _compose(chars: list[str]) -> list[str]:
    out: list[str] = []
    for ch in chars:
        pair = (out[-1], ch) if out else None
        if pair in DECOMPOSED_VOWELS:
            out[-1] = DECOMPOSED_VOWELS[pair]
        elif pair in DECOMPOSED_VOWEL_SIGNS and len(out) >= 2 and category(out[-2]) in (Cat.CONSONANT, Cat.NUKTA):
            out[-1] = DECOMPOSED_VOWEL_SIGNS[pair]
        else:
            out.append(ch)
    return out


def _consonant_cluster_end(chars: list[str], i: int) -> int:
    """End of the consonant cluster (C N? (H ZWJ? C N?)*) that starts at ``i``."""
    n = len(chars)
    j = i + 1
    while True:
        if j < n and chars[j] == NUKTA:
            j += 1
        if j < n and chars[j] == VIRAMA:
            k = j + 1
            if k < n and chars[k] in JOINERS:
                k += 1
            if k < n and category(chars[k]) is Cat.CONSONANT:
                j = k + 1
                continue
        return j


def _move_legacy_i_sign(chars: list[str]) -> list[str]:
    """ि typed before its consonant (legacy font order) → after the consonant cluster."""
    out = list(chars)
    i = 0
    while i < len(out):
        if out[i] == I_SIGN and i + 1 < len(out) and category(out[i + 1]) is Cat.CONSONANT:
            prev = category(out[i - 1]) if i else None
            attached = prev is Cat.CONSONANT or (prev is Cat.NUKTA and i >= 2 and category(out[i - 2]) is Cat.CONSONANT)
            if not attached:
                end = _consonant_cluster_end(out, i + 1)
                out[i:end] = [*out[i + 1 : end], I_SIGN]
                i = end
                continue
        i += 1
    return out


def _reorder_marks(chars: list[str]) -> list[str]:
    out = list(chars)
    changed = True
    while changed:
        changed = False
        for i in range(1, len(out)):
            a, b = out[i - 1], out[i]
            base = category(out[i - 2]) if i >= 2 else None
            nukta_after_sign = b == NUKTA and category(a) is Cat.VOWEL_SIGN and base is Cat.CONSONANT
            bindu_before_sign = a in BINDUS and category(b) is Cat.VOWEL_SIGN and base in (Cat.CONSONANT, Cat.NUKTA)
            if nukta_after_sign or bindu_before_sign:
                out[i - 1], out[i] = b, a
                changed = True
    return out


def _drop_repeated_marks(chars: list[str]) -> list[str]:
    out: list[str] = []
    for ch in chars:
        if out and ch == out[-1] and category(ch) in _ATTACHING:
            continue
        if ch == NUKTA and out and out[-1] in NUKTA_INCLUDED:
            continue
        out.append(ch)
    return out


def _pipes_to_dandas(text: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(text):
        if text[i] == "|" and _prev_visible_is_devanagari(text, i):
            double = text[i + 1 : i + 2] == "|"
            out.append("॥" if double else "।")  # ॥ or ।
            i += 2 if double else 1
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def fix(text: str) -> str:
    """Return ``text`` with the safe, unambiguous problems fixed.

    Fixed: invisible characters, joiners that do nothing, vowels typed as two
    characters (अ + ा → आ, ा + ॅ → ॉ), ि typed before its consonant (legacy
    font order), nukta or anusvara typed in the wrong order, marks typed twice,
    and ``|`` used as a danda. Everything else is left as it is; run
    :func:`check` to see it.
    """
    chars = list(text)
    for step in (_drop_invisibles, _compose, _move_legacy_i_sign, _reorder_marks, _drop_repeated_marks):
        chars = step(chars)
    return _pipes_to_dandas("".join(chars))
