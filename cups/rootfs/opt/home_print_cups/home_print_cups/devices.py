"""Find USB printers: CUPS's usb backend and ipp-usb's loopback DNS-SD."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

LOOPBACK = {"127.0.0.1", "::1"}
MAX_QUEUE_NAME = 127


@dataclass(frozen=True)
class UsbPrinter:
    """A printer plugged into this box. ``key`` stays the same across restarts."""

    key: str
    uri: str
    make: str
    model: str
    serial: str | None
    device_id: str
    ipp_usb: bool


def _device_id_fields(device_id: str) -> dict[str, str]:
    fields = {}
    for part in device_id.split(";"):
        name, sep, value = part.partition(":")
        if sep:
            fields[name.strip().upper()] = value.strip()
    return fields


def _key(serial: str | None, uri: str) -> str:
    return f"usb:{serial}" if serial else f"uri:{uri}"


def parse_lpinfo_lv(text: str) -> list[UsbPrinter]:
    """Parse ``lpinfo -l -v``; only ``usb://`` devices are kept."""
    devices: list[dict[str, str]] = []
    for line in text.splitlines():
        if line.startswith("Device: uri = "):
            devices.append({"uri": line.removeprefix("Device: uri = ").strip()})
        elif devices and " = " in line:
            name, _, value = line.strip().partition(" = ")
            devices[-1][name] = value.strip()

    printers = []
    for dev in devices:
        uri = dev["uri"]
        if not uri.startswith("usb://"):
            continue
        fields = _device_id_fields(dev.get("device-id", ""))
        make_model = dev.get("make-and-model", "")
        make = (
            fields.get("MFG") or fields.get("MANUFACTURER") or make_model.split(" ")[0]
        )
        model = (
            fields.get("MDL")
            or fields.get("MODEL")
            or make_model.removeprefix(make).strip()
        )
        serial = parse_qs(urlsplit(uri).query).get("serial", [None])[0]
        printers.append(
            UsbPrinter(
                key=_key(serial, uri),
                uri=uri,
                make=make,
                model=model,
                serial=serial,
                device_id=dev.get("device-id", ""),
                ipp_usb=False,
            )
        )
    return printers


def _unescape(value: str) -> str:
    """avahi-browse -p escapes bytes as \\DDD (decimal)."""
    return re.sub(r"\\(\d{3})", lambda m: chr(int(m.group(1))), value)


def parse_ipp_usb(avahi_text: str) -> list[UsbPrinter]:
    """Parse ``avahi-browse -rpt _ipp._tcp``: ipp-usb printers on loopback.

    CUPS announces its own queues on loopback too (``rp=printers/...``); those
    are skipped. IPv4 and IPv6 records of one printer give one entry.
    """
    printers: dict[str, UsbPrinter] = {}
    for line in avahi_text.splitlines():
        if not line.startswith("="):
            continue
        parts = line.split(";", 9)
        if len(parts) < 10 or parts[7] not in LOOPBACK:
            continue
        txt = {
            k: v
            for k, _, v in (
                item.partition("=")
                for item in re.findall(r'"((?:[^"\\]|\\.)*)"', parts[9])
            )
        }
        rp = txt.get("rp", "").strip("/")
        if rp.startswith("printers/") or rp.startswith("classes/"):
            continue
        uri = f"ipp://localhost:{parts[8]}/{rp}"
        serial = txt.get("usb_SER") or None
        make = txt.get("usb_MFG") or _unescape(parts[3]).split(" ")[0]
        model = txt.get("usb_MDL") or txt.get("ty", "").removeprefix(make).strip()
        printer = UsbPrinter(
            key=_key(serial, uri),
            uri=uri,
            make=make,
            model=model,
            serial=serial,
            device_id="",
            ipp_usb=True,
        )
        printers.setdefault(printer.key, printer)
    return list(printers.values())


def _same_model(a: UsbPrinter, b: UsbPrinter) -> bool:
    return (a.make.casefold(), a.model.casefold()) == (
        b.make.casefold(),
        b.model.casefold(),
    )


def merge_printers(
    usb: list[UsbPrinter], ipp_usb: list[UsbPrinter]
) -> list[UsbPrinter]:
    """A printer that ipp-usb serves also shows up in CUPS's usb backend.

    Keep only the ipp-usb entry: match on serial number, or on make and model
    when ipp-usb gives no serial.
    """
    kept = [
        p
        for p in usb
        if not any(
            (p.serial and p.serial == i.serial) or (not i.serial and _same_model(p, i))
            for i in ipp_usb
        )
    ]
    return kept + ipp_usb


def queue_name(make: str, model: str, taken: set[str]) -> str:
    """A CUPS queue name: letters, digits, ``_`` and ``-``; unique in ``taken``."""
    label = model if model.casefold().startswith(make.casefold()) else f"{make} {model}"
    # NFKD splits "É" into "E" plus an accent, which the next filter drops.
    base = re.sub(r"\s+", "_", unicodedata.normalize("NFKD", label).strip())
    base = re.sub(r"[^A-Za-z0-9_-]", "", base)
    base = re.sub(r"_+", "_", base).strip("_") or "Printer"
    name = base[:MAX_QUEUE_NAME]
    taken = {t.casefold() for t in taken}  # CUPS ignores case in queue names
    n = 2
    while name.casefold() in taken:
        suffix = f"_{n}"
        name = base[: MAX_QUEUE_NAME - len(suffix)] + suffix
        n += 1
    return name
