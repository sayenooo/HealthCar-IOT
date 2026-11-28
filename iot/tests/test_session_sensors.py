import unittest
from iot.session_sensors import event_order,apply_event,CAT,FLAGS
from iot.validate_inference import SPECS,REFERENCE_COUNTS

class FakeRuntime:
    def __init__(self):
        self.calls=[]
    def record_completion(self,row):
        self.calls.append(("completion",row))
    def confirm_history_through(self,t):
        self.calls.append(("watermark",t))
    def step(self,row):
        self.calls.append(("start",row))
        return "fixture_result"

class SessionTests(unittest.TestCase):
    def test_order_and_no_current_outcome_in_start(self):
        clock="2021-07-01T12:00:00"
        start=dict(source_clock=clock,context=dict(kind="start",row_id=1,post_id="1",start=clock,categories={CAT[0]:"1",CAT[1]:"test",CAT[2]:"test"}))
        completion=dict(source_clock=clock,context=dict(kind="completion",row_id=0,post_id="1",start="2021-07-01T11:00:00",end=clock,reported_at=clock,flags={k:int(i==0) for i,k in enumerate(FLAGS)}))
        self.assertLess(event_order(start),event_order(completion))
        runtime=FakeRuntime()
        self.assertEqual(apply_event(runtime,start),["fixture_result"])
        self.assertEqual(runtime.calls[0],("watermark",clock))
        self.assertFalse(set(FLAGS).intersection(runtime.calls[1][1]))
        self.assertNotIn("end",runtime.calls[1][1])
        self.assertEqual(apply_event(runtime,completion),[])
        self.assertEqual(runtime.calls[2][1]["reported_at"],clock)

    def test_inventory(self):
        self.assertEqual(SPECS["session_risk"][2:],(596913,155841,14785))
        self.assertEqual(REFERENCE_COUNTS["session_risk"],155841)
