"""Robot integration cases for the rotary and linear modules.

A two-joint arm uses two rotary modules. A knee linkage uses one linear
module. The geometry is a planning layout for sizing, not a robot design.
"""

from __future__ import annotations

import math

from design_model import roller_screw, strain_wave

G = 9.81

ARM = {
    "upper_m": 0.30,
    "fore_m": 0.30,
    "link_kg_per_m": 1.2,
    "payload_kg": 1.0,
}

KNEE = {
    "lever_m": 0.040,
    "anchor_m": 0.250,
    "range_deg": 90.0,
    "joint_nm": 60.0,
    "joint_peak_nm": 160.0,
}


def arm(module_mass_kg: float, payload_kg: float | None = None) -> dict:
    a = ARM
    payload = a["payload_kg"] if payload_kg is None else payload_kg
    l1, l2 = a["upper_m"], a["fore_m"]
    m1, m2 = l1 * a["link_kg_per_m"], l2 * a["link_kg_per_m"]
    # Worst case: both links horizontal.
    elbow = G * (m2 * l2 / 2.0 + payload * l2)
    shoulder = G * (m1 * l1 / 2.0 + module_mass_kg * l1 + m2 * (l1 + l2 / 2.0) + payload * (l1 + l2))
    # Payload that uses the full continuous screening torque at the shoulder.
    fixed = G * (m1 * l1 / 2.0 + module_mass_kg * l1 + m2 * (l1 + l2 / 2.0))
    max_payload = max(0.0, (strain_wave.T_CONT_NM - fixed) / (G * (l1 + l2)))
    inertia = m1 * l1**2 / 3.0 + module_mass_kg * l1**2 + m2 * (l1 + l2 / 2.0) ** 2 + payload * (l1 + l2) ** 2
    # Acceleration available from the peak torque above the gravity load.
    accel = max(0.0, strain_wave.T_PEAK_NM - shoulder) / inertia
    return {
        "payload_kg": payload,
        "elbow_nm": elbow,
        "shoulder_nm": shoulder,
        "shoulder_share": shoulder / strain_wave.T_CONT_NM,
        "elbow_share": elbow / strain_wave.T_CONT_NM,
        "max_payload_kg": max_payload,
        "inertia": inertia,
        "accel_rad_s2": accel,
        "reach_m": l1 + l2,
    }


def arm_map(module_mass_kg: float) -> list[dict]:
    a = ARM
    l1, l2 = a["upper_m"], a["fore_m"]
    m1, m2 = l1 * a["link_kg_per_m"], l2 * a["link_kg_per_m"]
    p = a["payload_kg"]
    rows = []
    for q1 in range(-90, 91, 30):
        for q2 in range(-120, 121, 30):
            t1, t2 = math.radians(q1), math.radians(q1 + q2)
            c1, c2 = math.cos(t1), math.cos(t2)
            elbow = G * (m2 * l2 / 2.0 + p * l2) * c2
            shoulder = G * (m1 * l1 / 2.0 + (module_mass_kg + m2 + p) * l1) * c1 + elbow
            rows.append({
                "shoulder_deg": q1,
                "elbow_deg": q2,
                "x_mm": round((l1 * c1 + l2 * c2) * 1e3, 1),
                "y_mm": round((l1 * math.sin(t1) + l2 * math.sin(t2)) * 1e3, 1),
                "shoulder_nm": round(shoulder, 3),
                "elbow_nm": round(elbow, 3),
            })
    return rows


def knee(lever: float | None = None) -> dict:
    """Linear actuator from an anchor on the thigh to a lever on the shank.

    The joint angle 0 puts the lever perpendicular to the thigh.
    """
    k = KNEE
    r = k["lever_m"] if lever is None else lever
    d = k["anchor_m"]
    half = k["range_deg"] / 2.0
    rows = []
    steps = 19
    for i in range(steps):
        q = math.radians(-half + k["range_deg"] * i / (steps - 1))
        # Lever tip relative to the joint. Anchor is at (-d, 0).
        px, py = r * math.sin(q), r * math.cos(q)
        ax, ay = px + d, py
        length = math.hypot(ax, ay)
        moment_arm = abs(px * ay - py * ax) / length
        rows.append({
            "angle_deg": math.degrees(q),
            "length_m": length,
            "moment_arm_m": moment_arm,
            "force_n": k["joint_nm"] / moment_arm,
            "peak_n": k["joint_peak_nm"] / moment_arm,
        })
    lengths = [row["length_m"] for row in rows]
    stroke = max(lengths) - min(lengths)
    worst = max(rows, key=lambda row: row["force_n"])
    # Actuator speed for a joint speed of 2 rad/s at the largest moment arm.
    best_arm = max(row["moment_arm_m"] for row in rows)
    speed = 2.0 * best_arm
    return {
        "lever_m": r,
        "rows": rows,
        "stroke_m": stroke,
        "worst_force_n": worst["force_n"],
        "worst_peak_n": worst["peak_n"],
        "min_arm_m": worst["moment_arm_m"],
        "speed_m_s": speed,
        "fits_force": worst["force_n"] <= roller_screw.F_CONT_N and worst["peak_n"] <= roller_screw.F_PEAK_N,
        "fits_stroke": stroke <= roller_screw.STROKE_M,
    }


def lever_options() -> list[dict]:
    out = []
    for mm in (15, 20, 25, 30, 40, 50, 60):
        k = knee(mm * 1e-3)
        out.append({
            "lever_mm": mm,
            "stroke_mm": round(k["stroke_m"] * 1e3, 1),
            "worst_force_n": round(k["worst_force_n"]),
            "worst_peak_n": round(k["worst_peak_n"]),
            "speed_mm_s_at_2rad_s": round(k["speed_m_s"] * 1e3, 1),
            "within_prs_r0_force": k["fits_force"],
            "within_prs_r0_stroke": k["fits_stroke"],
        })
    return out


def self_check() -> None:
    a = arm(0.8)
    assert a["shoulder_nm"] > a["elbow_nm"] > 0
    k = knee()
    mid = k["rows"][len(k["rows"]) // 2]
    assert abs(mid["angle_deg"]) < 1e-9
    assert 0.9 * k["lever_m"] < mid["moment_arm_m"] <= k["lever_m"]
