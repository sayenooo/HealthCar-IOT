import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from iot.product_policy import assess, enrich, load_profiles
from iot.vehicle_pilot import init, ingest, snapshot, now

class ProductPolicyTests(unittest.TestCase):
    def signal(self,value=55,stale=False,forecast=None):
        return dict(label="State of charge",unit="%",value=value,stale=stale,forecast=forecast)

    def test_charge_target_is_not_fault(self):
        r=assess(self.signal(),"gateway",{"target_min":60})
        self.assertEqual(r["status"],"target_below")
        self.assertIn("not a battery fault",r["comment"])
        self.assertEqual(assess(self.signal(65),"gateway",{"target_min":60})["status"],"within_target")

    def test_missing_and_stale_and_replay(self):
        self.assertEqual(assess(self.signal(),"gateway",None)["status"],"unconfigured")
        self.assertEqual(assess(self.signal(stale=True),"gateway",{"target_min":60})["status"],"stale")
        self.assertEqual(assess(self.signal(),"replay",{"target_min":60})["status"],"research_only")

    def test_current_and_future_deviation(self):
        self.assertEqual(assess(self.signal(70),"bench",{"max":60})["status"],"warning")
        f={"value":65,"horizon_seconds":30}
        self.assertEqual(assess(self.signal(55,forecast=f),"bench",{"max":60})["status"],"forecast_warning")

    def test_profile_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"profile.json"
            for rule in ({"target_min":101},{"max":60},{"target_min":True}):
                p.write_text(json.dumps({"profiles":[{"asset":"test","mode":"bench","limits":{"battery_soc_pct":rule}}]}))
                with self.assertRaises(ValueError):
                    load_profiles(p)

    def test_pipeline_updates_and_modes_separate(self):
        db=sqlite3.connect(":memory:")
        db.row_factory=sqlite3.Row
        try:
            init(db)
            for mode in ("bench","gateway"):
                ingest(db,dict(asset="test",mode=mode,seq=1,timestamp=now()-1,signals={"battery_soc_pct":55}))
            profiles={("test","bench"):{"battery_soc_pct":{"target_min":60}}}
            state=enrich(snapshot(db),profiles)
            bymode={a["mode"]:a["signals"][0]["assessment"]["status"] for a in state["assets"]}
            self.assertEqual(bymode,{"bench":"target_below","gateway":"unconfigured"})
            ingest(db,dict(asset="test",mode="bench",seq=2,timestamp=now(),signals={"battery_soc_pct":65}))
            state=enrich(snapshot(db),profiles)
            bench=next(a for a in state["assets"] if a["mode"]=="bench")
            self.assertEqual(bench["signals"][0]["assessment"]["status"],"within_target")
        finally:
            db.close()

if __name__=="__main__":
    unittest.main()
