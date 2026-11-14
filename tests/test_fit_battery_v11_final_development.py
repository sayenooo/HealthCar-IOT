"""No-source adversarial tests for the final v11 development fitting protocol.

Synthetic vehicles are not evidence of external EV fault performance.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/fit_battery_v11_final_development.py"
spec = importlib.util.spec_from_file_location("battery_final_dev_fit", SCRIPT)
fit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fit)


def synthetic_choices(methods=None):
    methods = methods or {"brand1": ["old__et"] * 5,
                          "brand2": ["combined__logistic"] * 5,
                          "brand3": ["response__et"] * 5}
    rows = []
    for profile in fit.REQUIRED_PROFILES:
        for fold in range(5):
            for policy in fit.EXPECTED_POLICIES:
                method = (methods[profile][fold] if policy == "all"
                          else policy + "__et")
                rows.append(dict(source=profile, fold=str(fold),
                                 policy=policy, method=method))
    return rows


def test_only_inner_primary_five_choices_control_final_model():
    rows = synthetic_choices({"brand1": ["old__et", "combined__et",
                                        "combined__et", "old__et", "response__et"],
                              "brand2": ["old__logistic"] * 5,
                              "brand3": ["response__et", "combined__logistic",
                                         "response__et", "combined__logistic",
                                         "old__et"]})
    choices = fit.choose_methods(rows)
    assert choices["brand1"]["method"] == "combined__et"  # tied 2:2 lexical
    assert choices["brand2"]["method"] == "old__logistic"
    assert choices["brand3"]["method"] == "combined__logistic"
    assert choices["brand1"]["inner_selection_vote_counts"]["old__et"] == 2


@pytest.mark.parametrize("mutation", [
    lambda rows: rows.pop(),
    lambda rows: rows.append(dict(rows[0])),
    lambda rows: rows[0].update(method="unknown_method"),
    lambda rows: rows[0].update(policy="foreign_cohort"),
    lambda rows: rows[0].update(source="external_source"),
    lambda rows: rows[0].update(fold="5"),
    lambda rows: rows[1].update(method="combined__et"),
])
def test_invalid_or_overwritten_inner_choices_fail_closed(mutation):
    rows = synthetic_choices()
    mutation(rows)
    with pytest.raises(fit.FinalFitError):
        fit.choose_methods(rows)


def test_response_transform_retains_frozen_v11_numerical_parity():
    random = np.random.default_rng(20261114)
    ids = np.arange(100, 116)
    cars = np.repeat(ids, 11)
    X = random.normal(size=(len(cars), 9))
    Y = random.normal(size=(len(cars), 4))
    normals = set(ids[:10])
    features, payload = fit.response_bundle(X, Y, cars, ids, normals)
    assert features.shape == (16, 12)
    assert np.isfinite(features).all()
    assert payload["response_feature_names"] == list(fit.RESPONSE)
    assert payload["normal_target_sd"].shape == (4,)


@pytest.mark.parametrize("type_of_error", ["missing_fit", "missing_vehicle"])
def test_response_transform_rejects_missing_source_coverage(type_of_error):
    cars = np.repeat(np.arange(100, 105), 4)
    X = np.arange(len(cars) * 9, dtype=float).reshape(-1, 9) / 17
    Y = np.arange(len(cars) * 4, dtype=float).reshape(-1, 4) / 23
    ids = np.arange(100, 106) if type_of_error == "missing_vehicle" else np.arange(100, 105)
    normal = {999} if type_of_error == "missing_fit" else {100, 101, 102}
    with pytest.raises(fit.FinalFitError):
        fit.response_bundle(X, Y, cars, ids, normal)


def fake_profile_spec(count):
    return {"old_features": ["x1", "x2"],
            "protocol": {"profile_development_evs": {"brand1": count},
                         "seed": 20261114}}


def test_profile_fit_uses_disjoint_normal_calibration_and_never_claims_pass(tmp_path, monkeypatch):
    num = 40
    origin = tmp_path / "origin"
    data_dir = origin / "data" / "processed"
    data_dir.mkdir(parents=True)
    cars = np.arange(100, 100 + num)
    labels = np.array([1] * 8 + [0] * 32)
    pd.DataFrame({
        "car": cars, "label": labels,
        "x1": np.linspace(-2, 2, num) + labels * .3,
        "x2": np.cos(np.linspace(0, 5, num)),
    }).to_csv(data_dir / "brand1_vehicle_features.csv", index=False)
    monkeypatch.setattr(fit, "BATTERY", origin)
    output = tmp_path / "output"
    output.mkdir()
    cache = tmp_path / "cache"
    cache.mkdir()
    result = fit.fit_profile("brand1",
                             {"method": "old__et", "inner_selection_vote_counts": {"old__et": 5}},
                             fake_profile_spec(num), tmp_path, cache, output)
    assert result["normal_calibration_evs"] >= 9
    assert result["training_evs"] + result["normal_calibration_evs"] == num
    assert result["fitted_input_features"] == 2
    assert len(result["normal_calibration_scores"]) == result["normal_calibration_evs"]
    assert hashlib.sha256(
        np.asarray(result["normal_calibration_scores"], dtype="<f8").tobytes()
    ).hexdigest() == result["calibration_score_sha256"]
    assert result["threshold"] == sorted(result["normal_calibration_scores"])[
        int(np.ceil((result["normal_calibration_evs"]+1)*.9))-1]
    assert result["scientific_ev_acceptance"] is False
    assert (output / "brand1_development_candidate.joblib").exists()
    assert fit.sha256_file(output / result["model_filename"]) == result["model_sha256"]
    with pytest.raises(fit.FinalFitError, match="overwrite"):
        fit.fit_profile("brand1", {"method": "old__et",
                                   "inner_selection_vote_counts": {"old__et": 5}},
                        fake_profile_spec(num), tmp_path, cache, output)


def test_source_archive_preflight_is_byte_and_identity_bound(tmp_path):
    root = tmp_path / "research"
    meta = root / "data" / "source_audit"
    meta.mkdir(parents=True)
    raw = tmp_path / "raw"
    raw.mkdir()
    records = []
    for profile in fit.REQUIRED_PROFILES:
        name = "battery_" + profile + ".tar.gz"
        payload = (profile * 11).encode()
        (raw / name).write_bytes(payload)
        records.append({"name": name, "size": len(payload),
                        "computed_md5": hashlib.md5(payload).hexdigest()})
    (meta / "fault_metadata.json").write_text(json.dumps({"files": records}))
    proof = fit.verify_sources(raw, root)
    assert set(proof) == set(fit.REQUIRED_PROFILES)
    assert all(v["source_manifest_md5_verified"] for v in proof.values())
    (raw / "battery_brand2.tar.gz").write_bytes(b"forged")
    with pytest.raises(fit.FinalFitError):
        fit.verify_sources(raw, root)


def test_preexisting_output_blocks_fit_before_model_execution(tmp_path, monkeypatch):
    output = tmp_path / "exists"
    output.mkdir()
    monkeypatch.setattr(fit, "preflight", lambda: {
        "methods": {}, "protocol": {}, "old_features": []})
    monkeypatch.setattr(fit, "verify_sources", lambda _: {})
    with pytest.raises(fit.FinalFitError, match="already exists"):
        fit.run(raw_dir=tmp_path / "raw", out_dir=output)


def test_cli_without_source_never_reports_training_success(capsys):
    assert fit.main([]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "BLOCKED"
    assert report["independent_ev_validation"] is False
    assert report["models_trained"] is False



def test_candidate_binary_output_cannot_be_inside_git_or_source_archive(tmp_path, monkeypatch):
    project = tmp_path / "project"
    archive = tmp_path / "original_archives"
    project.mkdir()
    archive.mkdir()
    monkeypatch.setattr(fit, "PROJECT", project)
    monkeypatch.setattr(fit, "preflight", lambda: {
        "methods": {}, "protocol": {}, "old_features": []})
    monkeypatch.setattr(fit, "verify_sources", lambda _: {})
    for target in (project / "untracked_models" / "fit",
                   archive / "nested_models"):
        with pytest.raises(fit.FinalFitError, match="outside Git|separate"):
            fit.run(raw_dir=archive, out_dir=target)
        assert not target.exists()



def test_committed_frozen_v11_inner_choices_are_deterministically_source_scoped():
    """One real saved development fixture; never looks at outer predictions."""
    import csv

    saved = (fit.BATTERY / "reports" / "experiments"
             / "20261105_feature_augmentation_v11" / "selection.csv")
    original_hashes = json.loads(
        (saved.parent / "EVIDENCE_SHA256.json").read_text(encoding="utf-8"))
    assert fit.sha256_file(saved) == original_hashes["selection.csv"]
    with saved.open(newline="", encoding="utf-8") as stream:
        chosen = fit.choose_methods(list(csv.DictReader(stream)))
    assert {profile: x["method"] for profile, x in chosen.items()} == {
        "brand1": "combined__et",
        "brand2": "old__et",
        "brand3": "combined__logistic",
    }
    assert all(sum(x["inner_selection_vote_counts"].values()) == 5
               for x in chosen.values())


def test_new_final_fit_receipt_pins_both_response_cache_files(tmp_path,monkeypatch):
    """A combined model cannot be recorded without exact cache byte digests."""
    n=40
    origin=tmp_path/"historical"
    data_dir=origin/"data"/"processed"
    data_dir.mkdir(parents=True)
    cars=np.arange(900,900+n)
    labels=np.asarray([1]*8+[0]*32)
    pd.DataFrame({"car":cars,"label":labels,
                  "x1":np.linspace(-1,1,n)+labels*.3,
                  "x2":np.cos(np.arange(n))}).to_csv(
                      data_dir/"brand1_vehicle_features.csv",index=False)
    monkeypatch.setattr(fit,"BATTERY",origin)
    cache=tmp_path/"cache";cache.mkdir()
    out=tmp_path/"new_candidates";out.mkdir()
    def stub_extract(source,rawdir,cache_dir):
        assert source=="brand1"
        x=np.random.default_rng(9).normal(size=(n*3,6))
        y=np.random.default_rng(7).normal(size=(n*3,4))
        np.savez_compressed(cache_dir/"brand1.npz",
                            car=np.repeat(cars,3),X=x,Y=y,
                            rank=np.arange(n*3))
        (cache_dir/"brand1.json").write_text(
            json.dumps({"source":"brand1","test_fixture":True}))
    def stub_response(X,Y,car,ids,normal):
        assert set(ids)==set(cars)
        return np.random.default_rng(8).normal(size=(n,12)),{
            "synthetic_transform":True}
    monkeypatch.setattr(fit,"extract",stub_extract)
    monkeypatch.setattr(fit,"response_bundle",stub_response)
    rec=fit.fit_profile("brand1",
        {"method":"combined__et",
         "inner_selection_vote_counts":{"combined__et":5}},
        fake_profile_spec(n),tmp_path,cache,out)
    assert rec["fitted_input_features"]==14
    assert len(rec["normal_calibration_scores"])==rec["normal_calibration_evs"]
    assert hashlib.sha256(np.asarray(rec["normal_calibration_scores"],dtype="<f8").tobytes()).hexdigest()==rec["calibration_score_sha256"]
    assert rec["response_cache_sha256"]==fit.sha256_file(cache/"brand1.npz")
    assert rec["response_cache_metadata_sha256"]==fit.sha256_file(cache/"brand1.json")
    assert rec["response_cache_sha256"] != rec["response_cache_metadata_sha256"]
    assert rec["scientific_ev_acceptance"] is False


def test_old_only_fit_does_not_claim_unused_raw_response_cache(tmp_path,monkeypatch):
    n=40
    origin=tmp_path/"historical"
    data_dir=origin/"data"/"processed"
    data_dir.mkdir(parents=True)
    labels=np.array([1]*8+[0]*32)
    pd.DataFrame({"car":np.arange(100,100+n),"label":labels,
                  "x1":np.arange(n)/n,
                  "x2":np.arange(n)**2/n}).to_csv(
                      data_dir/"brand1_vehicle_features.csv",index=False)
    monkeypatch.setattr(fit,"BATTERY",origin)
    out=tmp_path/"models";out.mkdir()
    cache=tmp_path/"cache";cache.mkdir()
    rec=fit.fit_profile("brand1",
        {"method":"old__et","inner_selection_vote_counts":{"old__et":5}},
        fake_profile_spec(n),tmp_path,cache,out)
    assert rec["response_cache_sha256"] is None
    assert rec["response_cache_metadata_sha256"] is None


def test_fit_cli_reason_is_safe_and_actionable_for_our_protocol_failure(
    monkeypatch, capsys
):
    def fail():
        raise fit.FinalFitError("original frozen v11 source altered\nrecheck")
    monkeypatch.setattr(fit, "preflight", fail)
    assert fit.main(["--plan-only"]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "BLOCKED"
    assert report["reason"] == "original frozen v11 source altered recheck"
    assert report["do_not_consume"] is True
    assert report["independent_ev_validation"] is False


def test_fit_cli_redacts_unexpected_library_error_message(monkeypatch, capsys):
    def fail():
        raise ValueError("DO_NOT_DISCLOSE_PRIVATE_VEHICLE_ID")
    monkeypatch.setattr(fit, "preflight", fail)
    assert fit.main(["--plan-only"]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["reason"] is None
    assert "DO_NOT_DISCLOSE_PRIVATE_VEHICLE_ID" not in json.dumps(report)
