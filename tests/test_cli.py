import json
import subprocess

import pytest

from unit_doctor import cli, collector
from unit_doctor.cli import main
from unit_doctor.collector import CollectError


def test_cli_exit_code_2_when_errors(list_file, show_file, capsys):
    code = main(["--list-file", str(list_file), "--show-file", str(show_file)])
    out = capsys.readouterr().out
    assert code == 2
    assert "backup.service" in out
    assert "9 units checked" in out


def test_cli_json_output(list_file, show_file, capsys):
    code = main(["--json", "--list-file", str(list_file), "--show-file", str(show_file)])
    data = json.loads(capsys.readouterr().out)
    assert code == 2
    assert data["summary"]["units_checked"] == 9
    assert data["summary"]["errors"] >= 2


def test_cli_exit_code_1_for_warnings_only(tmp_path, capsys):
    f = tmp_path / "list.txt"
    f.write_text("a.service loaded activating auto-restart A\n")
    assert main(["--list-file", str(f)]) == 1


def test_cli_exit_code_0_when_healthy(tmp_path, capsys):
    f = tmp_path / "list.txt"
    f.write_text("a.service loaded active running A\n")
    assert main(["--list-file", str(f)]) == 0
    assert "No problems found." in capsys.readouterr().out


def test_cli_threshold_changes_result(tmp_path):
    lst = tmp_path / "list.txt"
    lst.write_text("a.service loaded active running A\n")
    show = tmp_path / "show.txt"
    show.write_text("Id=a.service\nNRestarts=2\nResult=success\nExecMainStatus=0\n")
    base = ["--list-file", str(lst), "--show-file", str(show)]
    assert main(base) == 0
    assert main([*base, "--restart-threshold", "2"]) == 1


def test_cli_rejects_bad_threshold(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--restart-threshold", "0"])
    assert exc.value.code == 4
    assert "at least 1" in capsys.readouterr().err


def test_cli_rejects_non_numeric_threshold(capsys):
    """A usage error must not be reported with the code that means errors found."""
    with pytest.raises(SystemExit) as exc:
        main(["--restart-threshold", "abc"])
    assert exc.value.code == 4
    assert "not an integer" in capsys.readouterr().err


def test_cli_rejects_show_file_without_list_file(monkeypatch, capsys):
    """--show-file alone used to be ignored, silently auditing the local machine."""

    def fail(*_args, **_kw):
        raise AssertionError("systemctl must not be run when the arguments are wrong")

    monkeypatch.setattr(cli, "collect", fail)
    with pytest.raises(SystemExit) as exc:
        main(["--show-file", "show.txt"])
    assert exc.value.code == 4
    assert "--show-file needs --list-file" in capsys.readouterr().err


def test_cli_missing_file_returns_3(tmp_path, capsys):
    assert main(["--list-file", str(tmp_path / "nope.txt")]) == 3
    assert "unit-doctor:" in capsys.readouterr().err


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "unit-doctor" in capsys.readouterr().out


def test_collect_without_systemctl(monkeypatch):
    monkeypatch.setattr(collector.shutil, "which", lambda _name: None)
    with pytest.raises(CollectError, match="systemctl not found"):
        collector.collect()


def test_collect_runs_systemctl_and_merges(monkeypatch, list_file, show_file):
    monkeypatch.setattr(collector.shutil, "which", lambda _name: "/usr/bin/systemctl")
    calls = []

    def fake_run(cmd, **_kw):
        calls.append(cmd)
        text = list_file.read_text() if "list-units" in cmd else show_file.read_text()
        return subprocess.CompletedProcess(cmd, 0, stdout=text, stderr="")

    monkeypatch.setattr(collector.subprocess, "run", fake_run)
    units = collector.collect()
    assert len(units) == 9
    assert {u.name: u for u in units}["worker.service"].restarts == 5
    assert calls[0][1] == "list-units"
    assert "worker.service" in calls[1]


def test_collect_reports_systemctl_failure(monkeypatch):
    monkeypatch.setattr(collector.shutil, "which", lambda _name: "/usr/bin/systemctl")

    def fake_run(cmd, **_kw):
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="boom")

    monkeypatch.setattr(collector.subprocess, "run", fake_run)
    with pytest.raises(CollectError, match="boom"):
        collector.collect()


def test_collect_with_no_units_returns_empty(monkeypatch):
    monkeypatch.setattr(collector.shutil, "which", lambda _name: "/usr/bin/systemctl")
    monkeypatch.setattr(
        collector.subprocess,
        "run",
        lambda cmd, **_kw: subprocess.CompletedProcess(cmd, 0, stdout="", stderr=""),
    )
    assert collector.collect() == []


def test_cli_exit_code_0_when_only_orphaned_units(tmp_path, capsys):
    """A healthy machine with stale not-found leftovers must not exit non-zero."""
    lst = tmp_path / "list.txt"
    lst.write_text(
        "ssh.service loaded active running OpenBSD Secure Shell server\n"
        "orphan.service not-found inactive dead orphan.service\n"
    )
    show = tmp_path / "show.txt"
    show.write_text(
        "Id=ssh.service\nRequiredBy=\nWantedBy=multi-user.target\n\n"
        "Id=orphan.service\nRequiredBy=\nWantedBy=\n"
    )
    assert main(["--list-file", str(lst), "--show-file", str(show)]) == 0
    assert "No problems found." in capsys.readouterr().out


def test_cli_reports_referenced_missing_units_as_info(
    notfound_list_file, notfound_show_file, capsys
):
    """Dangling references are worth printing but must not fail the exit code."""
    code = main(
        ["--list-file", str(notfound_list_file), "--show-file", str(notfound_show_file)]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "referenced.service" in out
    assert "orphan.service" not in out


def test_cli_strict_makes_missing_unit_files_warnings(
    notfound_list_file, notfound_show_file, capsys
):
    code = main(
        [
            "--strict",
            "--list-file",
            str(notfound_list_file),
            "--show-file",
            str(notfound_show_file),
        ]
    )
    out = capsys.readouterr().out
    assert code == 1
    assert "WARNING" in out
    assert "orphan.service" not in out


def test_collect_asks_systemctl_for_reference_properties(monkeypatch):
    monkeypatch.setattr(collector.shutil, "which", lambda _name: "/usr/bin/systemctl")
    calls = []

    def fake_run(cmd, **_kw):
        calls.append(cmd)
        out = "a.service loaded active running A\n" if "list-units" in cmd else "Id=a.service\n"
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    monkeypatch.setattr(collector.subprocess, "run", fake_run)
    collector.collect()
    assert "RequiredBy" in calls[1]
    assert "WantedBy" in calls[1]
