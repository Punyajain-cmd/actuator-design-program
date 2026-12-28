"""Uncertainty budgets for C0, E0, G0, and the two benches.

Each contributor is a planning allocation. The budget shows which term has
to be measured first. It does not replace a repeatability run.
"""

from __future__ import annotations

import math

from design_model.roller_screw import RollerScrewDesign
from design_model.strain_wave import StrainWaveDesign

STEEL_CTE = 11.7e-6


def combine(items: list[tuple[str, float, str]]) -> dict:
    """items are (name, standard uncertainty, basis)."""
    total = math.sqrt(sum(u * u for _, u, _ in items))
    rows = [{"term": n, "u": u, "share_pct": 100.0 * u * u / total**2, "basis": b} for n, u, b in items]
    return {"rows": rows, "u": total, "u95": 2.0 * total}


def budgets(sw: StrainWaveDesign, prs: RollerScrewDesign, spacing_arc_m: float) -> dict:
    lead_target = prs.cumulative_lead_limit_m / 4.0
    match_target = prs.roller_axial_match_m / 4.0
    edm_target = spacing_arc_m / 4.0
    span = prs.engagement_m

    c0_lead = combine([
        ("Linear scale after compensation", 0.5e-6 / math.sqrt(3), "0.5 um rectangular"),
        ("Probe repeatability", 0.2e-6, "0.2 um standard"),
        ("Temperature drift over the engagement", span * STEEL_CTE * 0.2 / math.sqrt(3), "0.2 K rectangular"),
        ("Abbe arm of 0.5 mm at 20 urad", 0.5e-3 * 20e-6 / math.sqrt(3), "residual offset"),
        ("Index encoder 10 arcsec", prs.lead_m * math.radians(10 / 3600) / (2 * math.pi) / math.sqrt(3), "10 arcsec rectangular"),
    ])
    c0_match = combine([
        ("Probe repeatability, mean of 16 reads", 0.2e-6 / 4.0, "0.2 um over 16 reads"),
        ("Scale interpolation", 0.1e-6 / math.sqrt(3), "0.1 um rectangular"),
        ("Temperature drift during one set", 0.005 * STEEL_CTE * 0.5 / math.sqrt(3), "0.5 K over 5 mm"),
        ("Seat repeatability", 0.1e-6, "planning allocation"),
    ])
    e0 = combine([
        ("Table positioning", 0.8e-6 / math.sqrt(3), "0.8 um rectangular"),
        ("Wire lag variation", 0.5e-6 / math.sqrt(3), "0.5 um rectangular"),
        ("Spark gap variation", 0.6e-6 / math.sqrt(3), "0.6 um rectangular"),
        ("Workpiece temperature", sw.r_pitch_m * 10e-6 * 1.0 / math.sqrt(3), "1 K rectangular"),
    ])
    g0 = combine([
        ("Table scale", 0.5e-6 / math.sqrt(3), "0.5 um rectangular"),
        ("Workhead encoder 5 arcsec", prs.lead_m * math.radians(5 / 3600) / (2 * math.pi) / math.sqrt(3), "5 arcsec"),
        ("Electronic gearbox following error", 1.0e-6 / math.sqrt(3), "1 um rectangular"),
        ("Workpiece heating", span * STEEL_CTE * 2.0 / math.sqrt(3), "2 K rectangular"),
        ("Wheel wear over one pass", 1.0e-6 / math.sqrt(3), "1 um rectangular"),
    ])
    # Torque arm calibration: weight on a 100 mm arm.
    arm = 0.100
    weight_kg = 15.0 / (9.81 * arm)
    torque = combine([
        ("Calibration mass 0.01 percent", 15.0 * 1e-4 / math.sqrt(3), "N.m"),
        ("Arm length 0.05 mm", 15.0 * 0.05e-3 / arm / math.sqrt(3), "N.m"),
        ("Sensor 0.1 percent of 50 N.m", 50.0 * 1e-3 / math.sqrt(3), "N.m"),
        ("Bearing friction in the fixture", 0.02, "N.m planning allocation"),
    ])
    force = combine([
        ("Force cell 0.1 percent of 20 kN", 20.0 / math.sqrt(3), "N"),
        ("Frame and guide friction", 10.0, "N planning allocation"),
        ("Misalignment 0.5 degree", 5000.0 * (1 - math.cos(math.radians(0.5))), "N"),
    ])
    out = {
        "C0 lead": (c0_lead, lead_target, "um", 1e6),
        "C0 roller match": (c0_match, match_target, "um", 1e6),
        "E0 tooth spacing": (e0, edm_target, "um", 1e6),
        "G0 lead": (g0, prs.cumulative_lead_limit_m, "um", 1e6),
        "R2 torque": (torque, 0.01 * 15.0, "N.m", 1.0),
        "L2 force": (force, 0.01 * 5000.0, "N", 1.0),
    }
    return {"budgets": out, "arm_m": arm, "weight_kg": weight_kg}


def self_check() -> None:
    b = combine([("a", 3.0, ""), ("b", 4.0, "")])
    assert abs(b["u"] - 5.0) < 1e-12
