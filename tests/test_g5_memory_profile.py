"""Mocked engineering checks, not a real original five-archive memory measurement."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import profile_g5_offline as profiling


class FakeProcess:
    def __init__(self, pid, rss, children=()):
        self.pid, self.rss, self.descendants = pid, rss, children

    def children(self, recursive=True):
        return self.descendants

    def memory_info(self):
        return SimpleNamespace(rss=self.rss)


class FakePsutil:
    Error = RuntimeError

    def Process(self, pid):
        return FakeProcess(pid, 123, (FakeProcess(pid + 1, 200),))


def fake_launcher(monkeypatch, *, exit_code, create_success_report):
    observed = []

    class FakeChild:
        pid = 23456

        def poll(self):
            return exit_code

        def wait(self, timeout=None):
            return exit_code

    def fake_popen(command, *, cwd, stdout, stderr):
        observed.append(command)
        assert command[:2] == [
            sys.executable, str(ROOT / "scripts" / "run_g5_offline_scenario.py")
        ]
        assert "--manifest" in command and "--packages-dir" in command
        assert "--output-dir" in command and "--timeout" in command
        if create_success_report:
            out = Path(command[command.index("--output-dir") + 1])
            out.mkdir()
            (out / "summary.json").write_text(json.dumps({
                "status": "passed",
                "stage": "complete_source_separated_offline_verification",
                "pinned_original_component_verifiers_completed": True,
                "post_run_inventory_completed": True,
                "fully_integrated": False,
                "g5_full_acceptance": False,
                "g6_independent_ev_acceptance": False,
            }))
        return FakeChild()

    monkeypatch.setattr(profiling.subprocess, "Popen", fake_popen)

    def synthetic_evidence(run):
        # Fixture stub only: production uses the real five-stream SHA-256
        # cross-check of runner, inventory and top-level G5 attestations.
        summary = json.loads((Path(run) / "summary.json").read_text())
        if not (
            summary.get("status") == "passed"
            and summary.get("stage") == "complete_source_separated_offline_verification"
            and summary.get("pinned_original_component_verifiers_completed") is True
            and summary.get("post_run_inventory_completed") is True
            and summary.get("fully_integrated") is False
            and summary.get("g5_full_acceptance") is False
            and summary.get("g6_independent_ev_acceptance") is False
        ):
            raise ValueError("synthetic G5 summary incomplete")
        return {"streams": {name: "a" * 64 for name in (
            "battery", "motor", "inverter", "thermal", "charging"
        )}}

    monkeypatch.setattr(profiling, "inspect_completed_g5", synthetic_evidence)
    return observed


def test_sample_tree_uses_visible_root_and_children_once():
    p = FakeProcess(1, 100, (FakeProcess(2, 400), FakeProcess(2, 400)))
    assert profiling.sample_rss(p, FakePsutil()) == (500, 2)


def test_profile_success_records_sampled_not_exact_memory(monkeypatch, tmp_path):
    commands = fake_launcher(monkeypatch, exit_code=0, create_success_report=True)
    out = tmp_path / "g5"
    report = profiling.profile_run(
        "fixed-manifest.json", "sources", out, 900, 0.1,
        psutil_module=FakePsutil(),
    )
    assert len(commands) == 1
    assert report["status"] == "g5_offline_passed"
    assert report["attested_components"] == sorted([
        "battery", "motor", "inverter", "thermal", "charging"
    ])
    assert report["sample_count"] == 1
    assert report["sampled_peak_process_tree_rss_bytes"] == 323
    assert report["max_visible_processes"] == 2
    assert report["total_wall_seconds_including_archive_preflight"] >= 0
    assert report["g5_full_acceptance"] is False
    assert report["g6_independent_ev_acceptance"] is False
    assert "not exact peak" in report["measurement_limitations"]
    assert json.loads((tmp_path / "g5.profile.json").read_text()) == report
    assert (tmp_path / "g5.profile.log").is_file()
    with pytest.raises(ValueError, match="already exists"):
        profiling.profile_run(
            "fixed-manifest.json", "sources", out, 900, 0.1,
            psutil_module=FakePsutil(),
        )


def test_profile_nonzero_child_fails_closed(monkeypatch, tmp_path):
    fake_launcher(monkeypatch, exit_code=1, create_success_report=False)
    out = tmp_path / "failed_g5"
    report = profiling.profile_run(
        "fixed-manifest.json", "sources", out, 5, 0.1,
        psutil_module=FakePsutil(),
    )
    assert report["status"] == "failed"
    assert report["do_not_consume"] is True
    assert report["child_exit_code"] == 1
    assert report["sample_count"] == 1
    assert not out.exists()
    assert json.loads((tmp_path / "failed_g5.profile.json").read_text()) == report


@pytest.mark.parametrize("interval,timeout", [(0.001, 900), (2.1, 900),
                                                (0.1, 0), (0.1, 1801)])
def test_invalid_profiling_settings_create_no_files(tmp_path, interval, timeout):
    out = tmp_path / "blocked"
    with pytest.raises(ValueError):
        profiling.profile_run(
            "manifest", "sources", out, timeout, interval,
            psutil_module=FakePsutil(),
        )
    assert not out.exists()
    assert not (tmp_path / "blocked.profile.json").exists()



def test_profile_without_any_readable_rss_sample_does_not_claim_success(
    monkeypatch, tmp_path
):
    """Successful synthetic G5 execution alone does not prove RAM was sampled."""
    fake_launcher(monkeypatch, exit_code=0, create_success_report=True)

    class UnreadablePsutil(FakePsutil):
        def Process(self, pid):
            class NoRss(FakeProcess):
                def memory_info(self):
                    raise RuntimeError("process disappeared before RSS sampling")
            return NoRss(pid, 0)

    out = tmp_path / "no_samples"
    report = profiling.profile_run(
        "fixed-manifest.json", "sources", out, 900, 0.1,
        psutil_module=UnreadablePsutil(),
    )
    assert report["child_exit_code"] == 0
    assert report["sample_count"] == 0
    assert report["sampled_peak_process_tree_rss_bytes"] is None
    assert report["status"] == "failed"
    assert report["do_not_consume"] is True
    assert "no readable process-tree RSS samples" in report["error"]
    assert json.loads((tmp_path / "no_samples.profile.json").read_text()) == report


def test_profile_refuses_incomplete_success_summary_even_with_rss(monkeypatch, tmp_path):
    """Exit zero with only a partial status report is not a verified scenario."""
    fake_launcher(monkeypatch, exit_code=0, create_success_report=True)
    original = profiling.subprocess.Popen

    def partial_child(command, **kwargs):
        child = original(command, **kwargs)
        path = Path(command[command.index("--output-dir") + 1]) / "summary.json"
        summary = json.loads(path.read_text())
        summary["pinned_original_component_verifiers_completed"] = False
        path.write_text(json.dumps(summary))
        return child

    monkeypatch.setattr(profiling.subprocess, "Popen", partial_child)
    report = profiling.profile_run(
        "fixed-manifest.json", "sources", tmp_path / "partial", 900, 0.1,
        psutil_module=FakePsutil(),
    )
    assert report["child_exit_code"] == 0
    assert report["sample_count"] == 1
    assert report["status"] == "failed"
    assert report["do_not_consume"] is True



def test_exited_child_before_pid_lookup_is_fully_reported_not_raised(
    monkeypatch, tmp_path
):
    """Very short subprocesses may disappear before the first psutil lookup."""
    fake_launcher(monkeypatch, exit_code=0, create_success_report=True)

    class MissingProcessPsutil(FakePsutil):
        def Process(self, pid):
            raise self.Error("synthetic process already exited")

    out = tmp_path / "very_short_child"
    report = profiling.profile_run(
        "fixed-manifest.json", "sources", out, 900, 0.1,
        psutil_module=MissingProcessPsutil(),
    )
    assert report["child_exit_code"] == 0
    assert report["sample_count"] == 0
    assert report["status"] == "failed"
    assert report["do_not_consume"] is True
    assert json.loads((tmp_path / "very_short_child.profile.json").read_text()) == report



def test_profiler_cli_default_matches_real_thermal_timeout_fix(
    monkeypatch, tmp_path, capsys
):
    """The CLI must not silently repeat the observed 900s Thermal timeout."""
    commands = fake_launcher(monkeypatch, exit_code=0, create_success_report=True)
    monkeypatch.setitem(sys.modules, "psutil", FakePsutil())
    out = tmp_path / "default_limit"
    exit_code = profiling.main([
        "--manifest", "synthetic.json",
        "--packages-dir", "synthetic_sources",
        "--output-dir", str(out),
    ])
    assert exit_code == 0
    assert len(commands) == 1
    timeout = commands[0][commands[0].index("--timeout") + 1]
    assert timeout == "1800"
    assert '"g5_offline_passed"' in capsys.readouterr().out



def test_successful_exit_and_forged_status_without_five_streams_fails_profile(
    monkeypatch, tmp_path
):
    """A plausible G5 summary alone is NOT five-model completion evidence."""
    fake_launcher(monkeypatch, exit_code=0, create_success_report=True)
    from healthcar.g5_reproducibility import evidence as actual_evidence
    monkeypatch.setattr(profiling, "inspect_completed_g5", actual_evidence)

    out = tmp_path / "unattested"
    report = profiling.profile_run(
        "synthetic_manifest", "synthetic_sources", out, 1800, 0.1,
        psutil_module=FakePsutil(),
    )
    assert report["child_exit_code"] == 0
    assert report["sample_count"] == 1
    assert report["status"] == "failed"
    assert report["do_not_consume"] is True
    assert "G5 summary does not represent a completed source-separated offline run" in report["error"]
    assert "attested_components" not in report
    assert json.loads((tmp_path / "unattested.profile.json").read_text()) == report
