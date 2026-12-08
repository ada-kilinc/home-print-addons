"""Setting up queues for USB printers on their own."""

from fakes import FakeRunner
from home_print_cups.autosetup import (
    reconcile,
    remove_queue,
    scan,
    set_driver,
    setup_again,
)
from home_print_cups.state import QueueRecord, State

SAMSUNG = "usb:Z5ZDBJBZ00123"
SAMSUNG_URI = "usb://Samsung/SCX-4623F%20Series?serial=Z5ZDBJBZ00123&interface=1"
SPLIX = "drv:///splix-samsung.drv/scx4623f.ppd"
HP = "usb:CN12A3B4C5"


def _samsung_only():
    return FakeRunner(usb="lpinfo_lv_usb.txt")


def test_new_samsung_creates_queue_with_splix_and_a4():
    runner = _samsung_only()
    state, printers = reconcile(runner, State(), "A4")
    assert [
        "lpadmin",
        "-p",
        "Samsung_SCX-4623F_Series",
        "-E",
        "-v",
        SAMSUNG_URI,
        "-m",
        SPLIX,
        "-D",
        "Samsung SCX-4623F Series",
        "-o",
        "printer-is-shared=true",
        "-o",
        "PageSize=A4",
    ] in runner.lpadmin_calls()
    assert state.queues[SAMSUNG] == QueueRecord(
        queue="Samsung_SCX-4623F_Series", driver=SPLIX, chosen_by="auto"
    )
    assert {p.key for p in printers} == {SAMSUNG, HP}


def test_hp_deskjet_gets_hpcups_queue():
    state, _ = reconcile(_samsung_only(), State(), "A4")
    assert state.queues[HP].driver == "drv:///hpcups.drv/hp-deskjet_2700_series.ppd"


def test_known_device_is_not_reinstalled():
    runner = _samsung_only()
    state, _ = reconcile(runner, State(), "A4")
    runner.calls.clear()
    reconcile(runner, state, "A4")
    assert runner.lpadmin_calls() == []
    assert ["lpinfo", "-m"] not in runner.calls


def test_user_choice_is_never_overwritten():
    runner = _samsung_only()
    state = State(
        queues={
            SAMSUNG: QueueRecord(queue="Mine", driver="foo", chosen_by="user"),
            HP: QueueRecord(queue="HP", driver="bar", chosen_by="user"),
        }
    )
    state, _ = reconcile(runner, state, "A4", force=True)
    assert runner.lpadmin_calls() == []
    assert state.queues[SAMSUNG].driver == "foo"


def test_ignored_device_is_skipped():
    runner = _samsung_only()
    state, _ = reconcile(runner, State(ignored={SAMSUNG, HP}), "A4", force=True)
    assert runner.lpadmin_calls() == []
    assert state.queues == {}


def test_setup_again_reinstalls():
    runner = _samsung_only()
    state = State(ignored={SAMSUNG, HP})
    state = setup_again(runner, state, SAMSUNG, "A4")
    assert SAMSUNG not in state.ignored and HP in state.ignored
    assert state.queues[SAMSUNG].driver == SPLIX
    assert len(runner.lpadmin_calls()) == 1


def test_remove_connected_printer_ignores_it():
    runner = _samsung_only()
    state, printers = reconcile(runner, State(), "A4")
    state = remove_queue(runner, state, SAMSUNG, connected=True)
    assert ["lpadmin", "-x", "Samsung_SCX-4623F_Series"] in runner.calls
    assert SAMSUNG not in state.queues and SAMSUNG in state.ignored
    runner.calls.clear()
    reconcile(runner, state, "A4", force=True)
    assert runner.lpadmin_calls() == []


def test_remove_unplugged_printer_forgets_it():
    runner = _samsung_only()
    state, _ = reconcile(runner, State(), "A4")
    state = remove_queue(runner, state, SAMSUNG, connected=False)
    assert SAMSUNG not in state.queues and SAMSUNG not in state.ignored


def test_remove_queue_that_was_never_created_skips_lpadmin():
    runner = _samsung_only()
    state = State(queues={SAMSUNG: QueueRecord("S", "", "auto", error="no_driver")})
    state = remove_queue(runner, state, SAMSUNG, connected=True)
    assert runner.lpadmin_calls() == []
    assert SAMSUNG in state.ignored


def test_lpadmin_failure_is_recorded_and_not_retried_until_force():
    runner = _samsung_only()
    runner.fail["lpadmin -p Samsung"] = "lpadmin: Unable to copy PPD file."
    state, _ = reconcile(runner, State(), "A4")
    assert state.queues[SAMSUNG].error == "lpadmin: Unable to copy PPD file."
    runner.calls.clear()
    state, _ = reconcile(runner, state, "A4")
    assert not any(
        c[:3] == ["lpadmin", "-p", "Samsung_SCX-4623F_Series"]
        for c in runner.lpadmin_calls()
    )
    runner.fail.clear()
    state, _ = reconcile(runner, state, "A4", force=True)
    assert state.queues[SAMSUNG].error is None


def test_no_driver_records_error_no_driver():
    runner = FakeRunner(usb="lpinfo_lv_twins.txt")
    runner.outputs["lpinfo -m"] = "everywhere IPP Everywhere\n"
    state, _ = reconcile(runner, State(), "A4")
    assert runner.lpadmin_calls() == []
    assert {r.error for r in state.queues.values()} == {"no_driver"}
    assert sorted(r.queue for r in state.queues.values()) == [
        "Brother_HL-1110_series",
        "Brother_HL-1110_series_2",
    ]


def test_new_queue_name_avoids_existing_cups_queues():
    runner = _samsung_only()
    runner.outputs["lpstat -e"] = "Samsung_SCX-4623F_Series\nHome_Print_Virtual\n"
    state, _ = reconcile(runner, State(), "A4")
    assert state.queues[SAMSUNG].queue == "Samsung_SCX-4623F_Series_2"


def test_letter_paper_for_everywhere_queue():
    runner = FakeRunner(usb="", avahi="avahi_browse_ippusb.txt")
    state, _ = reconcile(runner, State(), "Letter")
    call = next(c for c in runner.lpadmin_calls() if "HP_DeskJet_2700_series" in c)
    assert call[call.index("-m") + 1] == "everywhere"
    assert call[-2:] == ["-o", "media-default=na_letter_8.5x11in"]
    assert call[call.index("-v") + 1] == "ipp://localhost:60000/ipp/print"


def test_scan_survives_avahi_failure():
    runner = _samsung_only()
    runner.fail["avahi-browse"] = "Failed to create client object"
    assert {p.key for p in scan(runner)} == {SAMSUNG, HP}


def test_set_driver_marks_user_choice():
    runner = _samsung_only()
    state, printers = reconcile(runner, State(), "A4")
    samsung = next(p for p in printers if p.key == SAMSUNG)
    state = set_driver(runner, state, samsung, "drv:///other.ppd", "A4")
    assert state.queues[SAMSUNG] == QueueRecord(
        queue="Samsung_SCX-4623F_Series", driver="drv:///other.ppd", chosen_by="user"
    )
    assert runner.lpadmin_calls()[-1][:2] == ["lpadmin", "-p"]
    assert "drv:///other.ppd" in runner.lpadmin_calls()[-1]
