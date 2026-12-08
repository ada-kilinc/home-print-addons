"""Start the 30-second USB scan and the Printers page."""

import json
import logging
import os
import threading
from pathlib import Path

from .cups import SubprocessRunner
from .manager import Manager
from .web import make_server

PORT = 8632
# Home Assistant's Ingress proxy; nothing else may use the page.
ALLOWED_IP = os.environ.get("ALLOWED_IP", "172.30.32.2")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    options = json.loads(Path("/data/options.json").read_text())
    manager = Manager(
        runner=SubprocessRunner(),
        state_path=Path("/data/state.json"),
        paper_size=options.get("paper_size", "A4"),
        port_busy_flag=Path("/run/home-print-cups/port-631-busy"),
    )
    threading.Thread(target=manager.run_forever, daemon=True).start()
    logging.info("Printers page on port %s", PORT)
    make_server(PORT, ALLOWED_IP, manager).serve_forever()


main()
