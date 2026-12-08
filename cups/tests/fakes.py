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
        if args[0] == "lpadmin":
            self._lpadmin(args)
        return self.outputs.get(line, "")

    def _lpadmin(self, args):
        """Keep ``lpstat -e`` in step with the queues lpadmin adds and deletes."""
        queues = self.outputs["lpstat -e"].split()
        if "-p" in args and args[args.index("-p") + 1] not in queues:
            queues.append(args[args.index("-p") + 1])
        if "-x" in args:
            queues.remove(args[args.index("-x") + 1])
        self.outputs["lpstat -e"] = "".join(q + "\n" for q in queues)

    def lpadmin_calls(self):
        return [c for c in self.calls if c[0] == "lpadmin"]
