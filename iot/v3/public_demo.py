"""Public read-only demonstration of the existing HealthCar 3.0 cockpit.
The original authenticated telemetry server stays bound to loopback.
No private gateway, operator settings, MQTT review, or archive directories.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from types import SimpleNamespace
from urllib.parse import urlsplit
from urllib.request import urlopen
import os
import secrets
import tempfile

from iot.vehicle_pilot import serve
from iot.v3.assets import FILES
from iot.v3.simulation import feed

PUBLIC = frozenset(p for p in FILES if not p.startswith("/v3/review/")) | {
    "/api/state", "/api/notifications", "/api/research"
}


def main():
    port = int(os.environ.get("PORT", "10000"))
    internal = 8513 if port != 8513 else 8514
    os.environ.pop("HEALTHCAR_OPERATOR_TOKEN", None)
    os.environ.pop("HEALTHCAR_DEFENSE_REVIEW_TOKEN", None)
    token = secrets.token_urlsafe(32)
    stop, ready = Event(), Event()
    with tempfile.TemporaryDirectory(prefix="healthcar-public-") as work:
        worker = Thread(target=feed, args=(internal, token, stop), daemon=True)

        def on_ready():
            worker.start()
            ready.set()

        args = SimpleNamespace(
            db=Path(work) / "simulation.sqlite3",
            port=internal, token=token, gateway_only=False,
            profiles=Path(__file__).with_name("simulation_profiles.json"),
            research_dir=None, open_browser=False, on_ready=on_ready,
        )
        Thread(target=serve, args=(args,), daemon=True).start()
        if not ready.wait(20):
            raise RuntimeError("Internal cockpit failed to start")

        class PublicHandler(BaseHTTPRequestHandler):
            def reply(self, status, body, kind="text/plain; charset=utf-8"):
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                path = urlsplit(self.path).path
                if path in ("/", "/v3", "/v3/drive"):
                    self.send_response(302)
                    self.send_header("Location", "/v3/drive/" if path == "/v3/drive" else "/v3/")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if path == "/healthz":
                    self.reply(200, b"ok")
                    return
                if path not in PUBLIC:
                    self.reply(404, b"Not found")
                    return
                try:
                    with urlopen(f"http://127.0.0.1:{internal}" + path, timeout=8) as response:
                        body = response.read(12_000_001)
                        if len(body) > 12_000_000:
                            raise ValueError("Response too large")
                        kind = response.headers.get("Content-Type", "application/octet-stream")
                except (OSError, ValueError):
                    self.reply(503, b"Cockpit temporarily unavailable")
                    return
                self.reply(200, body, kind)

            def do_POST(self):
                self.reply(405, b"Public demonstration is read-only")

        try:
            with ThreadingHTTPServer(("0.0.0.0", port), PublicHandler) as server:
                print(f"Public HealthCar cockpit ready on port {port}", flush=True)
                server.serve_forever()
        finally:
            stop.set()


if __name__ == "__main__":
    main()
