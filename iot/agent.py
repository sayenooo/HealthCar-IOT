"""Deterministic, evidence-scoped advisory agent. No model threshold changes."""
from collections import Counter

VERSION="contextual-agent-v2"
WINDOW=5

def stable_identity(result, measurement=None):
    identity=dict(result["identity"])
    # Motor files and session-risk row IDs identify individual records.
    # Only accepted measurement streams supply stable grouping; archived playback
    # continues to use its original identity.
    if measurement is not None and (identity["component"]=="motor" or result["task"]=="session_technical_termination_risk"):
        identity["source_id"]=measurement["stream_id"]
    return identity

def decide_context(result, history=(), previous=None, measurement=None):
    # Caller supplies only earlier results in the same source/task/horizon.
    identity=result["identity"]
    prediction=result["prediction"]
    def scope(r):
        return (stable_identity(r,measurement),r["task"],r["prediction"]["horizon"],r["timing"]["time_basis"])
    prior=[r for r in history if scope(r)==scope(result)][-(WINDOW-1):]
    observations=prior+[result]
    counts=Counter()
    streak=0
    for r in observations:
        if r["status"]!="available":
            counts["unavailable"]+=1
            streak=0
        elif r["decision"]["review"]:
            counts["review"]+=1
            streak+=1
        else:
            counts["unflagged"]+=1
            streak=0
        counts["notification"]+=int(r["decision"]["notification"])
    decision=result["decision"]
    if result["status"]!="available":
        action,reason="request_observations",result["unavailable_reason"]
        recommendation="Obtain sufficient valid observations before reassessing; missing evidence is not evidence of health."
        if counts["review"]:
            recommendation+=" Earlier review flags remain unresolved by this observation."
    elif decision["notification"]:
        action,reason="early_warning","original_model_notification"
        recommendation=decision["recommendation"]
    elif decision["review"]:
        action="recommend_inspection"
        reason="repeated_original_review" if streak>=2 else "original_model_review"
        recommendation=decision["recommendation"]
        if streak>=2:
            recommendation+=f" Review flags recur in {streak} consecutive available results within the recent observation window."
    else:
        action,reason="continue_monitoring","no_original_review_flag"
        recommendation="Continue monitoring; absence of a review flag does not establish health."
        if counts["review"]:
            reason="reassess_recent_review"
            recommendation+=" Recent review flags remain in the history; continue reassessment before drawing conclusions."
    # Compare only source-compatible observations. This is not a new anomaly score.
    latest=prior[-1] if prior else None
    current_value=result["observation"]["value"]
    previous_value=latest["observation"]["value"] if latest else None
    delta=None
    if latest and result["status"]==latest["status"]=="available" and type(current_value) in (int,float) and type(previous_value) in (int,float):
        import math
        difference=current_value-previous_value
        if math.isfinite(difference):
            delta=difference
    evidence=dict(task=result["task"],status=result["status"],review=decision["review"],
                  notification=decision["notification"],model=result["model"],
                  original_recommendation=decision["recommendation"],identity=identity,
                  data_quality=result["data_quality"],observation=result["observation"],
                  prediction=prediction,timing=result["timing"],event_probability=result["event_probability"],
                  observation_delta=delta,observation_delta_unit=result["observation"]["unit"] if delta is not None else None)
    if measurement is not None:
        evidence["input_measurement"]={k:measurement[k] for k in ("source","source_clock","measurements","provenance")}
        if measurement["source"]=="session_risk":
            evidence["input_measurement"]["context"]=measurement["context"]
    return dict(policy_version=VERSION,action=action,reason=reason,recommendation=recommendation,
                prior_action=previous["action"] if previous else None,
                changed=previous is None or previous["action"]!=action,
                evidence=evidence,context=dict(window_records=len(observations),window_limit=WINDOW,
                    available=counts["review"]+counts["unflagged"],unavailable=counts["unavailable"],
                    review_flags=counts["review"],notifications=counts["notification"],
                    consecutive_reviews=streak,source_clocks=[r["timing"]["as_of"] for r in observations]),
                cycle=["observe","analyze","decide","act","reassess"],
                next_step="await_next_valid_observation",informational_only=True)
