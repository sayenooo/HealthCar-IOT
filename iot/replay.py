"""Publish verified source excerpts over MQTT; no claim of raw model inference."""
import argparse
import json
import tempfile
import time
import threading
import uuid
from pathlib import Path
from healthcar.research_replay import run, digest, require
from iot.core import envelope, TOPIC, encode

def records(manifest_path):
    manifest_path = Path(manifest_path).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        summary = run(manifest_path, Path(tmp) / "verified")
        require(summary["status"] == "passed", summary.get("error", "verification failed"))
    streams = []
    for stream in json.loads(manifest_path.read_bytes())["streams"]:
        raw = (manifest_path.parent / stream["path"]).read_bytes()
        require(digest(raw) == stream["sha256"], "source changed after verification")
        streams.append((stream, [json.loads(line) for line in raw.splitlines()]))
    # Interleave independent source streams. This is NOT a synchronized vehicle timeline.
    for index in range(max(len(rows) for _, rows in streams)):
        for stream, rows in streams:
            if index < len(rows):
                yield stream["id"], index+1, rows[index]

def main():
    import paho.mqtt.client as mqtt
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", default="examples/research_replay/scenario.json")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--delay", type=float, default=.25)
    args = p.parse_args()
    if args.delay < 0:
        p.error("delay must be nonnegative")
    events = list(records(args.manifest))
    run_id = uuid.uuid4().hex
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    ready = threading.Event()
    def on_connect(client, userdata, flags, reason, properties):
        if not reason.is_failure:
            ready.set()
    client.on_connect = on_connect
    client.connect(args.host, args.port, 30)
    client.loop_start()
    try:
        if not ready.wait(10):
            raise RuntimeError('broker connection not acknowledged')
        for stream, seq, event in events:
            msg = envelope(run_id,stream,seq,event)
            info = client.publish(TOPIC + event["component"], encode(msg), qos=1, retain=False)
            info.wait_for_publish(timeout=10)
            if not info.is_published():
                raise RuntimeError("broker did not acknowledge event")
            time.sleep(args.delay)
        print(f"Broker acknowledged {len(events)} records; run_id={run_id}. Verify subscriber database separately.")
    finally:
        client.disconnect()
        client.loop_stop()

if __name__ == "__main__":
    main()
