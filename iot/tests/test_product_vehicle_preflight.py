import unittest
from iot.product_vehicle_preflight import demo, inspect

class VehiclePreflightTests(unittest.TestCase):
    def test_synthetic_coverage_and_shadow(self):
        m,r=demo()
        result=inspect(m,r)
        self.assertEqual(result["records"],40)
        self.assertEqual(result["source_mode"],"bench")
        self.assertFalse(result["physical_vehicle_verified"])
        self.assertFalse(result["fault_prediction_validated"])
        self.assertEqual([x["observed"] for x in result["components"]],[1]*5)
        signals={s["channel"]:s for s in result["signals"]}
        self.assertEqual(signals["battery_soc_pct"]["offline_shadow_status"],"experimental_forecast")
        self.assertEqual(signals["battery_voltage_v"]["offline_shadow_status"],"not_observed")
        self.assertGreater(result["latest_source_age_seconds"],3500)
    def test_missing_channel(self):
        m,r=demo()
        for row in r: del row["measurements"]["rpm"]
        result=inspect(m,r)
        motor=next(x for x in result["components"] if x["component"]=="motor")
        self.assertEqual((motor["mapped"],motor["observed"]),(1,0))
    def test_wrong_unit(self):
        m,r=demo()
        r[0]["measurements"]["soc"]["unit"]="V"
        with self.assertRaisesRegex(ValueError,"Record 1"):
            inspect(m,r)
    def test_out_of_order(self):
        m,r=demo()
        r[1]["seq"]=r[0]["seq"]
        with self.assertRaisesRegex(ValueError,"Record 2"):
            inspect(m,r)
    def test_empty_and_sequence_gap(self):
        m,r=demo()
        with self.assertRaisesRegex(ValueError,"No telemetry"):
            inspect(m,[])
        result=inspect(m,r[:1]+r[2:])
        self.assertEqual(result["sequence_gaps"],1)

if __name__=="__main__":
    unittest.main()
