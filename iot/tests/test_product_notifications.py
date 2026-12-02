import sqlite3
import unittest
from iot.vehicle_pilot import init, ingest, now
from iot.product_notifications import history

class ProductNotificationTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.db.row_factory=sqlite3.Row
        init(self.db)
        self.stamp=now()-10
        self.profiles={("test","bench"):{"battery_soc_pct":{"target_min":60}}}
    def tearDown(self):
        self.db.close()
    def send(self,seq,value,mode="bench",signals=None,timestamp=None):
        msg=dict(asset="test",mode=mode,seq=seq,timestamp=self.stamp+seq if timestamp is None else timestamp,signals=signals if signals is not None else {"battery_soc_pct":value})
        return ingest(self.db,msg,self.profiles)
    def test_episode_deduplicates_resolves_and_reopens(self):
        self.assertTrue(self.send(1,55))
        self.assertFalse(self.send(1,55))
        self.send(2,54)
        rows=history(self.db)
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]["opened_seq"],rows[0]["last_seq"]),(1,2))
        self.assertEqual(rows[0]["opening_evidence"]["observed"],55)
        self.assertEqual(rows[0]["evidence"]["observed"],54)
        self.send(3,60)
        self.assertEqual(history(self.db)[0]["lifecycle"],"resolved")
        self.send(4,59)
        rows=history(self.db)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]["lifecycle"],"open")
        self.assertEqual(rows[0]["opened_seq"],4)
    def test_missing_signal_and_other_mode_do_not_resolve(self):
        self.send(1,55)
        self.send(2,0,signals={"battery_voltage_v":374})
        self.send(1,65,mode="gateway")
        rows=history(self.db)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["lifecycle"],"open")
        self.assertEqual(rows[0]["last_seq"],1)
    def test_stale_and_replay_do_not_open(self):
        self.send(1,55,timestamp=now()-60)
        self.send(1,55,mode="replay",timestamp=10)
        self.assertEqual(history(self.db),[])
    def test_rejected_packet_does_not_mutate_history(self):
        self.send(1,55)
        with self.assertRaises(ValueError):
            self.send(1,65)
        self.assertEqual(history(self.db)[0]["evidence"]["observed"],55)
    def test_forecast_warning_requires_new_forecast_to_resolve(self):
        self.profiles={("test","bench"):{"coolant_temp_c":{"max":38}}}
        for i in range(1,8):
            self.send(i,0,signals={"coolant_temp_c":29+i},timestamp=now()-70+i*10)
        rows=history(self.db)
        self.assertEqual(rows[0]["status"],"forecast_warning")
        self.send(8,0,signals={"battery_soc_pct":80},timestamp=now()+1)
        self.assertEqual(history(self.db)[0]["lifecycle"],"open")
if __name__=="__main__":
    unittest.main()
