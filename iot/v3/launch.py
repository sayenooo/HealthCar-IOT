"""Launch the HealthCar cockpit with a synthetic bench or a gateway-only pilot."""
import argparse
from functools import partial
import os
from pathlib import Path
import secrets
import tempfile
from threading import Event, Thread
import webbrowser

from iot.v3.simulation import feed
from iot.vehicle_pilot import serve


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("simulation", "gateway"), default="simulation")
    parser.add_argument("--port", type=int, default=8513)
    parser.add_argument("--db", type=Path, help="Isolated gateway SQLite path")
    parser.add_argument("--profiles", type=Path, help="Reviewed gateway advisory profile")
    parser.add_argument("--research-dir", type=Path, help="Dedicated original-model output to read")
    parser.add_argument("--enable-settings", action="store_true", help="Allow gateway operator settings")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535")
    args.gateway_only = args.mode == "gateway"
    args.open_browser = False
    stop = Event()
    worker = None
    bench_dir = None
    if args.gateway_only:
        args.db = (args.db or Path.home() / ".healthcar" / "vehicle.sqlite3").expanduser().resolve()
        args.db.parent.mkdir(parents=True, exist_ok=True)
        args.token = os.environ.get("HEALTHCAR_PILOT_TOKEN") or secrets.token_urlsafe(32)
        if args.enable_settings and not os.environ.get("HEALTHCAR_OPERATOR_TOKEN"):
            parser.error("Set a private HEALTHCAR_OPERATOR_TOKEN before enabling gateway settings")
        if not args.enable_settings:
            os.environ.pop("HEALTHCAR_OPERATOR_TOKEN", None)
    else:
        if args.db or args.profiles or args.enable_settings:
            parser.error("--db, --profiles and --enable-settings are gateway options")
        bench_dir = tempfile.TemporaryDirectory(prefix="healthcar-v3-", ignore_cleanup_errors=True)
        args.db = Path(bench_dir.name) / "simulation.sqlite3"
        args.profiles = Path(__file__).with_name("simulation_profiles.json")
        args.token = secrets.token_urlsafe(32)
        operator = secrets.token_urlsafe(32)
        os.environ["HEALTHCAR_OPERATOR_TOKEN"] = operator
        worker = Thread(target=partial(feed, args.port, args.token, stop), daemon=True)

    def ready():
        if worker:
            worker.start()
        url = f"http://127.0.0.1:{args.port}/v3/"
        print(f"HealthCar 3.0 · {args.mode.capitalize()} · {url}", flush=True)
        if worker:
            print(f"Local simulation operator token for Vehicle settings: {operator}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)

    args.on_ready = ready
    try:
        serve(args)
    finally:
        stop.set()
        if worker and worker.ident is not None:
            worker.join()
        if bench_dir:
            bench_dir.cleanup()


if __name__ == "__main__":
    main()
