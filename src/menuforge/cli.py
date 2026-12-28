"""Command-line interface: ``menuforge build menu.json -o menu.pdf``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .builder import build_menu
from .diff import compare_menus, format_diff
from .models import MenuValidationError, load_menu


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="menuforge",
        description="Turn a structured restaurant menu (JSON) into an "
        "elegant, print-ready menu PDF.",
    )
    parser.add_argument(
        "--version", action="version", version=f"menuforge {__version__}"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="build a menu PDF from a JSON file")
    build.add_argument("input", help="path to the menu JSON file")
    build.add_argument(
        "-o", "--output", default="menu.pdf", help="output PDF path (default: menu.pdf)"
    )
    build.add_argument(
        "--page-width", type=float, default=None,
        help="page width in points (overrides JSON, default 540)",
    )
    build.add_argument(
        "--page-height", type=float, default=None,
        help="page height in points (overrides JSON, default 850)",
    )
    build.add_argument(
        "--validate-only", action="store_true",
        help="validate the JSON and exit without building",
    )
    diff = sub.add_parser(
        "diff", help="preview item/price changes between two menu JSON files"
    )
    diff.add_argument("old", help="path to the current (printed) menu JSON")
    diff.add_argument("new", help="path to the updated menu JSON")
    diff.add_argument(
        "--markdown", action="store_true",
        help="print Markdown (for sharing the preview with the owner)",
    )
    diff.add_argument(
        "--check", action="store_true",
        help="exit 1 if anything changed (for scripts/CI)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "build":
        input_path = Path(args.input)
        try:
            data = load_menu(input_path)
            if args.validate_only:
                print(f"{input_path}: valid menu document")
                return 0
            output = build_menu(
                data,
                args.output,
                base_dir=input_path.resolve().parent,
                page_width=args.page_width,
                page_height=args.page_height,
            )
        except MenuValidationError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(f"Wrote {output}")
        return 0
    if args.command == "diff":
        try:
            old, new = load_menu(args.old), load_menu(args.new)
        except MenuValidationError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        result = compare_menus(old, new)
        currency = str(new.get("currency") or old.get("currency") or "")
        print(format_diff(result, currency, markdown=args.markdown))
        return 1 if (args.check and result.has_changes) else 0
    return 1  # pragma: no cover - argparse enforces a command


if __name__ == "__main__":
    raise SystemExit(main())
