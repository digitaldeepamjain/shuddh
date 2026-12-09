import pytest

from shuddh import Font, FontNotFoundError, find_fonts, load_font
from shuddh.fonts import _script_runs, bundled_font_path


def test_default_font_is_bundled_mukta_extrabold():
    font = load_font()
    assert (font.family, font.style) == ("Mukta", "ExtraBold")
    assert font.upem > 0
    assert font.ascender > 0 > font.descender


@pytest.mark.parametrize(("weight", "style"), [("regular", "Regular"), ("bold", "Bold"), ("extrabold", "ExtraBold")])
def test_bundled_weights(weight, style):
    assert load_font(weight=weight).style == style


def test_unknown_weight():
    with pytest.raises(ValueError, match="Unknown weight"):
        bundled_font_path("thin")


def test_load_by_name_and_path():
    assert load_font("Mukta Bold").style == "Bold"
    assert load_font("mukta").style == "ExtraBold"
    assert load_font("Mukta", weight="regular").style == "Regular"
    assert load_font(bundled_font_path("regular")).style == "Regular"
    font = load_font()
    assert load_font(font) is font


def test_missing_font():
    with pytest.raises(FontNotFoundError):
        load_font("No Such Font 12345")
    with pytest.raises(FontNotFoundError):
        Font("missing-font-file.ttf")


def test_find_fonts_lists_bundled_first():
    names = [f.name for f in find_fonts(system=False)]
    assert names == ["Mukta Regular", "Mukta Bold", "Mukta ExtraBold"]
    assert all(f.bundled and f.has_latin for f in find_fonts(system=False))


def test_font_scripts_and_chars():
    font = load_font()
    assert {"deva", "dev2"} & set(font.scripts())
    assert font.has_char("क")
    assert font.has_char("A")
    assert not font.has_char("த")
    assert font.glyph_id("த") is None


def test_shaping_puts_i_sign_before_its_consonant():
    font = load_font()
    glyphs = font.shape("कि")
    assert [g.cluster for g in glyphs] == [0, 0]
    assert glyphs[1].glyph_id == font.glyph_id("क")
    assert glyphs[0].glyph_id != font.glyph_id("क")


def test_shaping_mixed_text_keeps_devanagari_rules():
    font = load_font()
    ids = [g.glyph_id for g in font.shape("Episode 16: कि")]
    assert ids.index(font.glyph_id("ि")) < ids.index(font.glyph_id("क"))


@pytest.mark.parametrize(
    ("text", "runs"),
    [
        ("Episode 16: कि", [(0, 12, False), (12, 14, True)]),
        ("प्रवचन 16", [(0, 9, True)]),
        ("16 प्रवचन", [(0, 9, True)]),
        ("", []),
    ],
)
def test_script_runs(text, runs):
    assert _script_runs(text) == runs


def test_width_scales_with_text():
    font = load_font()
    assert font.width("शुद्ध हिंदी") > font.width("शुद्ध") > 0


def test_rasterize():
    font = load_font()
    mask, left, top = font.rasterize(font.glyph_id("क"), 64, 10.3, 80.6)
    assert mask is not None and mask.mode == "L" and mask.getbbox()
    assert left >= 0 and top >= 0
    stroked, _, _ = font.rasterize(font.glyph_id("क"), 64, 10.3, 80.6, stroke=4)
    assert stroked.width > mask.width
    assert font.rasterize(font.glyph_id(" "), 64, 0, 0)[0] is None
