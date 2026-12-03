"""Render findings as a text table or JSON."""

from __future__ import annotations

import json

from .models import Finding, Severity


def summary(findings: list[Finding], total_units: int) -> dict[str, int]:
    return {
        "units_checked": total_units,
        "errors": sum(f.severity == Severity.ERROR for f in findings),
        "warnings": sum(f.severity == Severity.WARNING for f in findings),
        "info": sum(f.severity == Severity.INFO for f in findings),
    }


def render_json(findings: list[Finding], total_units: int) -> str:
    payload = {
        "summary": summary(findings, total_units),
        "findings": [
            {
                "unit": f.unit,
                "severity": f.severity.label,
                "code": f.code,
                "message": f.message,
            }
            for f in findings
        ],
    }
    return json.dumps(payload, indent=2)


def render_table(findings: list[Finding], total_units: int) -> str:
    counts = summary(findings, total_units)
    footer = (
        f"{counts['units_checked']} units checked: "
        f"{counts['errors']} errors, {counts['warnings']} warnings, {counts['info']} info"
    )
    if not findings:
        return f"No problems found.\n{footer}"

    rows = [("SEVERITY", "UNIT", "CODE", "MESSAGE")]
    rows += [(f.severity.label, f.unit, f.code, f.message) for f in findings]
    widths = [max(len(row[i]) for row in rows) for i in range(3)]
    lines = [
        "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row[:3])) + "  " + row[3]
        for row in rows
    ]
    return "\n".join(lines) + "\n\n" + footer
