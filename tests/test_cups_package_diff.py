"""The weekly check that tells us when the add-on image needs a rebuild."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_PATH = Path(__file__).parent.parent / "scripts" / "cups_package_diff.py"
_SPEC = importlib.util.spec_from_file_location("cups_package_diff", _PATH)
cups_package_diff = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cups_package_diff)
diff_packages = cups_package_diff.diff_packages

OLD = "avahi-daemon 0.8-16\ncups 2.4.10-3\nhplip 3.22.10+dfsg0-8\n"


def test_no_change_empty():
    assert diff_packages(OLD, OLD) == []


def test_upgrade_listed():
    new = OLD.replace("cups 2.4.10-3", "cups 2.4.10-3+deb13u1")
    assert diff_packages(OLD, new) == ["cups 2.4.10-3 -> 2.4.10-3+deb13u1"]


def test_added_and_removed_listed():
    new = "avahi-daemon 0.8-16\ncups 2.4.10-3\nipp-usb 0.9.23-1\n"
    assert diff_packages(OLD, new) == [
        "hplip 3.22.10+dfsg0-8 -> (removed)",
        "ipp-usb (new) -> 0.9.23-1",
    ]
