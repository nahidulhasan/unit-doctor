"""Data types shared across the package."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class Severity(IntEnum):
    """Finding severity. Higher numbers are more serious."""

    INFO = 1
    WARNING = 2
    ERROR = 3

    @property
    def label(self) -> str:
        return self.name


@dataclass(frozen=True)
class Unit:
    """One systemd service unit and the properties we care about."""

    name: str
    load: str
    active: str
    sub: str
    description: str = ""
    restarts: int = 0
    result: str = ""
    exit_status: int | None = None
    # Units that require or want this one. ``None`` means it was not collected,
    # which is not the same as nothing referencing the unit.
    referenced_by: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Finding:
    """A problem (or note) about a single unit."""

    unit: str
    severity: Severity
    code: str
    message: str
