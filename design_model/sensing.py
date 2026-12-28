"""SW-R1 dual-encoder torque sensing study.

SW-R1 is a later revision. The bench torque sensor stays the ground truth.
The estimate is the difference between the motor angle divided by the ratio
and the output angle, times the stiffness of the series element.
"""

from __future__ import annotations

import math

from design_model import strain_wave
from design_model.strain_wave import StrainWaveDesign

# Planning shear allowable for the sensing element at the peak torque.
ELEMENT_SHEAR_ALLOW = 150e6


def element(radius: float, wall: float, length: float) -> dict:
    j = 2.0 * math.pi * radius**3 * wall
    k = strain_wave.G_PA * j / length
    tau = strain_wave.T_PEAK_NM / (2.0 * math.pi * radius**2 * wall)
    return {"radius_m": radius, "wall_m": wall, "length_m": length, "k": k, "tau_peak_pa": tau}


def encoder_rows(k: float) -> list[dict]:
    rows = []
    for out_bits in (14, 16, 17, 18, 19, 20, 21, 22):
        count = 2.0 * math.pi / 2**out_bits
        rows.append({
            "output_bits": out_bits,
            "count_arcsec": math.degrees(count) * 3600.0,
            "torque_per_count_nm": k * count,
            "counts_at_cont": strain_wave.T_CONT_NM / (k * count),
            "share_of_cont_pct": 100.0 * k * count / strain_wave.T_CONT_NM,
        })
    return rows


def study(sw: StrainWaveDesign, spacing_arc_m: float) -> dict:
    base = element(sw.diaphragm_r_m, sw.diaphragm_t_m, sw.diaphragm_l_m)
    # A softer element: longer and thinner, held inside the shear allowable.
    options = []
    for wall_mm in (0.3, 0.4, 0.5, 0.6):
        for length_mm in (20.0, 30.0, 40.0, 60.0):
            e = element(sw.diaphragm_r_m, wall_mm * 1e-3, length_mm * 1e-3)
            if e["tau_peak_pa"] <= ELEMENT_SHEAR_ALLOW:
                options.append(e)
    soft = min(options, key=lambda e: e["k"])
    # Transmission error of one spacing gate, seen as false torque.
    spacing_rad = spacing_arc_m / sw.r_pitch_m
    # Motor encoder referred to the output.
    motor_bits = 14
    motor_ref = 2.0 * math.pi / 2**motor_bits / sw.ratio
    # Resonance of the sensing element with a planning link inertia.
    link_inertia = 0.05
    f_base = math.sqrt(base["k"] / link_inertia) / (2.0 * math.pi)
    f_soft = math.sqrt(soft["k"] / link_inertia) / (2.0 * math.pi)
    return {
        "base": base,
        "soft": soft,
        "options": options,
        "base_rows": encoder_rows(base["k"]),
        "soft_rows": encoder_rows(soft["k"]),
        "spacing_rad": spacing_rad,
        "false_torque_base_nm": base["k"] * spacing_rad,
        "false_torque_soft_nm": soft["k"] * spacing_rad,
        "motor_bits": motor_bits,
        "motor_ref_nm": base["k"] * motor_ref,
        "link_inertia": link_inertia,
        "f_base_hz": f_base,
        "f_soft_hz": f_soft,
    }


def self_check() -> None:
    e = element(0.018, 0.5e-3, 0.04)
    assert 30000 < e["k"] < 36000
    rows = encoder_rows(e["k"])
    assert rows[-1]["torque_per_count_nm"] < rows[0]["torque_per_count_nm"]
