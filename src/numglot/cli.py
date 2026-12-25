"""Command line for numglot."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .audit import Grader, audit
from .cases import build_cases
from .graders import TOOLS, quiet
from .locales import LOCALES, get_locale
from .reading import find_numerals, plain, readings
from .report import as_json, as_markdown, as_text

FORMATS = {"text": as_text, "md": as_markdown, "json": as_json}


def _locales(text: str) -> list[str]:
    try:
        return [get_locale(code.strip()).code for code in text.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def _load(name: str) -> tuple[Grader, bool]:
    if name in TOOLS:
        tool = TOOLS[name]
        try:
            return tool.load(), tool.pass_locale
        except ImportError as exc:
            raise SystemExit(f"numglot: {name} needs {tool.package} installed ({exc})") from None
    module, _, function = name.partition(":")
    if not function:
        raise SystemExit(f"numglot: unknown grader {name!r}. Use module:function or one of: "
                         + ", ".join(TOOLS))  # fmt: skip
    sys.path.insert(0, str(Path.cwd()))
    try:
        grader: Grader = getattr(importlib.import_module(module), function)
    except (ImportError, AttributeError) as exc:
        raise SystemExit(f"numglot: cannot load {name}: {exc}") from None
    return grader, False


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="numglot", description="Test whether LLM graders can read numbers in other languages."
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("audit", help="test a grader")
    run.add_argument("grader", help="a name from 'numglot graders', or your own module:function")
    run.add_argument("--locales", type=_locales, help="for example it,fa (default: all)")
    run.add_argument(
        "--with-locale", action="store_true", help="call grader(output, target, locale)"
    )
    run.add_argument("--format", choices=FORMATS, default="text")
    run.add_argument("--exit-zero", action="store_true", help="exit 0 even when failures are found")

    demo = commands.add_parser("demo", help="test the regex grader many projects write")
    demo.add_argument("--locales", type=_locales, default=["it", "fr", "fa", "bn"])

    commands.add_parser("graders", help="list the graders numglot can call")
    commands.add_parser("locales", help="list the locales and how each writes 12345.6")

    cases = commands.add_parser("cases", help="print the test cases as JSON lines")
    cases.add_argument("--locales", type=_locales)

    read = commands.add_parser("read", help="show every value a written number can have")
    read.add_argument("text")
    read.add_argument("--locale")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.command == "audit":
        grader, pass_locale = _load(args.grader)
        with quiet():
            report = audit(
                grader, args.locales, name=args.grader, pass_locale=pass_locale or args.with_locale
            )
        print(FORMATS[args.format](report))
        if report.problem:
            print(f"numglot: not a pass: {report.problem}", file=sys.stderr)
        return 0 if args.exit_zero or not (report.failures or report.problem) else 1
    if args.command == "demo":
        report = audit(TOOLS["last-number"].load(), args.locales, name="last-number")
        print(as_text(report))
        print("\nTest your own: numglot audit yourmodule:yourfunction")
    elif args.command == "graders":
        for tool in TOOLS.values():
            print(f"{tool.name:18}{tool.package:28}{tool.what}")
    elif args.command == "locales":
        from decimal import Decimal

        for locale in LOCALES.values():
            shown = "   ".join(style.write(Decimal("12345.6")) for style in locale.styles)
            print(f"{locale.code:7}{locale.name:24}{shown}")
    elif args.command == "cases":
        for case in build_cases(args.locales):
            print(json.dumps(case.as_dict(), ensure_ascii=False))
    elif args.command == "read":
        try:
            for numeral in find_numerals(args.text):
                values = sorted(readings(numeral, args.locale))
                print(f"{numeral}  {' or '.join(map(plain, values)) or 'no known reading'}")
        except ValueError as exc:
            raise SystemExit(f"numglot: {exc}") from None
    return 0
