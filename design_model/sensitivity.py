"""How far the R0 results move when an assumption moves.

These tables say which measurement changes the design most.
"""

from __future__ import annotations

import math

import numpy as np

from design_model import motor, roller_screw, strain_wave
from design_model.roller_screw import RollerScrewDesign
from design_model.strain_wave import StrainWaveDesign


def efficiency(sw: StrainWaveDesign, prs: RollerScrewDesign) -> list[dict]:
    rows = []
    for eta in (0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90):
        t_sw = strain_wave.T_CONT_NM / (sw.ratio * eta)
        t_prs = prs.t_ideal_cont_nm / eta
        p_prs = roller_screw.F_CONT_N * roller_screw.V_CONT_M_S
        rows.append({
            "eta": eta,
            "sw_motor_nm": round(t_sw, 3),
            "sw_heat_w": round(strain_wave.P_CONT_W * (1 / eta - 1), 1),
            "sw_housing_mm": round(motor.envelope(t_sw)["housing_diameter_m"] * 1e3, 1),
            "prs_screw_nm": round(t_prs, 2),
            "prs_heat_w": round(p_prs * (1 / eta - 1), 1),
        })
    return rows


def tooth_share(sw: StrainWaveDesign) -> list[dict]:
    rows = []
    base = strain_wave.HEAVY_ZONE_SHARE * strain_wave.TOOTH_PEAK_OVER_ZONE_AVG / strain_wave.ZONE_FRACTION
    for zone in (0.20, 0.25, 0.33, 0.40):
        for share in (0.5, 0.6, 0.7):
            factor = share * strain_wave.TOOTH_PEAK_OVER_ZONE_AVG / zone / base
            sigma = sw.sigma_tooth_peak_pa * factor
            rows.append({
                "zone_fraction": zone,
                "heavy_zone_share": share,
                "tooth_mpa": round(sigma / 1e6),
                "margin": round(strain_wave.SIGMA_TOOTH_ALLOW_PA / sigma, 2),
            })
    return rows


def roller_mismatch(prs: RollerScrewDesign) -> list[dict]:
    """Load share across rollers when each roller has its own axial offset.

    Each roller is a spring in parallel. The offsets are a fixed synthetic
    pattern scaled to the stated spread, so the table is repeatable.
    """
    n = prs.n_rollers
    k_roller = (roller_screw.F_CONT_N / n) / prs.elastic_approach_m
    pattern = np.array([math.sin(2.4 * i + 0.3) for i in range(n)])
    pattern = (pattern - pattern.min()) / (pattern.max() - pattern.min())
    helix = math.radians(prs.helix_deg)
    rows = []
    for factor in (0.0, 0.25, 0.5, 1.0, 1.5, 2.0):
        spread = factor * prs.roller_axial_match_m
        gaps = pattern * spread
        loads = parallel_share(gaps, roller_screw.F_CONT_N, k_roller)
        worst = float(loads.max())
        row = roller_screw.evaluate_contact_row(prs.d_s_m, prs.d_r_m, prs.d_n_m, prs.pitch_m, prs.crown_m,
                                                prs.n_threads, worst, helix, 0.0)
        rows.append({
            "spread_over_limit": factor,
            "spread_um": round(spread * 1e6, 3),
            "worst_roller_n": round(worst, 1),
            "worst_over_mean": round(worst / (roller_screw.F_CONT_N / n), 3),
            "loaded_rollers": int((loads > 0).sum()),
            "pmax_mpa": round(row["pmax_pa"] / 1e6) if row else "",
        })
    return rows


def parallel_share(gaps: np.ndarray, force: float, k: float) -> np.ndarray:
    """Springs in parallel, each closing after its own gap."""
    order = np.sort(gaps)
    for m in range(1, len(order) + 1):
        x = (force / k + order[:m].sum()) / m
        if m == len(order) or x <= order[m]:
            return np.maximum(0.0, (x - gaps) * k)
    raise AssertionError("unreachable")


def self_check() -> None:
    loads = parallel_share(np.array([0.0, 1e-6, 2e-6]), 300.0, 1e8)
    assert abs(loads.sum() - 300.0) < 1e-6
    assert loads[0] > loads[1] > loads[2]
