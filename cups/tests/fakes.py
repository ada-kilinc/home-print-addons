"""A Runner that answers CUPS commands from fixtures and records the calls."""

from conftest import FIXTURES
from home_print_cups.cups import CupsError


class FakeRunner:
    def __init__(self, usb="lpinfo_lv_usb.txt", avahi="", queues=""):
        self.outputs = {
            "lpinfo -l --include-schemes usb -v": (FIXTURES / usb).read_text()
            if usb
            else "",
            "lpinfo -m": (FIXTURES / "lpinfo_m.txt").read_text(),
            "avahi-browse -rpt _ipp._tcp": (FIXTURES / avahi).read_text()
            if avahi
            else "",
            "lpstat -e": queues,
        }
        self.fail = {}  # command prefix -> error message
        self.calls = []

    def run(self, args):
        self.calls.append(list(args))
        line = " ".join(args)
        for prefix, message in self.fail.items():
            if line.startswith(prefix):
                raise CupsError(message)
        return self.outputs.get(line, "")

    def lpadmin_calls(self):
        return [c for c in self.calls if c[0] == "lpadmin"]
