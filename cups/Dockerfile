ARG BUILD_FROM
FROM $BUILD_FROM

# ponytail: one apt layer; the weekly check (cups-weekly.yml) says when to rebuild.
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        cups cups-filters cups-ipp-utils \
        hplip printer-driver-gutenprint printer-driver-splix \
        printer-driver-foo2zjs printer-driver-brlaser \
        ipp-usb avahi-daemon avahi-utils dbus python3 \
    && rm -rf /var/lib/apt/lists/*

COPY rootfs /

# CUPS state lives in /data/cups (see init-data); the image copy is the seed.
RUN mv /etc/cups /etc/cups.image && ln -s /data/cups /etc/cups
