"""Queue and scheduler status from lpstat."""

from __future__ import annotations

import re

from .cups import CupsError, Runner

_LINE = re.compile(r"^printer (\S+) (is idle|now printing|disabled)")
_STATES = {"is idle": "ready", "now printing": "printing", "disabled": "stopped"}


def parse_lpstat(text: str) -> dict[str, str]:
    """``lpstat -p``: queue name → "ready", "printing" or "stopped"."""
    found = {}
    for line in text.splitlines():
        match = _LINE.match(line)
        if match:
            found[match.group(1)] = _STATES[match.group(2)]
    return found


def scheduler_running(runner: Runner) -> bool:
    try:
        return runner.run(["lpstat", "-r"]).strip() == "scheduler is running"
    except CupsError:
        return False
