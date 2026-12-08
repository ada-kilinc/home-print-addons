"""The Printers page, served to Home Assistant's Ingress proxy only."""

from __future__ import annotations

import json
import logging
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from .cups import CupsError
from .manager import BadRequest, Manager, NotFound

_LOGGER = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
ACTIONS = {
    "driver": "set_driver",
    "test-page": "test_page",
    "remove": "remove",
    "setup-again": "setup_again",
}


def make_server(
    port: int, allowed_ip: str, manager: Manager, host: str = "0.0.0.0"
) -> ThreadingHTTPServer:
    """Only requests whose socket comes from ``allowed_ip`` are served.

    Home Assistant logs the user in before Ingress forwards anything, so
    there is no login here; headers like X-Forwarded-For are never trusted.
    """

    class Handler(BaseHTTPRequestHandler):
        server_version = "HomePrintCUPS"

        def log_message(self, format: str, *args: object) -> None:
            _LOGGER.debug("%s " + format, self.client_address[0], *args)

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data: object) -> None:
            self._send(status, json.dumps(data).encode(), "application/json")

        def _allowed(self) -> bool:
            if self.client_address[0] == allowed_ip:
                return True
            self._json(HTTPStatus.FORBIDDEN, {"error": "Forbidden"})
            return False

        def do_GET(self) -> None:
            if not self._allowed():
                return
            url = urlsplit(self.path)
            if url.path in FILES:
                name, content_type = FILES[url.path]
                self._send(HTTPStatus.OK, (STATIC / name).read_bytes(), content_type)
            elif url.path == "/api/printers":
                self._json(HTTPStatus.OK, manager.overview())
            elif url.path == "/api/drivers":
                query = parse_qs(url.query).get("q", [""])[0]
                try:
                    found = manager.drivers(query)
                except CupsError as err:
                    self._json(HTTPStatus.BAD_GATEWAY, {"error": str(err)})
                    return
                self._json(
                    HTTPStatus.OK,
                    [{"name": d.name, "make_model": d.make_model} for d in found],
                )
            else:
                self._json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:
            if not self._allowed():
                return
            parts = urlsplit(self.path).path.split("/")
            try:
                if parts == ["", "api", "rescan"]:
                    manager.rescan()
                elif len(parts) == 5 and parts[:3] == ["", "api", "printers"]:
                    key, action = unquote(parts[3]), parts[4]
                    if action not in ACTIONS:
                        raise NotFound(action)
                    if action == "driver":
                        driver = self._body().get("driver")
                        if not isinstance(driver, str) or not driver:
                            raise BadRequest('Send {"driver": "<name>"}.')
                        manager.set_driver(key, driver)
                    else:
                        getattr(manager, ACTIONS[action])(key)
                else:
                    raise NotFound(self.path)
            except NotFound:
                self._json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            except BadRequest as err:
                self._json(HTTPStatus.BAD_REQUEST, {"error": str(err)})
            except CupsError as err:
                self._json(HTTPStatus.BAD_GATEWAY, {"error": str(err)})
            else:
                self._json(HTTPStatus.OK, {})

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
            except ValueError as err:
                raise BadRequest("Body is not JSON.") from err
            if not isinstance(data, dict):
                raise BadRequest("Body is not a JSON object.")
            return data

    return ThreadingHTTPServer((host, port), Handler)
