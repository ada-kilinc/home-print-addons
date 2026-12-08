"""Compare the add-on image's Debian packages with cups/packages.lock.

    python scripts/cups_package_diff.py cups/packages.lock new.txt

Both files hold ``dpkg-query -W -f '${Package} ${Version}\\n'`` output.
Exit code 0: no change. 1: changes, one per line on stdout.
"""

from __future__ import annotations

import sys
from pathlib import Path


def _parse(text: str) -> dict[str, str]:
    return dict(line.split(" ", 1) for line in text.splitlines() if line.strip())


def diff_packages(old: str, new: str) -> list[str]:
    before, after = _parse(old), _parse(new)
    return [
        f"{name} {before.get(name, '(new)')} -> {after.get(name, '(removed)')}"
        for name in sorted(before.keys() | after.keys())
        if before.get(name) != after.get(name)
    ]


def main() -> int:
    old, new = (Path(p).read_text() for p in sys.argv[1:3])
    changes = diff_packages(old, new)
    if changes:
        print("\n".join(changes))
    return 1 if changes else 0


if __name__ == "__main__":
    sys.exit(main())
