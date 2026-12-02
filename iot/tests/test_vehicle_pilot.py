import sqlite3
import unittest
from iot.vehicle_pilot import init, ingest, snapshot, trend, now

class VehiclePilotTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.db.row_factory=sqlite3.Row
        init(self.db)
    def tearDown(self): self.db.close()
    def sample(self,n=1,value=25,mode="replay"):
        return dict(asset="test",mode=mode,seq=n,timestamp=n*10 if mode=="replay" else now(),
                    signals={"battery_temp_c":value})
    def test_ingest_duplicate_and_conflict(self):
        m=self.sample()
        self.assertTrue(ingest(self.db,m))
        self.assertFalse(ingest(self.db,m))
        with self.assertRaises(ValueError): ingest(self.db,self.sample(value=26))
    def test_trend_updates_and_missing_channels(self):
        for n in range(1,7): ingest(self.db,self.sample(n,20+n))
        assets=snapshot(self.db)["assets"]
        self.assertEqual(len(assets),1)
        self.assertEqual(assets[0]["count"],6)
        self.assertEqual(len(assets[0]["signals"]),1)
        self.assertAlmostEqual(assets[0]["signals"][0]["forecast"]["value"],29)
    def test_reject_invalid_and_out_of_order(self):
        with self.assertRaises(ValueError): ingest(self.db,self.sample(value=float("nan")))
        ingest(self.db,self.sample(2))
        with self.assertRaises(ValueError): ingest(self.db,self.sample(1))
    def test_stale_no_forecast(self):
        for n in range(1,7):
            m=self.sample(n,20+n,mode="bench"); m["timestamp"]=now()-60+n*10
            ingest(self.db,m)
        self.db.execute("UPDATE pilot_samples SET received_at=0")
        self.assertIsNone(snapshot(self.db)["assets"][0]["signals"][0]["forecast"])
    def test_finished_replay_keeps_last_record_estimate(self):
        for n in range(1,7): ingest(self.db,self.sample(n,20+n))
        self.db.execute("UPDATE pilot_samples SET received_at=0")
        signal=snapshot(self.db)["assets"][0]["signals"][0]
        self.assertTrue(signal["stale"])
        self.assertAlmostEqual(signal["forecast"]["value"],29)
    def test_research_only_channel_rejected_from_gateway(self):
        m=self.sample(mode="gateway")
        m["signals"]={"research_inverter_vce_v":4.2}
        with self.assertRaises(ValueError): ingest(self.db,m)
    def test_no_short_history_forecast(self):
        self.assertIsNone(trend([(0,20),(10,21)]))
    def test_modes_separate(self):
        ingest(self.db,self.sample())
        ingest(self.db,self.sample(mode="bench"))
        self.assertEqual(len(snapshot(self.db)["assets"]),2)

if __name__=="__main__": unittest.main()
