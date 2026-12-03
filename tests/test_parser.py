from unit_doctor.models import Unit
from unit_doctor.parser import merge, parse_list_units, parse_show


def test_parse_list_units_reads_all_rows(list_file):
    units = parse_list_units(list_file.read_text())
    assert len(units) == 9
    ssh = units[0]
    assert (ssh.name, ssh.load, ssh.active, ssh.sub) == (
        "ssh.service",
        "loaded",
        "active",
        "running",
    )
    assert ssh.description == "OpenBSD Secure Shell server"


def test_parse_list_units_handles_markers_and_blank_lines():
    text = "\n● failed.service loaded failed failed Broken thing\n\n"
    units = parse_list_units(text)
    assert [u.name for u in units] == ["failed.service"]
    assert units[0].active == "failed"


def test_parse_list_units_skips_short_lines():
    assert parse_list_units("only two words") == []


def test_parse_list_units_description_is_optional():
    units = parse_list_units("a.service loaded active running")
    assert units[0].description == ""


def test_parse_show_groups_blocks_by_id(show_file):
    props = parse_show(show_file.read_text())
    assert props["worker.service"]["NRestarts"] == "5"
    assert props["backup.service"]["ExecMainStatus"] == "203"
    assert len(props) == 7


def test_parse_show_ignores_blocks_without_id():
    assert parse_show("NRestarts=3\n\n") == {}


def test_merge_attaches_properties(list_file, show_file):
    units = merge(
        parse_list_units(list_file.read_text()), parse_show(show_file.read_text())
    )
    by_name = {u.name: u for u in units}
    assert by_name["worker.service"].restarts == 5
    assert by_name["backup.service"].exit_status == 203
    assert by_name["backup.service"].result == "exit-code"


def test_merge_defaults_when_properties_missing():
    unit = Unit("x.service", "loaded", "active", "running")
    merged = merge([unit], {})[0]
    assert merged.restarts == 0
    assert merged.exit_status is None


def test_merge_ignores_bad_numbers():
    unit = Unit("x.service", "loaded", "active", "running")
    merged = merge([unit], {"x.service": {"NRestarts": "n/a", "ExecMainStatus": ""}})[0]
    assert merged.restarts == 0
    assert merged.exit_status is None


def test_merge_collects_referencing_units(notfound_list_file, notfound_show_file):
    units = merge(
        parse_list_units(notfound_list_file.read_text()),
        parse_show(notfound_show_file.read_text()),
    )
    by_name = {u.name: u for u in units}
    assert by_name["referenced.service"].referenced_by == ("multi-user.target",)
    assert by_name["required.service"].referenced_by == ("myapp.service",)
    assert by_name["orphan.service"].referenced_by == ()


def test_merge_leaves_references_unknown_when_not_collected():
    unit = Unit("x.service", "not-found", "inactive", "dead")
    # Output saved before unit-doctor asked for RequiredBy/WantedBy.
    merged = merge([unit], {"x.service": {"NRestarts": "0"}})[0]
    assert merged.referenced_by is None


def test_merge_deduplicates_and_merges_both_reference_properties():
    unit = Unit("x.service", "not-found", "inactive", "dead")
    props = {"x.service": {"RequiredBy": "a.target b.service", "WantedBy": "b.service c.target"}}
    merged = merge([unit], props)[0]
    assert merged.referenced_by == ("a.target", "b.service", "c.target")
