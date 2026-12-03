from unit_doctor.checks import check_unit, check_units
from unit_doctor.models import Severity, Unit
from unit_doctor.parser import merge, parse_list_units, parse_show


def make(**kw) -> Unit:
    base = {"name": "x.service", "load": "loaded", "active": "active", "sub": "running"}
    base.update(kw)
    return Unit(**base)


def codes(findings):
    return {f.code for f in findings}


def test_healthy_unit_has_no_findings():
    assert check_unit(make()) == []


def test_failed_unit_is_an_error_with_detail():
    findings = check_unit(make(active="failed", sub="failed", result="exit-code", exit_status=203))
    assert len(findings) == 1
    assert findings[0].severity == Severity.ERROR
    assert "exit status 203" in findings[0].message


def test_failed_unit_without_result_says_unknown():
    findings = check_unit(make(active="failed", sub="failed"))
    assert "result=unknown" in findings[0].message


def test_auto_restart_is_a_warning():
    findings = check_unit(make(active="activating", sub="auto-restart"))
    assert codes(findings) == {"restart-loop"}
    assert findings[0].severity == Severity.WARNING


def test_still_starting_is_info():
    findings = check_unit(make(active="activating", sub="start"))
    assert codes(findings) == {"still-starting"}
    assert findings[0].severity == Severity.INFO


def test_restart_threshold_is_respected():
    assert check_unit(make(restarts=2), restart_threshold=3) == []
    assert codes(check_unit(make(restarts=3), restart_threshold=3)) == {"many-restarts"}
    assert codes(check_unit(make(restarts=2), restart_threshold=2)) == {"many-restarts"}


def test_missing_unit_file_is_info_by_default():
    findings = check_unit(make(load="not-found", active="inactive", sub="dead"))
    assert codes(findings) == {"missing-unit-file"}
    assert findings[0].severity == Severity.INFO


def test_missing_unit_file_is_warning_in_strict_mode():
    findings = check_unit(make(load="not-found", active="inactive", sub="dead"), strict=True)
    assert findings[0].severity == Severity.WARNING


def test_load_error_is_an_error():
    findings = check_unit(make(load="error", active="inactive", sub="dead"))
    assert findings[0].severity == Severity.ERROR


def test_restart_loop_and_many_restarts_both_reported():
    findings = check_unit(make(active="activating", sub="auto-restart", restarts=9))
    assert codes(findings) == {"restart-loop", "many-restarts"}


def test_check_units_sorts_most_serious_first(list_file, show_file):
    units = merge(parse_list_units(list_file.read_text()), parse_show(show_file.read_text()))
    findings = check_units(units)
    severities = [int(f.severity) for f in findings]
    assert severities == sorted(severities, reverse=True)
    assert findings[0].severity == Severity.ERROR
    assert {f.unit for f in findings} >= {
        "backup.service",
        "myapp.service",
        "worker.service",
        "old-thing.service",
        "broken.service",
        "slow.service",
    }
    healthy = {"ssh.service", "nginx.service", "cron.service"}
    assert healthy.isdisjoint({f.unit for f in findings})


def test_orphan_missing_unit_is_not_reported():
    """A not-found unit that nothing refers to is inert, not a problem."""
    assert check_unit(make(load="not-found", active="inactive", sub="dead", referenced_by=())) == []


def test_referenced_missing_unit_names_what_refers_to_it():
    findings = check_unit(
        make(
            load="not-found",
            active="inactive",
            sub="dead",
            referenced_by=("multi-user.target",),
        )
    )
    assert codes(findings) == {"missing-unit-file"}
    assert findings[0].severity == Severity.INFO
    assert "multi-user.target still refers to it" in findings[0].message


def test_missing_unit_is_reported_when_references_were_not_collected():
    findings = check_unit(make(load="not-found", active="inactive", sub="dead", referenced_by=None))
    assert codes(findings) == {"missing-unit-file"}
    assert "unit is referenced" in findings[0].message


def test_orphans_do_not_hide_other_findings():
    findings = check_unit(
        make(load="not-found", active="failed", sub="failed", result="exit-code", referenced_by=())
    )
    assert codes(findings) == {"failed"}


def test_check_units_reports_only_referenced_missing_units(
    notfound_list_file, notfound_show_file
):
    units = merge(
        parse_list_units(notfound_list_file.read_text()),
        parse_show(notfound_show_file.read_text()),
    )
    findings = check_units(units)
    assert {f.unit for f in findings} == {"referenced.service", "required.service"}


def test_strict_does_not_resurrect_orphaned_units():
    """--strict raises severity; it must not undo the orphan filter."""
    unit = make(load="not-found", active="inactive", sub="dead", referenced_by=())
    assert check_unit(unit, strict=True) == []


def test_strict_leaves_other_severities_alone():
    findings = check_unit(make(active="activating", sub="start"), strict=True)
    assert findings[0].severity == Severity.INFO
