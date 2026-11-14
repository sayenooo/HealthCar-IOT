"""Read-only diagnostics for incomplete HealthCar G5/G6 Windows replays.

Never repairs or rewrites frozen files; never interprets a partial run as G5 PASS.
With --packages-dir, verify original archive SHA-256 before comparing reference
JSONL bytes against the exact immutable ZIP entries. No model execution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

REFERENCE_FILES = {
    "thermal": ("results/healthcar_common_results.jsonl",),
    "charging": (
        "results/monitoring/healthcar_charging_results.jsonl",
        "results/session_risk/healthcar_session_risk_results.jsonl",
    ),
}
MAX_JSON_BYTES = 10 * 1024 * 1024
BLOCK = 1024 * 1024


def sha256_stream(stream, *, normalize_crlf=False):
    """Stream SHA-256; normalize only CRLF boundaries, including split chunks."""
    h = hashlib.sha256()
    tail = b""
    for part in iter(lambda: stream.read(BLOCK), b""):
        if not isinstance(part, bytes):
            raise TypeError("binary stream required")
        if normalize_crlf:
            part = tail + part
            if part.endswith(b"\r"):
                part, tail = part[:-1], b"\r"
            else:
                tail = b""
            part = part.replace(b"\r\n", b"\n")
        h.update(part)
    if normalize_crlf and tail:
        h.update(tail)
    return h.hexdigest()


def safe_file(path):
    p = Path(path)
    if not p.is_file() or p.is_symlink():
        raise ValueError("missing or unsafe file")
    return p


def hash_file(path, *, normalize_crlf=False):
    with safe_file(path).open("rb") as stream:
        return sha256_stream(stream, normalize_crlf=normalize_crlf)


def read_json(path):
    p = safe_file(path)
    if p.stat().st_size > MAX_JSON_BYTES:
        raise ValueError("oversized diagnostic JSON")
    with p.open("r", encoding="utf-8") as stream:
        obj = json.load(stream)
    if not isinstance(obj, dict):
        raise ValueError("expected JSON object")
    return obj


def status_for(root):
    """Report stage/status evidence only, never certify acceptance."""
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("output root missing or unsafe")
    overall = {"output_exists": True, "two_run_summary": None, "runs": []}
    twos = root / "two_run_summary.json"
    if twos.exists():
        s = read_json(twos)
        overall["two_run_summary"] = {k: s.get(k) for k in
            ("status", "stage", "runs_completed", "failed_run", "do_not_consume", "error_type")}
    for index in (1, 2):
        run = root / f"original_run_{index}"
        if not run.is_dir() or run.is_symlink():
            overall["runs"].append({"index": index, "status": "not_found"})
            continue
        record = {"index": index, "status": "incomplete"}
        if (run / "component_run").is_symlink():
            raise ValueError("unsafe component run directory")
        for key, path in (
            ("scenario", run / "summary.json"),
            ("component", run / "component_run" / "summary.json"),
        ):
            if path.exists():
                report = read_json(path)
                record[key] = {"status": report.get("status")}
                if key == "scenario":
                    record[key]["stage"] = report.get("stage")
                    record[key]["do_not_consume"] = report.get("do_not_consume")
                    record[key]["error"] = report.get("error")
                    record[key]["component_runner_exit_code"] = report.get("component_runner_exit_code")
                if key == "component":
                    steps = report.get("steps", [])
                    if not isinstance(steps, list):
                        raise ValueError("invalid steps in component summary")
                    record[key]["steps"] = [
                        {"name": s.get("name"), "status": s.get("status"),
                         "exit_code": s.get("exit_code"), "reason": s.get("reason"),
                         "wall_seconds": s.get("wall_seconds"),
                         "log_file": ("component_run/logs/" + s["name"] + ".log")
                         if isinstance(s.get("name"), str) and
                            s.get("log") and s.get("status") != "blocked" else None}
                        for s in steps if isinstance(s, dict)
                    ]
                    record[key]["steps_completed"] = sum(
                        s["status"] == "passed" for s in record[key]["steps"])
                    record[key]["steps_total"] = len(record[key]["steps"])
                    record[key]["runtime_stream_integrity_error"] = report.get(
                        "runtime_stream_integrity_error")
                    incomplete = next((s for s in record[key]["steps"]
                                      if s["status"] != "passed"), None)
                    record[key]["first_non_passed_step"] = incomplete
        overall["runs"].append(record)
    overall["diagnostic_only"] = True
    overall["g5_g6_acceptance_not_inferred"] = True
    return overall


def load_registry(path):
    registry = read_json(path).get("packages")
    if not isinstance(registry, dict):
        raise ValueError("invalid original package registry")
    return registry


def original_zip_for(component, source_dir, registry):
    """Select archive by immutable hash; do not rely on a possibly renamed file."""
    expected = registry[component]["sha256"]
    if not isinstance(expected, str) or len(expected) != 64:
        raise ValueError("invalid original package hash")
    for candidate in sorted(Path(source_dir).glob("*.zip")):
        if candidate.is_symlink() or not candidate.is_file():
            continue
        if hash_file(candidate) == expected:
            return candidate
    raise ValueError("original ZIP SHA-256 not found: " + component)


def compare_reference(root, original_zip, archive_root, component, relative):
    """Read immutable archive member and extracted file without writing either."""
    archive_member = archive_root.rstrip("/") + "/" + relative
    run_root = Path(root)
    if not run_root.is_dir() or run_root.is_symlink():
        raise ValueError("unsafe run directory")
    local = run_root / "component_run" / "packages" / archive_root / relative
    # Never follow a symlink in any extracted path component, even if the
    # leaf file itself is regular. A different on-disk tree is not evidence.
    node = local
    while node != run_root:
        if node.is_symlink():
            raise ValueError("unsafe extracted reference path")
        node = node.parent
    if not local.exists():
        return {"component": component, "file": relative, "status": "not_found"}
    # ZIP filename is an exact known registry root + fixed reference filename.
    with ZipFile(original_zip) as archive:
        info = archive.getinfo(archive_member)
        if info.is_dir() or info.file_size > 1024 * 1024 * 1024:
            raise ValueError("invalid or oversized reference member")
        with archive.open(info) as stream:
            original_sha = sha256_stream(stream)
        with archive.open(info) as stream:
            normalized_original = sha256_stream(stream, normalize_crlf=True)
    extracted_sha = hash_file(local)
    normalized_extracted = hash_file(local, normalize_crlf=True)
    status = ("byte_identical" if extracted_sha == original_sha else
              "newline_only_difference" if normalized_extracted == normalized_original else
              "content_difference")
    return {"component": component, "file": relative, "status": status,
            "original_sha256": original_sha,
            "extracted_sha256": extracted_sha,
            "normalized_sha256_match": normalized_extracted == normalized_original,
            "no_repair_performed": True}


def reference_diagnostics(output_root, packages_dir, registry_path):
    root = Path(output_root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("output root missing or unsafe")
    source = Path(packages_dir)
    if not source.is_dir() or source.is_symlink():
        raise ValueError("source directory missing or unsafe")
    registry = load_registry(registry_path)
    entries = []
    for component, files in REFERENCE_FILES.items():
        if component not in registry:
            raise ValueError("missing component in registry: " + component)
        zippath = original_zip_for(component, source, registry)
        prefix = registry[component]["archive_root"]
        if not isinstance(prefix, str) or "/" in prefix or "\\" in prefix or prefix in ("", ".", ".."):
            raise ValueError("invalid archive root")
        for runidx in (1, 2):
            runpath = root / f"original_run_{runidx}"
            if runpath.is_symlink():
                raise ValueError("unsafe original run directory")
            if not runpath.is_dir():
                continue
            for filename in files:
                item = compare_reference(runpath, zippath, prefix, component, filename)
                item["run"] = runidx
                entries.append(item)
    return entries


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--packages-dir", type=Path,
                        help="Optional original 5-ZIP directory to compare Thermal/Charging references")
    parser.add_argument("--registry", type=Path,
                        default=Path(__file__).resolve().parents[1] / "components/research_packages.json")
    args = parser.parse_args(argv)
    try:
        result = status_for(args.output_root)
        if args.packages_dir:
            result["reference_bytes"] = reference_diagnostics(args.output_root, args.packages_dir, args.registry)
    except (ValueError, OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "diagnostic_failed", "error_type": type(exc).__name__,
                          "message": str(exc)}, indent=2))
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
