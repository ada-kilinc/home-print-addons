"""What the Printers page shows and does, plus the 30-second scan."""

from __future__ import annotations

import copy
import logging
import threading
import time
from pathlib import Path
from typing import Any

from . import autosetup
from .cups import CupsError, Runner
from .devices import UsbPrinter
from .drivers import EVERYWHERE, Driver, parse_lpinfo_m, search_drivers
from .state import State, load_state, save_state
from .status import parse_lpstat, scheduler_running

_LOGGER = logging.getLogger(__name__)
SCAN_INTERVAL = 30
TEST_PAGE = "/usr/share/cups/data/testprint"
VIRTUAL_QUEUE = "Home_Print_Virtual"
MANUAL = "queue:"


class NotFound(Exception):
    """No printer with that key."""


class BadRequest(Exception):
    """The action doesn't apply to this printer."""


class Manager:
    """Holds the add-on state; every method takes the same lock."""

    def __init__(
        self,
        runner: Runner,
        state_path: Path,
        paper_size: str,
        port_busy_flag: Path,
    ) -> None:
        self._runner = runner
        self._state_path = state_path
        self._paper_size = paper_size
        self._port_busy_flag = port_busy_flag
        self._lock = threading.RLock()
        self._state = load_state(state_path)
        self._printers: dict[str, UsbPrinter] = {}
        self._drivers: list[Driver] | None = None
        self._last_error: str | None = None
        self._seen: set[str] = set()
        self._retry = False

    # -- scanning ---------------------------------------------------------

    def _save(self, state: State) -> None:
        """Keep ``state`` and write it if it changed. Actions work on a copy,
        so a command that fails halfway leaves the old state in place."""
        if state != self._state:
            self._state = state
            save_state(self._state_path, state)

    def _reconcile(self, **kwargs: Any) -> None:
        state, printers = autosetup.reconcile(
            self._runner,
            copy.deepcopy(self._state),
            self._paper_size,
            **kwargs,
        )
        self._printers = {p.key: p for p in printers}
        self._save(state)

    def rescan(self) -> None:
        with self._lock:
            self._reconcile(force=True)

    def tick(self) -> None:
        """One background scan.

        A printer that appears (plugged in, or again) gets failed setups
        retried. A new printer on the usb backend waits one scan: ipp-usb may
        announce it as driverless a few seconds later. With another CUPS on
        port 631 nothing runs, so that CUPS is never touched.
        """
        with self._lock:
            if self._port_busy_flag.exists():
                return
            try:
                printers = autosetup.scan(self._runner)
                seen = {p.key for p in printers}
                appeared = seen - self._seen
                hold = frozenset(
                    p.key for p in printers if p.key in appeared and not p.ipp_usb
                )
                self._retry = self._retry or bool(appeared)
                self._reconcile(force=self._retry, printers=printers, hold=hold)
                self._seen = seen
                if not hold:
                    self._retry = False
                self._last_error = None
            except Exception as err:  # keep the scan thread alive
                if str(err) != self._last_error:
                    _LOGGER.error("Scan failed: %s", err)
                self._last_error = str(err)

    def run_forever(self) -> None:
        while True:
            self.tick()
            time.sleep(SCAN_INTERVAL)

    # -- what the page shows ------------------------------------------------

    def _queues(self) -> tuple[set[str], dict[str, str]]:
        try:
            # Not `lpstat -e`: that also lists printers CUPS sees on the
            # network, our own shared queues among them.
            statuses = parse_lpstat(self._runner.run(["lpstat", "-p"]))
        except CupsError:
            return set(), {}
        return set(statuses), statuses

    def overview(self) -> dict[str, Any]:
        with self._lock:
            names, statuses = self._queues()
            state = self._state
            items = []
            for key in list(self._printers) + [
                k for k in state.queues if k not in self._printers
            ]:
                printer = self._printers.get(key)
                record = state.queues.get(key)
                if key in state.ignored:
                    status = "ignored"
                elif record is None:
                    status = "stopped"
                elif record.error == autosetup.NO_DRIVER:
                    status = "no_driver"
                elif record.error:
                    status = "error"
                elif printer is None:
                    status = "not_connected"
                else:
                    status = statuses.get(record.queue, "stopped")
                if printer:
                    connection = "ipp-usb" if printer.ipp_usb else "usb"
                else:
                    everywhere = record and record.driver == EVERYWHERE
                    connection = "ipp-usb" if everywhere else "usb"
                items.append(
                    {
                        "key": key,
                        "name": f"{printer.make} {printer.model}".strip()
                        if printer
                        else record.queue,
                        "queue": record.queue if record else None,
                        "connection": connection,
                        "driver": record.driver if record else "",
                        "chosen_by": record.chosen_by if record else "auto",
                        "status": status,
                        "error": record.error
                        if record and record.error != autosetup.NO_DRIVER
                        else None,
                    }
                )
            known = {r.queue for r in state.queues.values()}
            for name in sorted(names - known):
                items.append(
                    {
                        "key": MANUAL + name,
                        "name": name,
                        "queue": name,
                        "connection": "virtual" if name == VIRTUAL_QUEUE else "other",
                        "driver": "",
                        "chosen_by": "manual",
                        "status": statuses.get(name, "stopped"),
                        "error": None,
                    }
                )
            return {
                "scheduler_running": scheduler_running(self._runner),
                "port_busy": self._port_busy_flag.exists(),
                "printers": items,
            }

    def drivers(self, query: str) -> list[Driver]:
        with self._lock:
            if self._drivers is None:
                self._drivers = parse_lpinfo_m(self._runner.run(["lpinfo", "-m"]))
            return search_drivers(self._drivers, query)

    # -- actions ------------------------------------------------------------

    def _manual_queue(self, key: str) -> str:
        name = key.removeprefix(MANUAL)
        if name not in self._queues()[0]:
            raise NotFound(key)
        return name

    def _known(self, key: str) -> None:
        if key not in self._printers and key not in self._state.queues:
            raise NotFound(key)

    def set_driver(self, key: str, driver: str) -> None:
        with self._lock:
            if key.startswith(MANUAL):
                self._manual_queue(key)
                raise BadRequest("This queue was not set up by the add-on.")
            self._known(key)
            printer = self._printers.get(key)
            if printer is None:
                raise BadRequest("Plug the printer in to change its driver.")
            self._save(
                autosetup.set_driver(
                    self._runner,
                    copy.deepcopy(self._state),
                    printer,
                    driver,
                    self._paper_size,
                )
            )

    def test_page(self, key: str) -> None:
        with self._lock:
            if key.startswith(MANUAL):
                queue = self._manual_queue(key)
            else:
                self._known(key)
                record = self._state.queues.get(key)
                if record is None or (record.error and record.chosen_by == "auto"):
                    raise BadRequest("This printer has no queue yet.")
                queue = record.queue
            self._runner.run(["lp", "-d", queue, TEST_PAGE])

    def remove(self, key: str) -> None:
        with self._lock:
            if key.startswith(MANUAL):
                self._runner.run(["lpadmin", "-x", self._manual_queue(key)])
                return
            self._known(key)
            self._save(
                autosetup.remove_queue(
                    self._runner,
                    copy.deepcopy(self._state),
                    key,
                    connected=key in self._printers,
                )
            )

    def setup_again(self, key: str) -> None:
        with self._lock:
            if key.startswith(MANUAL):
                raise BadRequest("This queue was not set up by the add-on.")
            self._known(key)
            self._save(
                autosetup.setup_again(
                    self._runner, copy.deepcopy(self._state), key, self._paper_size
                )
            )
