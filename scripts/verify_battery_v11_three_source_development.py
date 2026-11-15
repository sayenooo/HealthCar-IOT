"""Read-only composition of THREE original-source Battery v11 development models.

The two source-response profiles (brand1+brand3) need their ORIGINAL publisher
archives. The original inner-selected brand2 old-only method needs NO raw archive.
This receipt never makes independent EV fault, canonical 3-raw or G5/G6 PASS.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import fit_battery_v11_brand1_public_only as brand1
import fit_battery_v11_brand2_processed_only as brand2
import fit_battery_v11_brand3_public_only as brand3

SCHEMA = "healthcar.battery.v11.three_source_development_replay.v1"
STATUS = "THREE_SOURCE_SCOPED_DEVELOPMENT_CANDIDATES_REATTESTED_NOT_EV_VALIDATION"
PROFILES = ("brand1", "brand2", "brand3")
EXPECTED = {
    "brand1": ("BRAND1_ORIGINAL_SOURCE_SAVED_BYTES_REATTESTED", 198, 139, 59),
    "brand2": ("BRAND2_PROCESSED_ONLY_SAVED_BYTES_REATTESTED", 49, 37, 12),
    "brand3": ("BRAND3_ORIGINAL_SOURCE_SAVED_BYTES_REATTESTED", 100, 68, 32),
}
REPO = Path(__file__).resolve().parents[1]


class TrioEvidenceError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise TrioEvidenceError(message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def no_duplicate_keys(pairs):
    obj = {}
    for k, v in pairs:
        need(k not in obj, "duplicate key in trio evidence JSON")
        obj[k] = v
    return obj


def no_nonfinite(value):
    raise TrioEvidenceError("nonfinite value in trio evidence JSON: " + value)


def json_receipt(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink()
         and 0 < path.stat().st_size < 1024 * 1024,
         "missing or unsafe saved trio/partial manifest")
    try:
        obj = json.loads(path.read_text(encoding="utf-8"),
                         object_pairs_hook=no_duplicate_keys,
                         parse_constant=no_nonfinite)
    except (OSError, ValueError, UnicodeError) as exc:
        raise TrioEvidenceError("unreadable or ambiguous research receipt") from exc
    need(isinstance(obj, dict), "research evidence must be a JSON object")
    return obj


def collect(outputs, originals):
    """Re-run each ORIGINAL source-specific verifier; NEVER unpickle joblib."""
    need(set(outputs) == set(PROFILES) and
         set(originals) == {"brand1", "brand3"},
         "expected three distinct output folders and two raw-source folders")
    locations = [Path(outputs[k]) for k in PROFILES] + [
        Path(originals[k]) for k in ("brand1", "brand3")]
    need(all(p.is_dir() and not p.is_symlink() for p in locations),
         "missing or symlinked source/model folder")
    resolved = [p.resolve() for p in locations]
    # The two original tar.gz files MAY legitimately live in the same
    # source-only folder, but no model directory may overlap another model
    # directory or any source directory.
    models, raw_dirs = resolved[:3], resolved[3:]
    need(len(set(models)) == 3 and
         all(i == j or not (p.is_relative_to(q) or q.is_relative_to(p))
             for i, p in enumerate(models) for j, q in enumerate(models)) and
         all(not (m.is_relative_to(raw) or raw.is_relative_to(m))
             for m in models for raw in raw_dirs),
         "separate source and model destinations required")
    for out in resolved[:3]:
        need(not out.is_relative_to(REPO.resolve()),
             "research model output may not be inside Git repository")

    results = {
        "brand1": brand1.inspect_receipt(outputs["brand1"], originals["brand1"]),
        "brand2": brand2.inspect_receipt(outputs["brand2"]),
        "brand3": brand3.inspect_receipt(outputs["brand3"], originals["brand3"]),
    }
    bind = {}
    total = 0
    for profile in PROFILES:
        result = results[profile]
        status, count, train, cal = EXPECTED[profile]
        need(isinstance(result, dict) and result.get("status") == status
             and result.get("full_three_profile_fit") is False,
             "one partial candidate did not pass its own source verifier")
        available = (
            result.get("source_development_evs", result.get("original_development_evs")))
        train_actual = result.get("training_evs", 37 if profile == "brand2" else None)
        cal_actual = result.get("normal_only_calibration_evs", result.get("calibration_evs"))
        need(available == count and train_actual == train and cal_actual == cal
             and result.get("model_sha256") and
             len(result["model_sha256"]) == 64,
             "frozen development denominator or model fingerprint differs")
        original = json_receipt(Path(outputs[profile]) / "manifest.json")
        need(original.get("g5_full_acceptance") is False
             and original.get("g6_independent_ev_acceptance") is False
             and original.get("independent_physical_ev_fault_validation") is False,
             "one partial model claims unsupported scientific acceptance")
        bind[profile] = {
            "source": profile, "development_vehicles": count,
            "fit_vehicles": train, "normal_calibration_vehicles": cal,
            "partial_manifest_sha256": digest(Path(outputs[profile]) / "manifest.json"),
            "model_sha256": result["model_sha256"],
            "original_archive_sha256": (
                result["original_" + profile + "_archive_sha256"]
                if profile != "brand2" else None),
            "original_raw_archive_required": profile != "brand2",
            "source_profile_scientific_validation": False,
        }
        total += count
    need(total == 347, "frozen original 347 EV denominator changed")
    return {
        "schema_version": SCHEMA,
        "status": STATUS,
        "development_vehicles_total": 347,
        "verified_source_profile_count": 3,
        "profiles": bind,
        "assembler_sha256": digest(Path(__file__).resolve()),
        "canonical_three_archive_fit_executed": False,
        "raw_brand2_archive_claimed": False,
        "all_original_development_vehicles_previously_exposed": True,
        "independent_physical_ev_fault_validation": False,
        "external_fault_evs_scored": 0,
        "battery_ev_validation_passed": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
        "production_enabled": False,
        "scope": "source-separated development-only replay, not external vehicle evaluation",
    }


def attestation(outputs, originals, receipt_path, *, verify_only=False):
    """A receipt becomes visible only after all 3 original SHA guards succeed."""
    path = Path(receipt_path)
    if not verify_only:
        need(not path.exists() and not path.is_symlink(),
             "refuse overwrite of existing trio acceptance receipt")
        need(path.parent.is_dir() and not path.parent.is_symlink(),
             "trio receipt parent missing or unsafe")
        output_parents = [Path(outputs[p]).resolve() for p in PROFILES]
        raw_parents = [Path(originals[p]).resolve() for p in ("brand1", "brand3")]
        need(not path.resolve().is_relative_to(REPO.resolve())
             and not any(path.resolve().is_relative_to(x) for x in
                         output_parents + raw_parents),
             "trio receipt cannot be inside source/model/Git folder")
    expected = collect(outputs, originals)
    if verify_only:
        actual = json_receipt(path)
        need(actual == expected,
             "saved trio receipt does not match independently rehashed original models")
        return {"status": STATUS, "three_partial_models_byte_reverified": True,
                "models_loaded_or_unpickled": False,
                "independent_physical_ev_fault_validation": False,
                "g5_full_acceptance": False, "g6_independent_ev_acceptance": False}
    # Save exactly once, after all three independently reverified candidates.
    with path.open("x", encoding="utf-8") as fh:
        fh.write(json.dumps(expected, indent=2, sort_keys=True,
                            allow_nan=False) + "\n")
    return {"status": STATUS, "receipt_sha256": digest(path),
            "three_partial_models_byte_reverified": True,
            "models_loaded_or_unpickled": False,
            "independent_physical_ev_fault_validation": False,
            "g5_full_acceptance": False, "g6_independent_ev_acceptance": False}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for key in PROFILES:
        p.add_argument("--" + key + "-out", type=Path, required=True)
    for key in ("brand1", "brand3"):
        p.add_argument("--" + key + "-raw", type=Path, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    args = p.parse_args(argv)
    outputs = {key: getattr(args, key + "_out") for key in PROFILES}
    originals = {key: getattr(args, key + "_raw")
                 for key in ("brand1", "brand3")}
    try:
        result = attestation(outputs, originals, args.receipt,
                             verify_only=args.verify_only)
        status = 0
    except (TrioEvidenceError, ValueError, TypeError,
            OSError, KeyError, AssertionError) as exc:
        result = {"status": "BLOCKED", "do_not_consume": True,
                  "reason": str(exc)[:220] if type(exc) is TrioEvidenceError else None,
                  "error_type": type(exc).__name__,
                  "battery_ev_validation_passed": False,
                  "g5_full_acceptance": False, "g6_independent_ev_acceptance": False}
        status = 2
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
