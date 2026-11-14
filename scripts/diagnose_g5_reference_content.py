"""Read-only original-ZIP-vs-extracted G5 JSONL content forensic.

Reports structural/value categories, never raw private records. This cannot
certify G5 or G6 and never changes files, source ZIPs, models, or thresholds.
"""
from __future__ import annotations

import argparse
import hashlib
from collections import Counter, defaultdict
from itertools import zip_longest
import json
import math
from pathlib import Path
from zipfile import ZipFile

def safe_file(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("missing or unsafe extracted reference file")
    return path


def load_registry(path):
    with safe_file(path).open("r", encoding="utf-8") as f:
        obj = json.load(f)
    registry = obj.get("packages")
    if not isinstance(registry, dict):
        raise ValueError("invalid original package registry")
    return registry


def original_zip_for(component, source_dir, registry):
    expected = registry[component]["sha256"]
    if not isinstance(expected, str) or len(expected) != 64:
        raise ValueError("invalid original archive SHA-256")
    for zip_path in sorted(Path(source_dir).glob("*.zip")):
        if zip_path.is_symlink() or not zip_path.is_file():
            continue
        digest = hashlib.sha256()
        with zip_path.open("rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() == expected:
            return zip_path
    raise ValueError("original ZIP hash mismatch or archive missing: " + component)


COMPONENT = "charging"
RELATIVE = "results/session_risk/healthcar_session_risk_results.jsonl"


def compare_values(original, emitted, prefix=""):
    """Return field names and numerical deltas, not personal/source values."""
    changed = []
    if isinstance(original, dict) and isinstance(emitted, dict):
        for key in sorted(original.keys() | emitted.keys()):
            path = f"{prefix}.{key}" if prefix else key
            if key not in original or key not in emitted:
                changed.append((path, "missing_field", None))
            else:
                changed.extend(compare_values(original[key], emitted[key], path))
    elif isinstance(original, (int, float)) and not isinstance(original, bool) and isinstance(emitted, (int, float)) and not isinstance(emitted, bool):
        if original != emitted:
            if math.isfinite(original) and math.isfinite(emitted):
                changed.append((prefix, "numeric", abs(float(original)-float(emitted))))
            else:
                changed.append((prefix, "nonfinite_numeric", None))
    elif original != emitted or type(original) is not type(emitted):
        changed.append((prefix, "changed_value_or_type", None))
    return changed


def ensure_no_symlink_parents(local, run_root):
    current = local
    while True:
        if current.is_symlink():
            raise ValueError("unsafe symbolic link in extracted source path")
        if current == run_root:
            return
        if current == current.parent:
            raise ValueError("extracted file path outside run directory")
        current = current.parent


def compare_jsonl(source_stream, local_stream, *, expected_total=None):
    """Two streaming JSONL inputs; full count and no unredacted row values."""
    rows = original_rows = extracted_rows = changed_rows = newline_only = 0
    deleted = added = semantic = parse_errors = 0
    counts = Counter()
    max_numeric_delta = defaultdict(float)
    first_three = []
    for before, after in zip_longest(source_stream, local_stream):
        rows += 1
        if before is not None:
            original_rows += 1
        if after is not None:
            extracted_rows += 1
        if before is None:
            added += 1
            continue
        if after is None:
            deleted += 1
            continue
        if before == after:
            continue
        changed_rows += 1
        if before.rstrip(b"\r\n") == after.rstrip(b"\r\n"):
            newline_only += 1
            continue
        try:
            old = json.loads(before)
            new = json.loads(after)
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
            parse_errors += 1
            if len(first_three) < 3:
                first_three.append({"line": rows, "category": "unreadable_json"})
            continue
        changes = compare_values(old, new)
        if not changes:
            counts["__representation_only__"] += 1
            if len(first_three) < 3:
                first_three.append({"line": rows, "category": "representation_only"})
            continue
        semantic += 1
        for path, kind, delta in changes:
            counts[path + ":" + kind] += 1
            if delta is not None:
                max_numeric_delta[path] = max(max_numeric_delta[path], delta)
        if len(first_three) < 3:
            first_three.append({"line": rows,
                                "changed_fields": [k + ":" + typ for k, typ, _ in changes[:12]],
                                "more_fields": len(changes) > 12})
    if expected_total is not None and rows != expected_total:
        raise ValueError("unexpected reference length")
    return {
        "status": "byte_identical" if changed_rows == added == deleted == 0 else "content_difference",
        "comparison_only": True,
        "g5_acceptance_inferred": False,
        "original_rows_compared": original_rows,
        "extracted_rows_compared": extracted_rows,
        "changed_raw_rows": changed_rows,
        "newline_only_changed_rows": newline_only,
        "semantically_different_rows": semantic,
        "parse_error_rows": parse_errors,
        "extra_extracted_rows": added,
        "missing_extracted_rows": deleted,
        "field_change_counts": dict(counts.most_common(40)),
        "max_absolute_numeric_delta_by_field": dict(sorted(max_numeric_delta.items())),
        "first_three_mismatches_redacted": first_three,
    }


def run_forensic(output_root, packages_dir, registry_path, *, run_index=1):
    root = Path(output_root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("missing or unsafe output root")
    folder = Path(packages_dir)
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("missing or unsafe original archive directory")
    registry = load_registry(registry_path)
    spec = registry[COMPONENT]
    prefix = spec["archive_root"]
    if not prefix or prefix in (".", "..") or any(c in prefix for c in "/\\"):
        raise ValueError("unsafe archive root")
    archive = original_zip_for(COMPONENT, folder, registry)
    run_root = root / f"original_run_{run_index}"
    if run_root.is_symlink() or not run_root.is_dir():
        raise ValueError("missing or unsafe original run")
    relative = Path("component_run") / "packages" / prefix / RELATIVE
    local = run_root / relative
    ensure_no_symlink_parents(local, run_root)
    safe_file(local)
    with ZipFile(archive) as z:
        member = z.getinfo(prefix + "/" + RELATIVE)
        if member.is_dir() or member.file_size > 1_000_000_000:
            raise ValueError("oversized or invalid archive source member")
        with z.open(member) as reference, local.open("rb") as extracted:
            result = compare_jsonl(reference, extracted)
    result["source_package_hash_verified"] = True
    result["source_reference"] = RELATIVE
    result["original_run_index"] = run_index
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-root", type=Path, required=True)
    p.add_argument("--packages-dir", type=Path, required=True)
    p.add_argument("--registry", type=Path, default=Path(__file__).resolve().parents[1] / "components/research_packages.json")
    p.add_argument("--run-index", type=int, choices=(1, 2), default=1)
    args = p.parse_args(argv)
    try:
        result = run_forensic(args.output_root, args.packages_dir, args.registry, run_index=args.run_index)
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "diagnostic_failed", "error_type": type(exc).__name__,
                          "message": str(exc), "g5_acceptance_inferred": False}, indent=2))
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
