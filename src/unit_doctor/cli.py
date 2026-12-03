"""Command-line entry point.

Exit codes:
    0  no warnings or errors
    1  warnings found
    2  errors found
    3  could not collect data
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .checks import DEFAULT_RESTART_THRESHOLD, check_units
from .collector import CollectError, collect
from .models import Severity, Unit
from .parser import merge, parse_list_units, parse_show
from .report import render_json, render_table


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="unit-doctor",
        description="Audit systemd services: failed units, restart loops and missing unit files.",
    )
    p.add_argument("--json", action="store_true", help="print JSON instead of a table")
    p.add_argument(
        "--restart-threshold",
        type=int,
        default=DEFAULT_RESTART_THRESHOLD,
        metavar="N",
        help=f"warn when a unit restarted at least N times (default {DEFAULT_RESTART_THRESHOLD})",
    )
    p.add_argument(
        "--list-file",
        type=Path,
        help="read `systemctl list-units` output from a file instead of running systemctl",
    )
    p.add_argument(
        "--show-file",
        type=Path,
        help="read `systemctl show` output from a file (used with --list-file)",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _load_units(args: argparse.Namespace) -> list[Unit]:
    if args.list_file is None:
        return collect()
    units = parse_list_units(args.list_file.read_text(encoding="utf-8"))
    if args.show_file is not None:
        units = merge(units, parse_show(args.show_file.read_text(encoding="utf-8")))
    return units


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.restart_threshold < 1:
        print("unit-doctor: --restart-threshold must be at least 1", file=sys.stderr)
        return 3
    try:
        units = _load_units(args)
    except (CollectError, OSError) as exc:
        print(f"unit-doctor: {exc}", file=sys.stderr)
        return 3

    findings = check_units(units, args.restart_threshold)
    render = render_json if args.json else render_table
    print(render(findings, len(units)))

    worst = max((f.severity for f in findings), default=None)
    if worst == Severity.ERROR:
        return 2
    if worst == Severity.WARNING:
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
