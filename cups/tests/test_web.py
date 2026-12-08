"""The Printers page and its API, behind Ingress."""

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from conftest import FIXTURES
from fakes import FakeRunner
from home_print_cups.manager import Manager
from home_print_cups.state import QueueRecord, State, load_state, save_state
from home_print_cups.web import make_server

STATIC = Path(__file__).parents[1] / "rootfs/opt/home_print_cups/home_print_cups/static"
SAMSUNG = "usb:Z5ZDBJBZ00123"


def _runner(queues=""):
    runner = FakeRunner()
    runner.outputs["lpstat -r"] = "scheduler is running\n"
    runner.outputs["lpstat -e"] = queues
    runner.outputs["lpstat -p"] = (
        "printer Samsung_SCX-4623F_Series is idle.  enabled since x\n"
        "printer HP_DeskJet_2700_series is idle.  enabled since x\n"
        "printer DeskJet_Test is idle.  enabled since x\n"
    )
    return runner


@pytest.fixture
def setup(tmp_path):
    def make(runner=None, allowed_ip="127.0.0.1", port_flag=None):
        runner = runner or _runner()
        manager = Manager(
            runner=runner,
            state_path=tmp_path / "state.json",
            paper_size="A4",
            port_busy_flag=port_flag or tmp_path / "port-631-busy",
        )
        manager.rescan()
        server = make_server(0, allowed_ip, manager, host="127.0.0.1")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}/"
        return runner, manager, server, base

    servers = []

    def factory(**kw):
        made = make(**kw)
        servers.append(made[2])
        return made

    yield factory
    for server in servers:
        server.shutdown()
        server.server_close()


def _get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def _post(url, body=None):
    data = json.dumps(body).encode() if body is not None else b""
    req = urllib.request.Request(
        url, data=data, method="POST", headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"{}")


def _act(base, key, action, extra=None):
    """The key goes in the body: Ingress decodes %2F in paths."""
    return _post(f"{base}api/printers/{action}", {"key": key, **(extra or {})})


def test_other_ip_gets_403(setup):
    _, _, _, base = setup(allowed_ip="172.30.32.2")
    assert _get(base)[0] == 403
    assert _get(base + "api/printers")[0] == 403
    assert _post(base + "api/rescan")[0] == 403


def test_forwarded_header_does_not_help(setup):
    _, _, _, base = setup(allowed_ip="172.30.32.2")
    headers = {"X-Forwarded-For": "172.30.32.2", "X-Real-IP": "172.30.32.2"}
    assert _get(base + "api/printers", headers)[0] == 403


def test_index_is_served(setup):
    _, _, _, base = setup()
    status, body = _get(base)
    assert status == 200 and b"<title>Printers</title>" in body
    assert _get(base + "app.js")[0] == 200
    assert _get(base + "../state.json")[0] == 404


def test_printers_json_shape(setup):
    _, _, _, base = setup()
    status, body = _get(base + "api/printers")
    data = json.loads(body)
    assert status == 200
    assert data["scheduler_running"] is True and data["port_busy"] is False
    samsung = next(p for p in data["printers"] if p["key"] == SAMSUNG)
    assert samsung == {
        "key": SAMSUNG,
        "name": "Samsung SCX-4623F Series",
        "queue": "Samsung_SCX-4623F_Series",
        "connection": "usb",
        "driver": "drv:///splix-samsung.drv/scx4623f.ppd",
        "chosen_by": "auto",
        "status": "ready",
        "error": None,
    }


def test_manual_queue_listed_and_left_alone(setup):
    runner, _, _, base = setup(runner=_runner("DeskJet_Test\n"))
    data = json.loads(_get(base + "api/printers")[1])
    manual = next(p for p in data["printers"] if p["key"] == "queue:DeskJet_Test")
    assert manual["connection"] == "other" and manual["chosen_by"] == "manual"
    assert manual["status"] == "ready"
    assert not any("DeskJet_Test" in c for c in runner.lpadmin_calls())
    status, _ = _act(base, "queue:DeskJet_Test", "driver", {"driver": "x"})
    assert status == 400


def test_network_printers_are_not_listed(setup):
    """`lpstat -e` also lists printers CUPS merely sees on the network (and our
    own shared queues, announced back). Only real queues belong on the page."""
    runner = _runner("DeskJet_Test\nHP_DeskJet_4670_series_6DA656\n")
    _, _, _, base = setup(runner=runner)
    keys = [p["key"] for p in json.loads(_get(base + "api/printers")[1])["printers"]]
    assert "queue:DeskJet_Test" in keys
    assert "queue:HP_DeskJet_4670_series_6DA656" not in keys


def test_change_driver_calls_set_driver(setup, tmp_path):
    runner, _, _, base = setup()
    status, _ = _act(base, SAMSUNG, "driver", {"driver": "drv:///other.ppd"})
    assert status == 200
    assert "drv:///other.ppd" in runner.lpadmin_calls()[-1]
    assert load_state(tmp_path / "state.json").queues[SAMSUNG].chosen_by == "user"


def test_bad_body_is_400(setup):
    _, _, _, base = setup()
    assert _act(base, SAMSUNG, "driver", {"nope": 1})[0] == 400
    assert _post(base + "api/printers/remove", {"nope": 1})[0] == 400


def test_key_with_slashes(setup, tmp_path):
    """Printers without a serial have URI keys ("uri:usb://..."). Ingress would
    turn an escaped key in the path back into slashes, so keys go in the body."""
    runner = _runner()
    runner.outputs["lpinfo -l --include-schemes usb -v"] = (
        FIXTURES / "lpinfo_lv_twins.txt"
    ).read_text()
    _, _, _, base = setup(runner=runner)
    key = "uri:usb://Brother/HL-1110%20series?interface=1"
    assert _act(base, key, "remove")[0] == 200
    data = json.loads(_get(base + "api/printers")[1])
    assert next(p for p in data["printers"] if p["key"] == key)["status"] == "ignored"


def test_failed_remove_keeps_the_queue(setup):
    """lpadmin -x failing must not drop the record, or the next scan would
    set the printer up again as Name_2."""
    runner, manager, _, base = setup()
    runner.fail["lpadmin -x"] = "lpadmin: Unable to connect to server"
    assert _act(base, SAMSUNG, "remove")[0] == 502
    manager.tick()
    manager.tick()
    data = json.loads(_get(base + "api/printers")[1])
    samsung = next(p for p in data["printers"] if p["key"] == SAMSUNG)
    assert samsung["queue"] == "Samsung_SCX-4623F_Series"
    assert samsung["status"] == "ready"
    assert not any("Samsung_SCX-4623F_Series_2" in c for c in runner.lpadmin_calls())


def _manager(tmp_path, runner, flag=None):
    return Manager(
        runner=runner,
        state_path=tmp_path / "state.json",
        paper_size="A4",
        port_busy_flag=flag or tmp_path / "port-631-busy",
    )


def test_usb_printer_waits_one_scan_for_ipp_usb(tmp_path):
    """ipp-usb announces a driverless printer a few seconds after the usb
    backend sees it; set up a usb:// queue only once a second scan agrees."""
    runner = _runner()
    manager = _manager(tmp_path, runner)
    manager.tick()
    assert runner.lpadmin_calls() == []
    manager.tick()
    assert any("Samsung_SCX-4623F_Series" in c for c in runner.lpadmin_calls())


def test_port_busy_skips_the_scan(tmp_path):
    """With another CUPS on port 631, never touch it."""
    flag = tmp_path / "port-631-busy"
    flag.touch()
    runner = _runner()
    _manager(tmp_path, runner, flag).tick()
    assert runner.calls == []


def test_scan_survives_unexpected_errors(tmp_path, monkeypatch):
    """A full or read-only SD card must not kill the scan thread."""

    def broken(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("home_print_cups.manager.save_state", broken)
    manager = _manager(tmp_path, _runner())
    manager.tick()
    manager.tick()


def test_unknown_key_404(setup):
    _, _, _, base = setup()
    assert _act(base, "usb:NOPE", "test-page")[0] == 404
    assert _act(base, SAMSUNG, "explode")[0] == 404


def test_cups_error_502(setup):
    runner, _, _, base = setup()
    runner.fail["lp -d"] = "lp: The printer or class does not exist."
    status, body = _act(base, SAMSUNG, "test-page")
    assert status == 502 and body == {
        "error": "lp: The printer or class does not exist."
    }


def test_test_page_prints_cups_testprint(setup):
    runner, _, _, base = setup()
    assert _act(base, SAMSUNG, "test-page")[0] == 200
    assert runner.calls[-1] == [
        "lp",
        "-d",
        "Samsung_SCX-4623F_Series",
        "/usr/share/cups/data/testprint",
    ]


def test_remove_and_set_up_again(setup):
    runner, _, _, base = setup()
    assert _act(base, SAMSUNG, "remove")[0] == 200
    data = json.loads(_get(base + "api/printers")[1])
    assert next(p for p in data["printers"] if p["key"] == SAMSUNG)["status"] == (
        "ignored"
    )
    assert _act(base, SAMSUNG, "setup-again")[0] == 200
    data = json.loads(_get(base + "api/printers")[1])
    assert next(p for p in data["printers"] if p["key"] == SAMSUNG)["status"] == (
        "ready"
    )


def test_drivers_search(setup):
    _, _, _, base = setup()
    data = json.loads(_get(base + "api/drivers?q=laserjet%201020")[1])
    assert data and all("LaserJet 1020" in d["make_model"] for d in data)


def test_scheduler_down_flag(setup):
    runner = _runner()
    runner.outputs["lpstat -r"] = "scheduler is not running\n"
    _, _, _, base = setup(runner=runner)
    assert json.loads(_get(base + "api/printers")[1])["scheduler_running"] is False


def test_port_busy_flag(setup, tmp_path):
    flag = tmp_path / "busy"
    flag.touch()
    _, _, _, base = setup(port_flag=flag)
    assert json.loads(_get(base + "api/printers")[1])["port_busy"] is True


def test_unplugged_printer_shows_not_connected(setup, tmp_path):
    save_state(
        tmp_path / "state.json",
        State(queues={"usb:GONE": QueueRecord("Old_Printer", "drv:///x", "auto")}),
    )
    runner = _runner("Samsung_SCX-4623F_Series\nHP_DeskJet_2700_series\nOld_Printer\n")
    _, _, _, base = setup(runner=runner)
    data = json.loads(_get(base + "api/printers")[1])
    gone = next(p for p in data["printers"] if p["key"] == "usb:GONE")
    assert gone["status"] == "not_connected" and gone["name"] == "Old_Printer"


def test_index_uses_relative_urls():
    for name in ("index.html", "app.js"):
        text = (STATIC / name).read_text()
        assert '"/api' not in text and "'/api" not in text and "`/api" not in text
