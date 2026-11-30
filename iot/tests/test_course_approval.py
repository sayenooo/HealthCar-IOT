import tempfile
import unittest
from pathlib import Path
from iot.course_loop import open_db, init_receiver, receive, messages, message, topic
from iot.course_approval import requests, decide, execution_payload
from iot.agent import decide_context
from test_course_loop import fixture

class Approval(unittest.TestCase):
    def test_approve_reject_restart_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"receiver.db"
            db = open_db(path)
            try:
                init_receiver(db)
                r = fixture()
                for seq in (1,2):
                    for m in messages(r, decide_context(r), run_id="demo", stream_id="s", sequence=seq):
                        receive(db, "demo", topic("demo",m["stage"]),m)
                a,b = list(requests(db,"demo"))
                aid,bid = a["proposal"]["action_id"],b["proposal"]["action_id"]
                def execute(entry,payload):
                    m = message("demo",entry["event_id"],"approved_action",payload)
                    return receive(db,"demo",topic("demo","approved_action"),m)
                with self.assertRaises(ValueError):
                    execute(a,{"action_id":aid})
                decide(db,"demo",aid,"approve","operator","inspect evidence")
                decide(db,"demo",bid,"reject","operator","duplicate ticket")
                with self.assertRaises(ValueError):
                    decide(db,"demo",bid,"approve","operator","override")
                db.close()
                db = open_db(path)
                init_receiver(db)
                a,b = list(requests(db,"demo"))
                with self.assertRaises(ValueError):
                    execute(b,execution_payload(b["review"]))
                altered = execution_payload(a["review"])
                altered["simulation"] = False
                with self.assertRaises(ValueError):
                    execute(a,altered)
                payload = execution_payload(a["review"])
                self.assertEqual(execute(a,payload),execute(a,payload))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM course_receipts WHERE stage='approved_action'").fetchone()[0],1)
                self.assertEqual([x["review"]["executed"] for x in requests(db,"demo")],[1,0])
            finally:
                db.close()
