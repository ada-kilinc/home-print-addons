"""Running CUPS's command-line tools."""

from __future__ import annotations

import subprocess
from typing import Protocol

TIMEOUT = 60


class CupsError(Exception):
    """A CUPS command failed; the message is what it printed."""


class Runner(Protocol):
    def run(self, args: list[str]) -> str: ...


class SubprocessRunner:
    def run(self, args: list[str]) -> str:
        try:
            done = subprocess.run(
                args, capture_output=True, text=True, timeout=TIMEOUT, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as err:
            raise CupsError(f"{args[0]}: {err}") from err
        if done.returncode != 0:
            message = (done.stderr or done.stdout).strip()
            raise CupsError(message or f"{args[0]} exited with {done.returncode}")
        return done.stdout
