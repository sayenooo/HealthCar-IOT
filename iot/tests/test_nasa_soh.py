import os
import unittest
from iot.sensors import records
from iot.validate_inference import SPECS,REFERENCE_COUNTS
from iot.inference import FrozenModels
from iot.validate_inference import references,result_key,compare

class NASATests(unittest.TestCase):
    def test_source_identity(self):
        rows=list(records("nasa"))
        self.assertEqual(len(rows),636)
        self.assertEqual(len({r["asset_id"] for r in rows}),4)
        self.assertTrue(all(r["asset_id"]=="NASA_LAB_"+r["stream_id"].removeprefix("nasa_") and r["sequence"]==r["source_clock"] for r in rows))
        self.assertEqual(SPECS["nasa"][3],1908)
        self.assertEqual(REFERENCE_COUNTS["nasa"],1848)

    @unittest.skipUnless(os.environ.get("HEALTHCAR_BATTERY_ZIP"),"original Battery ZIP required")
    def test_original_model_reconstruction(self):
        archive=os.environ["HEALTHCAR_BATTERY_ZIP"]
        refs=references("nasa",archive)
        warmup=0
        with FrozenModels("nasa",archive) as models:
            for msg in records("nasa"):
                for result in models.step(msg):
                    if result["status"]=="unavailable":
                        self.assertEqual(result["unavailable_reason"],"warmup")
                        warmup+=1
                    else:
                        compare(result,refs.pop(result_key(result,"nasa")))
        self.assertFalse(refs)
        self.assertEqual(warmup,60)
