"""Synthetic audit tests: no unpickling and no independent EV PASS."""
import csv
import hashlib
import importlib.util
import json
import struct
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/verify_battery_v11_final_candidate.py"
spec = importlib.util.spec_from_file_location("battery_final_receipt", SCRIPT)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def build_fixture(tmp_path):
    project = tmp_path / "repo"
    frozen = project / "components/battery/ev_validation"
    doc = project / "docs"
    doc.mkdir(parents=True)
    original = frozen / "protocols/feature_augmentation_v11_freeze.json"
    original.parent.mkdir(parents=True)
    original.write_text('{"stage":"DEVELOPMENT_ONLY"}')
    proto = doc / "battery_v11_final_development_fit_protocol_20261114.json"
    proto.write_text('{"external_test_labels_accessed":false}')
    builder = project / "scripts/fit_battery_v11_final_development.py"
    builder.parent.mkdir(parents=True)
    builder.write_text("# trusted pinned fitting source fixture\\n")
    evidence = frozen / "reports/experiments/20261105_feature_augmentation_v11"
    evidence.mkdir(parents=True)
    choices = []
    for p in check.PROFILES:
        for f in range(5):
            for policy in check.POLICIES:
                choices.append({"source": p, "fold": f, "policy": policy,
                                "method": "old__et" if policy == "all"
                                          else policy + "__et"})
    selected = evidence / "selection.csv"
    with selected.open("w", newline="") as file:
        writer = csv.DictWriter(file,
                                fieldnames=["source", "fold", "policy", "method"])
        writer.writeheader()
        writer.writerows(choices)
    (evidence / "EVIDENCE_SHA256.json").write_text(json.dumps({
        "selection.csv": check.sha(selected)}))
    output = tmp_path / "research-output"
    output.mkdir()
    records = []
    sources = {}
    hashes = {}
    for p, n in (("brand1", 198), ("brand2", 49), ("brand3", 100)):
        # Use a real (synthetic) profile CSV for independent membership
        # verification, rather than trusting only manuscript counts.
        csv_rel = "data/processed/" + p + "_vehicle_features.csv"
        csv_path = frozen / csv_rel
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        identifiers = list(range(1000, 1000 + n))
        with csv_path.open("w", newline="", encoding="utf-8") as output_csv:
            writer = csv.DictWriter(output_csv, fieldnames=["car", "label"])
            writer.writeheader()
            writer.writerows({"car": car, "label": int(i < 6)}
                             for i, car in enumerate(identifiers))
        hashes[csv_rel] = check.sha(csv_path)
        name = p + "_development_candidate.joblib"
        (output / name).write_bytes(("test_only_" + p).encode())
        synthetic_calibration_scores = [0.05] * 11 + [0.55]
        synthetic_calibration_sha = hashlib.sha256(
            struct.pack("<12d", *synthetic_calibration_scores)).hexdigest()
        records.append({
            "profile": p, "method": "old__et",
            "inner_selection_vote_counts": {"old__et": 5},
            "method_source": "frozen_inner_only_plurality_vote",
            "labeled_development_evs": n,
            "training_evs": n - 12,
            "normal_calibration_evs": 12,
            "training_car_ids": identifiers[:-12],
            "normal_calibration_car_ids": identifiers[-12:],
            "training_positive_evs": 6,
            "training_normal_evs": n - 18,
            "fitted_input_features": 324,
            "scientific_ev_acceptance": False,
            "threshold": 0.55,
            "model_filename": name,
            "model_sha256": check.sha(output / name),
            "calibration_score_sha256": synthetic_calibration_sha,
            "normal_calibration_scores": synthetic_calibration_scores,
        })
        sources[p] = {"filename": "battery_" + p + ".tar.gz",
                      "bytes": 1234, "sha256": "a" * 64,
                      "source_manifest_md5_verified": True}
    original.write_text(json.dumps({"stage": "DEVELOPMENT_ONLY",
                                   "hashes": hashes}))
    manifest = {
        "schema_version": "healthcar.battery.v11.final_development_candidate.v1",
        "status": "FITTED_DEVELOPMENT_CANDIDATES_NOT_EXTERNALLY_VALIDATED",
        "original_development_evs": 347,
        "fitted_profiles": records,
        "original_archives_sha256_verified": sources,
        "protocol_sha256": check.sha(proto),
        "original_v11_freeze_sha256": check.sha(original),
        "source_inner_selection_sha256": check.sha(selected),
        "builder_script_sha256": check.sha(builder),
        "independent_physical_ev_fault_validation": False,
        "external_vehicles_scored": 0, "production_enabled": False,
        "g5_full_acceptance": False, "g6_independent_ev_acceptance": False,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return project, output


def edit_manifest(out, func):
    file = out / "manifest.json"
    data = json.loads(file.read_text())
    func(data)
    file.write_text(json.dumps(data, indent=2))


def test_complete_three_profile_receipt_is_byte_verified_without_unpickling(tmp_path):
    project, out = build_fixture(tmp_path)
    result = check.reattest(out, project=project)
    assert result["profile_candidates_rehashed"] == 3
    assert result["joblib_loaded"] is False
    assert result["independent_ev_validation"] is False
    assert result["archived_sources_rehashed"] is False


@pytest.mark.parametrize("field,value", [
    ("status", "EXTERNAL_EV_PASS"),
    ("independent_physical_ev_fault_validation", True),
    ("external_vehicles_scored", 1),
    ("production_enabled", True),
    ("g5_full_acceptance", True),
    ("g6_independent_ev_acceptance", True),
])
def test_any_scientific_promotion_is_rejected(tmp_path, field, value):
    project, out = build_fixture(tmp_path)
    edit_manifest(out, lambda d: d.update({field: value}))
    with pytest.raises(check.CandidateError):
        check.reattest(out, project=project)


@pytest.mark.parametrize("mutate", [
    lambda d: d["fitted_profiles"].pop(),
    lambda d: d["fitted_profiles"][0].update(method="combined__et"),
    lambda d: d["fitted_profiles"][0].update(threshold=1.5),
    lambda d: d["fitted_profiles"][0].update(normal_calibration_evs=0),
    lambda d: d["fitted_profiles"][1].update(training_evs=48),
    lambda d: d["fitted_profiles"][1].update(model_filename="../fake"),
    lambda d: d["fitted_profiles"][2].update(fitted_input_features=336),
    lambda d: d["fitted_profiles"][2].update(scientific_ev_acceptance=True),
    lambda d: d["fitted_profiles"][2].update(inner_selection_vote_counts={"old__et": 4}),
])
def test_model_selection_or_calibration_attestation_tampering_fails(tmp_path, mutate):
    project, out = build_fixture(tmp_path)
    edit_manifest(out, mutate)
    with pytest.raises(check.CandidateError):
        check.reattest(out, project=project)


def test_model_binary_changed_after_fit_fails(tmp_path):
    project, out = build_fixture(tmp_path)
    with (out / "brand3_development_candidate.joblib").open("ab") as file:
        file.write(b"modified")
    with pytest.raises(check.CandidateError, match="model binary"):
        check.reattest(out, project=project)


def test_missing_manifest_after_interrupted_fit_fails(tmp_path):
    project, out = build_fixture(tmp_path)
    (out / "manifest.json").unlink()
    with pytest.raises(check.CandidateError, match="JSON"):
        check.reattest(out, project=project)


def test_frozen_inner_choice_modified_after_fit_fails(tmp_path):
    project, out = build_fixture(tmp_path)
    path = (project / "components/battery/ev_validation/reports/"
            "experiments/20261105_feature_augmentation_v11/selection.csv")
    path.write_bytes(path.read_bytes() + b"bad")
    with pytest.raises(check.CandidateError):
        check.reattest(out, project=project)


def test_cli_returns_nonzero_without_complete_receipt(tmp_path, capsys):
    project, out = build_fixture(tmp_path)
    (out / "brand2_development_candidate.joblib").unlink()
    assert check.main(["--project-root", str(project), "--out", str(out)]) == 2
    obj = json.loads(capsys.readouterr().out)
    assert obj["do_not_consume"] is True
    assert obj["independent_ev_validation"] is False


def test_symlinked_model_is_not_trusted(tmp_path):
    project, out = build_fixture(tmp_path)
    path = out / "brand2_development_candidate.joblib"
    copy = out / "copy.joblib"
    copy.write_bytes(path.read_bytes())
    path.unlink()
    try:
        path.symlink_to(copy)
    except (NotImplementedError, OSError):
        pytest.skip("symlink creation not supported")
    with pytest.raises(check.CandidateError, match="model binary"):
        check.reattest(out, project=project)



def test_changed_original_fitting_code_fails_read_only_attestation(tmp_path):
    project, out = build_fixture(tmp_path)
    builder = project / "scripts" / "fit_battery_v11_final_development.py"
    builder.write_bytes(builder.read_bytes() + b"extra")
    with pytest.raises(check.CandidateError, match="provenance"):
        check.reattest(out, project=project)



@pytest.mark.parametrize("problem", [
    "overlap", "omit_vehicle", "false_normal", "false_class_counts",
    "extra_vehicle", "duplicate_car",
])
def test_unsafe_fit_calibration_memberships_rejected_without_unpickling(
    tmp_path, problem
):
    project, out = build_fixture(tmp_path)

    def damage(manifest):
        candidate = manifest["fitted_profiles"][0]
        fit_ids = candidate["training_car_ids"]
        cal_ids = candidate["normal_calibration_car_ids"]
        if problem == "overlap":
            cal_ids[0] = fit_ids[0]
            cal_ids.sort()
        elif problem == "omit_vehicle":
            fit_ids[0] = 999_999
            fit_ids.sort()
        elif problem == "false_normal":
            # Swap two original vehicles so coverage, distinctness and class
            # counts remain plausible, but a known anomaly enters calibration.
            anomaly, normal = fit_ids[0], cal_ids[0]
            fit_ids[0], cal_ids[0] = normal, anomaly
            fit_ids.sort()
            cal_ids.sort()
        elif problem == "false_class_counts":
            candidate["training_positive_evs"] = 1
        elif problem == "extra_vehicle":
            fit_ids.append(999_999)
            candidate["training_evs"] += 1
        else:
            fit_ids[1] = fit_ids[0]
    edit_manifest(out, damage)
    with pytest.raises(check.CandidateError):
        check.reattest(out, project=project)


def test_frozen_development_binary_label_table_modified_after_fit_is_rejected(tmp_path):
    project, out = build_fixture(tmp_path)
    csv_file = (project / "components/battery/ev_validation/data/processed"
                / "brand1_vehicle_features.csv")
    csv_file.write_bytes(csv_file.read_bytes() + b"\n")
    with pytest.raises(check.CandidateError, match="frozen development"):
        check.reattest(out, project=project)



def test_duplicate_original_ev_rows_are_rejected_even_when_sha_manifest_matches(
    tmp_path,
):
    project, out = build_fixture(tmp_path)
    csv_file = (project / "components/battery/ev_validation/data/processed"
                / "brand1_vehicle_features.csv")
    lines = csv_file.read_text(encoding="utf-8").splitlines()
    # Duplicate one real development EV while keeping exactly the original
    # number of rows and independently updating the frozen SHA for this
    # adversarial fixture. A naive dict would silently lose the first row.
    lines[-1] = lines[-2]
    csv_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    freeze = (project / "components/battery/ev_validation/protocols"
              / "feature_augmentation_v11_freeze.json")
    record = json.loads(freeze.read_text(encoding="utf-8"))
    record["hashes"]["data/processed/brand1_vehicle_features.csv"] = check.sha(csv_file)
    freeze.write_text(json.dumps(record), encoding="utf-8")
    edit_manifest(out, lambda manifest: manifest.update(
        original_v11_freeze_sha256=check.sha(freeze)))
    with pytest.raises(check.CandidateError, match="identities or binary labels"):
        check.reattest(out, project=project)


def fixture_with_bound_response_cache(tmp_path):
    """Modify one synthetic old-only profile into a response+old candidate.

    Exercise original-v11 choice binding and the independent read-only
    artifact attestor; no model binaries are ever loaded.
    """
    project,out=build_fixture(tmp_path)
    base=(project/"components/battery/ev_validation")
    selection=base/"reports/experiments/20261105_feature_augmentation_v11/selection.csv"
    with selection.open(newline="",encoding="utf-8") as stream:
        rows=list(csv.DictReader(stream))
    for row in rows:
        if row["source"]=="brand1" and row["policy"]=="all":
            row["method"]="combined__et"
    with selection.open("w",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=["source","fold","policy","method"])
        writer.writeheader();writer.writerows(rows)
    (selection.parent/"EVIDENCE_SHA256.json").write_text(
        json.dumps({"selection.csv":check.sha(selection)}))
    freeze=base/"protocols/feature_augmentation_v11_freeze.json"
    frozen=json.loads(freeze.read_text())
    frozen["hashes"]["scripts/conditional_response_v10.py"]="f"*64
    freeze.write_text(json.dumps(frozen))
    cache=out/"_private_raw_feature_cache"
    cache.mkdir()
    npz=cache/"brand1.npz";npz.write_bytes(b"synthetic_raw_response_arrays_not_unpickled")
    manifest_path=out/"manifest.json"
    manifest=json.loads(manifest_path.read_text())
    metadata=cache/"brand1.json"
    metadata.write_text(json.dumps({
        "source":"brand1",
        "cache_sha256":check.sha(npz),
        "extractor_sha256":"f"*64,
        "archive_sha256":manifest["original_archives_sha256_verified"]["brand1"]["sha256"]
    }))
    rec=manifest["fitted_profiles"][0]
    rec.update(method="combined__et",fitted_input_features=336,
               inner_selection_vote_counts={"combined__et":5},
               response_cache_sha256=check.sha(npz),
               response_cache_metadata_sha256=check.sha(metadata))
    manifest["source_inner_selection_sha256"]=check.sha(selection)
    manifest["original_v11_freeze_sha256"]=check.sha(freeze)
    manifest_path.write_text(json.dumps(manifest))
    return project,out,rec


def test_response_cache_bytes_and_frozen_lineage_reattest_without_unpickling(tmp_path):
    project,out,_=fixture_with_bound_response_cache(tmp_path)
    result=check.reattest(out,project=project)
    assert result["profile_candidates_rehashed"]==3
    assert result["joblib_loaded"] is False
    assert result["independent_ev_validation"] is False


@pytest.mark.parametrize("change",[
    "npz_bytes","metadata_bytes","missing_npz","missing_meta",
    "missing_manifest_npz_sha","missing_manifest_meta_sha",
    "alter_extractor","alter_archive","alter_source"
])
def test_response_cache_mutations_fail_byte_attestation(tmp_path,change):
    project,out,rec=fixture_with_bound_response_cache(tmp_path)
    cache=out/"_private_raw_feature_cache"
    npz=cache/"brand1.npz"
    metadata=cache/"brand1.json"
    if change=="npz_bytes":
        with npz.open("ab") as stream:stream.write(b"tampered")
    elif change=="metadata_bytes":
        with metadata.open("ab") as stream:stream.write(b"tampered")
    elif change=="missing_npz":npz.unlink()
    elif change=="missing_meta":metadata.unlink()
    elif change=="missing_manifest_npz_sha":
        edit_manifest(out,lambda m:m["fitted_profiles"][0].pop("response_cache_sha256"))
    elif change=="missing_manifest_meta_sha":
        edit_manifest(out,lambda m:m["fitted_profiles"][0].pop("response_cache_metadata_sha256"))
    else:
        data=json.loads(metadata.read_text())
        if change=="alter_extractor":data["extractor_sha256"]="0"*64
        if change=="alter_archive":data["archive_sha256"]="0"*64
        if change=="alter_source":data["source"]="brand2"
        metadata.write_text(json.dumps(data))
        edit_manifest(out,lambda m:m["fitted_profiles"][0].update(
            response_cache_metadata_sha256=check.sha(metadata)))
    with pytest.raises(check.CandidateError,match="response cache"):
        check.reattest(out,project=project)


def test_old_only_models_must_not_claim_any_raw_response_cache(tmp_path):
    project,out=build_fixture(tmp_path)
    edit_manifest(out,lambda m:m["fitted_profiles"][0].update(
        response_cache_sha256="a"*64))
    with pytest.raises(check.CandidateError,match="old-only"):
        check.reattest(out,project=project)


def test_verifier_cli_reason_is_safe_for_original_sha_failure(monkeypatch, capsys, tmp_path):
    def fail(*a, **kw):
        raise check.CandidateError("response cache was changed after original fitting\ncheck")
    monkeypatch.setattr(check, "reattest", fail)
    assert check.main(["--out", str(tmp_path)]) == 2
    report=json.loads(capsys.readouterr().out)
    assert report["status"]=="FAILED_CLOSED"
    assert report["reason"]=="response cache was changed after original fitting check"
    assert report["do_not_consume"] is True


def test_verifier_cli_unknown_error_is_not_echoed(monkeypatch, capsys, tmp_path):
    def fail(*a, **kw):
        raise ValueError("PRIVATE_SOURCE_PATH_WAS_NOT_REDACTED")
    monkeypatch.setattr(check, "reattest", fail)
    assert check.main(["--out", str(tmp_path)]) == 2
    report=json.loads(capsys.readouterr().out)
    assert report["reason"] is None
    assert "PRIVATE_SOURCE_PATH_WAS_NOT_REDACTED" not in json.dumps(report)



def test_saved_original_calibration_vector_sha_tamper_is_rejected(tmp_path):
    project,out=build_fixture(tmp_path)
    def mutate(m):
        m["fitted_profiles"][0]["normal_calibration_scores"][0]=0.15
    edit_manifest(out,mutate)
    with pytest.raises(check.CandidateError,match="calibration score vector digest"):
        check.reattest(out,project=project)


def test_cutoff_tamper_detected_even_when_calibration_scores_valid(tmp_path):
    project,out=build_fixture(tmp_path)
    edit_manifest(out,lambda m:m["fitted_profiles"][0].update(threshold=0.41))
    with pytest.raises(check.CandidateError,match="empirical 90th cutoff"):
        check.reattest(out,project=project)


def test_normal_calibration_vector_required_in_manifest(tmp_path):
    project,out=build_fixture(tmp_path)
    edit_manifest(out,lambda m:m["fitted_profiles"][0].pop("normal_calibration_scores"))
    with pytest.raises(check.CandidateError,match="normal-only calibration scores"):
        check.reattest(out,project=project)
