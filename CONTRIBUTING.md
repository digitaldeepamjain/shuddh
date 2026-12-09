# Contributing to shuddh

Thank you for helping Hindi look right everywhere. You do not need to be a Unicode or Python expert: a bug report with the exact text and a screenshot is a real contribution. There is a short Hindi version at the end.

## Ways to help

- **Report a problem.** Open an issue with the exact text (copy and paste it, so we get the same characters), what you expected, a screenshot, and the output of `shuddh doctor`.
- **Add test sentences.** Real words in Hindi, Marathi, Nepali, Sanskrit or other Devanagari languages that should pass or fail the checker.
- **Add a checker rule** for a typing mistake you see often (steps below).
- **Help with another script**: Gujarati, Bengali, Gurmukhi, Odia, Tamil, Telugu, Kannada or Malayalam. See the [roadmap](ROADMAP.md) and open an issue first so we agree on the design.
- **Improve the docs** or translate messages.
- Pick an issue labelled **good first issue**. Comment on it before you start so two people do not do the same work.

## Development setup

```bash
git clone https://github.com/digitaldeepamjain/shuddh
cd shuddh
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
```

Python 3.11 or newer is needed. Everything installs from pip; there are no system libraries to set up.

## Where things are

| Path | What it does |
|---|---|
| `src/shuddh/script.py` | Devanagari character tables and akshara splitting |
| `src/shuddh/checker.py` | the `check()` rules, their messages, and `fix()` |
| `src/shuddh/fonts.py` | shaping (HarfBuzz), drawing glyphs (FreeType), finding fonts |
| `src/shuddh/render.py` | wrapping, auto-fit, outline, shadow, backgrounds |
| `src/shuddh/cli.py` | the `shuddh` command |
| `tests/` | pytest tests |
| `scripts/make_readme_images.py` | regenerates the images in `docs/images/` |

## Adding a checker rule

1. Add the rule to `RULES` in `checker.py`: a code, a severity (`error` if the text will render wrong, `warning` if it is very likely a mistake, `info` otherwise), and a message in English and in Hindi.
2. Detect it in `_vowel_sign_issue`, `_mark_issue` or `_text_issues`.
3. If the problem has exactly one correct fix, add that fix to `fix()` and a case to `test_fix`.
4. Add a case to `test_rules`, and check that every word in `VALID` still passes. A rule that flags correct text is worse than no rule.
5. Add a row to the table in `README.md`.

## Pull requests

- Keep each pull request to one change, and include tests.
- Run `pytest`, `ruff check .` and `ruff format --check .` before pushing. CI runs the tests on Linux, Windows and macOS.
- Say what you changed and why. For rendering changes, attach before and after images.
- Write commit messages in the imperative: "Add Gujarati vowel tables", not "Added".
- AI-assisted contributions are welcome when you have read, run and understood the change and can answer review questions about it. Please do not send batches of generated pull requests.

## Releasing (maintainers)

1. Update the version in `src/shuddh/__init__.py` and move the `Unreleased` notes in `CHANGELOG.md` under the new version.
2. Create a GitHub release with a tag such as `v0.1.0`.
3. The `Release` workflow builds the package and publishes it to PyPI. It uses PyPI trusted publishing, so the project must first be registered at <https://pypi.org/manage/account/publishing/> with workflow `release.yml` and environment `pypi`.

## हिंदी में

shuddh में योगदान के लिए धन्यवाद! आपको Unicode या Python का विशेषज्ञ होने की ज़रूरत नहीं है।

- **गलती बताएँ:** issue खोलें, जिसमें सही टेक्स्ट कॉपी-पेस्ट करें, स्क्रीनशॉट लगाएँ और `shuddh doctor` का आउटपुट दें।
- **टेस्ट वाक्य जोड़ें:** हिंदी, मराठी, नेपाली या संस्कृत के असली शब्द जो सही या गलत होने चाहिए।
- **नया नियम जोड़ें:** टाइपिंग की कोई आम गलती जो आपको बार-बार दिखती है (ऊपर के steps देखें)।
- **दूसरी लिपि:** गुजराती, बांग्ला, गुरमुखी, ओड़िया, तमिल, तेलुगु, कन्नड़ या मलयालम के लिए मदद करें। पहले issue खोलें।
- **good first issue** वाले issue से शुरू करें, और काम शुरू करने से पहले उस पर comment कर दें।

सवाल हो तो GitHub Discussions या issue में पूछें। हिंदी में पूछना बिलकुल ठीक है।
