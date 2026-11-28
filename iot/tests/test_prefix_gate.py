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
