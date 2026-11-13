"""Canonical G5 entrypoint protects original archives and result acceptance."""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from run_g5_canonical import execute


def ok():
    return dict(status="ready",original_sources_verified=True,
                verified_original_package_count=5,python_supported=True,
                issues=[],do_not_consume=False)


def test_bad_environment_never_invokes_runner_or_allocates_output(tmp_path):
    output=tmp_path/"never_created"
    def denied(_):
        return {**ok(), "status":"blocked","issues":["dependency_mismatch:pyarrow"],
                "do_not_consume":True}
    def forbidden(*_args,**_kwargs):
        raise AssertionError("source models must not execute")
    result=execute("scenario.json","/private/originals",output,
                   checker=denied,runner=forbidden)
    assert result["status"]=="blocked"
    assert result["do_not_consume"] and not output.exists()


def test_real_ready_preflight_dispatches_verified_scenario(tmp_path):
    calls=[]
    def runner(manifest,packages,output,*,step_timeout):
        calls.append((manifest,packages,output,step_timeout))
        return dict(status="passed",stage="complete_source_separated_offline_verification",
                    pinned_original_component_verifiers_completed=True,
                    post_run_inventory_completed=True,
                    runtime_result_sha256_as_consumed={str(i): 'a'*64 for i in range(5)},
                    runtime_result_record_counts={str(i): 1 for i in range(5)})
    result=execute("scenario.json","/private/originals",tmp_path/"new",timeout=1800,
                   checker=lambda _:ok(),runner=runner,
                   attestor=lambda _: {
                       "streams": {str(i): 'a'*64 for i in range(5)},
                       "record_counts": {str(i): 1 for i in range(5)}})
    assert len(calls)==1 and calls[0][-1]==1800
    assert result["status"]=="passed" and result["do_not_consume"] is False
    assert result["g5_full_acceptance"] is False and result["g6_engineering_accepted"] is False


def test_superficial_success_without_inventory_is_rejected(tmp_path):
    result=execute("scenario.json","/private/originals",tmp_path/"new",
                   checker=lambda _:ok(),
                   runner=lambda *_args,**_kwargs: dict(
                       status="passed",stage="runtime_output_validation",
                       pinned_original_component_verifiers_completed=True,
                       post_run_inventory_completed=False))
    assert result["status"]=="failed" and result["do_not_consume"]


def test_failed_runner_rejected(tmp_path):
    result=execute("scenario.json","/private/originals",tmp_path/"new",
                   checker=lambda _:ok(),
                   runner=lambda *_args,**_kwargs: dict(
                       status="failed",stage="component_execution",
                       pinned_original_component_verifiers_completed=False,
                       post_run_inventory_completed=False))
    assert result["status"]=="failed" and result["do_not_consume"]


def test_reject_timeout_outside_frozen_bound_without_running(tmp_path):
    for t in [0,-1,1801,True,1.5]:
        try:
            execute("scenario.json","/private/originals",tmp_path/"new",
                    timeout=t,checker=lambda _: (_ for _ in ()).throw(
                        AssertionError("preflight must not run")))
        except ValueError:
            pass
        else:
            raise AssertionError(f"invalid timeout {t!r} accepted")


def test_preexisting_output_never_overwritten(tmp_path):
    existing=tmp_path/"existing";existing.mkdir()
    file=existing/"summary.json";file.write_text('important previous experiment')
    try:
        execute("scenario.json","/private/originals",existing,checker=lambda _:ok())
    except ValueError:
        pass
    else:
        raise AssertionError("preexisting output accepted")
    assert file.read_text()=='important previous experiment'


def test_forged_success_without_persisted_evidence_rejected(tmp_path):
    from run_g5_canonical import execute
    result=execute("scenario.json", "/private/originals", tmp_path/"never_created",
                   checker=lambda _:ok(),
                   runner=lambda *_a, **_kw: dict(
                       status="passed", stage="complete_source_separated_offline_verification",
                       pinned_original_component_verifiers_completed=True,
                       post_run_inventory_completed=True,
                       runtime_result_sha256_as_consumed={str(i): "a"*64 for i in range(5)},
                       runtime_result_record_counts={str(i): 1 for i in range(5)}))
    assert result["status"]=="failed" and result["do_not_consume"]
    assert result["stage"]=="post_run_evidence_attestation_failed"
    assert result["post_run_evidence_verified"] is False


def test_runner_and_independent_stream_proof_must_agree(tmp_path):
    from run_g5_canonical import execute
    def fake(*_a,**_kw):
        return dict(status="passed", pinned_original_component_verifiers_completed=True,
                    post_run_inventory_completed=True,
                    runtime_result_sha256_as_consumed={str(i): "a"*64 for i in range(5)},
                    runtime_result_record_counts={str(i): 1 for i in range(5)})
    def fake_wrong(_path):
        return {"streams": {str(i): "b"*64 for i in range(5)},
                "record_counts": {str(i): 1 for i in range(5)}}
    result=execute("scenario.json", "/private/originals", tmp_path/"new",
                   checker=lambda _:ok(), runner=fake, attestor=fake_wrong)
    assert result["status"]=="failed" and result["do_not_consume"]
    assert result["post_run_evidence_verified"] is False
