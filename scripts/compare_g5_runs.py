"""Compare two completed G5 offline runs for same-source byte reproducibility.

This is a read-only engineering audit. It does not execute frozen models,
process new telemetry, or demonstrate independent physical EV validation.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from healthcar.g5_reproducibility import ComparisonError, compare


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", required=True, type=Path, help="first completed G5 output directory")
    parser.add_argument("--second", required=True, type=Path, help="second completed G5 output directory")
    args = parser.parse_args(argv)
    if args.first.resolve() == args.second.resolve():
        print("G6 REPRODUCIBILITY BLOCKED: independent run directories required",
              file=sys.stderr)
        return 2
    try:
        result = compare(args.first, args.second)
    except (ComparisonError, OSError, ValueError, KeyError, TypeError) as exc:
        print("G6 REPRODUCIBILITY BLOCKED: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["status"] == "matched" else 1


if __name__ == "__main__":
    raise SystemExit(main())
