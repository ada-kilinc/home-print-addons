"""Driver choice for a USB printer, against the image's real lpinfo -m list."""

from conftest import FIXTURES
from home_print_cups.devices import UsbPrinter
from home_print_cups.drivers import Driver, parse_lpinfo_m, pick_driver, search_drivers

DRIVERS = parse_lpinfo_m((FIXTURES / "lpinfo_m.txt").read_text())


def _printer(make, model, cmd="", ipp_usb=False):
    return UsbPrinter(
        key=f"usb:{model}",
        uri=f"usb://{make}/{model}",
        make=make,
        model=model,
        serial=None,
        device_id=f"MFG:{make};MDL:{model};CMD:{cmd};"
        if cmd
        else f"MFG:{make};MDL:{model};",
        ipp_usb=ipp_usb,
    )


def test_parse_lpinfo_m_skips_comments_and_splits_name():
    assert Driver("everywhere", "IPP Everywhere") in DRIVERS
    assert all(not d.name.startswith("#") for d in DRIVERS)


def test_samsung_scx4623f_gets_splix():
    pick = pick_driver(_printer("Samsung", "SCX-4623F Series", "GDI"), DRIVERS)
    assert pick == Driver(
        "drv:///splix-samsung.drv/scx4623f.ppd", "Samsung SCX-4623f, 2.0.0"
    )


def test_hp_laserjet_1020_gets_foo2zjs():
    # hplip's driver for this model needs a closed-source plugin we don't ship.
    pick = pick_driver(_printer("HP", "LaserJet 1020"), DRIVERS)
    assert pick.name == "foo2zjs:0/ppd/foo2zjs/HP-LaserJet_1020.ppd"


def test_hewlett_packard_make_is_hp():
    pick = pick_driver(_printer("Hewlett-Packard", "HP LaserJet 1020"), DRIVERS)
    assert pick.name == "foo2zjs:0/ppd/foo2zjs/HP-LaserJet_1020.ppd"


def test_hp_deskjet_2700_gets_hpcups():
    pick = pick_driver(_printer("HP", "DeskJet 2700 series", "PCL3GUI,URF"), DRIVERS)
    assert pick.name == "drv:///hpcups.drv/hp-deskjet_2700_series.ppd"


def test_brother_hl1110_gets_brlaser():
    pick = pick_driver(_printer("Brother", "HL-1110 series", "PJL,HBP"), DRIVERS)
    assert pick.name == "drv:///brlaser.drv/br1110.ppd"


def test_unknown_pcl_printer_gets_generic_pcl():
    pick = pick_driver(_printer("Acme", "Laser 9", "PJL,PCL,PCL5E"), DRIVERS)
    assert pick.make_model.startswith("Generic PCL 5e Printer")


def test_unknown_pclxl_printer_gets_generic_pcl6():
    pick = pick_driver(_printer("Acme", "Laser 9", "PJL,PCLXL"), DRIVERS)
    assert pick.make_model.startswith("Generic PCL 6/PCL XL Printer")


def test_unknown_postscript_printer_gets_generic_postscript():
    pick = pick_driver(_printer("Acme", "Laser 9", "PJL,POSTSCRIPT"), DRIVERS)
    assert pick == Driver("drv:///sample.drv/generic.ppd", "Generic PostScript Printer")


def test_pcl3gui_is_not_generic_pcl():
    assert pick_driver(_printer("Acme", "Inkjet 1", "PCL3GUI"), DRIVERS) is None


def test_unknown_printer_without_cmd_gets_none():
    assert pick_driver(_printer("Acme", "Laser 9"), DRIVERS) is None


def test_model_match_is_whole_word():
    # SCX-4623fw is a different printer than SCX-4623F.
    pick = pick_driver(_printer("Samsung", "SCX-4623FW"), DRIVERS)
    assert pick.name == "drv:///splix-samsung.drv/scx4623fw.ppd"


def test_ipp_usb_gets_everywhere():
    pick = pick_driver(_printer("Canon", "G3010 series", ipp_usb=True), DRIVERS)
    assert pick == Driver("everywhere", "IPP Everywhere")


def test_search_is_case_insensitive_and_limited():
    found = search_drivers(DRIVERS, "laserjet 1020")
    assert found and all("LaserJet 1020" in d.make_model for d in found)
    assert len(search_drivers(DRIVERS, "generic", limit=3)) == 3
    assert search_drivers(DRIVERS, "") == DRIVERS[:50]


def test_model_number_match_when_names_differ():
    # The printer says "LaserJet Professional P1102"; foo2zjs calls it
    # "LaserJet Pro P1102". P1102w is a different model.
    pick = pick_driver(_printer("HP", "HP LaserJet Professional P1102"), DRIVERS)
    assert pick.name == "foo2zjs:0/ppd/foo2zjs/HP-LaserJet_Pro_P1102.ppd"


def test_full_name_match_beats_model_number_match():
    # "2700" alone would also match other HP lines; the full name wins.
    pick = pick_driver(_printer("HP", "DeskJet 2700 series"), DRIVERS)
    assert pick.name == "drv:///hpcups.drv/hp-deskjet_2700_series.ppd"


def test_model_number_alone_does_not_cross_series():
    # Same number, different product line: no driver rather than a wrong one.
    assert pick_driver(_printer("HP", "OfficeJet 2700"), DRIVERS) is None
