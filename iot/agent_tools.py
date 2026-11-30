"""Course-facing, deterministic tool adapter for existing contextual decisions.

No I/O, vehicle control or approval execution. Risk is action risk, not a
diagnosis or calibrated failure probability. Original results are untouched.
"""
from copy import deepcopy
import hashlib
import json

VERSION = "course-agent-tools-v1"
ACTIONS = {
    "continue_monitoring": ("continue_monitoring", "LOW"),
    "request_observations": ("request_observations", "LOW"),
    "recommend_inspection": ("create_inspection_recommendation", "MEDIUM"),
    "early_warning": ("create_warning", "MEDIUM"),
}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def get_component_health(result):
    return deepcopy({
        "identity": result["identity"], "status": result["status"],
        "observation": result["observation"], "data_quality": result["data_quality"],
        "review": result["decision"]["review"],
        "notification": result["decision"]["notification"],
    })


def get_sensor_history(decision):
    # Only the bounded, source-scoped summary produced by the contextual agent.
    return deepcopy(decision["context"])


def get_prediction(result):
    return deepcopy({
        "prediction": result["prediction"],
        "event_probability": result["event_probability"],
        "model": result["model"], "timing": result["timing"],
    })


def build_plan(result, decision, *, run_id, stream_id, sequence):
    """Return deterministic tool calls and action proposals, not executions."""
    if not isinstance(run_id, str) or not run_id or not isinstance(stream_id, str) or not stream_id:
        raise ValueError("run and stream identity required")
    if type(sequence) is not int or sequence < 0:
        raise ValueError("invalid sequence")
    if decision.get("informational_only") is not True:
        raise ValueError("non-advisory decision")
    if decision.get("policy_version") != "contextual-agent-v2":
        raise ValueError("unsupported contextual policy")
    flags = result["decision"]
    if result["status"] != "available":
        expected = "request_observations"
    elif flags["notification"]:
        expected = "early_warning"
    elif flags["review"]:
        expected = "recommend_inspection"
    else:
        expected = "continue_monitoring"
    if decision.get("action") != expected:
        raise ValueError("decision inconsistent with model evidence")
    if decision["evidence"]["identity"] != result["identity"] or decision["evidence"]["task"] != result["task"]:
        raise ValueError("decision evidence identity mismatch")
    if decision["evidence"]["prediction"] != result["prediction"]:
        raise ValueError("decision prediction mismatch")
    key = {"run_id": run_id, "stream_id": stream_id, "sequence": sequence,
           "task": result["task"], "horizon": result["prediction"]["horizon"]}
    event_id = hashlib.sha256(_canonical(key).encode()).hexdigest()
    calls = [
        {"tool": "get_component_health", "output": get_component_health(result)},
        {"tool": "get_sensor_history", "output": get_sensor_history(decision)},
        {"tool": "get_prediction", "output": get_prediction(result)},
    ]
    proposals = []

    def propose(tool, risk, message):
        action_id = hashlib.sha256((event_id + ":" + tool).encode()).hexdigest()
        proposals.append({
            "action_id": action_id, "tool": tool, "risk": risk,
            "approval_required": risk == "HIGH",
            "status": "pending_approval" if risk == "HIGH" else "ready",
            "message": message, "informational_only": True,
        })

    tool, risk = ACTIONS[expected]
    propose(tool, risk, decision["recommendation"])
    # A simulated maintenance-ticket request is a separate high-impact workflow.
    # It never replaces or delays the informational warning.
    if expected == "early_warning":
        propose("request_maintenance_ticket", "HIGH",
                "Propose a simulated inspection ticket for human review; no physical diagnosis or control.")
    return {
        "version": VERSION, "event_id": event_id, "key": deepcopy(key),
        "identity": deepcopy(result["identity"]),
        "reason": decision["reason"], "tool_calls": calls,
        "proposals": proposals,
    }
