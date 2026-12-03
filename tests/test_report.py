import json

from unit_doctor.models import Finding, Severity
from unit_doctor.report import render_json, render_table, summary

FINDINGS = [
    Finding("a.service", Severity.ERROR, "failed", "unit has failed"),
    Finding("b.service", Severity.WARNING, "many-restarts", "restarted 5 times"),
    Finding("c.service", Severity.INFO, "still-starting", "unit is still starting up"),
]


def test_summary_counts():
    assert summary(FINDINGS, 10) == {
        "units_checked": 10,
        "errors": 1,
        "warnings": 1,
        "info": 1,
    }


def test_table_has_header_rows_and_footer():
    out = render_table(FINDINGS, 10)
    lines = out.splitlines()
    assert lines[0].startswith("SEVERITY")
    assert "a.service" in lines[1]
    assert lines[-1] == "10 units checked: 1 errors, 1 warnings, 1 info"


def test_table_when_clean():
    out = render_table([], 4)
    assert out.startswith("No problems found.")
    assert "4 units checked" in out


def test_json_is_valid_and_complete():
    data = json.loads(render_json(FINDINGS, 10))
    assert data["summary"]["errors"] == 1
    assert data["findings"][0] == {
        "unit": "a.service",
        "severity": "ERROR",
        "code": "failed",
        "message": "unit has failed",
    }
