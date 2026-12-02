"""Vehicle product policy: explicit per-asset limits, advisory only.

Never apply historical model artifacts to incompatible live vehicle signals.
A configured SOC target is a charging preference, not a battery fault.
"""
import json
from pathlib import Path
from iot.vehicle_pilot import CHANNELS, ID, finite

def load_profiles(path):
    if path is None:
        return {}
    doc=json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return validate_profiles(doc)

def validate_profiles(doc):
    if not isinstance(doc,dict) or set(doc)!={"profiles"} or not isinstance(doc["profiles"],list):
        raise ValueError("Expected a profiles array")
    profiles={}
    for p in doc["profiles"]:
        if not isinstance(p,dict) or set(p)!={"asset","mode","limits"}:
            raise ValueError("Invalid profile fields")
        asset,mode,limits=p["asset"],p["mode"],p["limits"]
        if not isinstance(asset,str) or not ID.fullmatch(asset) or mode not in ("bench","gateway"):
            raise ValueError("Profiles require an explicit bench or gateway asset")
        if (asset,mode) in profiles or not isinstance(limits,dict):
            raise ValueError("Duplicate profile or invalid limits")
        for channel,rule in limits.items():
            if channel not in CHANNELS or channel.startswith("research_") or not isinstance(rule,dict) or not rule:
                raise ValueError("Invalid profile channel")
            allowed={"target_min"} if channel=="battery_soc_pct" else {"min","max"}
            if not set(rule)<=allowed:
                raise ValueError("Unsupported rule for "+channel)
            lo,hi=CHANNELS[channel][-2:]
            if any(not finite(v) or not lo<=v<=hi for v in rule.values()):
                raise ValueError("Invalid limit for "+channel)
            if "min" in rule and "max" in rule and rule["min"]>=rule["max"]:
                raise ValueError("Invalid range for "+channel)
        profiles[(asset,mode)]=limits
    return profiles

def assess(signal,mode,rule):
    label,unit,value=signal["label"],signal["unit"],signal["value"]
    def result(status,comment,**extra):
        return dict(status=status,comment=comment,observed=value,unit=unit,rule=rule,**extra)
    if mode=="replay":
        return result("research_only","Historical research asset. Vehicle-specific limits and fault diagnosis do not apply.")
    if signal["stale"]:
        return result("stale","Measurement is stale. Verify the connection before drawing conclusions.")
    if not rule:
        return result("unconfigured","No operating limit configured for this signal. Component health is unknown.")
    def fmt(v): return f"{v:.2f}".rstrip("0").rstrip(".")+" "+unit
    if "target_min" in rule:
        target=rule["target_min"]
        if value<target:
            return result("target_below",f"{label} is {fmt(value)}, below your configured charging target of {fmt(target)}. Consider charging before your next trip. This is not a battery fault.")
        return result("within_target",f"{label} meets your configured charging target. Battery health is not established by charge level.")
    def outside(v):
        return ("min" in rule and v<rule["min"]) or ("max" in rule and v>rule["max"])
    if outside(value):
        return result("warning",f"{label} is {fmt(value)}, outside the configured range. Check operating conditions and manufacturer guidance; seek qualified service if the deviation persists.")
    forecast=signal.get("forecast")
    if forecast and outside(forecast["value"]):
        return result("forecast_warning",f"{label} is {fmt(value)}. Experimental trend estimates {fmt(forecast['value'])} in {forecast['horizon_seconds']} seconds, outside the configured range. Review the trend; this is not a validated fault prediction.",forecast_value=forecast["value"])
    return result("within_range",f"{label} is within the configured range. This does not establish component health.")

def enrich(state,profiles):
    from iot.product_context import analyze
    for asset in state["assets"]:
        rules=profiles.get((asset["asset"],asset["mode"]),{})
        for signal in asset["signals"]:
            signal["assessment"]=assess(signal,asset["mode"],rules.get(signal["channel"]))
        asset["profile_configured"]=bool(rules)
        asset["agent_summary"]=analyze(asset)
    state["agent_status"]="Deterministic evidence-based advisory; no LLM or vehicle commands"
    state["model_status"]="Experimental temperature trend and shadow regression; original ML models are source-specific and not enabled for gateway input"
    return state
