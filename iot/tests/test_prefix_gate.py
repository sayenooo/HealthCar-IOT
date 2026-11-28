import unittest
from unittest.mock import patch
from iot.inference import index_source
from iot.core import encode
from iot.run_acceptance import PREFIX_LIMITS, SOURCES, validate_summary
from iot.validate_inference import SPECS
from healthcar.component_results import ResultInputError

class PrefixGateTests(unittest.TestCase):
    def test_prefix_index_is_exact_and_bounded(self):
        def sample(*args,**kwargs):
            for i in range(1,6):
                yield dict(stream_id="s",sequence=i,measurement=i)
        with patch("iot.inference.records",sample):
            result=index_source("bmw",None,2)
            self.assertEqual(result,{("s",i):encode(dict(stream_id="s",sequence=i,measurement=i)) for i in (1,2)})
            with self.assertRaises(ResultInputError):
                index_source("bmw",None,0)
    def test_limits_and_no_promotion(self):
        self.assertEqual(set(PREFIX_LIMITS),set(SOURCES))
        for source,n in PREFIX_LIMITS.items():
            self.assertTrue(0<n<SPECS[source][2])
            self.assertFalse(validate_summary(source,dict(status="prefix_passed",source=source,received=n,restart_parity=True)))

    def test_reference_reader_full_and_filtered(self):
        import json
        from pathlib import Path
        from unittest.mock import MagicMock
        from iot.validate_inference import references,result_key
        from healthcar.component_results import adapt_result
        root=Path(__file__).resolve().parents[2]
        raw=(root/"examples/research_replay/battery_01.jsonl").read_bytes()
        items=[json.loads(line) for line in raw.splitlines() if json.loads(line)["task"]=="voltage_monitoring"]
        self.assertTrue(items)
        model=MagicMock()
        model.__enter__.return_value=model
        model.hashes={"results/healthcar_battery_events.jsonl":"test"}
        model.package.read.return_value=raw
        key=result_key(adapt_result(items[0]),"bmw")
        with patch("iot.validate_inference.FrozenModels",return_value=model):
            self.assertEqual(references("bmw",None,{key}),{key:adapt_result(items[0])})
            self.assertEqual(references("bmw",None,set()),{})
            self.assertIn(key,references("bmw",None))

    def test_receipt_wait_checks_committed_identity(self):
        import tempfile
        import sqlite3
        from pathlib import Path
        from iot.sensors import wait_for_receipt
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"receipt.db"
            db=sqlite3.connect(path)
            db.execute("CREATE TABLE iot_measurements(run_id TEXT,stream_id TEXT,sequence INTEGER)")
            db.execute("INSERT INTO iot_measurements VALUES ('r','s',1)")
            db.commit()
            db.close()
            wait_for_receipt(path,"r","s",1,timeout=0)
            with self.assertRaisesRegex(RuntimeError,"MQTT receipt missing"):
                wait_for_receipt(path,"r","s",2,timeout=0)
