"""Optional sampled RAM profiler for the pinned five-package offline G5 runner.

Reports process-tree RSS only. It does not validate a physical EV or create
new predictions. Sampling may miss short-lived processes and memory peaks.
"""
import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def sample_rss(root_process, psutil_module):
    """Aggregate the visible process tree's RSS for a single sample."""
    try:
        processes = [root_process, *root_process.children(recursive=True)]
    except (psutil_module.Error, OSError):
        processes = [root_process]
    seen, total, count = set(), 0, 0
    for process in processes:
        if process.pid in seen:
            continue
        seen.add(process.pid)
        try:
            rss = process.memory_info().rss
        except (psutil_module.Error, OSError):
            continue
        total += max(0, rss)
        count += 1
    return total, count


def profile_run(manifest, packages_dir, output_dir, timeout, interval, *, psutil_module):
    """Launch the fixed G5 script, preserving all original source checks."""
    if not (0.02 <= interval <= 2.0):
        raise ValueError("sample interval must be between 0.02 and 2 seconds")
    if type(timeout) is not int or not (1 <= timeout <= 1800):
        raise ValueError("per-step timeout must be between 1 and 1800")
    output = Path(output_dir).resolve()
    profile = output.with_name(output.name + ".profile.json")
    log_path = output.with_name(output.name + ".profile.log")
    if output.exists() or profile.exists() or log_path.exists():
        raise ValueError("output/profile/log already exists; choose a new directory")
    if not output.parent.is_dir():
        raise ValueError("output parent directory does not exist")
    command = [sys.executable, str(ROOT / "scripts/run_g5_offline_scenario.py"),
               "--manifest", str(manifest), "--packages-dir", str(packages_dir),
               "--output-dir", str(output), "--timeout", str(timeout)]
    report = {
        "schema_version": "healthcar.g6_sampled_offline_memory.v1",
        "status": "failed",
        "sample_interval_seconds": interval,
        "sample_count": 0,
        "sampled_peak_process_tree_rss_bytes": None,
        "max_visible_processes": 0,
        "measurement_limitations": (
            "Sampled aggregate RSS of the visible process tree, not exact peak "
            "memory; short-lived peaks may be missed and shared pages counted twice. "
            "Not live EV latency or model throughput."
        ),
        "platform": platform.system(),
        "fully_integrated": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
    }
    started = time.perf_counter()
    try:
        with log_path.open("x", encoding="utf-8") as log:
            child = subprocess.Popen(command, cwd=ROOT, stdout=log,
                                     stderr=subprocess.STDOUT)
            try:
                # A very short-lived child can exit before psutil resolves its
                # PID. That means no memory evidence, not a Python crash.
                try:
                    root = psutil_module.Process(child.pid)
                except psutil_module.Error:
                    root = None
                peak = 0
                while True:
                    rss, count = (sample_rss(root, psutil_module)
                                  if root is not None else (0, 0))
                    if count:
                        report["sample_count"] += 1
                        peak = max(peak, rss)
                        report["max_visible_processes"] = max(
                            report["max_visible_processes"], count)
                    if child.poll() is not None:
                        break
                    time.sleep(interval)
                report["child_exit_code"] = child.wait()
                if report["sample_count"]:
                    report["sampled_peak_process_tree_rss_bytes"] = peak
            except BaseException:
                if child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()
                raise
        if report["child_exit_code"] == 0:
            summary_path = output / "summary.json"
            if summary_path.is_file() and not summary_path.is_symlink():
                summary = json.loads(summary_path.read_text(encoding="utf-8"))
                if (isinstance(summary, dict) and
                    summary.get("status") == "passed" and
                    summary.get("stage") == "complete_source_separated_offline_verification" and
                    summary.get("pinned_original_component_verifiers_completed") is True and
                    summary.get("post_run_inventory_completed") is True and
                    summary.get("fully_integrated") is False and
                    summary.get("g5_full_acceptance") is False and
                    summary.get("g6_independent_ev_acceptance") is False and
                    report["sample_count"] > 0):
                    report["status"] = "g5_offline_passed"
        if report["status"] != "g5_offline_passed":
            report["error"] = (
                "no readable process-tree RSS samples were collected"
                if report["sample_count"] == 0 else
                "G5 did not produce a verified successful report"
            )
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        report["error"] = "profiler or child failed: " + str(exc)
    finally:
        report["total_wall_seconds_including_archive_preflight"] = round(
            time.perf_counter() - started, 6)
        if report["status"] != "g5_offline_passed":
            report["do_not_consume"] = True
        with profile.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write("\n")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--packages-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--sample-interval", type=float, default=0.1)
    args = parser.parse_args(argv)
    try:
        import psutil
    except ImportError:
        parser.error("install optional requirements-profiling.txt for sampled RAM")
    try:
        result = profile_run(args.manifest, args.packages_dir, args.output_dir,
                             args.timeout, args.sample_interval, psutil_module=psutil)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "g5_offline_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
