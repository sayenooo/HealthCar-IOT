import unittest
from iot.product_context import explain, analyze

class ContextTests(unittest.TestCase):
    def signal(self):
        return dict(component="battery",channel="battery_soc_pct",unit="%",value=55,stale=False,
            history=[[0,60],[5,57],[10,55]],
            assessment={"status":"target_below","comment":"Consider charging","rule":{"target_min":60}},
            ml_shadow={"status":"experimental_forecast","value":51,"horizon_seconds":30,
                       "mae":.5,"baseline_mae":2,"evaluation_count":8})
    def test_history_and_forecast_evidence(self):
        r=explain(self.signal(),"bench")
        self.assertEqual(r["history"]["change"],-5)
        self.assertEqual(r["history"]["elapsed_seconds"],10)
        self.assertEqual(r["history"]["direction"],"decreasing")
        self.assertTrue(r["model"]["outside_configured_range"])
        self.assertFalse(r["model"]["used_for_alerts"])
        self.assertEqual(r["recommendation"],"Consider charging")
    def test_gap_and_stale(self):
        s=self.signal()
        s["history"]=[[0,90],[100,55]]
        self.assertIsNone(explain(s,"gateway")["history"])
        s["stale"]=True
        r=explain(s,"gateway")
        self.assertIsNone(r["model"])
        self.assertEqual(r["data_status"],"stale")
    def test_replay_never_current(self):
        r=explain(self.signal(),"replay")
        self.assertEqual(r["data_status"],"historical")
        self.assertIsNone(r["model"])
        self.assertIsNone(r["history"])
    def test_model_does_not_trigger_advisory(self):
        s=self.signal()
        s["assessment"]={"status":"within_target","comment":"Within target","rule":{"target_min":50}}
        s["ml_shadow"]["value"]=45
        a={"mode":"bench","signals":[s]}
        r=analyze(a)
        self.assertEqual(len(r["components"]),5)
        self.assertEqual(r["components"][0]["advisories"],0)
        self.assertEqual(r["components"][0]["shadow_forecasts"],1)
        self.assertEqual(r["components"][1]["observed"],0)
        self.assertTrue(s["agent_context"]["model"]["outside_configured_range"])
        self.assertEqual(s["assessment"]["status"],"within_target")
    def test_unconfigured_and_stale_not_assessed(self):
        s=self.signal()
        s["assessment"]={"status":"unconfigured"}
        s2=dict(self.signal(),stale=True)
        r=analyze({"mode":"gateway","signals":[s,s2]})["components"][0]
        self.assertEqual((r["observed"],r["fresh"],r["assessed"],r["advisories"]),(2,1,0,0))
if __name__=="__main__": unittest.main()
