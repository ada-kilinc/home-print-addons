"""Give every USB printer a shared CUPS queue, without asking."""

from __future__ import annotations

from .cups import CupsError, Runner
from .devices import UsbPrinter, merge_printers, parse_ipp_usb, parse_lpinfo_lv
from .devices import queue_name as make_queue_name
from .drivers import EVERYWHERE, Driver, parse_lpinfo_m, pick_driver
from .state import QueueRecord, State

NO_DRIVER = "no_driver"
MEDIA = {"A4": "iso_a4_210x297mm", "Letter": "na_letter_8.5x11in"}


def scan(runner: Runner) -> list[UsbPrinter]:
    """USB printers plugged in now. ipp-usb's list is best effort."""
    usb = parse_lpinfo_lv(
        runner.run(["lpinfo", "-l", "--include-schemes", "usb", "-v"])
    )
    try:
        ipp_usb = parse_ipp_usb(runner.run(["avahi-browse", "-rpt", "_ipp._tcp"]))
    except CupsError:
        ipp_usb = []
    return merge_printers(usb, ipp_usb)


def _lpadmin(
    runner: Runner, queue: str, printer: UsbPrinter, driver: str, paper_size: str
) -> None:
    paper = (
        f"media-default={MEDIA[paper_size]}"
        if driver == EVERYWHERE
        else f"PageSize={paper_size}"
    )
    runner.run(
        [
            "lpadmin",
            "-p",
            queue,
            "-E",
            "-v",
            printer.uri,
            "-m",
            driver,
            "-D",
            f"{printer.make} {printer.model}".strip(),
            "-o",
            "printer-is-shared=true",
            "-o",
            paper,
        ]
    )


def reconcile(
    runner: Runner,
    state: State,
    paper_size: str,
    *,
    force: bool = False,
    printers: list[UsbPrinter] | None = None,
    hold: frozenset[str] = frozenset(),
) -> tuple[State, list[UsbPrinter]]:
    """Set up a queue for each new USB printer; returns the printers seen.

    Never touches a queue whose driver the user chose, or a printer the user
    removed. A failed setup is kept with its error and only tried again with
    ``force`` (Rescan, or the printer plugged in again), not every scan.
    ``printers`` is a scan already made; printers in ``hold`` wait a round.
    """
    if printers is None:
        printers = scan(runner)
    drivers: list[Driver] | None = None
    taken: set[str] | None = None

    for printer in printers:
        record = state.queues.get(printer.key)
        if printer.key in hold or printer.key in state.ignored:
            continue
        if record and record.chosen_by == "user":
            continue
        if record and (record.error is None or not force):
            continue

        if drivers is None:
            drivers = parse_lpinfo_m(runner.run(["lpinfo", "-m"]))
        if taken is None:
            taken = {r.queue for r in state.queues.values()}
            taken |= set(runner.run(["lpstat", "-e"]).split())
        queue = (
            record.queue
            if record
            else make_queue_name(printer.make, printer.model, taken)
        )
        taken.add(queue)

        driver = pick_driver(printer, drivers)
        if driver is None:
            state.queues[printer.key] = QueueRecord(queue, "", "auto", NO_DRIVER)
            continue
        try:
            _lpadmin(runner, queue, printer, driver.name, paper_size)
        except CupsError as err:
            state.queues[printer.key] = QueueRecord(
                queue, driver.name, "auto", str(err)
            )
            continue
        state.queues[printer.key] = QueueRecord(queue, driver.name, "auto")

    return state, printers


def set_driver(
    runner: Runner, state: State, printer: UsbPrinter, driver: str, paper_size: str
) -> State:
    """Set the printer up with the driver the user picked; auto-setup then
    leaves it alone. Raises CupsError if lpadmin fails."""
    record = state.queues.get(printer.key)
    if record:
        queue = record.queue
    else:
        taken = {r.queue for r in state.queues.values()}
        taken |= set(runner.run(["lpstat", "-e"]).split())
        queue = make_queue_name(printer.make, printer.model, taken)
    _lpadmin(runner, queue, printer, driver, paper_size)
    state.queues[printer.key] = QueueRecord(queue, driver, "user")
    state.ignored.discard(printer.key)
    return state


def remove_queue(runner: Runner, state: State, key: str, *, connected: bool) -> State:
    """Delete the printer's queue. A printer that is still plugged in is
    ignored from now on, or the next scan would set it up again."""
    record = state.queues.get(key)
    if record and (record.error is None or record.chosen_by == "user"):
        runner.run(["lpadmin", "-x", record.queue])
    state.queues.pop(key, None)
    if connected:
        state.ignored.add(key)
    return state


def setup_again(runner: Runner, state: State, key: str, paper_size: str) -> State:
    """Undo Remove (or a failed setup) and let auto-setup try again."""
    state.ignored.discard(key)
    state.queues.pop(key, None)
    state, _ = reconcile(runner, state, paper_size, force=True)
    return state
