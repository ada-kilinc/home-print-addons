# Home Print CUPS

Share a USB printer plugged into your Home Assistant machine. The add-on
runs CUPS, sets up a queue for every USB printer it finds and announces the
queues on your network. Home Print then finds them like any network
printer, and phones and computers on your network can print to them too.

**This add-on is experimental.** It has been tested with a virtual printer,
not yet with real USB printers or most of the drivers. If you try it, please
[tell us how it went](https://github.com/ada-kilinc/home-print-addons/issues/new?template=usb-printer.yml),
whether it worked or not.

## Setup

1. Plug the printer into the Home Assistant machine with USB and turn it on.
2. Install and start this add-on. To get **Printers** in the sidebar, turn
   on **Show in sidebar** on the add-on's Info tab (admins only see it).
3. Open **Printers** (or **Open web UI**). Within a minute the printer shows
   up with a queue and a driver.
4. Go to **Settings → Devices & services**. Home Print shows the queue as a
   discovered printer at your Home Assistant's address. Add it.

## The Printers page

Only admins see it. For each printer it shows the connection, the queue,
the driver and the status.

- **Print test page** prints CUPS's test page.
- **Change driver** / **Choose driver** lets you pick another driver. Search
  for your model. Once you choose, the add-on never changes that driver.
- **Remove** deletes the queue. A printer that is still plugged in is left
  alone from then on, until you press **Set up again**.
- **Try again** retries a setup that failed.
- **Rescan** looks for USB printers now instead of waiting.

How the add-on picks a driver: printers that support IPP over USB
(most printers made since about 2015) need none and are set up driverless.
For others it looks for a matching driver from SpliX, foo2zjs, brlaser,
HPLIP and Gutenprint, in that order, then for a generic PostScript or PCL
driver. If nothing matches, the printer shows **No driver found** and you
can choose one yourself. Drivers that need HP's closed-source plugin are
not offered.

Queues you add yourself with CUPS's command-line tools show as
**Added by hand**. The add-on lists them and leaves them alone.

## Options

- **`paper_size`** (`A4` or `Letter`): the default paper size for new queues.
  Queues that already exist keep theirs.
- **`virtual_printer`**: adds **Home Print Virtual**, a printer that saves
  jobs instead of printing them. Useful to try Home Print without paper.

## Good to know

- **Anyone on your network can print to the shared queues**, without a
  password, like with most network printers. Changing queues is only
  possible from the Printers page.
- **Port 631.** The add-on uses the host network, so only one CUPS can run
  on the machine. If another CUPS add-on is running, this one doesn't start
  CUPS: the log and the Printers page say "Port 631 is already in use".
  Stop the other add-on and restart this one.
- **Two identical printers without serial numbers** look the same to CUPS,
  so only one of them can be shared. Most printers report a serial number.
- **Ink levels** may not show up in Home Print until the queue has printed
  something: CUPS reads them from the printer while it sends a job.
- Queues and settings are kept in the add-on's data, so they survive
  updates and are included in backups.
- Home Assistant's built-in IPP integration may also discover the queues.
  You don't need it for Home Print; ignore that discovery if you like.

## Reporting a problem

Use the [USB printer report](https://github.com/ada-kilinc/home-print-addons/issues/new?template=usb-printer.yml).
It asks for the printer model, the driver shown on the Printers page and
the add-on's log (**Log** tab).
