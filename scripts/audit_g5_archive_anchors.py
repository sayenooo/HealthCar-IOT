"""Read-only G5 original-source ZIP and frozen JSONL anchor audit.

Python stdlib only. This is not model execution, a G5 12/12 result or G6.
Never normalizes original evidence or writes to the source directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ANCHORS = {
    "thermal": ("results/healthcar_common_results.jsonl",),
    "charging": (
        "results/monitoring/healthcar_charging_results.jsonl",
        "results/session_risk/healthcar_session_risk_results.jsonl",
    ),
}
BLOCK = 1024 * 1024


def digest_file(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("missing or unsafe original archive")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(BLOCK), b""):
            h.update(chunk)
    return h.hexdigest()


def stream_anchor(f):
    original = hashlib.sha256()
    windows_crlf = hashlib.sha256()
    size = lines = crlf = 0
    last = b""
    for chunk in iter(lambda: f.read(BLOCK), b""):
        original.update(chunk)
        windows_crlf.update(chunk.replace(b"\n", b"\r\n"))
        size += len(chunk)
        lines += chunk.count(b"\n")
        crlf += (last + chunk).count(b"\r\n")
        last = chunk[-1:]
    return {
        "bytes": size, "records_by_lf": lines, "crlf_pairs": crlf,
        "ends_in_lf": last == b"\n", "sha256": original.hexdigest(),
        "sha256_if_lf_rewritten_as_crlf": windows_crlf.hexdigest(),
    }


def full_jsonl_roundtrip(stream):
    """Validate every original reference record against canonical UTF-8/LF JSON.

    This is a representation check, not an execution of the source model.
    """
    original = hashlib.sha256()
    reserialized = hashlib.sha256()
    records = mismatched = 0
    first_mismatch = None
    for line in stream:
        records += 1
        original.update(line)
        canonical = (json.dumps(json.loads(line), ensure_ascii=False,
                                allow_nan=False) + "\n").encode("utf-8")
        reserialized.update(canonical)
        if canonical != line:
            mismatched += 1
            if first_mismatch is None:
                first_mismatch = records
    return {"records_checked": records, "mismatched_records": mismatched,
            "first_mismatch_record": first_mismatch,
            "original_sha256": original.hexdigest(),
            "reserialized_sha256": reserialized.hexdigest(),
            "full_byte_match": mismatched == 0 and
                 original.hexdigest() == reserialized.hexdigest()}


def audit(packages_dir, registry, manifest_dir, *, full_jsonl=False):
    source = Path(packages_dir)
    if not source.is_dir() or source.is_symlink():
        raise ValueError("missing or unsafe original packages directory")
    packages = registry["packages"]
    if set(packages) != {"battery", "motor", "inverter", "thermal", "charging"}:
        raise ValueError("exact five original components required")
    files = [p for p in source.glob("*.zip") if p.is_file() and not p.is_symlink()]
    hashes = {digest_file(p): p for p in files}
    result = {"status": "passed", "scope": "original_source_anchor_audit_only",
              "canonical_g5_12_of_12": False, "g6_reproducibility": False,
              "independent_ev_validation": False, "packages": {}}
    for component in sorted(packages):
        spec = packages[component]
        expected = spec["sha256"]
        if expected not in hashes:
            raise ValueError("missing or SHA-mismatched original archive: " + component)
        archive = hashes[expected]
        prefix = spec["archive_root"]
        if not prefix or "/" in prefix or "\\" in prefix or prefix in {".", ".."}:
            raise ValueError("unsafe original archive prefix")
        record = {"original_archive_sha256": expected,
                  "archive_bytes": archive.stat().st_size, "anchors": {}}
        with ZipFile(archive) as z:
            if component in ANCHORS:
                ref_path = Path(manifest_dir) / component / "reference" / "runtime_sources.json"
                model_ref = json.loads(ref_path.read_text(encoding="utf-8"))["files_sha256"]
                for relative in ANCHORS[component]:
                    name = prefix + "/" + relative
                    info = z.getinfo(name)
                    if info.is_dir() or info.file_size > 1_000_000_000:
                        raise ValueError("invalid anchor member: " + component)
                    with z.open(info) as f:
                        anchor = stream_anchor(f)
                    if (anchor["sha256"] != model_ref[relative]
                            or anchor["crlf_pairs"] != 0
                            or not anchor["ends_in_lf"] or anchor["records_by_lf"] == 0):
                        raise ValueError("frozen reference mismatch: " + component + "/" + relative)
                    if full_jsonl:
                        with z.open(info) as f:
                            replay = full_jsonl_roundtrip(f)
                        if (not replay["full_byte_match"] or
                                replay["original_sha256"] != anchor["sha256"] or
                                replay["records_checked"] != anchor["records_by_lf"]):
                            raise ValueError("full JSONL roundtrip mismatch: " +
                                             component + "/" + relative)
                        anchor["full_jsonl_roundtrip"] = replay
                    record["anchors"][relative] = anchor
        result["packages"][component] = record
    result["verified_original_archives"] = len(result["packages"])
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--packages-dir", type=Path, required=True)
    p.add_argument("--registry", type=Path, default=ROOT / "components/research_packages.json")
    p.add_argument("--manifest-dir", type=Path, default=ROOT / "components")
    p.add_argument("--full-jsonl", action="store_true",
                   help="Re-parse and byte-compare every frozen JSONL reference line")
    a = p.parse_args(argv)
    try:
        registry = json.loads(a.registry.read_text(encoding="utf-8"))
        result = audit(a.packages_dir, registry, a.manifest_dir,
                       full_jsonl=a.full_jsonl)
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as e:
        print(json.dumps({"status": "failed", "scope": "original_source_anchor_audit_only",
                          "error_type": type(e).__name__, "reason": str(e)}, indent=2))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
