# unit-doctor

[![CI](https://github.com/nahidulhasan/unit-doctor/actions/workflows/ci.yml/badge.svg)](https://github.com/nahidulhasan/unit-doctor/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/unit-doctor.svg)](https://pypi.org/project/unit-doctor/)

A small command-line tool that audits systemd services and tells you what needs attention:
failed units, restart loops, units that keep restarting and unit files that cannot be found.

It has no runtime dependencies and uses only the Python standard library.

## Why

`systemctl --failed` shows failed units, but it does not show a service that is quietly stuck
in a restart loop or one that has restarted dozens of times. `unit-doctor` combines
`systemctl list-units` and `systemctl show` into one short report with a clear exit code, so it
can be used by hand or in a monitoring script.

## Install

```bash
pip install unit-doctor
```

Or from a clone of this repository:

```bash
pip install .
# or, for development
pip install -e ".[dev]"
```

Requires Python 3.9 or later and a systemd-based Linux system.

## Usage

```bash
unit-doctor                          # audit this machine
unit-doctor --json                   # machine-readable output
unit-doctor --restart-threshold 5    # warn only after 5 restarts
unit-doctor --strict                 # treat missing unit files as warnings
```

Example output (from the sample data in `tests/data`):

```text
SEVERITY  UNIT               CODE               MESSAGE
ERROR     backup.service     failed             unit has failed (result=exit-code, exit status 203)
ERROR     broken.service     load-error         unit file could not be loaded
WARNING   myapp.service      restart-loop       unit is waiting to restart after a failure
WARNING   worker.service     many-restarts      restarted 5 times (threshold 3)
INFO      old-thing.service  missing-unit-file  unit is referenced but its unit file was not found
INFO      slow.service       still-starting     unit is still starting up

9 units checked: 2 errors, 2 warnings, 2 info
```

### Exit codes

| Code | Meaning |
|------|---------|
| 0 | No warnings or errors |
| 1 | Warnings found |
| 2 | Errors found |
| 3 | Could not collect data (for example, `systemctl` is missing) |
| 4 | The command line was wrong |

`systemctl list-units --all` also lists units that were merely mentioned once and that
nothing refers to any more. Those are inert, so `missing-unit-file` is only reported when
something still requires or wants the unit. If the `RequiredBy` and `WantedBy` properties
were not collected (for example from saved output captured without them), every missing
unit file is reported, as before.

A dangling reference is a configuration smell rather than a broken service, so it is
reported as INFO and does not affect the exit code. Pass `--strict` to make it a warning,
which is useful when a host is meant to have no dangling references at all.

### Checks

| Code | Severity | Meaning |
|------|----------|---------|
| `failed` | ERROR | Unit is in the failed state; shows result and exit status |
| `load-error` | ERROR | Unit file exists but could not be loaded |
| `restart-loop` | WARNING | Unit is waiting to restart after a failure |
| `many-restarts` | WARNING | Restart count reached the threshold (default 3) |
| `missing-unit-file` | INFO (WARNING with `--strict`) | A unit still required or wanted by something has no unit file |
| `still-starting` | INFO | Unit is still in the activating state |

### Run against saved output

You can check output captured on another machine, which is also how the tests work:

```bash
systemctl list-units --type=service --all --plain --no-legend --no-pager > list.txt
systemctl show -p Id -p NRestarts -p Result -p ExecMainStatus -p RequiredBy -p WantedBy \
    $(awk '{print $1}' list.txt) > show.txt
unit-doctor --list-file list.txt --show-file show.txt
```

## Development

```bash
pip install -e ".[dev]"
ruff check .
pytest --cov=unit_doctor --cov-report=term-missing
```

The code is split so that each part can be tested without systemd:

- `parser.py`: pure functions that turn `systemctl` text into `Unit` objects
- `checks.py`: rules that turn units into findings
- `report.py`: table and JSON output
- `collector.py`: the only module that runs `systemctl`
- `cli.py`: argument handling and exit codes

## Limitations

- It only looks at service units, not timers, sockets or mounts.
- `NRestarts` needs systemd 235 or later; on older versions restart counts are treated as zero.
- It reports state at one moment and does not look at logs.

## Contributing

Issues and pull requests are welcome. Please add a test for any new check and run `ruff check .`
and `pytest` before opening a pull request.

## Licence

MIT. See [LICENSE](https://github.com/nahidulhasan/unit-doctor/blob/main/LICENSE).
