"""Inventory an ALREADY COMPLETED five-component research runtime check.

Not a new inference runner; no source data downloads or physical EV diagnosis.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from healthcar.runtime_inventory import run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True,
                        help="Previously completed 12-step component runner directory")
    parser.add_argument("--output-dir", type=Path, required=True,
                        help="Brand-new destination, outside original work directory")
    args = parser.parse_args(argv)
    try:
        report = run(args.work_dir, args.output_dir)
    except (ValueError, TypeError, OSError, KeyError) as exc:
        print("RUNTIME INVENTORY BLOCKED: " + str(exc), file=sys.stderr)
        return 1
    print(json.dumps({
        "status": report["status"],
        "mode": report["mode"],
        "total_records": report.get("total_records"),
        "components": report.get("components_present"),
        "output": str(args.output_dir),
        "error": report.get("error"),
    }, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
