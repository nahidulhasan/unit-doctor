"""Rules that turn a list of units into findings."""

from __future__ import annotations

from .models import Finding, Severity, Unit

DEFAULT_RESTART_THRESHOLD = 3


def check_unit(
    unit: Unit,
    restart_threshold: int = DEFAULT_RESTART_THRESHOLD,
    strict: bool = False,
) -> list[Finding]:
    """Return every finding for one unit.

    A missing unit file is reported as INFO unless ``strict`` is set, because a
    dangling reference is a configuration smell rather than a broken service.
    """
    findings: list[Finding] = []

    if unit.load == "error":
        findings.append(
            Finding(unit.name, Severity.ERROR, "load-error", "unit file could not be loaded")
        )
    elif unit.load == "not-found" and unit.referenced_by != ():
        # ``systemctl list-units --all`` also lists units that were merely
        # mentioned once and that nothing refers to any more. Those are inert,
        # so only report a missing unit file when something still pulls it in
        # (or when we could not collect that information).
        if unit.referenced_by:
            detail = f"unit file not found but {', '.join(unit.referenced_by)} still refers to it"
        else:
            detail = "unit is referenced but its unit file was not found"
        severity = Severity.WARNING if strict else Severity.INFO
        findings.append(Finding(unit.name, severity, "missing-unit-file", detail))

    if unit.active == "failed":
        detail = f"result={unit.result or 'unknown'}"
        if unit.exit_status is not None:
            detail += f", exit status {unit.exit_status}"
        findings.append(Finding(unit.name, Severity.ERROR, "failed", f"unit has failed ({detail})"))
    elif unit.sub == "auto-restart":
        findings.append(
            Finding(
                unit.name,
                Severity.WARNING,
                "restart-loop",
                "unit is waiting to restart after a failure",
            )
        )
    elif unit.active == "activating":
        findings.append(
            Finding(unit.name, Severity.INFO, "still-starting", "unit is still starting up")
        )

    if unit.restarts >= restart_threshold:
        findings.append(
            Finding(
                unit.name,
                Severity.WARNING,
                "many-restarts",
                f"restarted {unit.restarts} times (threshold {restart_threshold})",
            )
        )

    return findings


def check_units(
    units: list[Unit],
    restart_threshold: int = DEFAULT_RESTART_THRESHOLD,
    strict: bool = False,
) -> list[Finding]:
    """Check all units. Most serious findings come first, then by unit name."""
    findings: list[Finding] = []
    for unit in units:
        findings.extend(check_unit(unit, restart_threshold, strict))
    return sorted(findings, key=lambda f: (-int(f.severity), f.unit, f.code))
