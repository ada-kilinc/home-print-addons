"""USB printer discovery: lpinfo -l -v and ipp-usb's loopback DNS-SD."""

from conftest import FIXTURES
from home_print_cups.devices import (
    UsbPrinter,
    merge_printers,
    parse_ipp_usb,
    parse_lpinfo_lv,
    queue_name,
)


def _usb():
    return parse_lpinfo_lv((FIXTURES / "lpinfo_lv_usb.txt").read_text())


def _ipp_usb():
    return parse_ipp_usb((FIXTURES / "avahi_browse_ippusb.txt").read_text())


def test_parse_samsung_with_serial():
    samsung = _usb()[0]
    assert samsung.key == "usb:Z5ZDBJBZ00123"
    assert samsung.make == "Samsung"
    assert samsung.model == "SCX-4623F Series"
    assert samsung.serial == "Z5ZDBJBZ00123"
    assert samsung.uri.startswith("usb://Samsung/SCX-4623F%20Series?serial=")
    assert "CMD:GDI" in samsung.device_id
    assert samsung.ipp_usb is False


def test_only_usb_devices_are_returned():
    assert [p.make for p in _usb()] == ["Samsung", "HP"]


def test_long_device_id_keys_are_read():
    hp = _usb()[1]
    assert (hp.make, hp.model, hp.serial) == ("HP", "DeskJet 2700 series", "CN12A3B4C5")


def test_two_identical_without_serial_have_distinct_keys():
    twins = parse_lpinfo_lv((FIXTURES / "lpinfo_lv_twins.txt").read_text())
    assert [p.serial for p in twins] == [None, None]
    assert twins[0].key != twins[1].key
    assert all(p.key.startswith("uri:usb://Brother/") for p in twins)


def test_parse_ipp_usb_keeps_loopback_ipp_usb_only():
    found = _ipp_usb()
    assert [(p.make, p.model) for p in found] == [
        ("HP", "DeskJet 2700 series"),
        ("Canon", "G3010 series"),
    ]
    hp = found[0]
    assert hp.ipp_usb is True
    assert hp.uri == "ipp://localhost:60000/ipp/print"
    assert hp.key == "usb:CN12A3B4C5"
    assert found[1].key == "uri:ipp://localhost:60001/ipp/print"


def test_ipp_usb_hides_matching_usb_entry():
    merged = merge_printers(_usb(), _ipp_usb())
    hp = [p for p in merged if p.make == "HP"]
    assert len(hp) == 1 and hp[0].ipp_usb is True
    assert any(p.make == "Samsung" and not p.ipp_usb for p in merged)


def test_ipp_usb_without_serial_matches_by_model():
    usb = [
        UsbPrinter(
            key="uri:usb://Canon/G3010%20series",
            uri="usb://Canon/G3010%20series",
            make="Canon",
            model="G3010 Series",
            serial=None,
            device_id="MFG:Canon;MDL:G3010 Series;",
            ipp_usb=False,
        )
    ]
    merged = merge_printers(usb, _ipp_usb())
    canon = [p for p in merged if p.make == "Canon"]
    assert len(canon) == 1 and canon[0].ipp_usb is True


def test_queue_name_sanitizes():
    assert queue_name("Brother", "HL-1110 series", set()) == "Brother_HL-1110_series"
    assert queue_name("Kyocera", "ÉCOSYS P2135d", set()) == "Kyocera_ECOSYS_P2135d"
    assert queue_name("A", "B", {"A_B"}) == "A_B_2"
    assert queue_name("A", "B", {"A_B", "A_B_2"}) == "A_B_3"
    assert len(queue_name("Make", "x" * 200, set())) <= 127
    assert (
        len(queue_name("Make", "x" * 200, {queue_name("Make", "x" * 200, set())}))
        <= 127
    )


def test_queue_name_does_not_repeat_the_make():
    assert queue_name("HP", "HP LaserJet 1020", set()) == "HP_LaserJet_1020"


def test_queue_name_never_empty():
    assert queue_name("", "日本", set()) == "Printer"


def test_queue_name_taken_ignores_case():
    # CUPS queue names are case-insensitive.
    assert queue_name("HP", "LaserJet", {"hp_laserjet"}) == "HP_LaserJet_2"
