import sqlite3
import unittest
from iot.vehicle_pilot import init, ingest, now
from iot.product_settings import profiles, update
from iot.product_notifications import history

class ProductSettingsTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.db.row_factory=sqlite3.Row
        init(self.db)
        self.base={("test","bench"):{"battery_soc_pct":{"target_min":60}}}
        self.start=now()-5
        self.send(1,55)
    def tearDown(self):
        self.db.close()
    def send(self,seq,value,mode="bench"):
        return ingest(self.db,dict(asset="test",mode=mode,seq=seq,timestamp=self.start+seq,signals={"battery_soc_pct":value}),self.base)
    def change(self,rule,mode="bench",asset="test"):
        return update(self.db,dict(asset=asset,mode=mode,channel="battery_soc_pct",rule=rule))
    def test_settings_take_effect_on_next_packet(self):
        self.assertEqual(history(self.db)[0]["lifecycle"],"open")
        self.change({"target_min":50})
        self.assertEqual(profiles(self.db,self.base)[("test","bench")]["battery_soc_pct"]["target_min"],50)
        self.assertEqual(history(self.db)[0]["lifecycle"],"open")
        self.send(2,55)
        event=history(self.db)[0]
        self.assertEqual(event["lifecycle"],"resolved")
        self.assertEqual(event["opening_evidence"]["rule"]["target_min"],60)
        self.assertEqual(event["evidence"]["rule"]["target_min"],50)
    def test_invalid_settings_rejected(self):
        for rule in ({"target_min":101},{"target_min":True},{"max":60},{}):
            with self.assertRaises(ValueError): self.change(rule)
        with self.assertRaises(ValueError): self.change({"target_min":50},asset="unknown")
        self.assertEqual(self.db.execute("SELECT count(*) FROM pilot_profile_changes").fetchone()[0],0)
    def test_mode_isolation_and_revision_history(self):
        self.send(1,55,mode="gateway")
        self.change({"target_min":50})
        self.change({"target_min":65})
        self.assertNotIn(("test","gateway"),profiles(self.db,self.base))
        self.assertEqual(self.base[("test","bench")]["battery_soc_pct"]["target_min"],60)
        self.assertEqual(profiles(self.db,self.base)[("test","bench")]["battery_soc_pct"]["target_min"],65)
        self.assertEqual(self.db.execute("SELECT count(*) FROM pilot_profile_changes").fetchone()[0],2)
if __name__=="__main__":
    unittest.main()
