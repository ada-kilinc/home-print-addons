"""Redraw docs/images/cups-page.png from the real Printers page.

The page runs on the fake CUPS from the tests, in a headless Chromium with a
dark colour scheme, so no printer is needed.

    pip install playwright
    python -m playwright install chromium   # or pass --chrome /path/to/chrome
    python scripts/screenshot.py
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [
    str(ROOT / "cups" / "tests"),
    str(ROOT / "cups" / "rootfs" / "opt" / "home_print_cups"),
]

from fakes import FakeRunner  # noqa: E402
from home_print_cups.manager import Manager  # noqa: E402
from home_print_cups.web import make_server  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome", help="Chrome binary (default: Playwright's)")
    chrome = parser.parse_args().chrome

    runner = FakeRunner()
    runner.outputs["lpstat -r"] = "scheduler is running\n"
    runner.outputs["lpstat -p"] = (
        "printer Samsung_SCX-4623F_Series is idle.\n"
        "printer HP_DeskJet_2700_series now printing HP_DeskJet_2700_series-3.\n"
    )
    tmp = Path(tempfile.mkdtemp())
    manager = Manager(runner, tmp / "state.json", "A4", tmp / "port-631-busy")
    manager.rescan()
    server = make_server(0, "127.0.0.1", manager, host="127.0.0.1")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    out = ROOT / "docs" / "images" / "cups-page.png"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=chrome)
            page = browser.new_page(
                viewport={"width": 720, "height": 560}, color_scheme="dark"
            )
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/")
            page.locator("#printers li").first.wait_for()
            page.screenshot(path=str(out))
            browser.close()
        print("wrote", out)
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
