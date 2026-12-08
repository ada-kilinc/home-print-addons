#!/bin/sh
# Start the add-on image like the Supervisor would (host network, /data with
# options.json) and check CUPS, the virtual printer, its mDNS announcement and
# that queues survive a restart. Usage: cups/tests/smoke.sh <image>
set -eu
image="$1"
data=$(mktemp -d)
name="hpc-smoke-$$"
cleanup() { docker rm -f "$name" >/dev/null 2>&1 || true; }
trap cleanup EXIT
printf '{"paper_size":"A4","virtual_printer":true}\n' > "$data/options.json"

start() {
  docker run -d --name "$name" --network host -v "$data:/data" "$image" >/dev/null
}
wait_queue() {
  for _ in $(seq 60); do
    docker exec "$name" lpstat -p Home_Print_Virtual >/dev/null 2>&1 && return 0
    sleep 1
  done
  echo "FAIL: queue Home_Print_Virtual did not appear"; docker logs "$name" | tail -30; exit 1
}

start
wait_queue
echo "ok: queue"

# The Printers page answers, but only to the Ingress proxy (172.30.32.2).
for _ in $(seq 30); do
  code=$(docker exec "$name" curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8632/ || true)
  [ "$code" = 403 ] && break
  sleep 1
done
[ "$code" = 403 ] || { echo "FAIL: Printers page gave $code to 127.0.0.1, want 403"; docker logs "$name" | tail -30; exit 1; }
echo "ok: page refuses other clients"

if [ "${SKIP_MDNS:-0}" = 1 ]; then
  echo "SKIPPED: mDNS check (SKIP_MDNS=1)"
else
  found=0
  for _ in $(seq 20); do
    if docker exec "$name" avahi-browse -rpt _ipp._tcp 2>/dev/null | grep -q 'rp=printers/Home_Print_Virtual'; then
      found=1; break
    fi
    sleep 1
  done
  [ "$found" = 1 ] || { echo "FAIL: no _ipp._tcp record with rp=printers/Home_Print_Virtual"; exit 1; }
  echo "ok: mDNS"
fi

docker restart "$name" >/dev/null
wait_queue
docker exec "$name" test -f /data/cups/printers.conf || { echo "FAIL: printers.conf not in /data"; exit 1; }
echo "ok: survives restart"
