import unittest
from iot.validate_inference import compare
from healthcar.component_results import ResultInputError

class ValidationTest(unittest.TestCase):
    def test_numeric_and_exact_flags(self):
        compare({"v":1.0000000001,"flag":False},{"v":1.0,"flag":False})
        for value in ({"v":1.001,"flag":False},{"v":1.0,"flag":True},{"v":1.0,"flag":0},{"v":1.0}):
            with self.assertRaises(ResultInputError):
                compare(value,{"v":1.0,"flag":False})
