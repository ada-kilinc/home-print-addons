# ruff: noqa: E501
"""Queue status from lpstat."""

from fakes import FakeRunner
from home_print_cups.cups import CupsError
from home_print_cups.status import parse_lpstat, scheduler_running

# Real lpstat lines, kept whole.
LPSTAT_P = """\
printer Samsung_SCX-4623F_Series is idle.  enabled since Tue Dec  8 18:54:21 2026
printer HP_DeskJet_2700_series now printing HP_DeskJet_2700_series-12.  enabled since Tue Dec  8 18:55:02 2026
printer Brother_HL-1110_series disabled since Tue Dec  8 18:56:10 2026 -
\tUnable to locate printer.
"""


def test_parse_lpstat_states():
    assert parse_lpstat(LPSTAT_P) == {
        "Samsung_SCX-4623F_Series": "ready",
        "HP_DeskJet_2700_series": "printing",
        "Brother_HL-1110_series": "stopped",
    }


def test_scheduler_running():
    runner = FakeRunner()
    runner.outputs["lpstat -r"] = "scheduler is running\n"
    assert scheduler_running(runner) is True


def test_scheduler_not_running():
    runner = FakeRunner()
    runner.outputs["lpstat -r"] = "scheduler is not running\n"
    assert scheduler_running(runner) is False
    runner.fail["lpstat -r"] = "lpstat: No such file or directory"
    assert scheduler_running(runner) is False


def test_cups_error_is_an_exception():
    assert issubclass(CupsError, Exception)
