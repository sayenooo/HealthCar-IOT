"""Recompute labeled error metrics from preserved course research evidence.

No training, threshold tuning or inference. Charging counts are transcribed
from the versioned report; Paderborn weights are read from its original CSV.
"""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHARGING = {"tp": 7548, "fp": 7237, "fn": 10306, "tn": 130750}
MOTOR_CSV = ROOT / "components/motor/results/models/A_fusion_bearing_balanced_confusion.csv"

def classification_metrics(*, tp, fp, fn, tn):
    values = (tp, fp, fn, tn)
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("confusion entries must be finite nonnegative numbers")
    def ratio(a, b):
        return a / b if b else None
    return dict(tp=tp, fp=fp, fn=fn, tn=tn,
                precision=ratio(tp, tp+fp), recall=ratio(tp, tp+fn),
                f1=ratio(2*tp, 2*tp+fp+fn), fpr=ratio(fp, fp+tn),
                false_discovery_rate=ratio(fp, tp+fp),
                positive_prediction_rate=ratio(tp+fp, sum(values)))

def motor_counts(path=MOTOR_CSV):
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    if [r[0] for r in rows] != ["", "healthy", "damaged"] or rows[0][1:] != ["pred_healthy", "pred_damaged"]:
        raise ValueError("unexpected confusion schema")
    tn, fp = map(float, rows[1][1:])
    fn, tp = map(float, rows[2][1:])
    return dict(tp=tp, fp=fp, fn=fn, tn=tn)

def summary():
    return {
        "charging": {"scope": "session termination code; frozen warning threshold; integer counts",
                     "metrics": classification_metrics(**CHARGING)},
        "motor": {"scope": "fusion bearing-balanced classification; weighted counts; not notification FPR",
                  "metrics": classification_metrics(**motor_counts())},
        "unlabeled_fault_sources": {"diagnostic_fpr": None,
                                    "reason": "No verified physical fault ground truth for these tasks."},
    }

if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, allow_nan=False))
