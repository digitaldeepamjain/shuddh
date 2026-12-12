# shuddh (शुद्ध)

**Correct Hindi (Devanagari) text on images, from Python.** Matras in the right place, real conjuncts, thumbnails that size the text for you, and a checker that catches broken Hindi before anyone sees it.

[![CI](https://github.com/digitaldeepamjain/shuddh/actions/workflows/ci.yml/badge.svg)](https://github.com/digitaldeepamjain/shuddh/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

![The same Hindi text drawn by Pillow without libraqm (broken matras and conjuncts) and by shuddh (correct)](docs/images/before-after.png)

## Why

Devanagari needs *shaping*: ि is typed after its consonant but drawn before it, क + ् + ष becomes क्ष, र् moves on top of the next letter. Pillow only does this when libraqm is available, and on the Windows machine we tested, Pillow 13.0 reported that it was not. The result is the red line above: कतािब instead of किताब.

shuddh shapes text itself with [HarfBuzz](https://harfbuzz.github.io/) (through uharfbuzz) and draws the glyphs with [FreeType](https://freetype.org/) (through freetype-py). Pillow is only used for the image. It works the same on Windows, macOS and Linux, with nothing to install outside pip.

## Features

- **Correct rendering** of Hindi, Marathi, Sanskrit, Nepali and mixed Hindi + English text.
- **Auto-fit**: the text is made as large as the box allows, measured on the real ink of the letters, not the font's line height.
- **Safe wrapping**: lines break only between words, never inside a conjunct, and a danda (।) never starts a line. Lines are balanced.
- **Thumbnail styling**: outline, drop shadow, highlighted words (`*like this*`), gradient or photo backgrounds, presets for YouTube, YouTube 4K, square, story and podcast covers.
- **Checker** (`shuddh check`): finds 21 kinds of problems, from a matra with no letter before it to invisible characters and glyphs your font does not have. Messages in English or Hindi.
- **Fixer** (`shuddh fix`): repairs the problems that have only one right answer, such as text converted from Kruti Dev (`िकताब` → `किताब`).
- **Bundled font**: Mukta (Regular, Bold, ExtraBold), so it works out of the box. Any `.ttf`/`.otf` or installed Devanagari font also works.

| | |
|---|---|
| ![A YouTube-style thumbnail: सिर्फ़ ५ मिनट में पाइथन सीखें, with the word पाइथन highlighted](docs/images/example-youtube.jpg) | ![A square post: शुद्ध हिंदी, हर इमेज पर](docs/images/example-square.png) |

## Install

shuddh is not on PyPI yet. Until the first release, install it from GitHub:

```bash
pip install git+https://github.com/digitaldeepamjain/shuddh
```

It needs Python 3.11 or newer. Check that everything works on your computer:

```bash
shuddh doctor
```

## Command line

Make a YouTube thumbnail (1280×720) with a highlighted word, an outline and a shadow:

```bash
shuddh render "सिर्फ़ ५ मिनट में *पाइथन* सीखें" -o thumbnail.jpg \
  --gradient "#7c2d12,#1e1b4b" --direction diagonal \
  --highlight "#FFD60A" --stroke 8 --shadow
```

Useful options: `--size youtube-4k` (or `square`, `story`, `podcast`, `1920x1080`), `--bg photo.jpg --overlay 0.4`, `--font "Nirmala UI Bold"`, `--align left`, `--box X,Y,W,H`. Run `shuddh render --help` for all of them. `render` checks the text first and prints any problems; add `--strict` to refuse to render text with errors.

Make one thumbnail per episode with `shuddh batch episodes.csv --out thumbnails/ --highlight "#FFD60A"`. Save `episodes.csv` as UTF-8 (with or without a BOM):

```csv
text,output,bg,highlight
"नमस्ते, *दुनिया*",01.jpg,#101828,
*पाइथन* सीखें,02.png,,#00FFFF
```

`text` and `output` are required. Give each image a path relative to `--out`. The optional `bg` and `highlight` columns override the `render` options for that row; blank cells keep the command-line defaults. Like `render`, `batch` reports text problems and `--strict` skips images with errors, not warnings. If a row fails, `batch` reports its row number, continues with the other rows and exits with 1.

Check text before you publish it:

```console
$ shuddh check "िकताब अाम राम|"
1:1    error    orphan-vowel-sign  िकताब  →  किताब
       Vowel sign ि has no letter before it. In Unicode, ि is typed after its consonant. This often happens when text is converted from Kruti Dev or another legacy font.
1:7    warning  decomposed-vowel-letter  अाम  →  आम
       अ + ा looks like आ but is typed as two characters. Use आ.
1:14   warning  pipe-as-danda  राम|  →  राम।
       '|' is used as a danda. Use । (and ॥ for ||) instead.
1 error, 2 warnings, 0 notes.
```

`check` exits with 1 when it finds an error (or any warning, with `--strict`), so it can guard a script or a CI job. Add `--hindi` for messages in Hindi, `--json` for machine-readable output, `--font NAME` to also check that a font can draw every character, and `-f FILE` to check a file.

Fix what can be fixed safely:

```console
$ shuddh fix "िकताब अाम राम|"
किताब आम राम।
```

List the fonts you can use (bundled and installed):

```bash
shuddh fonts
```

## Python

```python
from shuddh import check, fix, render

image = render(
    "सिर्फ़ ५ मिनट में *पाइथन* सीखें",
    size="youtube",  # or "youtube-4k", "square", "story", "podcast", (width, height)
    gradient=("#7c2d12", "#1e1b4b"),
    gradient_direction="diagonal",
    highlight_color="#FFD60A",  # colour for words in *stars*
    stroke_width=8,
    shadow=True,
)
image.save("thumbnail.jpg", quality=92)

for issue in check("िकताब"):
    print(issue.severity, issue.code, issue.message, issue.suggestion)

fix("िकताब अाम राम|")  # 'किताब आम राम।'
```

Write on an image you already have:

```python
from PIL import Image
from shuddh import draw_text

photo = Image.open("photo.jpg")
layout = draw_text(photo, "आज का विचार", box=(80, 60, 1100, 300), stroke_width=6, align="left")
print(layout.font_size, layout.lines, layout.fits)
photo.save("photo-with-text.jpg")
```

Choose a font by name or file; `None` means the bundled Mukta ExtraBold:

```python
from shuddh import find_fonts, render

for font in find_fonts():
    print(font.name, font.path)

render("नमस्ते", font="Nirmala UI Bold")
render("नमस्ते", font="fonts/MyFont.ttf")
```

Other helpers: `aksharas("क्षत्रिय")` splits text into the letters a reader sees (`["क्ष", "त्रि", "य"]`), and `canvas()` makes a background without text.

## What the checker finds

| Code | Severity | Example | `fix` repairs it |
|---|---|---|---|
| `orphan-vowel-sign` | error | `िकताब` | when ि is just in the wrong order |
| `vowel-sign-after-virama` | error | `क्ा` | no |
| `sign-before-vowel-sign` | error | `कंि` | yes |
| `orphan-virama` | error | `्क` | no |
| `double-virama` | error | `क््ष` | yes |
| `orphan-nukta` | error | `़क` | no |
| `nukta-after-vowel-sign` | error | `कि़ला` | yes |
| `orphan-sign` | error | `ं` at the start of a word | no |
| `decomposed-vowel-sign` | warning | `डाॅक्टर` | yes |
| `multiple-vowel-signs` | warning | `कीे` | no |
| `conflicting-signs` | warning | `कँं` | no |
| `duplicate-sign` | warning | `काा` | yes |
| `decomposed-vowel-letter` | warning | `अाम` | yes |
| `vowel-sign-on-vowel-letter` | warning | `इि` | no |
| `invisible-char` | warning | a zero-width space inside a word | yes |
| `misplaced-joiner` | warning | a zero-width joiner that is not after ् | yes |
| `pipe-as-danda` | warning | `राम\|` | yes |
| `dotted-circle` | info | `◌` in the text | no |
| `mixed-nukta-forms` | info | ज़ typed as one character in one place and as ज + ़ in another | no |
| `missing-glyph` | error, with `--font` | Tamil text with a Hindi-only font | no |
| `broken-cluster` | error, with `--font` | the font would draw ◌ | no |

## Limits

- The checker knows Devanagari. Other Indian scripts are on the [roadmap](ROADMAP.md) and are a good first contribution.
- A text block uses one font. Characters the font does not have come out as boxes; `check(text, font=...)` tells you which.
- Right-to-left scripts (Urdu, Arabic) are not laid out, and colour emoji are not drawn.

## Contributing

Bug reports with a screenshot, new checker rules, examples in Marathi, Nepali or Sanskrit, and support for more scripts are all welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [roadmap](ROADMAP.md). Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md).

## हिंदी में

**shuddh** एक Python लाइब्रेरी और कमांड-लाइन टूल है जो इमेज पर हिंदी सही लिखता है: मात्राएँ सही जगह, संयुक्ताक्षर सही, और थंबनेल में टेक्स्ट अपने-आप डिब्बे में फ़िट। यह गलत टाइप हुई हिंदी भी पकड़ता और ठीक करता है, जैसे कृतिदेव से बदले टेक्स्ट में `िकताब` की जगह `किताब`।

```bash
pip install git+https://github.com/digitaldeepamjain/shuddh
shuddh render "नमस्ते दुनिया" -o thumbnail.jpg --stroke 8 --shadow
shuddh check --hindi "िकताब"
shuddh fix "िकताब"
```

योगदान का स्वागत है: नए नियम, मराठी, नेपाली या संस्कृत के उदाहरण, और गुजराती, बांग्ला, गुरमुखी जैसी दूसरी लिपियाँ। शुरुआत के लिए [CONTRIBUTING.md](CONTRIBUTING.md) देखें।

## Credits and license

The code is under the [MIT license](LICENSE). The bundled [Mukta](https://github.com/EkType/Mukta) fonts are by Ek Type (Girish Dalvi) under the SIL Open Font License 1.1, included as [src/shuddh/fonts/OFL.txt](src/shuddh/fonts/OFL.txt). Text shaping is done by HarfBuzz and glyph drawing by FreeType.
