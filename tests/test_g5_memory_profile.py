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
                "status": "passed", "post_run_inventory_completed": True,
                "g5_full_acceptance": False,
            }))
        return FakeChild()

    monkeypatch.setattr(profiling.subprocess, "Popen", fake_popen)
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
