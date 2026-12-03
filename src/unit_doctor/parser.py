"""Parsers for ``systemctl`` text output.

Both parsers are pure functions of a string, so they are easy to test with
saved output and do not need systemd to be present.
"""

from __future__ import annotations

from dataclasses import replace

from .models import Unit

# Markers systemctl prints in front of a unit name when not using --plain.
_MARKERS = "●○×*"


def parse_list_units(text: str) -> list[Unit]:
    """Parse ``systemctl list-units --plain --no-legend`` output."""
    units: list[Unit] = []
    for raw in text.splitlines():
        line = raw.strip().lstrip(_MARKERS).strip()
        if not line:
            continue
        parts = line.split(None, 4)
        if len(parts) < 4:
            continue  # not a unit row (for example a footer line)
        name, load, active, sub = parts[:4]
        description = parts[4] if len(parts) == 5 else ""
        units.append(Unit(name=name, load=load, active=active, sub=sub, description=description))
    return units


def parse_show(text: str) -> dict[str, dict[str, str]]:
    """Parse ``systemctl show`` output for several units.

    Blocks of ``Key=Value`` lines are separated by blank lines. The result is
    keyed by the ``Id`` property of each block.
    """
    result: dict[str, dict[str, str]] = {}
    block: dict[str, str] = {}

    def flush() -> None:
        if block.get("Id"):
            result[block["Id"]] = dict(block)
        block.clear()

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            flush()
            continue
        key, sep, value = line.partition("=")
        if sep:
            block[key] = value
    flush()
    return result


def _to_int(value: str | None) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        return None


def merge(units: list[Unit], props: dict[str, dict[str, str]]) -> list[Unit]:
    """Attach restart count, result and exit status to each unit."""
    merged: list[Unit] = []
    for unit in units:
        p = props.get(unit.name, {})
        merged.append(
            replace(
                unit,
                restarts=_to_int(p.get("NRestarts")) or 0,
                result=p.get("Result", ""),
                exit_status=_to_int(p.get("ExecMainStatus")),
            )
        )
    return merged
