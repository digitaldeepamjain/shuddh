# Roadmap

Items marked **good first issue** are small and well defined. Comment on the matching issue before you start, so two people do not do the same work.

## Next release (0.2)

- [ ] Publish to PyPI, so `pip install shuddh` works.
- [ ] Gradient fill for the text itself, not only the background. **good first issue**
- [ ] Two styles in one image: a large title line and a smaller subtitle line.
- [ ] Font fallback: draw characters the main font lacks (Latin, symbols) with a second font.
- [ ] Tests and examples for Marathi letter forms with `language="mr"`. **good first issue**
- [ ] More real sentences in Hindi, Marathi, Nepali and Sanskrit for the checker tests. **good first issue**
- [ ] Hindi translation of the command line help. **good first issue**

## More scripts

The checker knows only Devanagari today. Each script below is a self-contained piece of work: character tables, rules that differ from Devanagari, and tests.

- [ ] Gujarati (ગુજરાતી)
- [ ] Bengali and Assamese (বাংলা)
- [ ] Gurmukhi (ਗੁਰਮੁਖੀ)
- [ ] Odia (ଓଡ଼ିଆ)
- [ ] Tamil (தமிழ்)
- [ ] Telugu (తెలుగు)
- [ ] Kannada (ಕನ್ನಡ)
- [ ] Malayalam (മലയാളം)

The first step, before any of these, is to turn the Devanagari constants in `script.py` into a per-script table object that the checker can look up by Unicode block.

## Bigger ideas

- [ ] Convert legacy-font text (Kruti Dev, Chanakya) to Unicode.
- [ ] A web page where people can try shuddh in the browser.
- [ ] Batch mode: render many thumbnails from a CSV file.
- [ ] Right-to-left scripts (Urdu) with bidirectional layout.
