"""Post-run inventory of separately executed HealthCar component runtimes.

This reads *existing* normalized runtime results produced by the pinned offline
component runner. It never invokes a model, merges physical assets, recalculates
alerts, infers a vehicle health score or changes Battery G6 research status.
"""
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path

from healthcar.component_results import adapt_result, TASKS, SCHEMA_VERSION

SCHEMA = "healthcar.runtime_output_inventory.v1"
RUNTIME_FILES = {
    "battery": "battery_runtime_results.jsonl",
    "motor": "motor_runtime_results.jsonl",
    "inverter": "inverter_runtime_results.jsonl",
    "thermal": "thermal_runtime_results.jsonl",
    "charging": "charging_runtime_results.jsonl",
}
REQUIRED_STEPS = (
    "battery", "motor", "motor_runtime", "inverter", "inverter_runtime",
    "thermal", "thermal_runtime", "charging_monitoring",
    "charging_session_risk", "charging_runtime", "interface", "result_adapter",
)
NORMALIZED_FIELDS = {
    "schema_version", "task", "status", "unavailable_reason", "identity",
    "timing", "observation", "prediction", "event_probability",
    "physical_failure_probability", "decision", "model", "data_quality", "scope",
}
MAX_JSONL_RECORD_BYTES = 256 * 1024
MAX_SUMMARY_BYTES = 2 * 1024 * 1024


class InventoryError(ValueError):
    """Incompatible, incomplete, modified or misrepresented runtime evidence."""


def require(condition, reason):
    if not condition:
        raise InventoryError(reason)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def json_line(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)


def validate_runner_summary(path, *, require_stream_binding=False):
    require(path.is_file() and not path.is_symlink() and
            0 < path.stat().st_size <= MAX_SUMMARY_BYTES,
            "missing/unsafe completed runner summary.json")
    try:
        summary = json.loads(path.read_bytes())
    except (ValueError, TypeError) as exc:
        raise InventoryError("unreadable runner summary") from exc
    require(isinstance(summary, dict) and
            summary.get("status") == "passed" and
            summary.get("fully_integrated") is False and
            summary.get("ev_component_acceptance_changed") is False,
            "runner was not a completed research-only pass")
    steps = summary.get("steps")
    require(isinstance(steps, list) and
            len(steps) == len(REQUIRED_STEPS) and
            [s.get("name") for s in steps if isinstance(s, dict)] == list(REQUIRED_STEPS) and
            all(s.get("status") == "passed" and s.get("exit_code") == 0
                for s in steps),
            "all twelve original ordered verifier steps must have passed")
    packages = summary.get("packages")
    require(isinstance(packages, dict) and
            set(packages) == set(RUNTIME_FILES),
            "missing original five source package declarations")
    for component, package in packages.items():
        require(isinstance(package, dict) and
                isinstance(package.get("file"), str) and package["file"] and
                isinstance(package.get("sha256"), str) and
                len(package["sha256"]) == 64 and
                all(c in "0123456789abcdef" for c in package["sha256"].lower()),
                "malformed original source-package hash for " + component)
    bound = summary.get("runtime_streams")
    if bound is None:
        require(not require_stream_binding,
                "original runner did not bind emitted runtime stream hashes")
    else:
        require(summary.get("runtime_stream_binding_version") == 1 and
                isinstance(bound, dict) and set(bound) == set(RUNTIME_FILES),
                "malformed five-stream original runner binding")
        for component, item in bound.items():
            require(isinstance(item, dict) and
                    set(item) == {"file", "sha256", "bytes", "records"} and
                    item["file"] == RUNTIME_FILES[component] and
                    isinstance(item["sha256"], str) and
                    len(item["sha256"]) == 64 and
                    all(c in "0123456789abcdef" for c in item["sha256"]) and
                    type(item["bytes"]) is int and item["bytes"] > 0 and
                    type(item["records"]) is int and item["records"] > 0,
                    "malformed runner emitted-result binding: " + component)
    return summary


def legacy_from_normalized(record):
    """Reverse the exact task adapter and require byte-semantic round-trip."""
    require(isinstance(record, dict) and
            set(record) == NORMALIZED_FIELDS and
            record.get("schema_version") == SCHEMA_VERSION,
            "unsupported normalized result schema")
    keys = {
        "identity": {"component", "asset_id", "source_id",
                     "asset_type", "evidence_domain"},
        "timing": {"as_of", "time_basis", "forecast_issued_at",
                   "expected_snapshot_at", "history_latest_end"},
        "observation": {"value", "unit", "role", "measured_at"},
        "prediction": {"value", "kind", "target", "unit",
                       "horizon", "horizon_unit", "interval"},
        "decision": {"review", "notification", "recommendation"},
        "model": {"name", "version"},
        "scope": {"evidence", "fully_integrated",
                  "ev_component_acceptance_changed"},
    }
    for field, expected in keys.items():
        require(isinstance(record[field], dict) and set(record[field]) == expected,
                "invalid normalized " + field + " fields")
    identity, timing = record["identity"], record["timing"]
    prediction, obs = record["prediction"], record["observation"]
    decision, model = record["decision"], record["model"]
    risk = record["event_probability"]
    require(risk is None or
            (isinstance(risk, dict) and set(risk) == {"value", "definition"}),
            "invalid event probability fields")
    event = {
        **identity,
        "task": record["task"],
        "as_of": timing["as_of"],
        "time_basis": timing["time_basis"],
        "target": prediction["target"],
        "horizon": prediction["horizon"],
        "horizon_unit": prediction["horizon_unit"],
        "unit": prediction["unit"],
        "observed": obs["value"],
        "estimate": prediction["value"],
        "interval": prediction["interval"],
        "data_quality": record["data_quality"],
        "model": model["name"],
        "model_version": model["version"],
        "review": decision["review"],
        "notification": decision["notification"],
        "recommendation": decision["recommendation"],
        "fault_probability": risk["value"] if risk is not None else None,
    }
    if risk is not None:
        event["probability_definition"] = risk["definition"]
    # An explicitly unknown issue clock is different from an omitted field:
    # the adapter otherwise defaults it to as_of. Preserve the exact source.
    event["forecast_issued_at"] = timing["forecast_issued_at"]
    for name in ("expected_snapshot_at", "history_latest_end"):
        if timing[name] is not None:
            event[name] = timing[name]
    try:
        canonical = adapt_result(event)
    except (ValueError, TypeError, KeyError) as exc:
        raise InventoryError("invalid normalized task semantics: " + str(exc)) from exc
    require(canonical == record, "normalized result differs from task adapter")
    require(record["scope"] == {
        "evidence": "research_only", "fully_integrated": False,
        "ev_component_acceptance_changed": False},
        "research-only result scope was changed")
    require(record["physical_failure_probability"] is None,
            "physical failure risk without validated evidence")
    return record


def run(work_dir, output_dir, *, require_stream_binding=False):
    """Inspect previously executed runtime outputs; never overwrite evidence."""
    work_dir, output_dir = Path(work_dir).resolve(), Path(output_dir).resolve()
    require(work_dir.is_dir(), "completed component runner work directory required")
    require(output_dir != work_dir and
            not output_dir.is_relative_to(work_dir) and
            not work_dir.is_relative_to(output_dir),
            "inventory output cannot be inside or contain original runner directory")
    summary_path = work_dir / "summary.json"
    runner = validate_runner_summary(summary_path, require_stream_binding=require_stream_binding)
    for name, filename in RUNTIME_FILES.items():
        path = work_dir / filename
        require(path.is_file() and not path.is_symlink() and path.stat().st_size > 0,
                "missing or unsafe " + name + " runtime JSONL")
    # If output exists, fail before reading results, preserving old runs.
    output_dir.mkdir(parents=True, exist_ok=False)
    report = {
        "schema_version": SCHEMA,
        "status": "failed",
        "mode": "post_run_runtime_output_inventory_not_new_inference",
        "full_g5_or_g6_acceptance": False,
        "battery_external_ev_validation": False,
        "fully_integrated": False,
        "physical_failure_probability_produced": False,
        "source_runner_summary_sha256": sha256_file(summary_path),
        "source_package_sha256": {
            k: runner["packages"][k]["sha256"] for k in RUNTIME_FILES
        },
        "files": [],
        "runtime_streams_bound_to_original_runner": runner.get("runtime_streams") is not None,
    }
    groups = {}
    # Each logical stream has its *own* source clock. Never order across
    # different physical assets, source sessions or clock definitions.
    last_times = {}
    examples = {}
    try:
        for component, filename in RUNTIME_FILES.items():
            path = work_dir / filename
            counted = Counter()
            source_keys = set()
            with path.open("rb") as stream:
                for line_num, raw in enumerate(stream, 1):
                    require(raw and len(raw) <= MAX_JSONL_RECORD_BYTES,
                            f"{filename}:{line_num}: overlarge or empty event")
                    try:
                        parsed = json.loads(raw)
                        item = legacy_from_normalized(parsed)
                    except (ValueError, KeyError, TypeError) as exc:
                        raise InventoryError(f"{filename}:{line_num}: {exc}") from exc
                    ident = item["identity"]
                    require(ident["component"] == component,
                            f"{filename}:{line_num}: wrong component/source stream")
                    require(item["task"] in TASKS and
                            TASKS[item["task"]].component == component,
                            f"{filename}:{line_num}: unknown component task")
                    source_key = (
                        ident["component"], ident["asset_id"], ident["source_id"],
                        ident["asset_type"], ident["evidence_domain"],
                        item["timing"]["time_basis"],
                    )
                    source_keys.add(source_key)
                    clock_key = (*source_key, item["task"],
                                 item["prediction"]["horizon"])
                    stamp = item["timing"]["as_of"]
                    if stamp is None:
                        require(item["status"] == "unavailable",
                                "available record missing assessment time")
                        counted["unknown_source_clock"] += 1
                    else:
                        clock = datetime.fromisoformat(stamp) if isinstance(stamp, str) else stamp
                        last = last_times.get(clock_key)
                        require(last is None or clock > last,
                                f"{filename}:{line_num}: duplicate/reversed source task time")
                        last_times[clock_key] = clock
                    group_key = (
                        component, item["task"], item["prediction"]["horizon"],
                        item["prediction"]["horizon_unit"],
                        ident["asset_type"], ident["evidence_domain"],
                        item["timing"]["time_basis"],
                    )
                    if group_key not in groups:
                        groups[group_key] = {
                            "component": component,
                            "task": item["task"],
                            "horizon": item["prediction"]["horizon"],
                            "horizon_unit": item["prediction"]["horizon_unit"],
                            "prediction_kind": item["prediction"]["kind"],
                            "target": item["prediction"]["target"],
                            "unit": item["prediction"]["unit"],
                            "asset_type": ident["asset_type"],
                            "evidence_domain": ident["evidence_domain"],
                            "source_clock": item["timing"]["time_basis"],
                            "counts": Counter(),
                            "source_keys": set(),
                        }
                    g = groups[group_key]
                    g["counts"][item["status"]] += 1
                    g["counts"]["notifications"] += int(item["decision"]["notification"])
                    g["counts"]["review"] += int(item["decision"]["review"])
                    g["source_keys"].add(source_key)
                    counted[item["status"]] += 1
                    counted["records"] += 1
                    counted["notifications"] += int(item["decision"]["notification"])
                    example_key = (group_key, item["status"],
                                   bool(item["decision"]["notification"]))
                    # Bounded one example per group/status/notification category,
                    # no source identifiers or raw measurements exported.
                    examples.setdefault(example_key, {
                        "component": component,
                        "task": item["task"],
                        "status": item["status"],
                        "unavailable_reason": item["unavailable_reason"],
                        "horizon": item["prediction"]["horizon"],
                        "horizon_unit": item["prediction"]["horizon_unit"],
                        "prediction_kind": item["prediction"]["kind"],
                        "target": item["prediction"]["target"],
                        "unit": item["prediction"]["unit"],
                        "notification": item["decision"]["notification"],
                        "review": item["decision"]["review"],
                        "recommendation": item["decision"]["recommendation"],
                        "physical_failure_probability": None,
                        "source_id_redacted": True,
                        "prediction_value_redacted": True,
                    })
            require(counted["records"] > 0, "empty verified runtime result " + filename)
            consumed_sha256 = sha256_file(path)
            declared = (runner.get("runtime_streams") or {}).get(component)
            if declared is not None:
                require(
                    declared["sha256"] == consumed_sha256 and
                    declared["bytes"] == path.stat().st_size and
                    declared["records"] == counted["records"],
                    "runtime stream missing/modified since original runner: " + component
                )
            report["files"].append({
                "component": component, "name": filename,
                "sha256_as_consumed": consumed_sha256,
                "records": counted["records"],
                "available": counted["available"],
                "unavailable": counted["unavailable"],
                "unknown_source_clock": counted["unknown_source_clock"],
                "notifications": counted["notifications"],
                "distinct_source_asset_session_clocks": len(source_keys),
            })
        output_groups = []
        for key in sorted(groups):
            g = groups[key]
            output_groups.append({
                k: (dict(v) if isinstance(v, Counter) else len(v)
                    if k == "source_keys" else v)
                for k, v in g.items()
            })
        report.update(
            status="passed",
            total_records=sum(f["records"] for f in report["files"]),
            total_available=sum(f["available"] for f in report["files"]),
            total_unavailable=sum(f["unavailable"] for f in report["files"]),
            total_notifications=sum(f["notifications"] for f in report["files"]),
            components_present=sorted(RUNTIME_FILES),
            task_group_count=len(output_groups),
            source_task_groups=output_groups,
            representative_research_only_statuses=[
                examples[k] for k in sorted(examples)
            ],
            integrity_limit=(
                "The original runner binds exact five emitted JSONL SHA-256/bytes/record "
                "counts and the post-run audit compares all three; this prevents silent "
                "drop, edit or reorder after the runner, but is not a new model replay."
                if runner.get("runtime_streams") is not None else
                "Legacy runner summary has NO original output-stream binding. "
                "Only as-consumed file hashes and task semantics are checked; silent "
                "row deletion in a legacy file may be undetectable."
            ),
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        report["status"] = "failed"
        report["error"] = str(exc)
        report["do_not_consume"] = True
    (output_dir / "summary.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    if report["status"] == "passed":
        lines = [
            "# HealthCar — source-isolated post-run runtime inventory",
            "",
            "**Completed runtime results from five separate research sources.**",
            "This command did NOT run new models, merge a physical vehicle, "
            "validate faults, or produce a universal health score.",
            "",
            f"Validated normalized records: **{report['total_records']:,}**; "
            f"available: **{report['total_available']:,}**, "
            f"unavailable: **{report['total_unavailable']:,}**, "
            f"original research notifications: **{report['total_notifications']:,}**.",
            "",
            "The prior 12-step runner must report PASS. "
            + ("Exact runtime stream bytes/records match the original runner binding."
               if report["runtime_streams_bound_to_original_runner"] else
               "This legacy source runner does not bind output bytes; integrity is limited.")
            + " The report never re-runs models or independent scientific validation.",
            "",
        ]
        for component in RUNTIME_FILES:
            f = next(f for f in report["files"] if f["component"] == component)
            lines += [
                f"## {component.title()}",
                "",
                f"Source-bound results: {f['records']:,}; "
                f"available {f['available']:,}; unavailable {f['unavailable']:,}; "
                f"notifications {f['notifications']:,}. "
                f"Distinct original asset/session/clock identities: "
                f"{f['distinct_source_asset_session_clocks']:,}.",
                "",
            ]
            for g in output_groups:
                if g["component"] != component:
                    continue
                lines += [
                    f"- \`{g['task']}\` — {g['prediction_kind']}, "
                    f"horizon {g['horizon']} {g['horizon_unit']}; "
                    f"available {g['counts'].get('available', 0):,}, "
                    f"unavailable {g['counts'].get('unavailable', 0):,}, "
                    f"notifications {g['counts'].get('notifications', 0):,}; "
                    f"asset type \`{g['asset_type']}\`; clock \`{g['source_clock']}\`.",
                ]
            lines.append("")
        lines += [
            "## Interpretation",
            "",
            "A recorded review/notification is the source component's original "
            "research decision, not a diagnosed physical fault or repair order. "
            "The charging-session probability refers to a coded termination "
            "event, never vehicle failure. Missing source inputs remain "
            "unavailable, not healthy.",
            "",
            "**G5 unified source-to-model orchestration remains open; this "
            "is a post-run inventory, not a fresh execution across five runtimes. "
            "Battery G6 external physical-EV acceptance remains open.**",
            "",
        ]
        (output_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return report
