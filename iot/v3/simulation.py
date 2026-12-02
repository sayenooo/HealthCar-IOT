"""Two synthetic scenarios delivered through the authenticated pilot ingress."""
import json
import math
from threading import Event
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

DRIVE = "bench-healthcar"
CHARGE = "bench-fast-charge"
CADENCE = 3
SEED_COUNT = 48


def scenario(asset, elapsed):
    phase = elapsed / 24
    wave = math.sin(phase)
    if asset == CHARGE:
        taper = math.exp(-max(0, elapsed - 300) / 400)
        power = (119 + 7 * math.cos(phase / 2)) * taper
        return {
            "battery_soc_pct": 68 + 0.04 * min(elapsed, 300) + 16 * (1 - taper),
            "battery_voltage_v": 394 + 3 * wave,
            "battery_current_a": -power * 1000 / (394 + 3 * wave),
            "battery_temp_c": 34 + 1.6 * wave,
            "motor_rpm": 0,
            "motor_temp_c": 31 + wave,
            "inverter_temp_c": 36 + wave,
            "inverter_dc_voltage_v": 394 + 3 * wave,
            "coolant_temp_c": 36 + 1.3 * wave,
            "charging_current_a": power * 1000 / (394 + 3 * wave),
            "charging_power_kw": power,
        }
    return {
        "battery_soc_pct": 46 + 30 * math.exp(-elapsed / 5000),
        "battery_voltage_v": 388 + 3.5 * wave,
        "battery_current_a": 47 + 14 * wave,
        "battery_temp_c": 31 + 1.9 * wave,
        "motor_rpm": 3150 + 210 * wave,
        "motor_temp_c": 53 + 2.9 * wave,
        "motor_vibration_rms_mps2": 1.2 + 0.18 * wave,
        "inverter_temp_c": 46 + 8 * math.exp(-((elapsed + 13) / 4) ** 2) + wave,
        "inverter_dc_voltage_v": 391 + 4 * wave,
        "coolant_temp_c": 41.7 + 1.2 * wave,
        "charging_current_a": 0,
        "charging_power_kw": 0,
    }


def feed(port: int, token: str, stop: Event):
    start = time.time()
    sequence = 0
    try:
        while not stop.is_set():
            sequence += 1
            elapsed = CADENCE * (sequence - SEED_COUNT)
            for asset in (DRIVE, CHARGE):
                signals = {key: round(value, 4) for key, value in scenario(asset, elapsed).items()}
                request = Request(
                    f"http://127.0.0.1:{port}/api/telemetry",
                    data=json.dumps(dict(asset=asset, mode="bench", seq=sequence,
                                         timestamp=start + elapsed, signals=signals)).encode(),
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
                )
                with urlopen(request, timeout=2) as response:
                    response.read()
            if sequence >= SEED_COUNT:
                stop.wait(max(0, start + elapsed + CADENCE - time.time()))
    except (URLError, OSError) as error:
        if not stop.is_set():
            print(f"Synthetic telemetry stopped: {error}", flush=True)
