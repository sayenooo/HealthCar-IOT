"""Run the real bounded MQTT course pipeline beside the HealthCar cockpit.

Requires the original authorized Motor archive, prepared research Python
environment and a running local broker. The cockpit's vehicle telemetry is
still synthetic; the historical evidence is displayed separately.
"""
import argparse
import json
import os
import secrets
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import urlopen
import uuid
import webbrowser

from iot.course_acceptance import run

ROOT = Path(__file__).resolve().parents[1]


def ledger(root, status, **extra):
    path = root / "paderborn.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(dict(source="paderborn", kind="course_mqtt",
                                    status=status, **extra)), encoding="utf-8")
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--output", type=Path, default=Path.home() / ".healthcar" / "course-demos")
    parser.add_argument("--port", type=int, default=8514)
    parser.add_argument("--broker-port", type=int, default=1883)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--manual", action="store_true", help="Enable local human review of simulated requests")
    args = parser.parse_args()
    if not (1 <= args.port <= 65535 and 1 <= args.broker_port <= 65535):
        parser.error("Invalid port")
    registry = json.loads((ROOT / "components/research_packages.json").read_text(encoding="utf-8"))
    archive = args.packages.resolve() / registry["packages"]["motor"]["file"]
    if not archive.is_file():
        parser.error("Original authorized Motor archive not found: " + str(archive))
    work = args.output.resolve() / ("course-" + uuid.uuid4().hex)
    work.mkdir(parents=True, exist_ok=False)
    ledger(work, "waiting for MQTT run")
    url = f"http://127.0.0.1:{args.port}/v3/#research"
    print("Evidence directory:", work, flush=True)
    env = dict(os.environ)
    env.pop("HEALTHCAR_DEFENSE_REVIEW_TOKEN", None)
    env.pop("HEALTHCAR_DEFENSE_BROKER_PORT", None)
    if args.manual:
        token = secrets.token_urlsafe(32)
        env["HEALTHCAR_DEFENSE_REVIEW_TOKEN"] = token
        env["HEALTHCAR_DEFENSE_BROKER_PORT"] = str(args.broker_port)
        print("Private local review token:", token, flush=True)
    receiver = None
    with (work / "cockpit.log").open("w", encoding="utf-8") as log:
        proc = subprocess.Popen([sys.executable, "-m", "iot.v3.launch",
                                 "--port", str(args.port), "--research-dir", str(work),
                                 "--no-browser"], cwd=ROOT, env=env, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError("Cockpit failed; inspect cockpit.log")
                try:
                    # Check child startup marker as well as the API, not merely an existing port.
                    if f"http://127.0.0.1:{args.port}/v3/" in (work / "cockpit.log").read_text(encoding="utf-8", errors="replace"):
                        with urlopen(f"http://127.0.0.1:{args.port}/api/research", timeout=1) as response:
                            if json.load(response).get("enabled"):
                                break
                except (OSError, ValueError):
                    pass
                time.sleep(.2)
            else:
                raise RuntimeError("Cockpit did not start; inspect cockpit.log")
            print("Open Original research, expand Paderborn:", url, flush=True)
            if not args.no_browser:
                webbrowser.open(url)
            ledger(work, "running MQTT replay")
            try:
                result = run(archive, work / "paderborn", port=args.broker_port, manual=args.manual)
                expected = "manual_ready" if args.manual else "course_prefix_passed"
                if result.get("status") != expected:
                    raise RuntimeError("Course runner did not report acceptance")
                if args.manual:
                    receiver_log = work / "manual-receiver.log"
                    with receiver_log.open("w", encoding="utf-8") as log:
                        receiver = subprocess.Popen([sys.executable, "-m", "iot.course_loop", "receiver",
                            "--db", str(work / "paderborn" / "course-receiver.sqlite3"),
                            "--run-id", result["run_id"], "--host", "127.0.0.1",
                            "--port", str(args.broker_port)], cwd=ROOT, stdout=log, stderr=log)
                    deadline = time.monotonic() + 20
                    while time.monotonic() < deadline:
                        if receiver.poll() is not None:
                            raise RuntimeError("Manual receiver exited")
                        if "READY:" in receiver_log.read_text(encoding="utf-8", errors="replace"):
                            break
                        time.sleep(.2)
                    else:
                        raise RuntimeError("Manual receiver is not ready")
                    ledger(work, "manual_ready")
                    print(f"Manual review: http://127.0.0.1:{args.port}/v3/review/", flush=True)
                else:
                    ledger(work, "course_prefix_passed")
                    print("COURSE PREFIX PASS — automated approval fixture, local broker only.", flush=True)
            except Exception as exc:
                ledger(work, "failed", error=str(exc))
                print("Course replay failed; inspect the evidence directory:", exc, flush=True)
                return 1
            print("Keep this window open to inspect computed evidence; Ctrl+C stops the cockpit.", flush=True)
            while proc.poll() is None:
                if receiver is not None and receiver.poll() is not None:
                    ledger(work, "failed", error="Manual receiver stopped")
                    return 1
                time.sleep(.5)
            return 1
        except KeyboardInterrupt:
            print("Stopped. Evidence retained:", work, flush=True)
            return 130
        finally:
            if receiver is not None and receiver.poll() is None:
                receiver.terminate()
                try:
                    receiver.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    receiver.kill()
                    receiver.wait()
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


if __name__ == "__main__":
    sys.exit(main())
