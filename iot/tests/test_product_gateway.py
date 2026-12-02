import copy
import json
from pathlib import Path
import unittest
from iot.product_gateway import load_mapping, normalize
from iot.vehicle_pilot import now

class ProductGatewayTests(unittest.TestCase):
    def setUp(self):
        self.mapping=load_mapping(json.loads((Path(__file__).resolve().parents[1]/"product_gateway_bench.json").read_text()))
        self.record={"seq":12,"timestamp":now()-2,"measurements":{
            "soc_fraction":{"value":.55,"unit":"fraction"},
            "pack_mv":{"value":374000,"unit":"mV"}}}
    def test_units_and_identity_preserved(self):
        packet=normalize(self.mapping,self.record)
        self.assertEqual((packet["seq"],packet["timestamp"],packet["mode"]),(12,self.record["timestamp"],"bench"))
        self.assertAlmostEqual(packet["signals"]["battery_soc_pct"],55)
        self.assertEqual(packet["signals"]["battery_voltage_v"],374)
        self.assertEqual(len(packet["signals"]),2)
    def test_wrong_units_rejected(self):
        self.record["measurements"]["pack_mv"]["unit"]="V"
        with self.assertRaises(ValueError): normalize(self.mapping,self.record)
    def test_missing_and_out_of_range_rejected(self):
        self.record["measurements"]={}
        with self.assertRaises(ValueError): normalize(self.mapping,self.record)
        self.record["measurements"]={"soc_fraction":{"value":1.5,"unit":"fraction"}}
        with self.assertRaises(ValueError): normalize(self.mapping,self.record)
    def test_invalid_mapping(self):
        m=copy.deepcopy(self.mapping)
        m["signals"]["battery_soc_pct"]["scale"]=0
        with self.assertRaises(ValueError): load_mapping(m)
        m=copy.deepcopy(self.mapping)
        m["signals"]["research_motor_vibration_rms"]=m["signals"]["motor_rpm"]
        with self.assertRaises(ValueError): load_mapping(m)
    def test_gateway_requires_explicit_identity_and_keeps_source_time(self):
        m=copy.deepcopy(self.mapping)
        m.update(asset="vehicle-test",mode="gateway")
        packet=normalize(load_mapping(m),self.record)
        self.assertEqual((packet["asset"],packet["mode"],packet["timestamp"]),("vehicle-test","gateway",self.record["timestamp"]))
if __name__=="__main__":
    unittest.main()
