"""Pick a CUPS driver for a USB printer from ``lpinfo -m``."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .devices import UsbPrinter

EVERYWHERE = "everywhere"
# Lower is better when several drivers match the model.
FAMILY_ORDER = ("splix", "foo2zjs", "brlaser", "hpcups", "gutenprint")
MAKE_ALIASES = {"hewlett-packard": "hp"}
NEEDS_PLUGIN = "requires proprietary plugin"
GENERIC = {
    "postscript": "Generic PostScript Printer",
    "pcl6": "Generic PCL 6/PCL XL Printer",
    "pcl5": "Generic PCL 5e Printer",
}
PCL6_TOKENS = {"PCL6", "PCLXL"}
PCL5_TOKENS = {"PCL", "PCL5", "PCL5C", "PCL5E"}
POSTSCRIPT_TOKENS = {"POSTSCRIPT", "PS", "BR-SCRIPT3"}


@dataclass(frozen=True)
class Driver:
    name: str
    make_model: str


def parse_lpinfo_m(text: str) -> list[Driver]:
    drivers = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, _, make_model = line.partition(" ")
        drivers.append(Driver(name, make_model.strip()))
    return drivers


def _family(driver: Driver) -> int:
    text = f"{driver.name} {driver.make_model}".casefold()
    if "hplip" in driver.name:
        text += " hpcups"
    for rank, family in enumerate(FAMILY_ORDER):
        if family in text:
            return rank
    return len(FAMILY_ORDER)


def _best(drivers: list[Driver]) -> Driver | None:
    return min(
        drivers,
        key=lambda d: (_family(d), len(d.make_model), d.name),
        default=None,
    )


def _cmd_tokens(device_id: str) -> set[str]:
    for part in device_id.split(";"):
        name, _, value = part.partition(":")
        if name.strip().upper() in {"CMD", "COMMAND SET"}:
            return {t.strip().upper() for t in value.split(",") if t.strip()}
    return set()


def pick_driver(printer: UsbPrinter, drivers: list[Driver]) -> Driver | None:
    """The driver to set the printer up with, or None if nothing fits.

    IPP-over-USB printers are driverless. Others need a driver whose make and
    model name the printer (whole words, so SCX-4623F is not SCX-4623FW),
    best family first. Without one, a generic PostScript or PCL driver if the
    printer says it speaks that language.
    """
    if printer.ipp_usb:
        return next((d for d in drivers if d.name == EVERYWHERE), None)

    make = MAKE_ALIASES.get(printer.make.casefold(), printer.make.casefold())
    model = printer.model.casefold()
    model = model.removeprefix(make).strip()
    model = re.sub(r"\s+series$", "", model).strip()
    usable = [
        d
        for d in drivers
        if d.make_model.casefold().startswith(make) and NEEDS_PLUGIN not in d.make_model
    ]
    # First the whole model name, then the product line (first word) plus the
    # words with digits in them: drivers spell series names differently
    # ("LaserJet Pro P1102" for a printer that says "LaserJet Professional
    # P1102"). The product line keeps OfficeJet 2700 off DeskJet 2700's driver.
    words = model.split()
    numbers = [w for w in words if any(c.isdigit() for c in w)]
    loose = list(dict.fromkeys(words[:1] + numbers)) if numbers else []
    for words in ([model], loose):
        if not words or not all(words):
            continue
        patterns = [re.compile(rf"(?<![\w-]){re.escape(w)}(?![\w-])") for w in words]
        matches = [
            d
            for d in usable
            if all(p.search(d.make_model.casefold()) for p in patterns)
        ]
        if matches:
            return _best(matches)

    tokens = _cmd_tokens(printer.device_id)
    if tokens & POSTSCRIPT_TOKENS:
        wanted = GENERIC["postscript"]
    elif tokens & PCL6_TOKENS:
        wanted = GENERIC["pcl6"]
    elif tokens & PCL5_TOKENS:
        wanted = GENERIC["pcl5"]
    else:
        return None
    return _best([d for d in drivers if d.make_model.startswith(wanted)])


def search_drivers(drivers: list[Driver], query: str, limit: int = 50) -> list[Driver]:
    """Drivers whose name or make and model contain every word of the query."""
    words = query.casefold().split()
    found = [
        d
        for d in drivers
        if all(w in f"{d.name} {d.make_model}".casefold() for w in words)
    ]
    return found[:limit]
