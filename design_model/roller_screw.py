"""Planetary roller screw: helix-matched rollers, gear-timed, 90° thread.

The screw and the nut have the same lead. Each roller is single-start with
pitch equal to the screw's axial pitch, and its pitch diameter is the screw
pitch diameter divided by the number of starts so the roller helix matches
the screw helix. The nut is larger, so its helix does not match; spur timing
gears enforce the orbit. That is the usual production architecture, not a
friction-timed experiment.

Contact is elliptical Hertz on a crowned roller flank. Load sharing along
one roller is a row of unilateral springs on elastic screw and nut sections.
Pitch error and roller-to-roller mismatch are applied as initial gaps.
The tolerance that keeps the peak contact inside its screening limit is the
tolerance the grinder and the comparator have to hit.

Force targets are a compact high-force class, not the 15 N·m knee converted
through a long lever. A long lever only needs about 1 kN, which a ball screw
can carry. The knee-lever point is checked on the chosen screw so the linear
and rotary tracks stay comparable.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from design_model.hertz import combined_modulus, contact

# Declared screening class. Not a customer requirement.
F_CONT_N = 5000.0
F_PEAK_N = 15000.0
V_CONT_M_S = 0.050
STROKE_M = 0.100
# Knee surrogate through a 15 mm lever: 15 N·m and 40 N·m.
F_KNEE_CONT_N = 15.0 / 0.015
F_KNEE_PEAK_N = 40.0 / 0.015

E_PA = 210e9
NU = 0.30
RHO = 7810.0
E_PRIME = combined_modulus(E_PA, NU)
P_CONT_ALLOW = 2000e6
P_PEAK_ALLOW = 3500e6
# Included thread angle 90°, so each flank is 45° from the radial bisector.
FLANK_FROM_RADIAL_RAD = math.radians(45.0)
MU_ROLL = 0.008  # ASSUMED rolling-plus-microslip coefficient, both interfaces

# Roller pitch diameter / screw pitch diameter = 1 / n_starts (helix match).
# Gear tooth ratio ring:roller = n_starts + 2, from d_nut / d_roller.


@dataclass(frozen=True)
class RollerScrewDesign:
    d_s_m: float
    d_r_m: float
    d_n_m: float
    n_starts: int
    pitch_m: float
    lead_m: float
    n_rollers: int
    n_threads: int
    engagement_m: float
    crown_m: float
    helix_deg: float
    pmax_cont_pa: float
    pmax_peak_pa: float
    patch_major_peak_m: float
    flank_usable_m: float
    eta: float
    heat_cont_w: float
    t_ideal_cont_nm: float
    n_screw_rpm: float
    n_critical_rpm: float
    buckling_safety_peak: float
    pitch_error_limit_m: float
    cumulative_lead_limit_m: float
    roller_axial_match_m: float
    elastic_approach_m: float
    gear_module_m: float
    z_roller_gear: int
    z_ring_gear: int
    mass_screw_kg: float
    binding: str


def max_rollers(d_s: float, d_r: float, gap_frac: float = 0.20) -> int:
    need = d_r * (1.0 + gap_frac)
    have = d_s + d_r
    if need >= have:
        return 0
    return int(math.floor(math.pi / math.asin(need / have)))


def _radii(d_r: float, d_other: float, crown: float, internal: bool) -> tuple[float, float]:
    """Principal relative radii.

    Transverse curvature is the cylinder curvature about a contact normal
    tilted 45° from the radial direction: κ = cos^2(45°)/r = 1/d.
    The nut is concave, so its transverse curvature subtracts.
    The crown radius is the other principal radius, on the roller only.
    """
    kappa_r = 1.0 / d_r
    kappa_o = 1.0 / d_other
    kappa_t = kappa_r - kappa_o if internal else kappa_r + kappa_o
    if kappa_t <= 1e-6:
        return 0.0, 0.0
    return 1.0 / kappa_t, crown


def normal_force(f_axial: float, helix_rad: float) -> float:
    """Axial component of the flank normal is cos(45°)*cos(helix)."""
    axial_fraction = math.cos(FLANK_FROM_RADIAL_RAD) * math.cos(helix_rad)
    return f_axial / axial_fraction


def solve_thread_forces(
    n: int,
    total_force: float,
    k_contact: float,
    c_segment: float,
    gaps_m: np.ndarray,
) -> np.ndarray:
    """Unilateral thread loads (N) along one roller. gaps_m[i] > 0 delays contact i."""
    active = list(range(n))
    for _ in range(n + 1):
        if not active:
            return np.zeros(n)
        forces = _solve_active(active, total_force, k_contact, c_segment, gaps_m)
        if np.all(forces >= -1e-4 * total_force):
            out = np.zeros(n)
            for i, idx in enumerate(active):
                out[idx] = max(0.0, float(forces[i]))
            return out
        drop = int(np.argmin(forces))
        active.pop(drop)
    return np.zeros(n)


def _solve_active(
    active: list[int],
    total_force: float,
    k_contact: float,
    c_segment: float,
    gaps_m: np.ndarray,
) -> np.ndarray:
    m = len(active)
    a = np.zeros((m, m))
    b = np.zeros(m)
    a[m - 1, :] = 1.0
    b[m - 1] = total_force
    for i in range(1, m):
        a[i - 1, i] += 1.0 / k_contact
        a[i - 1, i - 1] -= 1.0 / k_contact
        for j in range(i, m):
            a[i - 1, j] += c_segment
        b[i - 1] = gaps_m[active[i - 1]] - gaps_m[active[i]]
    try:
        return np.linalg.solve(a, b)
    except np.linalg.LinAlgError:
        return np.full(m, -1.0)


def _section_compliance(d_s: float, d_n: float, pitch: float) -> float:
    """Axial compliance of one pitch of screw core plus nut wall, m/N."""
    # 90° thread, radial half-depth p/4, so minor ≈ pitch diameter - p/2.
    d_minor = max(d_s - pitch, 0.4 * d_s)
    a_s = math.pi * d_minor**2 / 4.0
    nut_od = d_n + 4.0 * pitch
    d_nut_in = d_n + pitch / 2.0
    a_n = math.pi * (nut_od**2 - d_nut_in**2) / 4.0
    k_s = E_PA * a_s / pitch
    k_n = E_PA * a_n / pitch
    return 1.0 / k_s + 1.0 / k_n


def _flank_usable(pitch: float) -> float:
    """Truncated flank length. Full sharp flank of a 90° tooth is p/√2.

    The 0.70 factor removes the crest flat and the root flat. The sizing
    gate then keeps the contact semi-axis under 45% of this length, so the
    whole patch (2a) stays inside the truncated flank with a small margin.
    """
    return 0.70 * pitch / math.sqrt(2.0)


def evaluate_contact_row(
    d_s: float,
    d_r: float,
    d_n: float,
    pitch: float,
    crown: float,
    n_threads: int,
    force_on_roller: float,
    helix_rad: float,
    pitch_error_per_thread: float,
) -> dict[str, float] | None:
    rx, ry = _radii(d_r, d_s, crown, internal=False)
    if rx <= 0.0:
        return None
    # Secant stiffness at an equal-share guess, then two updates.
    guess = force_on_roller / n_threads
    gaps = np.arange(n_threads) * pitch_error_per_thread
    c_seg = _section_compliance(d_s, d_n, pitch)
    k_c = None
    forces = None
    delta_mean = None
    for _ in range(3):
        fn = normal_force(max(guess, 1.0), helix_rad)
        h = contact(fn, rx, ry, E_PRIME)
        if h["delta_m"] <= 0.0:
            return None
        # f in the solver is the axial component. A relative axial displacement
        # δ_ax closes the normal gap by δ_ax * (axial part of the unit normal).
        # F_ax = F_n * axial_fraction, so
        # k_ax = F_ax / δ_ax = (F_n / δ_n) * axial_fraction^2.
        axial_fraction = math.cos(FLANK_FROM_RADIAL_RAD) * math.cos(helix_rad)
        k_c = (fn / h["delta_m"]) * axial_fraction**2
        forces = solve_thread_forces(n_threads, force_on_roller, k_c, c_seg, gaps)
        loaded = forces[forces > 0.0]
        if loaded.size == 0:
            return None
        guess = float(np.mean(loaded))
        delta_mean = h["delta_m"]
    assert forces is not None and k_c is not None
    peak_ax = float(np.max(forces))
    fn_peak = normal_force(peak_ax, helix_rad)
    h_peak = contact(fn_peak, rx, ry, E_PRIME)
    return {
        "pmax_pa": h_peak["pmax_pa"],
        "a_m": h_peak["a_m"],
        "b_m": h_peak["b_m"],
        "delta_m": float(delta_mean if delta_mean is not None else 0.0),
        "k_c": float(k_c),
        "peak_over_mean": peak_ax / (force_on_roller / n_threads),
        "forces": forces,
    }


def _binary_pitch_limit(
    d_s: float,
    d_r: float,
    d_n: float,
    pitch: float,
    crown: float,
    n_threads: int,
    force_on_roller: float,
    helix_rad: float,
    p_allow: float,
) -> tuple[float, float]:
    """Largest per-thread pitch error that keeps peak pressure under the continuous limit.

    Also returns the zero-error elastic approach of the mean contact.
    """
    base = evaluate_contact_row(
        d_s, d_r, d_n, pitch, crown, n_threads, force_on_roller, helix_rad, 0.0
    )
    if base is None:
        return 0.0, 0.0
    if base["pmax_pa"] > p_allow:
        return 0.0, base["delta_m"]

    lo, hi = 0.0, 20e-6
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        trial = evaluate_contact_row(
            d_s, d_r, d_n, pitch, crown, n_threads, force_on_roller, helix_rad, mid
        )
        if trial is None or trial["pmax_pa"] > p_allow or trial["peak_over_mean"] > 3.0:
            hi = mid
        else:
            lo = mid
    return lo, base["delta_m"]


def _efficiency(force_n: float, lead_m: float, d_s: float) -> tuple[float, float]:
    """Ideal torque and forward efficiency from an assumed rolling coefficient.

    Friction torque uses both flanks (screw and nut) and a moment arm of
    order the screw radius. It is an order-of-magnitude model, not a map.
    """
    t_ideal = force_n * lead_m / (2.0 * math.pi)
    # Two interfaces, normal/axial = √2, moment arm ~ d_s/2, times 2 for the two sides
    # gives μ * F * √2 * d_s.
    t_loss = MU_ROLL * force_n * math.sqrt(2.0) * d_s
    eta = t_ideal / (t_ideal + t_loss) if (t_ideal + t_loss) > 0 else 0.0
    return t_ideal, eta


def _buckling_and_speed(d_s: float, pitch: float, lead_m: float) -> tuple[float, float]:
    d_minor = max(d_s - pitch, 0.4 * d_s)
    inertia = math.pi * d_minor**4 / 64.0
    length = STROKE_M
    p_cr = math.pi**2 * E_PA * inertia / length**2  # pinned-pinned
    safety = p_cr / F_PEAK_N
    mass_per_m = RHO * math.pi * d_minor**2 / 4.0
    omega = (math.pi / length) ** 2 * math.sqrt(E_PA * inertia / mass_per_m)
    n_cr = omega * 60.0 / (2.0 * math.pi)
    return safety, n_cr


def evaluate(
    d_s: float,
    n_starts: int,
    pitch: float,
    crown: float,
    engagement: float,
) -> RollerScrewDesign | None:
    d_r = d_s / n_starts
    if d_r < 2.0e-3 or d_r > 0.45 * d_s:
        return None
    d_n = d_s + 2.0 * d_r
    n_roll = max_rollers(d_s, d_r)
    if n_roll < 5:
        return None
    lead = n_starts * pitch
    n_threads = int(math.floor(engagement / pitch))
    if n_threads < 6:
        return None
    helix = math.atan(lead / (math.pi * d_s))
    force_one = F_CONT_N / n_roll
    force_one_peak = F_PEAK_N / n_roll

    base = evaluate_contact_row(d_s, d_r, d_n, pitch, crown, n_threads, force_one, helix, 0.0)
    peak = evaluate_contact_row(d_s, d_r, d_n, pitch, crown, n_threads, force_one_peak, helix, 0.0)
    if base is None or peak is None:
        return None
    usable = _flank_usable(pitch)
    # Major axis of the ellipse lies along the crown, across the flank.
    # 2a under 90% of the truncated flank.
    if peak["a_m"] > 0.45 * usable:
        return None
    if base["pmax_pa"] > P_CONT_ALLOW or peak["pmax_pa"] > P_PEAK_ALLOW:
        return None

    pitch_lim, delta = _binary_pitch_limit(
        d_s, d_r, d_n, pitch, crown, n_threads, force_one, helix, P_CONT_ALLOW
    )
    # A roller that is axially proud by δ takes about
    # F/n + K δ (n-1)/n. Cap the proud roller at 1.5× share.
    # With K ≈ (F/n) / δ_elastic, δ_limit ≈ 0.5 δ_elastic * n/(n-1).
    match = 0.5 * delta * n_roll / (n_roll - 1.0)

    t_ideal, eta = _efficiency(F_CONT_N, lead, d_s)
    p_mech = F_CONT_N * V_CONT_M_S
    heat = p_mech * (1.0 / eta - 1.0) if eta > 0.05 else 1e9
    n_rpm = V_CONT_M_S / lead * 60.0
    safety, n_cr = _buckling_and_speed(d_s, pitch, lead)
    if safety < 3.0 or n_cr < 2.0 * n_rpm:
        return None

    # Timing gears: pitch diameter of the roller gear ≈ roller thread pitch diameter.
    # Pick the largest integer tooth count whose module is at least 0.25 mm,
    # otherwise the finest integer count at or above 12 teeth.
    z_goal = int(math.floor(d_r / 0.25e-3))
    z_roller = max(12, z_goal)
    # Keep the gear inside the roller diameter.
    while z_roller > 12 and (d_r / z_roller) < 0.20e-3:
        z_roller -= 1
    m_g = d_r / z_roller
    z_ring = z_roller * (n_starts + 2)

    length_screw = STROKE_M + engagement + 0.04
    mass = RHO * math.pi * (d_s**2) / 4.0 * length_screw

    margins = {
        "continuous contact": P_CONT_ALLOW / base["pmax_pa"],
        "peak contact": P_PEAK_ALLOW / peak["pmax_pa"],
        "flank patch": (0.45 * usable) / peak["a_m"],
        "buckling": safety / 3.0,
    }
    binding = min(margins, key=margins.get)
    return RollerScrewDesign(
        d_s_m=d_s,
        d_r_m=d_r,
        d_n_m=d_n,
        n_starts=n_starts,
        pitch_m=pitch,
        lead_m=lead,
        n_rollers=n_roll,
        n_threads=n_threads,
        engagement_m=n_threads * pitch,
        crown_m=crown,
        helix_deg=math.degrees(helix),
        pmax_cont_pa=base["pmax_pa"],
        pmax_peak_pa=peak["pmax_pa"],
        patch_major_peak_m=peak["a_m"],
        flank_usable_m=usable,
        eta=eta,
        heat_cont_w=heat,
        t_ideal_cont_nm=t_ideal,
        n_screw_rpm=n_rpm,
        n_critical_rpm=n_cr,
        buckling_safety_peak=safety,
        pitch_error_limit_m=pitch_lim,
        cumulative_lead_limit_m=pitch_lim * n_threads,
        roller_axial_match_m=match,
        elastic_approach_m=delta,
        gear_module_m=m_g,
        z_roller_gear=z_roller,
        z_ring_gear=z_ring,
        mass_screw_kg=mass,
        binding=binding,
    )


def sweep() -> list[RollerScrewDesign]:
    found: list[RollerScrewDesign] = []
    for d_mm in (10.0, 12.0, 14.0, 16.0, 20.0):
        for starts in (4, 5, 6):
            for p_mm in (0.50, 0.60, 0.80, 1.00, 1.25):
                for crown_mm in (5.0, 8.0, 12.0, 20.0, 40.0):
                    for eng_factor in (1.0, 1.4):
                        design = evaluate(
                            d_mm * 1e-3,
                            starts,
                            p_mm * 1e-3,
                            crown_mm * 1e-3,
                            eng_factor * d_mm * 1e-3,
                        )
                        if design is not None:
                            found.append(design)
    return found


def selection_key(d: RollerScrewDesign) -> tuple:
    """Prefer a makeable gear, then pressure margin, then a small screw.

    A screw that sits just under 2000 MPa has almost no pitch-error budget.
    1500 MPa leaves room for the pitch error the grinder will actually have.
    Among those, the loosest cumulative lead tolerance is the easier machine.
    """
    fine_gear = 0 if d.gear_module_m >= 0.25e-3 - 1e-12 else 1
    pressure_margin = 0 if d.pmax_cont_pa <= 1500e6 else 1
    cumulative = d.pitch_error_limit_m * d.n_threads
    return (fine_gear, pressure_margin, d.d_s_m, -cumulative, d.pmax_cont_pa)


def select(designs: list[RollerScrewDesign]) -> RollerScrewDesign | None:
    if not designs:
        return None
    return min(designs, key=selection_key)


def knee_point(design: RollerScrewDesign) -> dict[str, float]:
    """Same screw at the 15 mm lever knee force. Efficiency model is linear in a
    Coulomb coefficient, so η does not change with load. Heat does.
    """
    _, eta = _efficiency(F_KNEE_CONT_N, design.lead_m, design.d_s_m)
    # Recompute properly: _efficiency η is independent of force for this Coulomb
    # model. Heat scales with power.
    p = F_KNEE_CONT_N * (V_CONT_M_S * (F_KNEE_CONT_N / F_CONT_N))
    # Don't invent a speed. Report heat at the same 50 mm/s only if the user
    # later wants that speed. At the knee, joint 60 rpm and a 15 mm lever is
    # v = ω * r = 0.094 m/s at the perpendicular position.
    v_knee = 60.0 * 2.0 * math.pi / 60.0 * 0.015
    p_knee = F_KNEE_CONT_N * v_knee
    heat = p_knee * (1.0 / eta - 1.0)
    return {
        "f_cont_n": F_KNEE_CONT_N,
        "f_peak_n": F_KNEE_PEAK_N,
        "v_m_s": v_knee,
        "eta": eta,
        "heat_w": heat,
        "t_ideal_nm": F_KNEE_CONT_N * design.lead_m / (2.0 * math.pi),
        "unused": p,
    }
