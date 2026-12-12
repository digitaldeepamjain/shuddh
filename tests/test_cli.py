import json

import pytest
from PIL import Image

from shuddh import __version__
from shuddh.cli import main


def test_check_clean_text(capsys):
    assert main(["check", "नमस्ते"]) == 0
    assert "No problems found." in capsys.readouterr().out


def test_check_errors_exit_with_1(capsys):
    assert main(["check", "िकताब"]) == 1
    out = capsys.readouterr().out
    assert "orphan-vowel-sign" in out
    assert "किताब" in out
    assert "1 error, 0 warnings, 0 notes." in out


def test_check_in_hindi(capsys):
    main(["check", "--hindi", "िकताब"])
    out = capsys.readouterr().out
    assert "मात्रा" in out
    assert "1 गलती" in out


def test_check_json(capsys):
    assert main(["check", "--json", "अाम"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data[0]["code"] == "decomposed-vowel-letter"
    assert data[0]["suggestion"] == "आम"


def test_check_strict_fails_on_warnings(capsys):
    assert main(["check", "अाम"]) == 0
    assert main(["check", "--strict", "अाम"]) == 1


def test_check_reads_a_file(tmp_path, capsys):
    path = tmp_path / "text.txt"
    path.write_text("िकताब\nनमस्ते", encoding="utf-8")
    assert main(["check", "-f", str(path)]) == 1
    assert "1:1" in capsys.readouterr().out


def test_check_with_font(capsys):
    assert main(["check", "--font", "Mukta", "தமிழ்"]) == 1
    assert "missing-glyph" in capsys.readouterr().out


def test_fix(capsys):
    assert main(["fix", "िकताब"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "किताब\n"
    assert "Fixed 1 problem" in captured.err


def test_fix_to_file(tmp_path, capsys):
    out = tmp_path / "fixed.txt"
    assert main(["fix", "अाम", "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == "आम"


def test_render_jpeg(tmp_path, capsys):
    out = tmp_path / "thumb.jpg"
    assert main(["render", "नमस्ते", "-o", str(out), "--size", "640x360", "--stroke", "4", "--shadow"]) == 0
    with Image.open(out) as image:
        assert image.size == (640, 360)
    assert "Saved" in capsys.readouterr().out


def test_render_png_with_gradient_and_highlight(tmp_path, capsys):
    out = tmp_path / "nested" / "thumb.png"
    args = ["render", "*शुद्ध* हिंदी", "-o", str(out), "--size", "square"]
    args += ["--gradient", "#000000,#333333", "--highlight", "#FFD60A", "--weight", "bold"]
    assert main(args) == 0
    assert out.exists()
    assert capsys.readouterr().err == ""  # the stars are not reported as problems


def test_render_reports_problems_but_still_renders(tmp_path, capsys):
    out = tmp_path / "thumb.png"
    assert main(["render", "िकताब", "-o", str(out), "--size", "320x180"]) == 0
    assert out.exists()
    assert "orphan-vowel-sign" in capsys.readouterr().err


def test_render_strict_refuses_errors(tmp_path, capsys):
    out = tmp_path / "thumb.png"
    assert main(["render", "िकताब", "-o", str(out), "--strict"]) == 1
    assert not out.exists()


def test_render_unknown_font(tmp_path, capsys):
    assert main(["render", "क", "-o", str(tmp_path / "x.png"), "--font", "No Such Font 12345"]) == 1
    assert "No Devanagari font" in capsys.readouterr().err


def test_render_missing_background(tmp_path, capsys):
    assert main(["render", "क", "-o", str(tmp_path / "x.png"), "--bg", "missing/photo.jpg"]) == 1
    assert "not found" in capsys.readouterr().err


def test_fonts(capsys):
    assert main(["fonts", "--no-system"]) == 0
    assert "Mukta ExtraBold" in capsys.readouterr().out
    assert main(["fonts", "--no-system", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert rows[0]["name"] == "Mukta Regular"


def test_doctor(capsys):
    assert main(["doctor"]) == 0
    assert "Self-test    OK" in capsys.readouterr().out


def test_text_is_required(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["check"])
    assert exc.value.code == 2


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert __version__ in capsys.readouterr().out


def test_batch_matches_render_with_overrides_and_defaults(tmp_path, capsys):
    source = tmp_path / "episodes.csv"
    source.write_text(
        'text,output,bg,highlight\n"नमस्ते, *दुनिया*",one.png,#102030,#00FFFF\n*किताब*,more/two.png,,\n',
        encoding="utf-8-sig",
    )
    out = tmp_path / "thumbnails"
    defaults = ["--size", "320x180", "--bg", "#101828", "--highlight", "#FFD60A", "--shadow"]
    assert main(["batch", str(source), "--out", str(out), *defaults]) == 0
    assert capsys.readouterr().err == ""
    expected = tmp_path / "expected.png"
    overrides = ["--bg", "#102030", "--highlight", "#00FFFF"]
    assert main(["render", "नमस्ते, *दुनिया*", "-o", str(expected), *defaults, *overrides]) == 0
    assert (out / "one.png").read_bytes() == expected.read_bytes()
    assert main(["render", "*किताब*", "-o", str(expected), *defaults]) == 0
    assert (out / "more/two.png").read_bytes() == expected.read_bytes()


@pytest.mark.parametrize("strict", [False, True])
def test_batch_checks_each_title_like_render(tmp_path, capsys, strict):
    source = tmp_path / "episodes.csv"
    source.write_text("text,output\nिकताब,error.png\nराम|,warning.png\nकिताब,ok.jpg\n", encoding="utf-8")
    args = ["batch", str(source), "--out", str(tmp_path), "--size", "320x180"]
    if strict:
        args.append("--strict")
    assert main(args) == (1 if strict else 0)
    err = capsys.readouterr().err
    assert "row 2:" in err and "orphan-vowel-sign" in err
    assert "row 3:" in err and "pipe-as-danda" in err
    assert (tmp_path / "error.png").exists() == (not strict)
    assert (tmp_path / "warning.png").exists()
    assert (tmp_path / "ok.jpg").exists()


def test_batch_continues_after_bad_rows(tmp_path, capsys):
    source = tmp_path / "episodes.csv"
    source.write_text(
        'text,output,bg,highlight\n"एक\nदो",first.png,,\n'
        "क,,,#FFFFFF\n,empty.png,,\nक,../escape.png,,\nक,bad.png,missing.jpg,\n"
        "*क*,color.png,,not-a-colour\nक,extra.png,,,extra\n"
        '"क"oops,broken.png,,\nक,last.png,,\n',
        encoding="utf-8",
    )
    out = tmp_path / "thumbnails"
    assert main(["batch", str(source), "--out", str(out), "--size", "320x180"]) == 1
    err = capsys.readouterr().err
    for number in range(4, 11):
        assert f"row {number}:" in err
    assert not (tmp_path / "escape.png").exists()
    assert {p.name for p in out.iterdir()} == {"first.png", "last.png"}


def test_batch_requires_text_and_output_headers(tmp_path, capsys):
    source = tmp_path / "episodes.csv"
    source.write_text("text,bg\nक,red\n", encoding="utf-8")
    assert main(["batch", str(source), "--out", str(tmp_path)]) == 1
    assert "text and output" in capsys.readouterr().err


def test_batch_rejects_symlink_outside_output_directory(tmp_path, capsys):
    out = tmp_path / "thumbnails"
    out.mkdir()
    try:
        (out / "link").symlink_to(tmp_path, target_is_directory=True)
    except OSError:
        pytest.skip("cannot create a directory symlink")
    source = tmp_path / "episodes.csv"
    source.write_text("output,text\nlink/escape.png,क\n", encoding="utf-8")
    assert main(["batch", str(source), "--out", str(out)]) == 1
    assert "inside --out" in capsys.readouterr().err
    assert not (tmp_path / "escape.png").exists()
