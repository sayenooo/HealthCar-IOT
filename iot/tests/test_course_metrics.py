import unittest
from iot.course_metrics import CHARGING, classification_metrics, motor_counts, summary

class CourseMetrics(unittest.TestCase):
    def test_charging_archived_counts(self):
        m = classification_metrics(**CHARGING)
        self.assertEqual(sum(CHARGING.values()), 155841)
        self.assertEqual(CHARGING["tp"] + CHARGING["fn"], 17854)
        self.assertEqual(CHARGING["tp"] + CHARGING["fp"], 14785)
        self.assertAlmostEqual(m["precision"], .5105, places=4)
        self.assertAlmostEqual(m["recall"], .4228, places=4)
        self.assertAlmostEqual(m["fpr"], 7237/137987)
        self.assertNotEqual(m["fpr"], m["false_discovery_rate"])

    def test_motor_original_weighted_csv(self):
        counts = motor_counts()
        self.assertAlmostEqual(counts["tn"]+counts["fp"], 6)
        self.assertAlmostEqual(counts["tp"]+counts["fn"], 6)
        m = classification_metrics(**counts)
        self.assertAlmostEqual(m["recall"], .5165854978354948)
        self.assertAlmostEqual(m["fpr"], .26981837606837545)
        self.assertIsNone(summary()["unlabeled_fault_sources"]["diagnostic_fpr"])

    def test_undefined_and_invalid(self):
        m = classification_metrics(tp=0, fp=0, fn=0, tn=0)
        self.assertIsNone(m["fpr"])
        self.assertIsNone(m["precision"])
        with self.assertRaises(ValueError):
            classification_metrics(tp=-1, fp=0, fn=0, tn=0)
