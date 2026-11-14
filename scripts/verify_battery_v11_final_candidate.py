"""Read-only manifest and byte attestor for Battery v11 development candidates.

Never loads/unpickles joblib; never executes models or reports fault validation.
The original fitting environment and private archives are optional for a
saved-bundle hash audit, mandatory for an original-source reattestation.
"""
from __future__ import annotations
import argparse
import collections
import csv
import hashlib
import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BATTERY = ROOT / "components" / "battery" / "ev_validation"
PROFILES = ("brand1", "brand2", "brand3")
POLICIES = ("all", "old", "response", "combined")
METHODS = {f"{v}__{a}" for v in ("old", "response", "combined")
           for a in ("et", "logistic")}
BASE = BATTERY / "reports" / "experiments" / "20261105_feature_augmentation_v11"
PROTOCOL = ROOT / "docs" / "battery_v11_final_development_fit_protocol_20261114.json"
MAX_JSON = 4 * 1024 * 1024


class CandidateError(ValueError):
    pass


def need(condition, reason):
    if not condition:
        raise CandidateError(reason)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path):
    path = Path(path)
    need(path.is_file() and not path.is_symlink()
         and 0 < path.stat().st_size <= MAX_JSON,
         "missing unsafe or oversized JSON")
    obj = json.loads(path.read_text(encoding="utf-8"))
    need(isinstance(obj, dict), "unexpected JSON shape")
    return obj


def clean_sha(value):
    return isinstance(value, str) and len(value) == 64 and all(
        x in "0123456789abcdef" for x in value)


def expected_methods_from_saved(battery=BATTERY):
    root = Path(battery)
    where = root / "reports" / "experiments" / "20261105_feature_augmentation_v11"
    hashes = read_json(where / "EVIDENCE_SHA256.json")
    choices = where / "selection.csv"
    need(choices.is_file() and not choices.is_symlink() and
         sha(choices) == hashes.get("selection.csv"),
         "unverified frozen inner choices")
    buckets = {p: collections.Counter() for p in PROFILES}
    seen = set()
    with choices.open(newline="", encoding="utf-8") as fp:
        reader = csv.DictReader(fp)
        need(reader.fieldnames == ["source", "fold", "policy", "method"],
             "invalid original choice columns")
        for row in reader:
            try:
                fold = int(row["fold"])
            except (ValueError, TypeError) as exc:
                raise CandidateError("invalid fold") from exc
            p, pol, method = row["source"], row["policy"], row["method"]
            need(p in PROFILES and pol in POLICIES and method in METHODS
                 and fold in range(5), "unknown frozen choice")
            need(pol == "all" or method.startswith(pol + "__"),
                 "invalid frozen policy family")
            key = (p, pol, fold)
            need(key not in seen, "duplicate frozen choice")
            seen.add(key)
            if pol == "all":
                buckets[p][method] += 1
    need(seen == {(p, pol, fold) for p in PROFILES
                 for pol in POLICIES for fold in range(5)},
         "incomplete frozen choices")
    return {
        p: {"method": sorted(buckets[p], key=lambda m: (-buckets[p][m], m))[0],
            "inner_selection_vote_counts": dict(sorted(buckets[p].items()))}
        for p in PROFILES
    }


def reattest(output_root, *, project=ROOT, raw_dir=None):
    root = Path(output_root)
    need(root.is_dir() and not root.is_symlink(),
         "missing or unsafe final candidate directory")
    need(not (root / "_private_raw_feature_cache").is_symlink(),
         "unsafe fitting cache")
    manifest = read_json(root / "manifest.json")
    need(manifest.get("schema_version") ==
         "healthcar.battery.v11.final_development_candidate.v1"
         and manifest.get("status") ==
         "FITTED_DEVELOPMENT_CANDIDATES_NOT_EXTERNALLY_VALIDATED"
         and manifest.get("original_development_evs") == 347
         and manifest.get("independent_physical_ev_fault_validation") is False
         and manifest.get("external_vehicles_scored") == 0
         and manifest.get("production_enabled") is False
         and manifest.get("g5_full_acceptance") is False
         and manifest.get("g6_independent_ev_acceptance") is False,
         "candidate receipt not a complete development-only fit")
    project = Path(project)
    battery = project / "components" / "battery" / "ev_validation"
    proto = project / "docs" / "battery_v11_final_development_fit_protocol_20261114.json"
    original = battery / "protocols" / "feature_augmentation_v11_freeze.json"
    selection = (battery / "reports" / "experiments" /
                 "20261105_feature_augmentation_v11" / "selection.csv")
    builder = project / "scripts" / "fit_battery_v11_final_development.py"
    for filename, manifest_key in (
        (proto, "protocol_sha256"),
        (original, "original_v11_freeze_sha256"),
        (selection, "source_inner_selection_sha256"),
        (builder, "builder_script_sha256"),
    ):
        need(filename.is_file() and not filename.is_symlink()
             and clean_sha(manifest.get(manifest_key))
             and sha(filename) == manifest[manifest_key],
             "candidate provenance not bound to frozen sources")
    expected = expected_methods_from_saved(battery)
    original_freeze = read_json(original)
    frozen_hashes = original_freeze.get("hashes")
    need(isinstance(frozen_hashes, dict),
         "frozen v11 data hashes missing")
    records = manifest.get("fitted_profiles")
    need(isinstance(records, list) and len(records) == 3,
         "three completed source-specific candidates required")
    seen = set()
    for rec in records:
        need(isinstance(rec, dict) and rec.get("profile") in PROFILES
             and rec["profile"] not in seen, "duplicate or invalid candidate")
        p = rec["profile"]
        seen.add(p)
        method = rec.get("method")
        need(method == expected[p]["method"]
             and rec.get("inner_selection_vote_counts") ==
             expected[p]["inner_selection_vote_counts"]
             and rec.get("method_source") == "frozen_inner_only_plurality_vote",
             "candidate chosen using wrong source method")
        origin_count = {"brand1": 198, "brand2": 49, "brand3": 100}[p]
        feature_dim = 324 if method.startswith("old__") else (
            12 if method.startswith("response__") else 336)
        need(type(rec.get("labeled_development_evs")) is int
             and rec["labeled_development_evs"] == origin_count
             and type(rec.get("training_evs")) is int
             and type(rec.get("normal_calibration_evs")) is int
             and rec["training_evs"] >= 2 and
             rec["normal_calibration_evs"] >= 9
             and rec["training_evs"] + rec["normal_calibration_evs"] ==
             origin_count
             and rec.get("fitted_input_features") == feature_dim
             and rec.get("scientific_ev_acceptance") is False,
             "inconsistent candidate training/calibration counts")
        # Reconstruct exact cohort membership directly from the old SHA-
        # pinned vehicle-level CSV, without executing or unpickling a model.
        csv_rel = "data/processed/" + p + "_vehicle_features.csv"
        original_csv = battery / csv_rel
        need(original_csv.is_file() and not original_csv.is_symlink()
             and sha(original_csv) == frozen_hashes.get(csv_rel),
             "frozen development vehicle data changed")
        with original_csv.open(newline="", encoding="utf-8") as handle:
            table = csv.DictReader(handle)
            need({"car", "label"} <= set(table.fieldnames or ()),
                 "frozen development labels missing")
            rows = [(int(row["car"]), int(row["label"])) for row in table]
            source_labels = dict(rows)
        need(len(rows) == origin_count
             and len(source_labels) == len(rows)
             and set(source_labels.values()) == {0, 1},
             "frozen vehicle identities or binary labels changed")
        trained = rec.get("training_car_ids")
        calibrated = rec.get("normal_calibration_car_ids")
        need(isinstance(trained, list) and isinstance(calibrated, list)
             and all(type(x) is int for x in trained + calibrated)
             and trained == sorted(set(trained))
             and calibrated == sorted(set(calibrated))
             and len(trained) == rec["training_evs"]
             and len(calibrated) == rec["normal_calibration_evs"]
             and set(trained).isdisjoint(calibrated)
             and set(trained) | set(calibrated) == set(source_labels),
             "candidate fit/calibration vehicle membership invalid")
        need(all(source_labels[x] == 0 for x in calibrated),
             "candidate normal-only calibration labels violated")
        positives = sum(source_labels[x] == 1 for x in trained)
        normals = sum(source_labels[x] == 0 for x in trained)
        need(type(rec.get("training_positive_evs")) is int
             and type(rec.get("training_normal_evs")) is int
             and positives > 0 and normals > 0
             and positives == rec["training_positive_evs"]
             and normals == rec["training_normal_evs"],
             "candidate training class balance or counts invalid")
        value = rec.get("threshold")
        need(type(value) is float and math.isfinite(value) and 0 <= value <= 1,
             "invalid candidate normal threshold")
        # Verify calibration threshold and original scores without ever
        # deserializing a model. A score-vector byte hash alone was previously
        # non-auditable because the score values were not saved.
        scores = rec.get("normal_calibration_scores")
        need(isinstance(scores, list)
             and len(scores) == rec["normal_calibration_evs"]
             and all(type(x) is float and math.isfinite(x) and 0 <= x <= 1
                     for x in scores),
             "missing or malformed original normal-only calibration scores")
        raw_scores = struct.pack("<" + "d" * len(scores), *scores)
        need(hashlib.sha256(raw_scores).hexdigest() ==
             rec.get("calibration_score_sha256"),
             "normal-only calibration score vector digest mismatch")
        cutoff_rank = math.ceil((len(scores) + 1) * .9)
        need(cutoff_rank <= len(scores) and
             value == sorted(scores)[cutoff_rank - 1],
             "normal-only empirical 90th cutoff does not match original scores")
        expected_name = p + "_development_candidate.joblib"
        name = rec.get("model_filename")
        need(name == expected_name
             and clean_sha(rec.get("model_sha256"))
             and clean_sha(rec.get("calibration_score_sha256")),
             "candidate binary or calibration digest missing")
        data = root / name
        need(data.is_file() and not data.is_symlink()
             and 0 < data.stat().st_size < 512 * 1024 * 1024
             and sha(data) == rec["model_sha256"],
             "candidate model binary missing, unsafe or modified")
        # The post-fit smoke executes saved response transforms on this
        # source cache. Its exact NPZ *and* JSON metadata bytes must be
        # bound to the original final-fit receipt before any unpickling.
        if method.startswith("old__"):
            need(rec.get("response_cache_sha256") is None
                 and rec.get("response_cache_metadata_sha256") is None,
                 "old-only candidate unexpectedly names a response cache")
        else:
            cache = root / "_private_raw_feature_cache"
            feature_npz = cache / (p + ".npz")
            feature_meta = cache / (p + ".json")
            need(cache.is_dir() and not cache.is_symlink()
                 and feature_npz.is_file() and not feature_npz.is_symlink()
                 and feature_meta.is_file() and not feature_meta.is_symlink(),
                 "source response cache absent or unsafe")
            need(clean_sha(rec.get("response_cache_sha256"))
                 and clean_sha(rec.get("response_cache_metadata_sha256"))
                 and sha(feature_npz) == rec["response_cache_sha256"]
                 and sha(feature_meta) == rec["response_cache_metadata_sha256"],
                 "response cache was changed after original fitting")
            extracted = read_json(feature_meta)
            archive_meta = manifest.get("original_archives_sha256_verified")
            need(isinstance(archive_meta, dict)
                 and isinstance(archive_meta.get(p), dict)
                 and extracted.get("source") == p
                 and extracted.get("cache_sha256") == rec["response_cache_sha256"]
                 and extracted.get("extractor_sha256") ==
                 frozen_hashes.get("scripts/conditional_response_v10.py")
                 and extracted.get("archive_sha256") ==
                 archive_meta[p].get("sha256"),
                 "response cache provenance does not match frozen source")
    need(seen == set(PROFILES), "incomplete candidate set")
    original_sources = manifest.get("original_archives_sha256_verified")
    need(isinstance(original_sources, dict)
         and set(original_sources) == set(PROFILES),
         "source archive evidence incomplete")
    for p, meta in original_sources.items():
        need(isinstance(meta, dict)
             and meta.get("filename") == "battery_" + p + ".tar.gz"
             and type(meta.get("bytes")) is int and meta["bytes"] > 0
             and clean_sha(meta.get("sha256"))
             and meta.get("source_manifest_md5_verified") is True,
             "source archive attestation incomplete")
    source_rechecked = False
    if raw_dir is not None:
        directory = Path(raw_dir)
        need(directory.is_dir() and not directory.is_symlink(),
             "original archives missing")
        manifest_sources = read_json(battery / "data" / "source_audit" / "fault_metadata.json")
        records = {x["name"]: x for x in manifest_sources["files"]}
        for meta in original_sources.values():
            file = directory / meta["filename"]
            need(file.is_file() and not file.is_symlink()
                 and file.stat().st_size == meta["bytes"],
                 "original archive missing or changed")
            md5, s = hashlib.md5(), hashlib.sha256()
            with file.open("rb") as source:
                for buf in iter(lambda: source.read(1048576), b""):
                    md5.update(buf)
                    s.update(buf)
            need(s.hexdigest() == meta["sha256"]
                 and md5.hexdigest() == records[meta["filename"]]["computed_md5"],
                 "original archive content does not match source manifest")
        source_rechecked = True
    return {
        "status": "READ_ONLY_CANDIDATE_BYTES_REATTESTED_NOT_EXTERNAL_VALIDATION",
        "profile_candidates_rehashed": 3,
        "archived_sources_rehashed": source_rechecked,
        "joblib_loaded": False,
        "models_executed": False,
        "external_evs_scored": 0,
        "independent_ev_validation": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--project-root", type=Path, default=ROOT)
    parser.add_argument("--raw-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        result = reattest(args.out, project=args.project_root, raw_dir=args.raw_dir)
    except (CandidateError, ValueError, TypeError, OSError, KeyError, UnicodeError) as exc:
        reason = (str(exc).replace("\r", " ").replace("\n", " ")[:240]
                  if type(exc) is CandidateError else None)
        result = {"status": "FAILED_CLOSED", "do_not_consume": True,
                  "error_type": type(exc).__name__, "reason": reason,
                  "independent_ev_validation": False}
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["status"].startswith("READ_ONLY_CANDIDATE_BYTES") else 2


if __name__ == "__main__":
    raise SystemExit(main())
