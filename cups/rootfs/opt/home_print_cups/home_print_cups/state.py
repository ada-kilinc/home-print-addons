"""What the add-on remembers between restarts, in /data/state.json."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal


@dataclass
class QueueRecord:
    """A queue the add-on set up (or tried to) for one USB printer."""

    queue: str
    driver: str
    chosen_by: Literal["auto", "user"]
    error: str | None = None


@dataclass
class State:
    queues: dict[str, QueueRecord] = field(default_factory=dict)
    ignored: set[str] = field(default_factory=set)


def load_state(path: Path) -> State:
    """Read the state; a missing or broken file gives an empty one.

    A broken file is kept as ``state.json.bad`` so nothing is lost silently.
    """
    try:
        raw = json.loads(path.read_text())
        return State(
            queues={k: QueueRecord(**v) for k, v in raw.get("queues", {}).items()},
            ignored=set(raw.get("ignored", [])),
        )
    except FileNotFoundError:
        return State()
    except (ValueError, TypeError, AttributeError):
        path.replace(path.with_name(path.name + ".bad"))
        return State()


def save_state(path: Path, state: State) -> None:
    """Write atomically: a power cut leaves the old file or the new one."""
    data = {
        "queues": {k: asdict(v) for k, v in sorted(state.queues.items())},
        "ignored": sorted(state.ignored),
    }
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())  # else a power cut can leave an empty state.json
    os.replace(tmp, path)
