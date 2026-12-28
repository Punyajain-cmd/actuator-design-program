"""Thermal derate for the first actuator board.

The screening torque is a bench load, not a product rating.
Trip temperatures stay unset until the dyno measures them.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

SCREEN_TORQUE_NM = 15.0
GEAR_HEAT_W = 22.0


@dataclass(frozen=True)
class Limits:
    t_start_c: float | None
    t_limit_c: float | None
    adc_open: int = 1000
    adc_short: int = 20


def allowed_torque(adc_gear: int, adc_motor: int, temp_gear_c: float | None, temp_motor_c: float | None, limits: Limits) -> tuple[float, str]:
    if not 0 <= limits.adc_short < limits.adc_open <= 1023:
        return 0.0, "SENSOR"
    for adc in (adc_gear, adc_motor):
        if not isfinite(adc) or adc >= limits.adc_open or adc <= limits.adc_short:
            return 0.0, "SENSOR"
    if any(t is None or not isfinite(t) for t in (limits.t_start_c, limits.t_limit_c)):
        return 0.0, "UNMEASURED"
    if limits.t_start_c <= 0 or limits.t_limit_c <= limits.t_start_c:
        return 0.0, "UNMEASURED"
    if any(t is None or not isfinite(t) for t in (temp_gear_c, temp_motor_c)):
        return 0.0, "SENSOR"
    temp = max(temp_gear_c, temp_motor_c)
    if temp >= limits.t_limit_c:
        return 0.0, "LIMIT"
    if temp <= limits.t_start_c:
        return SCREEN_TORQUE_NM, "HOLD"
    span = limits.t_limit_c - limits.t_start_c
    fraction = (limits.t_limit_c - temp) / span
    return SCREEN_TORQUE_NM * fraction, "DERATE"


def planning_rise_k(heat_w: float, r_th_k_per_w: float) -> float:
    return heat_w * r_th_k_per_w


def self_check() -> None:
    unset = Limits(None, None)
    assert allowed_torque(500, 500, 25.0, 25.0, unset) == (0.0, "UNMEASURED")
    measured = Limits(60.0, 80.0)
    assert allowed_torque(500, 500, 40.0, 41.0, measured) == (15.0, "HOLD")
    torque, reason = allowed_torque(500, 500, 70.0, 65.0, measured)
    assert reason == "DERATE" and abs(torque - 7.5) < 1e-9
    assert allowed_torque(500, 500, 80.0, 70.0, measured) == (0.0, "LIMIT")
    assert allowed_torque(1023, 500, 40.0, 40.0, measured) == (0.0, "SENSOR")
    assert allowed_torque(500, 0, 40.0, 40.0, measured) == (0.0, "SENSOR")
    assert abs(planning_rise_k(GEAR_HEAT_W, 4.0) - 88.0) < 1e-9


if __name__ == "__main__":
    self_check()
    print("derate checks passed")
    print(f"gear heat at the screening load {GEAR_HEAT_W:.0f} W")
    print("trip temperatures unset until the dyno measures them")
