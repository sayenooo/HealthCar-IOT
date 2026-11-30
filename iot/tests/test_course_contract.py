import copy
import os
import unittest
from unittest.mock import patch
from iot.course_contract import namespace, broker_settings, validator, validate_envelope
from iot.course_loop import messages, topic, receive, open_db, init_receiver
from iot.agent import decide_context
from test_course_loop import fixture

class Contract(unittest.TestCase):
    def test_namespace_isolation(self):
        self.assertEqual(namespace({}), "healthcar/course/v1")
        for value in ("a/+", "a/#", "/a", "a/", "a//b", ""):
            with self.assertRaises(ValueError):
                namespace({"HEALTHCAR_COURSE_MQTT_PREFIX":value})
        with patch.dict(os.environ, {"HEALTHCAR_COURSE_MQTT_PREFIX":"class/team7/healthcar"}):
            self.assertEqual(topic("demo","event"), "class/team7/healthcar/demo/event")
            r=fixture()
            first=next(messages(r,decide_context(r),run_id="demo",stream_id="s",sequence=1))
            db=open_db(":memory:")
            try:
                init_receiver(db)
                with self.assertRaises(ValueError):
                    receive(db,"demo","healthcar/course/v1/demo/event",first)
                ack=receive(db,"demo",topic("demo","event"),first)
                validator("course_ack.schema.json").validate(ack)
            finally:
                db.close()

    def test_broker_fails_closed(self):
        self.assertFalse(broker_settings("127.0.0.1",1883,{})["tls"])
        with self.assertRaises(ValueError):
            broker_settings("shared.example",1883,{})
        secure={"HEALTHCAR_COURSE_MQTT_TLS":"1",
                "HEALTHCAR_COURSE_MQTT_USERNAME":"team",
                "HEALTHCAR_COURSE_MQTT_PASSWORD":"test-only",
                "HEALTHCAR_COURSE_ALLOW_SHARED":"1",
                "HEALTHCAR_COURSE_MQTT_PREFIX":"class/team7"}
        self.assertTrue(broker_settings("shared.example",8883,secure)["tls"])
        for key in secure:
            with self.assertRaises(ValueError):
                broker_settings("shared.example",8883,{k:v for k,v in secure.items() if k!=key})

    def test_message_schemas(self):
        r=fixture()
        items=list(messages(r,decide_context(r),run_id="demo",stream_id="s",sequence=1))
        for m in items:
            validate_envelope(m)
        invalid=copy.deepcopy(items[-1])
        invalid["stage"]="action"
        with self.assertRaises(ValueError):
            validate_envelope(invalid)
        invalid=copy.deepcopy(items[0])
        invalid["extra"]=True
        with self.assertRaises(ValueError):
            validate_envelope(invalid)
