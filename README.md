# Home Print add-ons

[![CI](https://github.com/ada-kilinc/home-print-addons/actions/workflows/ci.yml/badge.svg)](https://github.com/ada-kilinc/home-print-addons/actions/workflows/ci.yml)
[![CUPS add-on](https://github.com/ada-kilinc/home-print-addons/actions/workflows/cups.yml/badge.svg)](https://github.com/ada-kilinc/home-print-addons/actions/workflows/cups.yml)

Home Assistant add-ons for [Home Print](https://github.com/ada-kilinc/home-print), the integration that prints and scans from a dashboard. Home Print works without them; you only need an add-on for the case it covers.

## Home Print CUPS (experimental)

Shares a printer plugged into your Home Assistant machine with USB. It runs CUPS, sets up a queue for each USB printer with a matching driver, and announces the queues on your network. Home Print then finds them like any network printer, and so do phones and computers. Needs Home Assistant OS or Supervised; amd64 and aarch64 (Raspberry Pi 4 and newer).

[![Add this repository to Home Assistant.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fada-kilinc%2Fhome-print-addons)

1. Add this repository to the add-on store (button above), install **Home Print CUPS** and start it. Turn on **Show in sidebar** to get its **Printers** page there.
2. Plug the printer in. Within a minute it shows up on the **Printers** page.
3. Add the discovered printer in **Settings → Devices & services**.

![The add-on's Printers page with two USB printers](docs/images/cups-page.png)

**What has been tested:** printing from Home Print through the add-on's CUPS to a virtual printer in CI on every change, and on a Raspberry Pi 4, where a job from Home Print reached a network printer's queue (held, so no paper). **What hasn't:** real USB printers and most of the drivers. If you try it, please [report your printer](https://github.com/ada-kilinc/home-print-addons/issues/new?template=usb-printer.yml), whether it worked or not. See the [add-on's documentation](cups/DOCS.md) for details.

## Contributing

Issues and pull requests are welcome, from typo fixes to "this didn't work with my printer" reports.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements_dev.txt
.venv/bin/pytest -q                                   # unit tests
docker build --build-arg BUILD_FROM=ghcr.io/home-assistant/amd64-base-debian:trixie -t hpc cups
sh cups/tests/smoke.sh hpc                            # start it like the Supervisor would
python scripts/screenshot.py                          # redraw docs/images (needs playwright)
```

The add-on's Python lives under `cups/rootfs/opt/home_print_cups/`. The end-to-end test (`cups/tests/e2e`) prints with Home Print's own client; CI checks out [home-print](https://github.com/ada-kilinc/home-print) for it.

**Releases:** bump `version` in `cups/config.yaml`, add a `cups/CHANGELOG.md` entry, refresh `cups/packages.lock` from the amd64 image, push, then push a `cups-v<version>` tag. CI builds and pushes both images to GHCR. The Supervisor reads the version from `config.yaml`.

## License

MIT
