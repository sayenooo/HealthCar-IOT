import unittest
from iot.run_acceptance import SOURCES,validate_summary
from iot.validate_inference import SPECS,REFERENCE_COUNTS

class AcceptanceLedgerTest(unittest.TestCase):
    def test_source_counts_and_no_partial_pass(self):
        self.assertEqual(set(SOURCES),set(SPECS))
        for source,(_,_,inputs,outputs,notifications) in SPECS.items():
            summary=dict(status="passed",source=source,received=inputs,results=outputs,
                         notifications=notifications,reference_matches=REFERENCE_COUNTS[source],restart_parity=True)
            self.assertTrue(validate_summary(source,summary))
            for field,value in [("status","pending"),("received",inputs-1),("results",outputs-1),
                                ("notifications",notifications+1),("reference_matches",REFERENCE_COUNTS[source]-1),
                                ("restart_parity",False)]:
                self.assertFalse(validate_summary(source,dict(summary,**{field:value})))
