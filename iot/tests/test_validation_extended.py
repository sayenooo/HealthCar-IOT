import unittest
from iot.validate_inference import check_unmatched,reference_selected,result_key,SPECS,REFERENCE_COUNTS
from healthcar.component_results import ResultInputError

class ExtendedValidation(unittest.TestCase):
    def test_reference_scope(self):
        self.assertEqual(set(SPECS),set(REFERENCE_COUNTS))
        self.assertFalse(reference_selected("paderborn",{"task":"future_vibration_indicator"}))
        self.assertTrue(reference_selected("pronostia",{"task":"future_vibration_indicator"}))
        self.assertFalse(reference_selected("thermal_grid",{"task":"coolant_inlet_temperature_monitoring","estimate":None}))
        self.assertTrue(reference_selected("charging_grid",{"task":"charging_current_response_expectation","estimate":0.0}))

    def test_only_expected_extra_results(self):
        check_unmatched("pronostia",{"status":"unavailable","task":"future_vibration_indicator","unavailable_reason":"insufficient_valid_history"})
        check_unmatched("thermal_grid",{"status":"available","task":"coolant_inlet_temperature_forecast"})
        check_unmatched("charging_grid",{"status":"unavailable"})
        for source,result in [
            ("pronostia",{"status":"available","task":"future_vibration_indicator"}),
            ("thermal_grid",{"status":"available","task":"coolant_inlet_temperature_monitoring"}),
            ("charging_grid",{"status":"available"}),
            ("igbt",{"status":"unavailable"})]:
            with self.assertRaises(ResultInputError):
                check_unmatched(source,result)

    def test_charging_clock_key(self):
        r={"identity":{"asset_id":"a","source_id":"s"},"task":"x","timing":{"as_of":1.20000000000001},"prediction":{"horizon":0}}
        self.assertEqual(result_key(r,"charging_grid")[3],1.2)
