# Home Print add-ons

Home Assistant add-ons for the Home Print integration (github.com/ada-kilinc/home-print). One add-on so far: `cups/`, Home Print CUPS, which shares USB printers through CUPS.

## Working here

- **Checks before saying something is done:** `ruff check .`, `ruff format --check .`, `pytest -q` (plain `pytest`, as CI runs it: `python -m pytest` also puts the working directory on `sys.path` and hides import errors). For image changes, build it and run `cups/tests/smoke.sh <image>`. For UI changes, `python scripts/screenshot.py` and look at it.
- **The Python** (Printers page, USB auto-setup) is under `cups/rootfs/opt/home_print_cups/`; s6 services under `cups/rootfs/etc/s6-overlay/`. Tests fake the CUPS command line (`cups/tests/fakes.py`).
- **The end-to-end test** needs the running image and a home-print checkout (`HOME_PRINT_PATH`). On a Mac, macOS's own CUPS owns port 631 and Docker Desktop forwards ports from an address cupsd doesn't count as local, so the real check is CI's.

## Releases and GitHub

- Everything on GitHub is in English: README, release notes, issues, PRs, commit messages.
- Release: bump `version` in `cups/config.yaml`, `cups/CHANGELOG.md`, refresh `cups/packages.lock` from the amd64 image, then tag `cups-vX.Y.Z`.
- Issue-closing references (`Closes #n`) go in commit messages only, never in release notes.
- Commit author: Ada Kılınç <adakilinc23@gmail.com>. Never add a `Claude-Session:` line to commits or PRs.

## Lessons

1. **bashio turns on errexit.** In a `with-contenv bashio` script, a command that is allowed to fail needs `|| rc=$?` or `|| true`, or the service dies and s6 restarts it forever.
2. **Read options from `/data/options.json` with jq**, not `bashio::config`: the latter calls the Supervisor API, so the image wouldn't run in CI.
3. **Host networking means one CUPS per machine.** cupsd's run script checks port 631 first and tells the user (log and Printers page) instead of fighting another CUPS add-on.
4. **binNMU versions (`+b1`) differ per architecture.** `cups/packages.lock` comes from the amd64 image, because that's what the weekly check builds.
5. **Add-ons get one icon and one logo, no dark variants.** The Supervisor reads only `icon.png` and `logo.png`, so they must read on light and dark backgrounds: no near-black outlines or text.
