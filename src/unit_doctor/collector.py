"""Collect service data by running ``systemctl``."""

from __future__ import annotations

import shutil
import subprocess

from .models import Unit
from .parser import merge, parse_list_units, parse_show

LIST_CMD = [
    "systemctl",
    "list-units",
    "--type=service",
    "--all",
    "--plain",
    "--no-legend",
    "--no-pager",
]
SHOW_PROPS = ["Id", "NRestarts", "Result", "ExecMainStatus", "RequiredBy", "WantedBy"]


class CollectError(RuntimeError):
    """Raised when systemctl is missing or fails."""


def _run(cmd: list[str]) -> str:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CollectError(f"could not run {cmd[0]}: {exc}") from exc
    if proc.returncode != 0:
        raise CollectError(f"{' '.join(cmd[:2])} failed: {proc.stderr.strip() or proc.returncode}")
    return proc.stdout


def collect() -> list[Unit]:
    """Run systemctl and return units with restart data attached."""
    if shutil.which("systemctl") is None:
        raise CollectError("systemctl not found: this tool needs a systemd-based Linux system")
    units = parse_list_units(_run(LIST_CMD))
    if not units:
        return []
    show_cmd = ["systemctl", "show", "--no-pager"]
    for prop in SHOW_PROPS:
        show_cmd += ["-p", prop]
    show_cmd += [u.name for u in units]
    return merge(units, parse_show(_run(show_cmd)))
