# Changelog

## 0.1.1

- New queues keep accented letters as plain ones ("ÉCOSYS" becomes "ECOSYS") instead of dropping them.
- A new queue can't get a name that differs from an existing one only in case.
- The add-on's state file is written to disk safely, so a power cut can't leave it empty.
- The icon and logo are readable in dark mode.

## 0.1.0

First release, experimental.

- Runs CUPS with drivers from HPLIP, Gutenprint, SpliX, foo2zjs and brlaser, and ipp-usb for driverless USB printers.
- Sets up a shared queue for every USB printer it finds, and announces the queues on your network.
- A Printers page in the sidebar: test page, change driver, remove and set up again.
- Optional virtual printer for testing without paper.
