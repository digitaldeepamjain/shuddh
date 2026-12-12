"""Command line interface: ``shuddh check | fix | render | batch | fonts | doctor``."""

from __future__ import annotations

import argparse
import csv
import json
import platform
import sys
from importlib import metadata
from pathlib import Path

from shuddh import __version__
from shuddh.checker import ERROR, INFO, WARNING, Issue, check, fix, has_errors
from shuddh.fonts import Font, FontNotFoundError, find_fonts, load_font
from shuddh.render import ALIGNS, PRESETS, VALIGNS, Shadow, canvas, draw_text, image_size


def _utf8_streams() -> None:
    """Windows pipes default to a legacy code page that cannot print Hindi."""
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("-", "")
        if encoding != "utf8" and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _read_text(args: argparse.Namespace, parser: argparse.ArgumentParser) -> str:
    if getattr(args, "file", None):
        return Path(args.file).read_text(encoding="utf-8-sig")
    if args.text == "-":
        return sys.stdin.buffer.read().decode("utf-8-sig")
    if args.text is None:
        parser.error("give the text, '-f FILE', or '-' to read from standard input")
    return args.text


def _position(text: str, index: int) -> str:
    line = text.count("\n", 0, index) + 1
    column = index - (text.rfind("\n", 0, index) + 1) + 1
    return f"{line}:{column}"


def _print_issues(text: str, issues: list[Issue], hindi: bool, stream) -> None:
    for issue in issues:
        where = _position(text, issue.start)
        fixed = f"  →  {issue.suggestion}" if issue.suggestion else ""
        print(f"{where:<6} {issue.severity:<8} {issue.code}  {issue.word}{fixed}", file=stream)
        print(f"       {issue.message_hi if hindi else issue.message}", file=stream)


def _summary(issues: list[Issue], hindi: bool) -> str:
    counts = {s: sum(1 for i in issues if i.severity == s) for s in (ERROR, WARNING, INFO)}
    if not issues:
        return "कोई समस्या नहीं मिली।" if hindi else "No problems found."
    if hindi:
        return f"{counts[ERROR]} गलती, {counts[WARNING]} चेतावनी, {counts[INFO]} सूचना।"
    plural = {ERROR: "errors", WARNING: "warnings", INFO: "notes"}
    singular = {ERROR: "error", WARNING: "warning", INFO: "note"}
    parts = [f"{n} {singular[s] if n == 1 else plural[s]}" for s, n in counts.items()]
    return ", ".join(parts) + "."


# ---------------------------------------------------------------- commands


def cmd_check(args, parser) -> int:
    text = _read_text(args, parser)
    issues = check(text, args.font) if args.font else check(text)
    if args.json:
        print(json.dumps([i.to_dict() for i in issues], ensure_ascii=False, indent=2))
    else:
        _print_issues(text, issues, args.hindi, sys.stdout)
        print(_summary(issues, args.hindi))
    failed = has_errors(issues) or (args.strict and any(i.severity == WARNING for i in issues))
    return 1 if failed else 0


def cmd_fix(args, parser) -> int:
    text = _read_text(args, parser)
    fixed = fix(text)
    if args.output:
        Path(args.output).write_text(fixed, encoding="utf-8")
    else:
        sys.stdout.write(fixed if fixed.endswith("\n") else fixed + "\n")
    remaining = check(fixed)
    if fixed != text:
        print(f"Fixed {len(check(text)) - len(remaining)} problem(s).", file=sys.stderr)
    if remaining:
        print(f"{len(remaining)} problem(s) need a human: run 'shuddh check'.", file=sys.stderr)
    return 0


def _parse_box(value: str) -> tuple[int, int, int, int]:
    parts = [int(p) for p in value.replace(" ", "").split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("box must be X,Y,WIDTH,HEIGHT")
    return parts[0], parts[1], parts[2], parts[3]


def _parse_gradient(value: str) -> tuple[str, str]:
    parts = [p.strip() for p in value.split(",")]
    if len(parts) != 2:
        raise argparse.ArgumentTypeError("gradient must be two colours: START,END")
    return parts[0], parts[1]


def cmd_render(args, parser) -> int:
    text = _read_text(args, parser)
    try:
        font = load_font(args.font, weight=args.weight)
        return _render_image(args, text, font, Path(args.output))
    except (FontNotFoundError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _render_image(args, text: str, font: Font, out: Path, prefix: str = "") -> int:
    if not args.no_check:
        checked = text.replace("*", "") if args.highlight else text
        issues = check(checked, font)
        if issues:
            if prefix:
                print(f"{prefix}{out}", file=sys.stderr)
            _print_issues(checked, issues, args.hindi, sys.stderr)
            print(_summary(issues, args.hindi), file=sys.stderr)
        if args.strict and has_errors(issues):
            print("Not rendering because of the errors above (--strict).", file=sys.stderr)
            return 1

    image = canvas(
        image_size(args.size),
        background=args.bg,
        gradient=args.gradient,
        gradient_direction=args.direction,
        overlay=args.overlay,
    )
    box = args.box
    if box is None:
        mx, my = round(image.width * args.padding), round(image.height * args.padding)
        box = (mx, my, image.width - 2 * mx, image.height - 2 * my)
    layout = draw_text(
        image,
        text,
        box,
        font=font,
        font_size=args.font_size,
        max_size=args.max_size,
        min_size=args.min_size,
        color=args.color,
        highlight_color=args.highlight,
        stroke_width=args.stroke,
        stroke_color=args.stroke_color,
        shadow=Shadow() if args.shadow else False,
        align=args.align,
        valign=args.valign,
        line_spacing=args.line_spacing,
        language=args.language,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    suffix = out.suffix.lower()
    if suffix in (".jpg", ".jpeg"):
        image.save(out, quality=args.quality, optimize=True, subsampling=0)
    elif suffix == ".webp":
        image.save(out, quality=args.quality)
    else:
        image.save(out)
    if not layout.fits:
        print(f"{prefix}warning: the text does not fit the box even at --min-size; it may be cut off.", file=sys.stderr)
    lines = len(layout.lines)
    print(
        f"Saved {out} ({image.width}x{image.height}, {font.name} {layout.font_size:.0f}px, "
        f"{lines} line{'s' if lines != 1 else ''})"
    )
    return 0


def _batch_output(directory: Path, name: str) -> Path:
    path = Path(name)
    out = directory / path
    if path.anchor or ".." in path.parts or not out.resolve().is_relative_to(directory.resolve()):
        raise ValueError("output must be a relative path inside --out")
    if out.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
        raise ValueError(f"expected a .jpg, .png or .webp output, got {name!r}")
    return out


def _render_row(args, row: dict[str, str], font: Font, prefix: str) -> int:
    text = row.get("text", "")
    name = row.get("output", "").strip()
    if not text.strip() or not name:
        raise ValueError("text and output are required")
    out = _batch_output(args.out, name)
    options = argparse.Namespace(**vars(args))
    options.bg = row.get("bg", "").strip() or args.bg
    options.highlight = row.get("highlight", "").strip() or args.highlight
    return _render_image(options, text, font, out, prefix)


def cmd_batch(args, parser) -> int:
    failed = False
    try:
        font = load_font(args.font, weight=args.weight)
        with args.csv.open(encoding="utf-8-sig", newline="") as source:
            rows = csv.reader(source, strict=True)
            header = next(rows, [])
            if not {"text", "output"}.issubset(header) or len(set(header)) != len(header):
                raise ValueError("expected unique CSV headers including text and output")

            while True:
                # Use the starting line even when a quoted title spans several lines.
                prefix = f"row {rows.line_num + 1}: "
                try:
                    fields = next(rows, None)
                except csv.Error as exc:
                    print(f"{prefix}error: {exc}", file=sys.stderr)
                    failed = True
                    continue
                if fields is None:
                    break
                if not fields:
                    continue
                try:
                    if len(fields) > len(header):
                        raise ValueError("more fields than column names")
                    row = dict(zip(header, fields, strict=False))
                    if _render_row(args, row, font, prefix):
                        failed = True
                except (OSError, ValueError, RuntimeError) as exc:
                    print(f"{prefix}error: {exc}", file=sys.stderr)
                    failed = True
    except (csv.Error, FontNotFoundError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return int(failed)


def cmd_fonts(args, parser) -> int:
    fonts = find_fonts(system=not args.no_system)
    if args.json:
        rows = [dict(f.__dict__, name=f.name) for f in fonts]
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    for f in fonts:
        where = "bundled" if f.bundled else f.path + (f" (#{f.index})" if f.index else "")
        latin = "" if f.has_latin else "  [no Latin letters]"
        print(f"{f.name:<36} {where}{latin}")
    print(f'{len(fonts)} font(s) can draw Devanagari. Use one with --font "NAME".')
    return 0


def _version(dist: str) -> str:
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        return "not installed"


def cmd_doctor(args, parser) -> int:
    import freetype
    import uharfbuzz
    from PIL import features

    print(f"shuddh       {__version__}")
    print(f"Python       {platform.python_version()} on {platform.system()} {platform.release()}")
    raqm = features.check("raqm")
    pillow_note = "can shape Hindi by itself" if raqm else "cannot shape Hindi by itself; shuddh does it instead"
    print(f"Pillow       {_version('pillow')} (raqm: {'yes' if raqm else 'no'}, {pillow_note})")
    hb_version = getattr(uharfbuzz, "version_string", lambda: "?")()
    print(f"uharfbuzz    {_version('uharfbuzz')} (HarfBuzz {hb_version})")
    ft_version = ".".join(str(p) for p in freetype.version())
    print(f"freetype-py  {_version('freetype-py')} (FreeType {ft_version})")

    bundled = [f.name for f in find_fonts(system=False)]
    print(f"Bundled      {', '.join(bundled) if bundled else 'MISSING'}")
    system = [f for f in find_fonts() if not f.bundled]
    families = sorted({f.family for f in system})
    shown = ", ".join(families[:6]) + (" ..." if len(families) > 6 else "")
    print(f"System fonts {len(system)} Devanagari face(s){': ' + shown if families else ''}")

    font = load_font()
    glyphs = font.shape("कि")
    ok = bool(bundled) and len(glyphs) >= 2 and glyphs[0].glyph_id != font.glyph_id("क")
    print(f"Self-test    {'OK: ि is drawn before क in कि' if ok else 'FAILED: matras are not reordered'}")
    return 0 if ok else 1


# ------------------------------------------------------------------ parser


def _render_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--size", default="youtube", help=f"WIDTHxHEIGHT or a preset: {', '.join(PRESETS)}")
    p.add_argument("--font", help="font name or file (default: bundled Mukta)")
    p.add_argument(
        "--weight", default="extrabold", choices=["regular", "bold", "extrabold"], help="weight of the bundled font"
    )
    p.add_argument("--color", default="#FFFFFF", help="text colour")
    p.add_argument("--highlight", help="colour for words written as *word*")
    p.add_argument("--stroke", type=float, default=0, help="outline width in pixels")
    p.add_argument("--stroke-color", default="#000000", help="outline colour")
    p.add_argument("--shadow", action="store_true", help="add a soft drop shadow")
    p.add_argument("--bg", default="#101828", help="background colour or image file")
    p.add_argument("--gradient", type=_parse_gradient, help="background gradient: START,END colours")
    p.add_argument(
        "--direction", default="vertical", choices=["vertical", "horizontal", "diagonal"], help="gradient direction"
    )
    p.add_argument("--overlay", type=float, default=0.0, help="darken the background, 0 to 1")
    p.add_argument("--padding", type=float, default=0.07, help="margin as a fraction of the image")
    p.add_argument("--box", type=_parse_box, help="text area as X,Y,WIDTH,HEIGHT (overrides --padding)")
    p.add_argument("--align", default="center", choices=ALIGNS)
    p.add_argument("--valign", default="middle", choices=VALIGNS)
    p.add_argument("--font-size", type=float, help="fixed size in pixels (default: as large as fits)")
    p.add_argument("--max-size", type=float, help="largest size to try, in pixels")
    p.add_argument("--min-size", type=float, default=8, help="smallest size to try, in pixels")
    p.add_argument("--line-spacing", type=float, default=0.9, help="line height multiplier")
    p.add_argument("--language", help="language tag for letter forms, e.g. hi, mr, ne, sa")
    p.add_argument("--quality", type=int, default=92, help="JPEG/WebP quality")
    p.add_argument("--no-check", action="store_true", help="do not check the text first")
    p.add_argument("--strict", action="store_true", help="do not render if the check finds errors")
    p.add_argument("--hindi", "--hi", action="store_true", help="check messages in Hindi")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shuddh",
        description="Correct Hindi (Devanagari) text on images, and a checker for broken Hindi text.",
    )
    parser.add_argument("--version", action="version", version=f"shuddh {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def text_args(p):
        p.add_argument("text", nargs="?", help="the text, or '-' to read standard input")
        p.add_argument("-f", "--file", help="read the text from a UTF-8 file")

    p = sub.add_parser("check", help="find Hindi text that will render wrong")
    text_args(p)
    p.add_argument("--font", help="also check that this font (name or file) can draw the text")
    p.add_argument("--json", action="store_true", help="print the issues as JSON")
    p.add_argument("--hindi", "--hi", action="store_true", help="messages in Hindi")
    p.add_argument("--strict", action="store_true", help="exit with 1 on warnings too")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("fix", help="fix the safe problems and print the result")
    text_args(p)
    p.add_argument("-o", "--output", help="write the fixed text to this file")
    p.set_defaults(func=cmd_fix)

    p = sub.add_parser("render", help="make an image (thumbnail, poster) with the text")
    text_args(p)
    p.add_argument("-o", "--output", required=True, help="output image: .jpg, .png or .webp")
    _render_options(p)
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("batch", help="make one image per CSV row using render options as defaults")
    p.add_argument("csv", type=Path, help="UTF-8 CSV with text, output and optional bg and highlight columns")
    p.add_argument("--out", type=Path, required=True, help="directory for the output images")
    _render_options(p)
    p.set_defaults(func=cmd_batch)

    p = sub.add_parser("fonts", help="list fonts that can draw Devanagari")
    p.add_argument("--no-system", action="store_true", help="only the bundled fonts")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_fonts)

    p = sub.add_parser("doctor", help="check that shaping works on this computer")
    p.set_defaults(func=cmd_doctor)
    return parser


def main(argv: list[str] | None = None) -> int:
    _utf8_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args, parser)


if __name__ == "__main__":
    raise SystemExit(main())
