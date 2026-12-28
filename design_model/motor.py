"""Motor duty for the first bought motors, and a rare-earth-free planning envelope.

The first robot unit uses a bought motor. The duty comes from the screening
loads and the assumed transmission efficiency. Those efficiencies are not
measurements. The induction envelope uses an assumed air-gap shear. It is a
size for a later motor made here, not a purchased part and not a rating.
"""

from __future__ import annotations

import math

from design_model.roller_screw import F_PEAK_N, RollerScrewDesign
from design_model.strain_wave import StrainWaveDesign

# Planning air-gap shear for a small induction rotor. Not a measurement.
SHEAR_PA = 8000.0
STACK_OVER_DIAMETER = 1.0
HOUSING_OVER_ROTOR = 1.8


def shaft_power_w(torque_nm: float, rpm: float) -> float:
    return torque_nm * rpm * 2.0 * math.pi / 60.0


def rotor_diameter_m(torque_nm: float, shear_pa: float = SHEAR_PA, stack_ratio: float = STACK_OVER_DIAMETER) -> float:
    # T = (pi/2) * shear * D^2 * L, with L = stack_ratio * D.
    return (2.0 * torque_nm / (math.pi * shear_pa * stack_ratio)) ** (1.0 / 3.0)


def envelope(torque_nm: float) -> dict:
    rotor = rotor_diameter_m(torque_nm)
    stack = rotor * STACK_OVER_DIAMETER
    housing = rotor * HOUSING_OVER_ROTOR
    return {
        "rotor_diameter_m": rotor,
        "stack_m": stack,
        "housing_diameter_m": housing,
        "housing_length_m": stack + 0.020,
    }


def duties(sw: StrainWaveDesign, prs: RollerScrewDesign) -> dict:
    sw_peak_force_ratio = F_PEAK_N / 5000.0
    prs_motor_cont = prs.t_ideal_cont_nm / prs.eta
    prs_motor_peak = prs_motor_cont * sw_peak_force_ratio
    sw_env = envelope(sw.t_motor_cont_nm)
    prs_env = envelope(prs_motor_cont)
    return {
        "shear_pa": SHEAR_PA,
        "sw_torque_cont_nm": sw.t_motor_cont_nm,
        "sw_torque_peak_nm": sw.t_motor_peak_nm,
        "sw_speed_rpm": sw.n_motor_cont_rpm,
        "sw_power_cont_w": shaft_power_w(sw.t_motor_cont_nm, sw.n_motor_cont_rpm),
        "prs_torque_cont_nm": prs_motor_cont,
        "prs_torque_peak_nm": prs_motor_peak,
        "prs_speed_rpm": prs.n_screw_rpm,
        "prs_power_cont_w": shaft_power_w(prs_motor_cont, prs.n_screw_rpm),
        "sw_envelope": sw_env,
        "prs_envelope": prs_env,
    }


def self_check() -> None:
    diameter = rotor_diameter_m(0.463)
    assert 0.030 < diameter < 0.040
    power = shaft_power_w(0.463, 2400.0)
    assert 110.0 < power < 120.0
