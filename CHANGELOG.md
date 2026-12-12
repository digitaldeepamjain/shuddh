# Changelog

All notable changes to this project are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [0.1.0] - Unreleased

### Added

- Text shaping with HarfBuzz and glyph drawing with FreeType, so Hindi renders correctly even when Pillow has no libraqm.
- `render`, `draw_text` and `canvas`: auto-fit measured on the real ink, balanced wrapping that never splits a word, outline, drop shadow, highlighted `*words*`, colour, gradient and photo backgrounds, and size presets.
- `check` with 21 rules for Devanagari text, messages in English and Hindi, and font checks for missing glyphs and dotted circles.
- `fix` for the safe repairs, including ि typed in legacy (Kruti Dev) order.
- `aksharas` to split text into aksharas.
- The `shuddh` command: `check`, `fix`, `render`, `batch` (one image per CSV row), `fonts` and `doctor`.
- Bundled Mukta fonts (Regular, Bold, ExtraBold) under the SIL Open Font License 1.1.
