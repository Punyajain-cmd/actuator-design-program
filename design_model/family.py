"""Later size candidates from the same sizing models.

These are candidates for after SW-R0 and PRS-R0 have been measured. They use
the same assumptions, so a measured correction to R0 moves every one of them.
"""

from __future__ import annotations

import math
from contextlib import contextmanager

from design_model import machines, motor, roller_screw, strain_wave

ROTARY_SIZES = (5.0, 10.0, 15.0, 20.0, 30.0, 45.0)
LINEAR_SIZES = (1000.0, 2500.0, 5000.0, 10000.0, 20000.0)


@contextmanager
def _override(module, **values):
    saved = {k: getattr(module, k) for k in values}
    for k, v in values.items():
        setattr(module, k, v)
    try:
        yield
    finally:
        for k, v in saved.items():
            setattr(module, k, v)


def rotary_family() -> list[dict]:
    peak_ratio = strain_wave.T_PEAK_NM / strain_wave.T_CONT_NM
    rpm = strain_wave.N_OUT_CONT_RPM
    rows = []
    for torque in ROTARY_SIZES:
        with _override(strain_wave, T_CONT_NM=torque, T_PEAK_NM=torque * peak_ratio,
                       P_CONT_W=torque * rpm * 2.0 * math.pi / 60.0):
            best = None
            for ratio in (30, 40, 50, 60):
                for module_mm in (0.45, 0.5, 0.6, 0.7, 0.8, 1.0, 1.25):
                    # Hold the SW-R0 face proportion, 8 mm on a 36 mm pitch diameter.
                    face_floor = module_mm * ratio * 2 * 8.0 / 36.0
                    for t_over in (1.0, 1.2, 1.5, 1.8, 2.2):
                        for face_mm in (8.0, 10.0, 12.0, 14.0, 16.0, 20.0, 25.0, 30.0):
                            if face_mm < face_floor - 1e-9:
                                continue
                            d = strain_wave.evaluate(ratio * 2, module_mm * 1e-3, t_over * module_mm * 1e-3, face_mm * 1e-3)
                            if d is None or not d.first_process:
                                continue
                            if best is None or (d.mass_gearset_kg, d.sigma_oval_pa) < (best.mass_gearset_kg, best.sigma_oval_pa):
                                best = d
        if best is None:
            rows.append({"cont_nm": torque, "peak_nm": round(torque * peak_ratio, 1), "status": "outside the model range"})
            continue
        od = machines.circular_spline_od_m(best)
        env = motor.envelope(best.t_motor_cont_nm)
        rows.append({
            "cont_nm": torque,
            "peak_nm": round(torque * peak_ratio, 1),
            "ratio": best.ratio,
            "module_mm": round(best.module_m * 1e3, 2),
            "wall_mm": round(best.wall_m * 1e3, 3),
            "face_mm": round(best.face_m * 1e3, 1),
            "pitch_d_mm": round(best.r_pitch_m * 2e3, 1),
            "spline_od_mm": round(od * 1e3, 1),
            "gearset_g": round(best.mass_gearset_kg * 1e3, 1),
            "motor_nm": round(best.t_motor_cont_nm, 3),
            "motor_rpm": round(best.n_motor_cont_rpm),
            "motor_housing_mm": round(env["housing_diameter_m"] * 1e3, 1),
            "heat_w": round(best.heat_cont_w, 1),
            "binding": best.binding,
            "fits_t0_e0": od < 0.080,
            "status": "candidate after SW-R0 is measured",
        })
    keys = list(max(rows, key=len).keys())
    return [{k: r.get(k, "") for k in keys} for r in rows]


def _screen(d_s, starts, pitch, crown, engagement):
    """Contact screen without the pitch-error search."""
    d_r = d_s / starts
    if d_r < 2.0e-3 or d_r > 0.45 * d_s:
        return None
    d_n = d_s + 2.0 * d_r
    n_roll = roller_screw.max_rollers(d_s, d_r)
    n_threads = int(math.floor(engagement / pitch))
    if n_roll < 5 or n_threads < 6:
        return None
    helix = math.atan(starts * pitch / (math.pi * d_s))
    base = roller_screw.evaluate_contact_row(d_s, d_r, d_n, pitch, crown, n_threads, roller_screw.F_CONT_N / n_roll, helix, 0.0)
    peak = roller_screw.evaluate_contact_row(d_s, d_r, d_n, pitch, crown, n_threads, roller_screw.F_PEAK_N / n_roll, helix, 0.0)
    if base is None or peak is None:
        return None
    if peak["a_m"] > 0.45 * roller_screw._flank_usable(pitch):
        return None
    if base["pmax_pa"] > roller_screw.P_CONT_ALLOW or peak["pmax_pa"] > roller_screw.P_PEAK_ALLOW:
        return None
    z_roller = max(12, int(math.floor(d_r / 0.25e-3)))
    fine = 0 if d_r / z_roller >= 0.25e-3 - 1e-12 else 1
    margin = 0 if base["pmax_pa"] <= 1500e6 else 1
    # Keep the lead near the PRS-R0 proportion so the screw torque stays modest.
    coarse = 0 if starts * pitch <= 0.35 * d_s else 1
    return (fine, margin, coarse, d_s, base["pmax_pa"])


def linear_family(reference: roller_screw.RollerScrewDesign | None = None) -> list[dict]:
    peak_ratio = roller_screw.F_PEAK_N / roller_screw.F_CONT_N
    base_force = roller_screw.F_CONT_N
    rows = []
    for force in LINEAR_SIZES:
        with _override(roller_screw, F_CONT_N=force, F_PEAK_N=force * peak_ratio):
            pool = []
            for d_mm in (8.0, 10.0, 12.0, 14.0, 16.0, 20.0, 25.0, 32.0):
                for starts in (4, 5):
                    for p_mm in (0.6, 0.8, 1.0, 1.25, 1.5, 2.0):
                        for crown_mm in (8.0, 12.0, 20.0, 40.0):
                            args = (d_mm * 1e-3, starts, p_mm * 1e-3, crown_mm * 1e-3, 1.4 * d_mm * 1e-3)
                            key = _screen(*args)
                            if key is not None:
                                pool.append((key, args))
                # Stop growing the screw once a size with pressure margin exists.
                if any(k[:3] == (0, 0, 0) for k, _ in pool):
                    break
            pool.sort(key=lambda item: item[0])
            if reference is not None and force == base_force:
                best = reference
            else:
                found = []
                for key, args in pool[:6]:
                    d = roller_screw.evaluate(*args)
                    if d is not None:
                        found.append((key[:3], roller_screw.selection_key(d), d))
                best = min(found, key=lambda f: f[:2])[2] if found else None
        if best is None:
            rows.append({"cont_n": force, "peak_n": round(force * peak_ratio), "status": "outside the model range"})
            continue
        t_motor = best.t_ideal_cont_nm / best.eta
        rows.append({
            "cont_n": force,
            "peak_n": round(force * peak_ratio),
            "screw_d_mm": round(best.d_s_m * 1e3, 1),
            "starts": best.n_starts,
            "pitch_mm": round(best.pitch_m * 1e3, 2),
            "lead_mm": round(best.lead_m * 1e3, 2),
            "rollers": best.n_rollers,
            "engagement_mm": round(best.engagement_m * 1e3, 2),
            "crown_mm": round(best.crown_m * 1e3, 1),
            "pmax_cont_mpa": round(best.pmax_cont_pa / 1e6),
            "pmax_peak_mpa": round(best.pmax_peak_pa / 1e6),
            "lead_limit_um": round(best.cumulative_lead_limit_m * 1e6, 2),
            "roller_match_um": round(best.roller_axial_match_m * 1e6, 2),
            "screw_nm": round(t_motor, 2),
            "screw_rpm": round(best.n_screw_rpm),
            "heat_w": round(best.heat_cont_w, 1),
            "fits_t0": (best.d_n_m + 0.010) < 0.080,
            "status": "candidate after PRS-R0 is measured",
        })
    keys = list(max(rows, key=len).keys())
    return [{k: r.get(k, "") for k in keys} for r in rows]
