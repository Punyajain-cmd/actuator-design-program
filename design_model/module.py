"""Complete rotary and linear actuator modules around SW-R0 and PRS-R0.

The coupons are the transmissions. These modules add the housing, the
bearings, the shafts, and the joints that carry the same screening loads
into a robot. Bearing figures are the loads a purchased bearing has to
carry. No catalog bearing is selected here.
"""

from __future__ import annotations

import math

from design_model import motor, roller_screw, strain_wave
from design_model.roller_screw import RollerScrewDesign
from design_model.strain_wave import StrainWaveDesign

STEEL_E = 200e9
STEEL_G = 79e9
ALU_E = 69e9
ALU_G = 26e9
STEEL_RHO = 7850.0
ALU_RHO = 2700.0

# Planning allowables. Screening values, not coupon results.
SHAFT_SHEAR_ALLOW = 120e6
ALU_SHEAR_ALLOW = 60e6
BOLT_FRICTION = 0.15
M4_PRELOAD_N = 3000.0
M3_PRELOAD_N = 1700.0

# Rotary module geometry, millimetres. CAD/parameters.py carries the same values.
ROTARY = {
    "housing_wall": 4.0,
    "adapter": 6.0,
    "output_tube_length": 16.0,
    "output_tube_wall": 2.0,
    "bearing_section": 6.0,
    "bearing_width": 10.0,
    "flange": 5.0,
    "input_shaft": 8.0,
}

# Linear module geometry, millimetres.
LINEAR = {
    "tube_wall": 3.0,
    "rod_wall": 3.0,
    "thrust_width": 20.0,
    "thrust_od": 42.0,
    "journal": 10.0,
    "end_cap": 8.0,
    "key_width": 6.0,
    "key_length": 16.0,
    "coupling": 20.0,
}

REDUCTION_ETA = 0.95


def _tube_shear(torque: float, r_out: float, r_in: float) -> float:
    j = math.pi / 2.0 * (r_out**4 - r_in**4)
    return torque * r_out / j


def _tube_mass(r_out: float, r_in: float, length: float, rho: float) -> float:
    return math.pi * (r_out**2 - r_in**2) * length * rho


def _bolt_capacity(count: int, preload: float, radius: float) -> float:
    return count * BOLT_FRICTION * preload * radius


def rotary(sw: StrainWaveDesign) -> dict:
    g = {k: v * 1e-3 for k, v in ROTARY.items()}
    duty = motor.envelope(sw.t_motor_cont_nm)
    spline_out = sw.module_m * sw.z_circ / 2.0 + strain_wave.DEDENDUM_COEF * sw.module_m + 3.0e-3
    flex_root = sw.r_pitch_m - strain_wave.DEDENDUM_COEF * sw.module_m
    # The output tube sleeves over the flexspline neck.
    tube_in = flex_root
    tube_out = tube_in + g["output_tube_wall"]
    bearing_out = tube_out + g["bearing_section"]
    housing_in = max(spline_out, bearing_out)
    housing_out = housing_in + g["housing_wall"]
    housing_len = sw.face_m + g["output_tube_length"]
    motor_r = duty["housing_diameter_m"] / 2.0
    motor_l = duty["housing_length_m"]
    total_len = motor_l + g["adapter"] + housing_len + g["flange"]

    peak = strain_wave.T_PEAK_NM
    bolt_r = housing_in + g["housing_wall"] / 2.0
    flange_bolt_r = tube_out - 3.0e-3
    out_bolts = 6
    clamp = _bolt_capacity(out_bolts, M3_PRELOAD_N, flange_bolt_r)
    # The output flange is small, so the torque is taken by dowels as well.
    dowel_d = 4.0e-3
    dowels = 3
    dowel_force = peak / (dowels * flange_bolt_r)
    dowel_shear = dowel_force / (math.pi * dowel_d**2 / 4.0)

    shaft_shear = 16.0 * sw.t_motor_peak_nm / (math.pi * g["input_shaft"] ** 3)
    tube_shear = _tube_shear(peak, tube_out, tube_in)
    housing_shear = _tube_shear(peak, housing_out, housing_in)

    # External load case: a radial force on the output flange, offset from the bearing centre.
    overhang = g["bearing_width"] / 2.0 + g["flange"]
    radial_case = 200.0
    moment = radial_case * overhang
    # A link 250 mm long carrying the continuous torque puts this force on the bearing.
    link_case = strain_wave.T_CONT_NM / 0.25

    j_tube = math.pi / 2.0 * (tube_out**4 - tube_in**4)
    k_tube = STEEL_G * j_tube / g["output_tube_length"]

    housing_mass = _tube_mass(housing_out, housing_in, housing_len, ALU_RHO)
    tube_mass = _tube_mass(tube_out, tube_in, g["output_tube_length"], STEEL_RHO)
    flange_mass = _tube_mass(tube_out + 2e-3, 6e-3, g["flange"], STEEL_RHO)
    adapter_mass = _tube_mass(max(motor_r, housing_out), 6e-3, g["adapter"], ALU_RHO)
    # Planning motor mass from the housing volume at an assumed bulk density.
    motor_mass = math.pi * motor_r**2 * motor_l * 3500.0
    bearing_mass = _tube_mass(bearing_out, tube_out, g["bearing_width"], STEEL_RHO * 0.8)
    mass = housing_mass + tube_mass + flange_mass + adapter_mass + motor_mass + bearing_mass + sw.mass_gearset_kg

    return {
        "spline_out_m": spline_out,
        "tube_out_m": tube_out,
        "tube_in_m": tube_in,
        "bearing_out_m": bearing_out,
        "housing_in_m": housing_in,
        "housing_out_m": housing_out,
        "housing_len_m": housing_len,
        "motor_r_m": motor_r,
        "motor_l_m": motor_l,
        "total_len_m": total_len,
        "outer_d_m": 2.0 * max(motor_r, housing_out),
        "shaft_shear_pa": shaft_shear,
        "tube_shear_pa": tube_shear,
        "housing_shear_pa": housing_shear,
        "clamp_nm": clamp,
        "dowel_shear_pa": dowel_shear,
        "flange_bolt_r_m": flange_bolt_r,
        "housing_bolt_r_m": bolt_r,
        "radial_case_n": radial_case,
        "link_case_n": link_case,
        "overhang_m": overhang,
        "bearing_moment_nm": moment,
        "k_tube_nm_per_rad": k_tube,
        "mass_kg": mass,
        "motor_mass_kg": motor_mass,
        "housing_mass_kg": housing_mass,
        "surface_m2": 2.0 * math.pi * motor_r * motor_l + 2.0 * math.pi * housing_out * housing_len
        + math.pi * motor_r**2 + math.pi * housing_out**2,
        "fits_t0": 2.0 * housing_out <= 0.080,
    }


def linear(prs: RollerScrewDesign) -> dict:
    g = {k: v * 1e-3 for k, v in LINEAR.items()}
    half_depth = prs.pitch_m / 4.0 * 0.70
    nut_out = prs.d_n_m / 2.0 + half_depth + 4.0e-3
    flange_out = nut_out + 6.0e-3
    rod_out = nut_out
    rod_in = rod_out - g["rod_wall"]
    tube_in = flange_out + 1.0e-3
    tube_out = tube_in + g["tube_wall"]
    stroke = roller_screw.STROKE_M
    thread = stroke + prs.engagement_m
    rod_len = thread + 30e-3
    tube_len = thread + 36e-3

    peak = roller_screw.F_PEAK_N
    rod_area = math.pi * (rod_out**2 - rod_in**2)
    rod_stress = peak / rod_area
    rod_i = math.pi / 4.0 * (rod_out**4 - rod_in**4)
    rod_buckle = math.pi**2 * STEEL_E * rod_i / rod_len**2
    tube_area = math.pi * (tube_out**2 - tube_in**2)
    tube_stress = peak / tube_area

    screw_torque_peak = prs.t_ideal_cont_nm / prs.eta * peak / roller_screw.F_CONT_N
    journal_shear = 16.0 * screw_torque_peak / (math.pi * g["journal"] ** 3)
    key_force = screw_torque_peak / flange_out
    key_bearing = key_force / (g["key_length"] * 2.0e-3)

    # Thrust bearing: static capacity the purchased pair has to provide.
    thrust_static = 1.5 * peak
    # L10 life demand for a ball thrust pair, 1000 h at the continuous point.
    hours = 1000.0
    revs_m = prs.n_screw_rpm * 60.0 * hours / 1e6
    thrust_dynamic = roller_screw.F_CONT_N * revs_m ** (1.0 / 3.0)

    # Rod and screw compliance in series.
    k_rod = STEEL_E * rod_area / rod_len
    d_minor = prs.d_s_m - prs.pitch_m
    k_screw = roller_screw.E_PA * math.pi * d_minor**2 / 4.0 / thread
    k_mesh = roller_screw.F_CONT_N / (2.0 * prs.elastic_approach_m)
    k_total = 1.0 / (1.0 / k_rod + 1.0 / k_screw + 1.0 / k_mesh)

    options = []
    for ratio in (1.0, 2.0, 3.0, 4.0):
        eta = 1.0 if ratio == 1.0 else REDUCTION_ETA
        t_motor = prs.t_ideal_cont_nm / prs.eta / (ratio * eta)
        env = motor.envelope(t_motor)
        options.append({
            "ratio": ratio,
            "eta": eta,
            "torque_nm": t_motor,
            "peak_nm": t_motor * peak / roller_screw.F_CONT_N,
            "rpm": prs.n_screw_rpm * ratio,
            "rotor_m": env["rotor_diameter_m"],
            "housing_m": env["housing_diameter_m"],
            "length_m": env["housing_length_m"],
            "extra_heat_w": roller_screw.F_CONT_N * roller_screw.V_CONT_M_S / prs.eta * (1.0 / eta - 1.0),
        })
    chosen = options[2]

    tube_mass = _tube_mass(tube_out, tube_in, tube_len, ALU_RHO)
    rod_mass = _tube_mass(rod_out, rod_in, rod_len, STEEL_RHO)
    nut_mass = _tube_mass(nut_out, prs.d_n_m / 2.0, prs.engagement_m, STEEL_RHO)
    roller_mass = prs.n_rollers * STEEL_RHO * math.pi * prs.d_r_m**2 / 4.0 * prs.engagement_m
    motor_mass = math.pi * (chosen["housing_m"] / 2.0) ** 2 * chosen["length_m"] * 3500.0
    cap_mass = 2.0 * _tube_mass(tube_out, 5e-3, g["end_cap"], ALU_RHO)
    mass = tube_mass + rod_mass + nut_mass + roller_mass + motor_mass + cap_mass + prs.mass_screw_kg

    return {
        "nut_out_m": nut_out,
        "flange_out_m": flange_out,
        "rod_out_m": rod_out,
        "rod_in_m": rod_in,
        "tube_in_m": tube_in,
        "tube_out_m": tube_out,
        "rod_len_m": rod_len,
        "tube_len_m": tube_len,
        "thread_m": thread,
        "rod_stress_pa": rod_stress,
        "rod_buckle_safety": rod_buckle / peak,
        "tube_stress_pa": tube_stress,
        "screw_torque_peak_nm": screw_torque_peak,
        "journal_shear_pa": journal_shear,
        "key_force_n": key_force,
        "key_bearing_pa": key_bearing,
        "thrust_static_n": thrust_static,
        "thrust_dynamic_n": thrust_dynamic,
        "thrust_hours": hours,
        "k_total_n_per_m": k_total,
        "deflection_cont_m": roller_screw.F_CONT_N / k_total,
        "options": options,
        "chosen": chosen,
        "mass_kg": mass,
        "motor_mass_kg": motor_mass,
        "surface_m2": 2.0 * math.pi * tube_out * tube_len + math.pi * chosen["housing_m"] * chosen["length_m"]
        + math.pi * (chosen["housing_m"] / 2.0) ** 2,
        "fits_t0": 2.0 * tube_out <= 0.080 and max(tube_len, rod_len) <= 0.200,
    }


def self_check(sw: StrainWaveDesign, prs: RollerScrewDesign) -> None:
    r = rotary(sw)
    assert r["shaft_shear_pa"] < SHAFT_SHEAR_ALLOW
    assert r["tube_shear_pa"] < SHAFT_SHEAR_ALLOW
    assert r["housing_shear_pa"] < ALU_SHEAR_ALLOW
    assert r["dowel_shear_pa"] < SHAFT_SHEAR_ALLOW
    assert r["fits_t0"]
    lin = linear(prs)
    assert lin["rod_buckle_safety"] > 3.0
    assert lin["journal_shear_pa"] < SHAFT_SHEAR_ALLOW
    assert lin["rod_in_m"] > prs.d_s_m / 2.0 + prs.pitch_m
    assert lin["fits_t0"]
