"""Reproduce only NC2023 brand2 v11 old__et on ORIGINAL frozen CSVs.

This is NOT the canonical three-profile raw-NC2023 fit and NOT an
independent fault-vehicle validation. No archive downloads; no raw
source claim. Artifacts MUST remain outside the Git repository.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import struct
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

# Preserve import behavior for CLI and importlib-based offline tests.
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from fit_battery_v11_final_development import (
    PROJECT, BATTERY, FinalFitError, fit_profile, preflight, sha256_file,
)
from develop_profiles_v7 import roles

PROFILE = "brand2"
METHOD = "old__et"
SEED = 20261115
CALIBRATION_SHA256 = "606652997b35be1b3b42dc8ffb9c33731849285a1540f340403011365bb8bfdc"
SCHEMA = "healthcar.battery.v11.brand2_processed_only.v1"
STATUS = "BRAND2_FROZEN_PROCESSED_ONLY_DEVELOPMENT_NOT_EXTERNAL_VALIDATION"

# Independent original-publication pins, not merely mutable local manifest hashes.
# All four exact source identities were previously verified against the original
# 5 Nov v11 frozen evidence; failure means no training and no receipt acceptance.
ORIGINAL_BRAND2_SHA256 = "0005b9f74c46a8cde02d92dbaeb6df2b47edc391157b7a1ad81971e861176092"
ORIGINAL_FEATURE_NAMES_SHA256 = "2bb1480021026a8be7fec9dabbc8943ea458e8f38591f8edbaf3049c7c819cf2"
ORIGINAL_SELECTION_SHA256 = "660588f1f1fd9c029a3d1de082480298a2350c3c2afb1a11b36ccd47e21692a0"
ORIGINAL_FREEZE_GIT_BLOB_SHA1 = "1549974a26b74030b8f09969886d16b4fd46e496"


def need(ok, message):
    if not ok:
        raise FinalFitError(message)


def reject_json_duplicate_keys(pairs):
    """Do not allow a second field to override saved model provenance."""
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate key in saved brand2 receipt")
        result[key] = value
    return result


def reject_json_nonfinite(value):
    """Reject non-standard NaN/Infinity tokens in saved research JSON."""
    raise FinalFitError("nonfinite constant in saved brand2 receipt: " + value)


def sorted_ids_digest(ids):
    ids = sorted(int(x) for x in ids)
    return hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode("utf-8")).hexdigest()


def original_git_blob_sha1(path):
    # Git blob identity additionally pins the original freeze file itself.
    data = Path(path).read_bytes()
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") +
                        b"\x00" + data).hexdigest()


def require_published_originals(spec):
    freeze = BATTERY / "protocols" / "feature_augmentation_v11_freeze.json"
    names = BATTERY / "data" / "processed" / "vehicle_feature_names.json"
    brand2 = BATTERY / "data" / "processed" / "brand2_vehicle_features.csv"
    need(spec.get("selection_sha256") == ORIGINAL_SELECTION_SHA256
         and sha256_file(names) == ORIGINAL_FEATURE_NAMES_SHA256
         and sha256_file(brand2) == ORIGINAL_BRAND2_SHA256
         and original_git_blob_sha1(freeze) == ORIGINAL_FREEZE_GIT_BLOB_SHA1,
         "published original v11 source or saved inner selection changed")


def canonical_plan():
    spec = preflight()
    require_published_originals(spec)
    selected = spec["methods"][PROFILE]
    need(selected["method"] == METHOD, "original inner-only brand2 method changed")
    frame = pd.read_csv(BATTERY / "data" / "processed" / "brand2_vehicle_features.csv")
    frame = frame.sort_values("car").reset_index(drop=True)
    need(len(frame) == 49 and frame.car.nunique() == 49
         and int((frame.label == 1).sum()) == 16
         and int((frame.label == 0).sum()) == 33,
         "brand2 original development cohort differs")
    fit, cal = roles(frame, SEED)
    need(len(fit) == 37 and len(cal) == 12
         and int((fit.label == 1).sum()) == 16
         and bool((cal.label == 0).all()),
         "original brand2 seed/calibration roles differ")
    need(sorted_ids_digest(cal.car) == CALIBRATION_SHA256,
         "original brand2 calibration IDs changed")
    return spec, selected, frame, fit, cal


def inspect_receipt(out_dir, *, plan=None):
    """Independent byte/ID/threshold check: never unpickles the saved model."""
    out = Path(out_dir)
    need(out.is_dir() and not out.is_symlink(), "missing or unsafe output")
    manifest_path = out / "manifest.json"
    need(manifest_path.is_file() and not manifest_path.is_symlink()
         and 0 < manifest_path.stat().st_size < 1024 * 1024,
         "complete partial-development manifest missing")
    obj = json.loads(manifest_path.read_text(encoding="utf-8"),
                     object_pairs_hook=reject_json_duplicate_keys,
                     parse_constant=reject_json_nonfinite)
    need(isinstance(obj, dict) and obj.get("schema_version") == SCHEMA
         and obj.get("status") == STATUS
         and obj.get("full_three_profile_fit") is False
         and obj.get("original_raw_archives_verified") is False
         and obj.get("independent_physical_ev_fault_validation") is False
         and obj.get("external_evs_scored") == 0
         and obj.get("g5_full_acceptance") is False
         and obj.get("g6_independent_ev_acceptance") is False
         and obj.get("production_enabled") is False,
         "partial development status falsely inflated")
    if plan is None:
        plan = canonical_plan()
    spec, selected, frame, fit, cal = plan
    need(obj.get("protocol_sha256") == spec["protocol_sha256"]
         and obj.get("source_selection_sha256") == spec["selection_sha256"]
         and obj.get("fit_builder_sha256") ==
             sha256_file(PROJECT / "scripts" / "fit_battery_v11_final_development.py")
         and obj.get("partial_builder_sha256") == sha256_file(Path(__file__).resolve()),
         "saved candidate code/selection provenance changed")
    original_csv = BATTERY / "data" / "processed" / "brand2_vehicle_features.csv"
    need(obj.get("original_processed_brand2_sha256") == sha256_file(original_csv),
         "original processed brand2 source hash differs from receipt")
    smoke = obj.get("smoke")
    need(isinstance(smoke, dict)
         and smoke.get("known_development_calibration_scores_recomputed") == 12
         and smoke.get("trusted_local_model_execution") is True
         and smoke.get("independent_fault_labels_scored") == 0,
         "trusted local development-only smoke receipt missing or inflated")
    rec = obj.get("candidate")
    need(isinstance(rec, dict) and rec.get("profile") == PROFILE
         and rec.get("method") == METHOD
         and rec.get("method_source") == "frozen_inner_only_plurality_vote"
         and rec.get("inner_selection_vote_counts") ==
             selected["inner_selection_vote_counts"]
         and rec.get("training_evs") == 37
         and rec.get("normal_calibration_evs") == 12
         and rec.get("training_positive_evs") == 16
         and rec.get("training_normal_evs") == 21
         and rec.get("labeled_development_evs") == 49
         and rec.get("fitted_input_features") == 324
         and rec.get("scientific_ev_acceptance") is False,
         "saved brand2 model does not match frozen source cohort/method")
    need(rec.get("training_car_ids") == sorted(int(x) for x in fit.car)
         and rec.get("normal_calibration_car_ids") == sorted(int(x) for x in cal.car)
         and sorted_ids_digest(rec["normal_calibration_car_ids"]) == CALIBRATION_SHA256,
         "saved model calibration membership changed")
    scores = rec.get("normal_calibration_scores")
    need(isinstance(scores, list) and len(scores) == 12
         and all(type(x) is float and math.isfinite(x) and 0 <= x <= 1 for x in scores),
         "invalid saved normal calibration scores")
    packed = struct.pack("<" + "d" * len(scores), *scores)
    need(hashlib.sha256(packed).hexdigest() == rec.get("calibration_score_sha256")
         and type(rec.get("threshold")) is float
         and rec["threshold"] == sorted(scores)[math.ceil((len(scores) + 1) * .9) - 1],
         "saved original normal-only cutoff does not match score vector")
    need(rec.get("response_cache_sha256") is None
         and rec.get("response_cache_metadata_sha256") is None,
         "old-only method unexpectedly uses raw response data")
    model_path = out / "brand2_development_candidate.joblib"
    need(rec.get("model_filename") == model_path.name
         and model_path.is_file() and not model_path.is_symlink()
         and 0 < model_path.stat().st_size < 512 * 1024 * 1024
         and sha256_file(model_path) == rec.get("model_sha256"),
         "saved model artifact missing or tampered")
    return {"status": "BRAND2_PROCESSED_ONLY_SAVED_BYTES_REATTESTED",
            "model_sha256": rec["model_sha256"],
            "original_development_evs": 49,
            "calibration_evs": 12,
            "full_three_profile_fit": False,
            "independent_ev_validation": False}


def trusted_local_smoke(out_dir, rec, frame, cal, old_features):
    """Only for joblib generated seconds ago by THIS same local process."""
    path = Path(out_dir) / rec["model_filename"]
    need(sha256_file(path) == rec["model_sha256"],
         "model bytes changed before local smoke")
    payload = joblib.load(path)
    need(isinstance(payload, dict)
         and payload.get("method") == METHOD
         and payload.get("source_profile") == PROFILE
         and payload.get("threshold") == rec["threshold"]
         and payload.get("normal_response") is None
         and payload.get("old_feature_names") == old_features,
         "trusted-local model has unexpected provenance or settings")
    ids = list(rec["normal_calibration_car_ids"])
    features = frame.set_index("car").loc[ids, old_features].to_numpy(dtype=float)
    scores = np.asarray(payload["model"].predict_proba(features)[:, 1], dtype=float)
    need(scores.shape == (12,) and bool(np.isfinite(scores).all())
         and np.allclose(scores, rec["normal_calibration_scores"],
                         atol=1e-12, rtol=1e-12),
         "saved model cannot reproduce original normal-only scores")
    return {"known_development_calibration_scores_recomputed": 12,
            "trusted_local_model_execution": True,
            "independent_fault_labels_scored": 0}


def build(out_dir):
    plan = canonical_plan()
    spec, selected, frame, fit, cal = plan
    out = Path(out_dir)
    need(not out.exists() and not out.is_symlink(), "refuse existing output directory")
    dest = out.resolve()
    need(not dest.is_relative_to(PROJECT.resolve()),
         "candidate model must be outside the repository")
    need(not dest.is_relative_to(BATTERY.resolve()),
         "original source data must remain unchanged")
    out.mkdir(parents=True, exist_ok=False)
    try:
        cache = out / "_private_raw_feature_cache"
        cache.mkdir()
        rec = fit_profile(PROFILE, selected, spec, raw_dir=None, cache=cache, out=out)
        need(rec["method"] == METHOD and rec["response_cache_sha256"] is None,
             "unexpected raw-source requirement")
        smoke = trusted_local_smoke(out, rec, frame, cal, spec["old_features"])
        report = {
            "schema_version": SCHEMA, "status": STATUS,
            "candidate": rec,
            "source_development_evs": 49,
            "original_development_cohort_exposed": True,
            "protocol_sha256": spec["protocol_sha256"],
            "source_selection_sha256": spec["selection_sha256"],
            "original_processed_brand2_sha256":
                sha256_file(BATTERY / "data" / "processed" / "brand2_vehicle_features.csv"),
            "fit_builder_sha256":
                sha256_file(PROJECT / "scripts" / "fit_battery_v11_final_development.py"),
            "partial_builder_sha256": sha256_file(Path(__file__).resolve()),
            "python": platform.python_version(), "numpy": np.__version__,
            "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__, "smoke": smoke,
            "full_three_profile_fit": False,
            "original_raw_archives_verified": False,
            "external_evs_scored": 0,
            "independent_physical_ev_fault_validation": False,
            "g5_full_acceptance": False,
            "g6_independent_ev_acceptance": False,
            "production_enabled": False,
        }
        # Final marker last: interrupted runs have no accepted manifest.
        (out / "manifest.json").write_text(
            json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8")
        return inspect_receipt(out, plan=plan)
    except Exception:
        # Partial file remnants are deliberately preserved for forensics;
        # no manifest is published if fitting / smoke failed.
        (out / "manifest.json").unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        need(not (args.plan_only and args.verify_only),
             "choose one operation")
        if args.plan_only:
            spec, method, _, fit, cal = canonical_plan()
            result = {"status": "BRAND2_PROCESSED_ONLY_PLAN_NOT_A_MODEL",
                      "source": PROFILE, "method": method["method"],
                      "training_evs": len(fit), "calibration_evs": len(cal),
                      "external_fault_validation": False}
        else:
            need(args.out is not None, "--out is required for fit/verification")
            result = (inspect_receipt(args.out) if args.verify_only
                      else build(args.out))
    except (FinalFitError, OSError, TypeError, KeyError, ValueError,
            AssertionError, ImportError) as exc:
        result = {"status": "BLOCKED", "do_not_consume": True,
                  "error_type": type(exc).__name__,
                  "reason": str(exc)[:220] if type(exc) is FinalFitError else None,
                  "external_fault_validation": False}
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 2 if result["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
