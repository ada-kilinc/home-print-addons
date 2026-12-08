#!/bin/sh
# Check that every driver family the add-on promises is in the image.
# Usage: cups/tests/check_drivers.sh <image>
set -eu
image="$1"
list=$(docker run --rm --entrypoint /bin/sh "$image" -c \
  'mkdir -p /data && cp -a /etc/cups.image /data/cups && cupsd && for i in 1 2 3 4 5 6 7 8 9 10; do lpstat -r >/dev/null 2>&1 && break; sleep 1; done; lpinfo -m')
missing=0
for family in splix foo2zjs brlaser 'hpcups|hplip' gutenprint everywhere; do
  if ! printf '%s\n' "$list" | grep -Eqi "$family"; then
    echo "missing driver family: $family"
    missing=1
  fi
done
[ "$missing" -eq 0 ] && echo "all driver families present ($(printf '%s\n' "$list" | wc -l | tr -d ' ') drivers)"
exit "$missing"
