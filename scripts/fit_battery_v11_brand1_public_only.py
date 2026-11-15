"""Fit ONLY frozen NC2023 brand1 from the original public 1.19 GB archive.

This is a source-specific DEVELOPMENT checkpoint, NOT the canonical
three-profile fit, independently evaluated EV, or production diagnosis.
Model binaries and extracted caches MUST remain outside the Git repository.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from fit_battery_v11_final_development import (
    PROJECT, BATTERY, FinalFitError, preflight, fit_profile,
    source_archive_digest, sha256_file, response_bundle,
)
from fetch_battery_nc2023_originals import (
    pinned_manifest, fetch_to_directory, SourceDownloadError,
)
from develop_profiles_v7 import roles, cut
from conditional_response_v10 import design

SOURCE = "brand1"
METHOD = "combined__et"
ARCHIVE = "battery_brand1.tar.gz"
ORIGINAL_ARCHIVE_BYTES = 1191991306
ORIGINAL_ARCHIVE_MD5 = "8d32af34063c0475587c07f6021861a1"
ORIGINAL_ARCHIVE_URL = "https://ndownloader.figshare.com/files/41520222"
ORIGINAL_BRAND1_SHA256 = "116e253a9da82722184d2dfe4218c0f2f3ff099fde5086d678f70f5f2051b31c"
ORIGINAL_NAMES_SHA256 = "2bb1480021026a8be7fec9dabbc8943ea458e8f38591f8edbaf3049c7c819cf2"
ORIGINAL_SELECTION_SHA256 = "660588f1f1fd9c029a3d1de082480298a2350c3c2afb1a11b36ccd47e21692a0"
ORIGINAL_FREEZE_GIT_SHA1 = "1549974a26b74030b8f09969886d16b4fd46e496"
CALIBRATION_SHA256 = "446252799438b54a41cc4d6153d83699eb10d121f89cc44c192deeb9b418cdd3"
SCHEMA = "healthcar.battery.v11.brand1_public_single_source_development.v1"
STATUS = "BRAND1_PUBLIC_ORIGINAL_SINGLE_SOURCE_FITTED_DEVELOPMENT_ONLY"


def need(condition, explanation):
    if not condition:
        raise FinalFitError(explanation)


def git_blob_sha1(path):
    payload = Path(path).read_bytes()
    header = b"blob " + str(len(payload)).encode("ascii") + bytes([0])
    return hashlib.sha1(header + payload).hexdigest()


def reject_json_duplicate_keys(pairs):
    """A second status/source/model key must never replace the first."""
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate key in saved brand1 receipt")
        result[key] = value
    return result


def reject_json_nonfinite(value):
    """Reject non-standard Python NaN and Infinity in saved scientific JSON."""
    raise FinalFitError("nonfinite constant in saved brand1 receipt: " + value)


def id_hash(ids):
    normalized = sorted(int(x) for x in ids)
    return hashlib.sha256(json.dumps(normalized, separators=(",", ":")).encode("utf-8")).hexdigest()


def original_manifest_record():
    original = [x for x in pinned_manifest() if x["name"] == ARCHIVE]
    need(len(original) == 1 and
         original[0] == {"name": ARCHIVE, "size": ORIGINAL_ARCHIVE_BYTES,
                         "md5": ORIGINAL_ARCHIVE_MD5,
                         "url": ORIGINAL_ARCHIVE_URL},
         "original publisher brand1 archive metadata differs from frozen source")
    return original[0]


def canonical_plan():
    spec = preflight()
    source_path = BATTERY / "data" / "processed" / (SOURCE + "_vehicle_features.csv")
    freeze = BATTERY / "protocols" / "feature_augmentation_v11_freeze.json"
    names = BATTERY / "data" / "processed" / "vehicle_feature_names.json"
    need(sha256_file(source_path) == ORIGINAL_BRAND1_SHA256
         and sha256_file(names) == ORIGINAL_NAMES_SHA256
         and spec["selection_sha256"] == ORIGINAL_SELECTION_SHA256
         and git_blob_sha1(freeze) == ORIGINAL_FREEZE_GIT_SHA1,
         "original source/feature/inner selection changed")
    selected = spec["methods"][SOURCE]
    need(selected["method"] == METHOD,
         "frozen original brand1 inner-only policy changed")
    frame = pd.read_csv(source_path).sort_values("car").reset_index(drop=True)
    need(len(frame) == 198 and frame.car.nunique() == 198
         and int((frame.label == 1).sum()) == 30
         and int((frame.label == 0).sum()) == 168,
         "frozen brand1 development vehicle denominator differs")
    fit, cal = roles(frame, spec["protocol"]["seed"] + 0)
    need(len(fit) == 139 and len(cal) == 59
         and int((fit.label == 1).sum()) == 30
         and int((fit.label == 0).sum()) == 109
         and bool((cal.label == 0).all())
         and id_hash(cal.car) == CALIBRATION_SHA256,
         "frozen brand1 normal-only calibration members differ")
    return spec, selected, frame, fit, cal


def verified_original(raw_dir):
    folder = Path(raw_dir)
    need(folder.is_dir() and not folder.is_symlink(),
         "source directory missing or unsafe")
    record = original_manifest_record()
    archive = folder / ARCHIVE
    need(archive.is_file() and not archive.is_symlink() and
         archive.stat().st_size == record["size"],
         "original brand1 archive absent or wrong size")
    md5, digest = source_archive_digest(archive)
    need(md5 == ORIGINAL_ARCHIVE_MD5, "original publisher brand1 MD5 does not match")
    return {"filename": ARCHIVE, "bytes": ORIGINAL_ARCHIVE_BYTES,
            "original_publisher_md5_verified": True, "sha256": digest}


def score_sha256(scores):
    vals = np.asarray(scores, dtype="<f8")
    return hashlib.sha256(vals.tobytes()).hexdigest()


def inspect_receipt(output, raw_dir, *, plan=None):
    """Read-only hash/cohort/cutoff proof. Never deserializes saved joblib."""
    out = Path(output)
    need(out.is_dir() and not out.is_symlink(), "missing saved model directory")
    manifest = out / "manifest.json"
    need(manifest.is_file() and not manifest.is_symlink()
         and 0 < manifest.stat().st_size < 1024 * 1024,
         "complete brand1 model manifest missing")
    receipt = json.loads(manifest.read_text(encoding="utf-8"),
                         object_pairs_hook=reject_json_duplicate_keys,
                         parse_constant=reject_json_nonfinite)
    need(isinstance(receipt, dict) and receipt.get("schema_version") == SCHEMA
         and receipt.get("status") == STATUS
         and receipt.get("full_three_profile_fit") is False
         and receipt.get("independent_physical_ev_fault_validation") is False
         and receipt.get("external_fault_evs_scored") == 0
         and receipt.get("g5_full_acceptance") is False
         and receipt.get("g6_independent_ev_acceptance") is False
         and receipt.get("production_enabled") is False,
         "saved partial profile receipt falsely inflates scientific scope")
    if plan is None:
        plan = canonical_plan()
    spec, selected, frame, fit, cal = plan
    source = verified_original(raw_dir)
    need(receipt.get("original_archive") == source
         and receipt.get("source_selection_sha256") == spec["selection_sha256"]
         and receipt.get("protocol_sha256") == spec["protocol_sha256"]
         and receipt.get("original_brand1_feature_sha256") == ORIGINAL_BRAND1_SHA256
         and receipt.get("fit_builder_sha256") ==
             sha256_file(PROJECT / "scripts" / "fit_battery_v11_final_development.py")
         and receipt.get("partial_builder_sha256") == sha256_file(Path(__file__).resolve()),
         "saved model protocol/source/builder provenance differs")
    rec = receipt.get("candidate")
    need(isinstance(rec, dict) and rec.get("profile") == SOURCE
         and rec.get("method") == METHOD
         and rec.get("method_source") == "frozen_inner_only_plurality_vote"
         and rec.get("inner_selection_vote_counts") == selected["inner_selection_vote_counts"]
         and rec.get("training_evs") == 139
         and rec.get("normal_calibration_evs") == 59
         and rec.get("training_positive_evs") == 30
         and rec.get("training_normal_evs") == 109
         and rec.get("labeled_development_evs") == 198
         and rec.get("fitted_input_features") == 336
         and rec.get("scientific_ev_acceptance") is False,
         "candidate model does not match the frozen brand1 selection and 198 EVs")
    need(rec.get("training_car_ids") == sorted(int(x) for x in fit.car)
         and rec.get("normal_calibration_car_ids") == sorted(int(x) for x in cal.car)
         and id_hash(rec["normal_calibration_car_ids"]) == CALIBRATION_SHA256,
         "saved fit/calibration vehicle membership differs")
    scores = rec.get("normal_calibration_scores")
    need(isinstance(scores, list) and len(scores) == 59
         and all(type(x) is float and math.isfinite(x) and 0 <= x <= 1 for x in scores)
         and score_sha256(scores) == rec.get("calibration_score_sha256")
         and type(rec.get("threshold")) is float
         and rec["threshold"] == float(cut(scores)),
         "original normal-only calibration score vector/cutoff differs")
    cache = out / "_private_raw_feature_cache"
    expected = {"response_cache_sha256": cache / (SOURCE + ".npz"),
                "response_cache_metadata_sha256": cache / (SOURCE + ".json")}
    for field, location in expected.items():
        need(location.is_file() and not location.is_symlink()
             and sha256_file(location) == rec.get(field),
             "original brand1 response cache hash differs: " + field)
    model = out / (SOURCE + "_development_candidate.joblib")
    need(rec.get("model_filename") == model.name
         and model.is_file() and not model.is_symlink()
         and 0 < model.stat().st_size < 512 * 1024 * 1024
         and sha256_file(model) == rec.get("model_sha256"),
         "saved original brand1 model bytes missing/changed")
    smoke = receipt.get("smoke")
    need(isinstance(smoke, dict)
         and smoke.get("trusted_local_model_execution") is True
         and smoke.get("normal_calibration_scores_recomputed") == 59
         and smoke.get("external_fault_evs_scored") == 0,
         "original development-only inference smoke proof missing")
    return {"status": "BRAND1_ORIGINAL_SOURCE_SAVED_BYTES_REATTESTED",
            "source_development_evs": 198, "training_evs": 139,
            "normal_only_calibration_evs": 59,
            "original_brand1_archive_sha256": source["sha256"],
            "model_sha256": rec["model_sha256"],
            "independent_fault_validation": False,
            "full_three_profile_fit": False}


def trusted_local_smoke(output, plan, rec):
    """Only load joblib generated moments ago inside THIS same fit operation."""
    spec, _, frame, fit, cal = plan
    out = Path(output)
    path = out / rec["model_filename"]
    need(sha256_file(path) == rec["model_sha256"],
         "freshly fitted model was modified before trusted smoke")
    cache_path = out / "_private_raw_feature_cache" / (SOURCE + ".npz")
    need(sha256_file(cache_path) == rec["response_cache_sha256"],
         "fresh response cache was modified before smoke")
    with np.load(cache_path, allow_pickle=False) as raw:
        X, Y, cars = design(raw["X"]), raw["Y"], raw["car"]
    response, _ = response_bundle(
        X, Y, cars, frame.car.to_numpy(),
        set(fit.loc[fit.label == 0, "car"]))
    combined = np.column_stack([
        frame[spec["old_features"]].to_numpy(dtype=float), response,
    ])
    model = joblib.load(path)
    need(isinstance(model, dict)
         and model.get("source_profile") == SOURCE
         and model.get("method") == METHOD
         and model.get("threshold") == rec["threshold"]
         and model.get("input_feature_names") ==
             list(spec["old_features"]) + list(model["normal_response"]["response_feature_names"]),
         "newly trained brand1 joblib method/threshold/features differ")
    probs = np.asarray(model["model"].predict_proba(combined[cal.index])[:, 1], dtype=float)
    need(probs.shape == (59,) and bool(np.isfinite(probs).all())
         and np.allclose(probs, rec["normal_calibration_scores"],
                         atol=1e-12, rtol=1e-12),
         "saved brand1 model fails original normal-calibration replay")
    return {"trusted_local_model_execution": True,
            "normal_calibration_scores_recomputed": 59,
            "external_fault_evs_scored": 0}


def build(output, raw_dir, *, download=False):
    """Never overwrites frozen experiments or existing saved model directories."""
    plan = canonical_plan()
    out, raw = Path(output), Path(raw_dir)
    resolved_out, resolved_raw = out.resolve(), raw.resolve()
    need(not out.exists() and not out.is_symlink(), "existing candidate folder refused")
    need(not resolved_out.is_relative_to(PROJECT.resolve())
         and not resolved_out.is_relative_to(resolved_raw)
         and not resolved_raw.is_relative_to(resolved_out),
         "new candidate output must be outside repository and original source tree")
    if download:
        fetch_to_directory(raw, [original_manifest_record()])
    original = verified_original(raw)
    out.mkdir(parents=True, exist_ok=False)
    try:
        cache = out / "_private_raw_feature_cache"
        cache.mkdir()
        spec, selected, _, _, _ = plan
        rec = fit_profile(SOURCE, selected, spec, raw_dir=raw,
                          cache=cache, out=out)
        need(rec["method"] == METHOD and
             isinstance(rec["response_cache_sha256"], str)
             and isinstance(rec["response_cache_metadata_sha256"], str),
             "frozen brand1 response model was not actually fitted")
        smoke = trusted_local_smoke(out, plan, rec)
        result = {
            "schema_version": SCHEMA, "status": STATUS, "candidate": rec,
            "original_archive": original,
            "original_brand1_feature_sha256": ORIGINAL_BRAND1_SHA256,
            "source_selection_sha256": spec["selection_sha256"],
            "protocol_sha256": spec["protocol_sha256"],
            "fit_builder_sha256":
                sha256_file(PROJECT / "scripts" / "fit_battery_v11_final_development.py"),
            "partial_builder_sha256": sha256_file(Path(__file__).resolve()),
            "smoke": smoke, "python": platform.python_version(),
            "numpy": np.__version__, "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__, "joblib": joblib.__version__,
            "original_profile_evs_previously_exposed": True,
            "full_three_profile_fit": False,
            "original_all_three_raw_archives_verified": False,
            "independent_physical_ev_fault_validation": False,
            "external_fault_evs_scored": 0,
            "g5_full_acceptance": False,
            "g6_independent_ev_acceptance": False,
            "production_enabled": False,
        }
        (out / "manifest.json").write_text(
            json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8")
        return inspect_receipt(out, raw, plan=plan)
    except Exception:
        (out / "manifest.json").unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--download-public-original", action="store_true")
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        need(not (args.plan_only and (args.verify_only or args.download_public_original))
             and not (args.verify_only and args.download_public_original),
             "incompatible requested operations")
        if args.plan_only:
            spec, selected, _, fit, cal = canonical_plan()
            result = {"status": "BRAND1_ORIGINAL_PUBLIC_ARCHIVE_PLAN_NO_MODEL",
                      "original_archive_bytes": ORIGINAL_ARCHIVE_BYTES,
                      "selected_method": selected["method"],
                      "fit_evs": len(fit), "calibration_evs": len(cal),
                      "independent_fault_validation": False}
        else:
            need(args.out is not None and args.raw_dir is not None,
                 "--out and --raw-dir are required for fit/verification")
            result = (inspect_receipt(args.out, args.raw_dir)
                      if args.verify_only else
                      build(args.out, args.raw_dir,
                            download=args.download_public_original))
    except (FinalFitError, SourceDownloadError, OSError, ValueError,
            TypeError, KeyError, AssertionError, ImportError) as exc:
        result = {"status": "BLOCKED", "do_not_consume": True,
                  "error_type": type(exc).__name__,
                  "reason": str(exc)[:220] if type(exc) in
                      (FinalFitError, SourceDownloadError) else None,
                  "independent_fault_validation": False}
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 2 if result["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
