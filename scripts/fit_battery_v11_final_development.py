"""Fit source-scoped final-development Battery v11 candidates, without external labels.

Research ONLY. Selection uses frozen v11 inner choices, never outer metric rows.
All original source archives must pass the frozen manifest before any output
is created. New artifacts are never overwritten. No validation PASS is issued.
"""
from __future__ import annotations
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import platform
import sys

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

PROJECT = Path(__file__).resolve().parents[1]
BATTERY = PROJECT / "components" / "battery" / "ev_validation"
sys.path.insert(0, str(BATTERY / "scripts"))

from conditional_response_v10 import extract, design
from develop_profiles_v7 import roles, cut
from feature_augmentation_v11 import (
    METHODS, RESPONSE, estimator, response_features,
)

PROTOCOL_PATH = PROJECT / "docs" / "battery_v11_final_development_fit_protocol_20261114.json"
REQUIRED_PROFILES = ("brand1", "brand2", "brand3")
EXPECTED_POLICIES = ("all", "old", "response", "combined")


class FinalFitError(ValueError):
    """An input changed or a frozen research boundary was violated."""


def require(ok, reason):
    if not ok:
        raise FinalFitError(reason)


def sha256_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as source:
        for data in iter(lambda: source.read(1024 * 1024), b""):
            h.update(data)
    return h.hexdigest()


def load_json(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink()
            and 0 < path.stat().st_size <= 5 * 1024 * 1024,
            "missing or unsafe frozen JSON")
    obj = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(obj, dict), "expected frozen JSON object")
    return obj


def choose_methods(rows):
    """Plurality among five INNER-only primary choices, lexical tie-break."""
    profiles = {}
    seen = set()
    for row in rows:
        require(set(row) == {"source", "fold", "policy", "method"},
                "invalid saved selection columns")
        source, policy, method = row["source"], row["policy"], row["method"]
        try:
            fold = int(row["fold"])
        except (ValueError, TypeError) as exc:
            raise FinalFitError("invalid saved fold") from exc
        require(source in REQUIRED_PROFILES and policy in EXPECTED_POLICIES
                and fold in range(5) and method in METHODS,
                "unexpected saved development choice")
        if policy != "all":
            require(method.startswith(policy + "__"),
                    "saved policy used another representation")
        key = (source, fold, policy)
        require(key not in seen, "duplicate frozen development choice")
        seen.add(key)
        if policy == "all":
            profiles.setdefault(source, []).append(method)
    expected = {(p, f, policy) for p in REQUIRED_PROFILES
                for f in range(5) for policy in EXPECTED_POLICIES}
    require(seen == expected and len(rows) == 60, "incomplete saved selection")
    selected = {}
    for source in REQUIRED_PROFILES:
        counts = collections.Counter(profiles[source])
        require(sum(counts.values()) == 5, "incorrect primary fold count")
        selected[source] = {
            "method": sorted(counts, key=lambda m: (-counts[m], m))[0],
            "inner_selection_vote_counts": dict(sorted(counts.items())),
        }
    return selected


def preflight(root=BATTERY, protocol_path=PROTOCOL_PATH):
    root = Path(root)
    protocol = load_json(protocol_path)
    require(protocol.get("schema_version") ==
            "healthcar.battery.v11.final_development_fit_protocol.v1"
            and protocol.get("status") ==
            "DEVELOPMENT_FINAL_FIT_PROTOCOL_NOT_EXTERNAL_VALIDATION"
            and protocol.get("external_test_labels_accessed") is False
            and protocol.get("outer_predictions_consulted_for_final_selection") is False
            and protocol.get("profiles") == list(REQUIRED_PROFILES)
            and type(protocol.get("seed")) is int
            and protocol.get("seed") == 20261114,
            "development-only fitting protocol changed")

    freeze_path = root / "protocols" / "feature_augmentation_v11_freeze.json"
    freeze = load_json(freeze_path)
    require(freeze.get("stage") == "DEVELOPMENT_ONLY"
            and isinstance(freeze.get("hashes"), dict),
            "original v11 protocol changed")
    for name, digest in freeze["hashes"].items():
        require(isinstance(name, str) and isinstance(digest, str)
                and len(digest) == 64, "invalid v11 source hash entry")
        source = root / name
        require(source.is_file() and not source.is_symlink()
                and sha256_file(source) == digest,
                "original frozen v11 source altered")
    baseline = root / "reports" / "experiments" / "20261105_feature_augmentation_v11"
    checksum = load_json(baseline / "EVIDENCE_SHA256.json")
    for name in ("selection.csv", "summary.json"):
        file = baseline / name
        require(file.is_file() and not file.is_symlink()
                and sha256_file(file) == checksum.get(name),
                "original saved selection evidence altered")
    status = load_json(baseline / "summary.json")
    require(status.get("status") == "NESTED_DEVELOPMENT_ONLY"
            and status.get("source_evs") == 347
            and status.get("independent_final_test") is False
            and status.get("full_battery_ev_validation_passed") is False,
            "old development status altered")
    with (baseline / "selection.csv").open(newline="", encoding="utf-8") as file:
        import csv
        choices = choose_methods(list(csv.DictReader(file)))
    names = json.loads((root / "data" / "processed"
                        / "vehicle_feature_names.json").read_text(encoding="utf-8"))
    require(isinstance(names, list) and len(names) == 324
            and len(set(names)) == 324
            and len(RESPONSE) == 12,
            "unexpected original v11 feature schema")
    return {
        "protocol": protocol,
        "methods": choices,
        "old_features": names,
        "protocol_sha256": sha256_file(protocol_path),
        "original_v11_freeze_sha256": sha256_file(freeze_path),
        "selection_sha256": sha256_file(baseline / "selection.csv"),
    }


def source_archive_digest(path):
    md5, sha = hashlib.md5(), hashlib.sha256()
    with path.open("rb") as file:
        for data in iter(lambda: file.read(1024 * 1024), b""):
            md5.update(data)
            sha.update(data)
    return md5.hexdigest(), sha.hexdigest()


def verify_sources(raw_dir, root=BATTERY):
    raw_dir = Path(raw_dir)
    require(raw_dir.is_dir() and not raw_dir.is_symlink(),
            "original research archive directory missing")
    spec = load_json(root / "data" / "source_audit" / "fault_metadata.json")
    specs = spec.get("files")
    require(isinstance(specs, list), "original archive manifest missing")
    verified = {}
    for source in REQUIRED_PROFILES:
        matches = [x for x in specs if source in x.get("name", "")]
        require(len(matches) == 1, "original archive identity ambiguous")
        record = matches[0]
        name = record["name"]
        require(Path(name).name == name and name.endswith(".tar.gz"),
                "unsafe research archive filename")
        path = raw_dir / name
        require(path.is_file() and not path.is_symlink()
                and path.stat().st_size == record["size"],
                "original archive missing or size changed")
        md5, sha = source_archive_digest(path)
        require(md5 == record["computed_md5"],
                "original research archive hash changed")
        verified[source] = {
            "filename": name, "bytes": path.stat().st_size,
            "sha256": sha, "source_manifest_md5_verified": True,
        }
    return verified


def response_bundle(X, Y, cars, ids, normal_ids):
    """Fit the *same* v11 normal-only Ridge response transform; retain weights."""
    normal_ids = set(normal_ids)
    mask = np.isin(cars, list(normal_ids))
    require(bool(mask.any()), "no normal fit snippets")
    unique, n = np.unique(cars[mask], return_counts=True)
    require(set(unique) == normal_ids, "normal FIT EV lost all clean snippets")
    counts = dict(zip(unique, n))
    w = np.array([1 / counts[x] for x in cars[mask]], dtype=float)
    w *= len(w) / w.sum()
    scaler = StandardScaler().fit(X[mask], sample_weight=w)
    z = scaler.transform(X)
    model = Ridge(alpha=10.).fit(z[mask], Y[mask], sample_weight=w)
    avg = np.average(Y[mask], axis=0, weights=w)
    sd = np.maximum(np.sqrt(np.average((Y[mask] - avg)**2,
                                       axis=0, weights=w)), 1e-6)
    diff = np.abs(Y - model.predict(z)) / sd
    rows = []
    for car in ids:
        sample = diff[cars == car]
        require(len(sample) > 0, "vehicle without valid raw response snippets")
        row = []
        for idx in range(4):
            col = sample[:, idx]
            row.extend([np.median(col), np.quantile(col, .9),
                        np.sort(col)[-max(1, math.ceil(.1 * len(col))):].mean()])
        rows.append(row)
    features = np.asarray(rows, dtype=float)
    # Compare against the original frozen function, not our own test oracle.
    reference = response_features(X, Y, cars, ids, normal_ids)
    require(features.shape == reference.shape and
            np.allclose(features, reference, atol=1e-10, rtol=1e-10),
            "response features deviate from frozen v11 implementation")
    return features, {
        "scaler": scaler, "ridge": model, "normal_target_sd": sd,
        "response_feature_names": list(RESPONSE),
    }


def fit_profile(source, selected, spec, raw_dir, cache, out):
    frame = pd.read_csv(BATTERY / "data" / "processed"
                        / (source + "_vehicle_features.csv"))
    frame = frame.sort_values("car").reset_index(drop=True)
    count = spec["protocol"]["profile_development_evs"][source]
    require(len(frame) == count and frame.car.nunique() == count
            and set(frame.label.astype(int).unique()) == {0, 1},
            "frozen profile is incomplete")
    old = frame[spec["old_features"]].to_numpy(dtype=float)
    require(np.isfinite(old).all(), "nonfinite historic features")
    fit, cal = roles(frame, spec["protocol"]["seed"] +
                     REQUIRED_PROFILES.index(source))
    fit_ids, cal_ids = set(fit.car), set(cal.car)
    require(fit_ids.isdisjoint(cal_ids) and
            fit_ids | cal_ids == set(frame.car)
            and (cal.label == 0).all()
            and fit.label.nunique() == 2,
            "final normal-only calibration isolation failed")
    method = selected["method"]
    require(method in METHODS, "selected method changed")
    transformer = None
    if method.startswith("old__"):
        feature_matrix = old
        names = spec["old_features"]
    else:
        # extract() is original source reader and performs its own pinned
        # cache + source provenance checks. Output cache is brand-new.
        extract(source, raw_dir, cache)
        with np.load(cache / (source + ".npz"), allow_pickle=False) as data:
            X = design(data["X"])
            Y, cars = data["Y"], data["car"]
        response, transformer = response_bundle(
            X, Y, cars, frame.car.to_numpy(),
            set(fit.loc[fit.label == 0, "car"]))
        feature_matrix = (response if method.startswith("response__")
                          else np.column_stack([old, response]))
        names = (list(RESPONSE) if method.startswith("response__")
                 else list(spec["old_features"]) + list(RESPONSE))
    require(feature_matrix.shape == (count, len(names))
            and np.isfinite(feature_matrix).all(),
            "final input features invalid")
    model = estimator(method).fit(feature_matrix[fit.index], fit.label)
    calibration_scores = model.predict_proba(feature_matrix[cal.index])[:, 1]
    require(np.isfinite(calibration_scores).all()
            and len(calibration_scores) == len(cal)
            and len(cal) >= 9, "invalid normal-only calibration")
    threshold = float(cut(calibration_scores))
    require(np.isfinite(threshold) and 0 <= threshold <= 1,
            "unusable normal-calibrated threshold")
    payload = {
        "model": model, "normal_response": transformer,
        "source_profile": source, "old_feature_names": list(spec["old_features"]),
        "method": method, "input_feature_names": names,
        "threshold": threshold, "decision": "strict_gt",
        "scope": "source_profile_development_only_not_external_ev_validated",
    }
    destination = out / (source + "_development_candidate.joblib")
    require(not destination.exists(), "refuse candidate overwrite")
    joblib.dump(payload, destination, compress=3)
    # Anonymized source-scoped car IDs are part of the scientific receipt:
    # an independent byte attestor can prove fit/calibration disjointness,
    # full development coverage and normal-only threshold calibration.
    fit_ids_sorted = sorted(int(car) for car in fit.car)
    cal_ids_sorted = sorted(int(car) for car in cal.car)
    require(not set(fit_ids_sorted) & set(cal_ids_sorted)
            and len(fit_ids_sorted) == len(fit)
            and len(cal_ids_sorted) == len(cal),
            "fit/calibration vehicle receipt invalid")
    return {
        "profile": source,
        "method": method,
        "training_car_ids": fit_ids_sorted,
        "normal_calibration_car_ids": cal_ids_sorted,
        "training_positive_evs": int((fit.label == 1).sum()),
        "training_normal_evs": int((fit.label == 0).sum()),
        "training_evs": len(fit),
        "normal_calibration_evs": len(cal),
        "labeled_development_evs": count,
        "fitted_input_features": len(names),
        "threshold": threshold,
        "model_filename": destination.name,
        "model_sha256": sha256_file(destination),
        "calibration_score_sha256": hashlib.sha256(
            np.asarray(calibration_scores, dtype="<f8").tobytes()).hexdigest(),
        # Preserve the actual original normal-only score vector in the
        # calibration-car order. Recomputed probabilities can differ by a
        # final IEEE-754 bit after joblib reload / BLAS; the byte attestor
        # validates this original vector exactly while executable smoke
        # checks the rescored values within a tight numeric tolerance.
        "normal_calibration_scores": [
            float(score) for score in calibration_scores
        ],
        # Bind the exact raw-source response cache used at fitting to the
        # final manifest. Previous receipts hashed saved models but NOT
        # these intermediate NPZ/JSON bytes used by the post-fit smoke.
        "response_cache_sha256": (
            sha256_file(cache / (source + ".npz"))
            if transformer is not None else None),
        "response_cache_metadata_sha256": (
            sha256_file(cache / (source + ".json"))
            if transformer is not None else None),
        "method_source": "frozen_inner_only_plurality_vote",
        "inner_selection_vote_counts": selected["inner_selection_vote_counts"],
        "scientific_ev_acceptance": False,
    }


def run(*, raw_dir, out_dir):
    spec = preflight()
    originals = verify_sources(raw_dir)
    out = Path(out_dir)
    require(not out.exists() and not out.is_symlink(),
            "candidate output already exists; do not overwrite")
    output_path = out.resolve()
    source_path = Path(raw_dir).resolve()
    project_path = PROJECT.resolve()
    require(output_path != source_path
            and not output_path.is_relative_to(source_path)
            and not source_path.is_relative_to(output_path),
            "output must be separate from original archive tree")
    require(not output_path.is_relative_to(project_path),
            "fitted model binaries must be outside Git repository")
    out.mkdir(parents=True, exist_ok=False)
    cache = out / "_private_raw_feature_cache"
    cache.mkdir()
    artifacts = []
    for source in REQUIRED_PROFILES:
        artifacts.append(fit_profile(source, spec["methods"][source],
                                     spec, raw_dir, cache, out))
    # The cache is a private research intermediate; do not rebrand it as
    # an external test. Keep it for reproducibility with full source hashes.
    result = {
        "schema_version": "healthcar.battery.v11.final_development_candidate.v1",
        "status": "FITTED_DEVELOPMENT_CANDIDATES_NOT_EXTERNALLY_VALIDATED",
        "original_development_evs": 347,
        "fitted_profiles": artifacts,
        "original_archives_sha256_verified": originals,
        "protocol_sha256": spec["protocol_sha256"],
        "original_v11_freeze_sha256": spec["original_v11_freeze_sha256"],
        "source_inner_selection_sha256": spec["selection_sha256"],
        "builder_script_sha256": sha256_file(Path(__file__).resolve()),
        "python": platform.python_version(),
        "numpy": np.__version__, "pandas": pd.__version__,
        "scikit_learn": sklearn.__version__, "joblib": joblib.__version__,
        "independent_physical_ev_fault_validation": False,
        "external_vehicles_scored": 0,
        "g5_full_acceptance": False, "g6_independent_ev_acceptance": False,
        "production_enabled": False,
        "limitations": [
            "Every development EV has already been disclosed.",
            "Methods were selected from inner decisions, not external outcomes.",
            "No verified transfer of source-specific profiles to new fleet.",
            "No external independent fault labels or fault event timing tested.",
        ],
    }
    # Final marker is created only after all three profile artifacts exist.
    (out / "manifest.json").write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.plan_only:
            p = preflight()
            result = {
                "status": "DEVELOPMENT_ONLY_INNER_SELECTION_PLAN",
                "profile_methods": p["methods"],
                "source_development_evs": 347,
                "models_trained": False,
                "independent_ev_validation": False,
            }
        else:
            require(args.raw_dir is not None and args.out is not None,
                    "--raw-dir and --out are required for actual fitting")
            result = run(raw_dir=args.raw_dir, out_dir=args.out)
    except (FinalFitError, ValueError, TypeError, OSError,
            KeyError, ImportError, AssertionError) as exc:
        # No private source path, labels or stack traces in public gate output.
        # If fitting started, a partial model/cache can remain on disk,
        # but there is no complete manifest and it must not be consumed.
        fit_attempted = args.raw_dir is not None and args.out is not None
        # Only our explicitly curated protocol exceptions have safe,
        # actionable messages. Never echo unknown library exceptions:
        # they may embed private paths, vehicle identifiers or data.
        reason = (str(exc).replace("\r", " ").replace("\n", " ")[:240]
                  if type(exc) is FinalFitError else None)
        result = {"status": "BLOCKED", "do_not_consume": True,
                  "error_type": type(exc).__name__, "reason": reason,
                  "independent_ev_validation": False,
                  "models_trained": None if fit_attempted else False,
                  "complete_manifest_created": False,
                  "partial_output_may_exist": fit_attempted}
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0 if result["status"] in (
        "DEVELOPMENT_ONLY_INNER_SELECTION_PLAN",
        "FITTED_DEVELOPMENT_CANDIDATES_NOT_EXTERNALLY_VALIDATED") else 2


if __name__ == "__main__":
    raise SystemExit(main())
