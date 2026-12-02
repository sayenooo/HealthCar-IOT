"""Deterministic contextual explanations for the product's measured signals.

No fault diagnosis, new alert policy, external LLM, or vehicle commands.
Shadow forecasts remain evidence for review, never triggers.
"""
from math import isfinite

COMPONENTS=("battery","motor","inverter","thermal","charging")
ACTIVE={"warning","forecast_warning","target_below"}

def explain(signal, mode):
    assessment=signal.get("assessment") or {}
    status=assessment.get("status","unknown")
    model=signal.get("ml_shadow") or {}
    result=dict(status=status, recommendation=assessment.get("comment","No assessment available."),
                scope="contextual rule-based explanation; not a fault diagnosis",
                history=None, model=None)
    if mode not in ("bench","gateway") or signal.get("stale",True):
        result["data_status"]="historical" if mode=="replay" else "stale"
        return result
    result["data_status"]="fresh"
    points=signal.get("history") or []
    if points:
        # Only a contiguous recent segment; never describe movement across a gap.
        tail=[points[-1]]
        for p in reversed(points[:-1]):
            gap=tail[-1][0]-p[0]
            if not 0<gap<=60: break
            tail.append(p)
        if len(tail)>=2:
            elapsed=tail[0][0]-tail[-1][0]
            change=tail[0][1]-tail[-1][1]
            if isfinite(change) and isfinite(elapsed):
                result["history"]=dict(samples=len(tail),elapsed_seconds=elapsed,
                    change=change,unit=signal.get("unit",""),
                    direction="increasing" if change>0 else "decreasing" if change<0 else "unchanged")
    if model:
        result["model"]={"status":model.get("status","unknown"),"used_for_alerts":False}
        for field in ("mae","baseline_mae","evaluation_count","sample_count","required_samples"):
            if field in model: result["model"][field]=model[field]
        if model.get("status")=="experimental_forecast" and "value" in model:
            result["model"]["estimate"]=model["value"]
            result["model"]["horizon_seconds"]=model.get("horizon_seconds",30)
            rule=assessment.get("rule") or {}
            v=model["value"]
            result["model"]["outside_configured_range"]=(
                ("min" in rule and v<rule["min"]) or ("max" in rule and v>rule["max"])
                or ("target_min" in rule and v<rule["target_min"])) if rule else None
    return result

def analyze(asset):
    signals=asset.get("signals",[])
    mode=asset.get("mode")
    groups=[]
    for component in COMPONENTS:
        entries=[s for s in signals if s.get("component")==component]
        fresh=[s for s in entries if mode in ("bench","gateway") and not s.get("stale",True)]
        assessed=[s for s in fresh if (s.get("assessment") or {}).get("status") in
                  ACTIVE|{"within_range","within_target"}]
        groups.append(dict(component=component, observed=len(entries), fresh=len(fresh),
            assessed=len(assessed),
            advisories=sum((s.get("assessment") or {}).get("status") in ACTIVE for s in assessed),
            shadow_forecasts=sum((s.get("ml_shadow") or {}).get("status")=="experimental_forecast" for s in fresh)))
    for signal in signals:
        signal["agent_context"]=explain(signal,mode)
    return dict(components=groups,scope="coverage and configured advisories only; component health unknown")
