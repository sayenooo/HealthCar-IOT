"""Human-readable advisories without unsupported vehicle-failure diagnosis."""
import numpy as np

def battery_health_advice(measured_soh, forecast_soh=None, horizon=None):
    if not np.isfinite(measured_soh) or measured_soh<=0:
        return 'Sensor/calibration data invalid; do not issue a condition assessment.'
    if measured_soh<0.8:
        base='Capacity is below the 80% of initial measured capacity reference. Arrange a battery health check.'
    elif measured_soh<0.9:
        base='Some measured capacity decline is present. Continue periodic battery checks.'
    else:
        base='No advanced capacity decline established by this indicator alone.'
    if forecast_soh is not None and horizon is not None:
        base+=f' Estimated SOH {horizon} cycles ahead: {100*forecast_soh:.1f}% (research forecast, not failure probability).'
    return base


def monitoring_advice(flag,quality_alert=False):
    if quality_alert: return 'Check sensor/telemetry quality before drawing diagnostic conclusions.'
    if flag: return 'An unusual sensor pattern was detected; repeat the measurement and seek professional inspection if persistent.'
    return 'No unusual pattern was flagged by this model; normal output does not guarantee absence of faults.'
