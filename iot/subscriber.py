"""MQTT ingestion service for the research demonstration."""
import argparse
import json
import logging
from iot.core import connect, ingest, TOPIC
from iot.measurement_store import init, ingest_measurement
from iot.sensors import TOPIC_PREFIX as MEASUREMENT_PREFIX

def main():
    import paho.mqtt.client as mqtt
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", default="healthcar_iot.sqlite3")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=1883)
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO)
    db = connect(args.db)
    init(db)
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    def on_connect(client, userdata, flags, reason, properties):
        if reason.is_failure:
            logging.error("broker connection rejected: %s", reason)
            return
        client.subscribe([(TOPIC + "+", 1), (MEASUREMENT_PREFIX + '+', 1)])
    def on_subscribe(client, userdata, mid, reasons, properties):
        if any(reason.is_failure for reason in reasons):
            logging.error("subscription rejected: %s", reasons)
        else:
            logging.info("READY: subscribed to %s+", TOPIC)
    def on_message(client, userdata, msg):
        payload=None
        try:
            if len(msg.payload) > 1024*1024:
                raise ValueError("oversized message")
            payload = json.loads(msg.payload)
            inserted = ingest_measurement(db,payload,msg.topic) if msg.topic.startswith(MEASUREMENT_PREFIX) else ingest(db,payload,msg.topic)
            logging.info("%s %s", "stored" if inserted else "duplicate", msg.topic)
        except Exception:
            identity={k:payload.get(k) for k in ("run_id","stream_id","sequence","source_clock")} if isinstance(payload,dict) else {}
            logging.exception("REJECTED: %s %s",msg.topic,identity)
    client.on_connect, client.on_subscribe, client.on_message = on_connect, on_subscribe, on_message
    try:
        client.connect(args.host,args.port,30)
        client.loop_forever()
    finally:
        client.disconnect()
        db.close()

if __name__ == "__main__":
    main()
