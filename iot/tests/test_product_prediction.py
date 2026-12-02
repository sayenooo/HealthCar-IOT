import sqlite3
import unittest
from unittest.mock import patch
from iot.product_prediction import evaluate, fit
from iot.vehicle_pilot import init, ingest, snapshot, now
from iot.product_policy import enrich

class PredictionTests(unittest.TestCase):
    def points(self,n=40):
        return [(i*5,20+i*.2) for i in range(n)]
    def test_ramp_beats_persistence(self):
        r=evaluate(self.points(),-80,200)
        self.assertEqual(r["status"],"experimental_forecast")
        self.assertAlmostEqual(r["value"],29)
        self.assertAlmostEqual(r["baseline_mae"],1.2)
        self.assertLess(r["mae"],1e-8)
        self.assertEqual(r["evaluation_count"],8)
    def test_constant_withholds_forecast(self):
        r=evaluate([(i*5,30) for i in range(40)],-80,200)
        self.assertEqual(r["status"],"baseline_not_beaten")
        self.assertNotIn("value",r)
    def test_missing_stale_and_wrong_source(self):
        self.assertEqual(evaluate(self.points(7),-80,200)["status"],"collecting")
        self.assertEqual(evaluate(self.points(),-80,200,stale=True)["status"],"stale")
        self.assertEqual(evaluate(self.points(),-80,200,mode="replay")["status"],"unsupported_source")
        self.assertEqual(evaluate(self.points()+[(195,20)],-80,200)["status"],"irregular_sampling")
        self.assertEqual(evaluate([(i*20,20) for i in range(40)],-80,200)["status"],"unsupported_cadence")
    def test_gap_restarts_history(self):
        p=self.points()
        p.extend([(400+i*5,30) for i in range(8)])
        r=evaluate(p,-80,200)
        self.assertEqual(r["status"],"collecting")
        self.assertEqual(r["sample_count"],8)
    def test_training_targets_are_known_at_origin(self):
        # Encode each observation as its index to inspect every training target.
        def audited_fit(rows,x):
            self.assertTrue(all(row[0]+row[2]<=x[0] for row in rows))
            return fit(rows,x)
        with patch("iot.product_prediction.fit",side_effect=audited_fit):
            r=evaluate([(i*5,i) for i in range(40)],0,100)
        self.assertEqual(r["status"],"experimental_forecast")
    def test_snapshot_all_components_and_isolation(self):
        db=sqlite3.connect(":memory:")
        db.row_factory=sqlite3.Row
        try:
            init(db)
            t=now()-195
            for i in range(40):
                ingest(db,dict(asset="fixture",mode="bench",seq=i+1,timestamp=t+i*5,
                    signals={"battery_soc_pct":40+i*.2,"motor_rpm":2000+i*5,
                             "inverter_temp_c":25+i*.2,"coolant_temp_c":20+i*.2,
                             "charging_current_a":10+i*.2}))
            ingest(db,dict(asset="other",mode="bench",seq=1,timestamp=now(),signals={"battery_soc_pct":90}))
            state=enrich(snapshot(db),{("fixture","bench"):{"battery_soc_pct":{"target_min":70}}})
            asset=next(a for a in state["assets"] if a["asset"]=="fixture")
            self.assertEqual(len(asset["signals"]),5)
            for s in asset["signals"]:
                self.assertEqual(s["ml_shadow"]["status"],"experimental_forecast")
            soc=next(s for s in asset["signals"] if s["channel"]=="battery_soc_pct")
            self.assertIsNone(soc["forecast"])
            self.assertEqual(soc["assessment"]["status"],"target_below")
            other=next(a for a in state["assets"] if a["asset"]=="other")
            self.assertEqual(other["signals"][0]["ml_shadow"]["status"],"collecting")
        finally: db.close()

if __name__=="__main__": unittest.main()
