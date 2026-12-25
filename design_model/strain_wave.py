"""Ring-type strain-wave gear sized from the knee screening points.

Kinematics and ovalization stress follow the inextensional thin-ring result:
the circular spline has two more teeth than the flexspline, the pitch-line
radial deflection is one module, and

    σ = E * 3 * t * w / (2 R^2)

with two fully reversed bending cycles per wave-generator revolution.
Tooth stress uses a Lewis estimate with an AGMA-style thin-rim factor,
and the two mesh zones are not assumed to split the torque equally.

Nothing here is a measured efficiency, a fatigue allowble from our own
coupons, or a copy of a proprietary tooth profile.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


# Screening loads from the existing program. Surrogate, not a robot spec.
T_CONT_NM = 15.0
T_PEAK_NM = 40.0
N_OUT_CONT_RPM = 60.0
N_OUT_PEAK_RPM = 60.0
P_CONT_W = T_CONT_NM * N_OUT_CONT_RPM * 2.0 * math.pi / 60.0  # 94.2 W

# 6:1 planetary baseline, 90% forward efficiency assumed in the program.
PLANETARY_RATIO = 6.0
PLANETARY_ETA = 0.90

# 18Ni-250 maraging, aged. Chosen because the cup/ring is thin and a
# quench would warp it. E and fatigue allowables are screening values.
E_PA = 186e9
NU = 0.30
G_PA = E_PA / (2.0 * (1.0 + NU))
RHO = 8000.0
SIGMA_OVAL_ALLOW_PA = 280e6  # fully reversed, EDM surface, not a coupon result
SIGMA_TOOTH_ALLOW_PA = 400e6
SIGMA_SHEAR_ALLOW_PA = 180e6

# First tooth process is wire EDM. A 0.25 mm wire cannot put a sharp root
# on a fine module. 0.45 mm is the smallest module treated as a first-article
# process; finer modules are reported as the reason to build a tooth grinder.
M_FIRST_ARTICLE_MIN_M = 0.45e-3
T_FIRST_ARTICLE_MIN_M = 0.45e-3

ALPHA_DEG = 30.0
# Stub tooth. A full-depth 20° pair with only two teeth difference interferes
# at the tip. 30° and a short addendum is the first profile we can cut and mesh;
# it is not a proprietary harmonic-drive profile.
ADDENDUM_COEF = 0.80
DEDENDUM_COEF = 1.00
LEWIS_Y = 0.45
KF_FILLET = 1.4
ZONE_FRACTION = 0.33  # fraction of all teeth in one mesh zone
HEAVY_ZONE_SHARE = 0.60
TOOTH_PEAK_OVER_ZONE_AVG = 2.0
# Forward efficiency anchors, ASSUMED until the bench map exists.
# 30:1 -> 0.85, 50:1 -> 0.78, 100:1 -> 0.65, 160:1 -> 0.55
ETA_ANCHORS = ((30.0, 0.85), (50.0, 0.78), (100.0, 0.65), (160.0, 0.55))


@dataclass(frozen=True)
class StrainWaveDesign:
    ratio: float
    z_flex: int
    z_circ: int
    module_m: float
    face_m: float
    wall_m: float
    r_pitch_m: float
    r_neutral_m: float
    w_m: float
    sigma_oval_pa: float
    sigma_tooth_peak_pa: float
    sigma_shear_peak_pa: float
    kb_rim: float
    eta_fwd: float
    eta_rev_model: float
    t_motor_cont_nm: float
    t_motor_peak_nm: float
    n_motor_cont_rpm: float
    heat_cont_w: float
    mass_gearset_kg: float
    k_diaphragm_nm_per_rad: float
    diaphragm_l_m: float
    diaphragm_t_m: float
    diaphragm_r_m: float
    twist_at_cont_deg: float
    encoder_bits_for_50_counts: int
    first_process: bool
    binding: str


def eta_forward(ratio: float) -> float:
    xs = [a[0] for a in ETA_ANCHORS]
    ys = [math.log(a[1]) for a in ETA_ANCHORS]
    if ratio <= xs[0]:
        return math.exp(ys[0])
    if ratio >= xs[-1]:
        return math.exp(ys[-1])
    for i in range(len(xs) - 1):
        if xs[i] <= ratio <= xs[i + 1]:
            t = (ratio - xs[i]) / (xs[i + 1] - xs[i])
            return math.exp(ys[i] * (1.0 - t) + ys[i + 1] * t)
    return math.exp(ys[-1])


def eta_reverse_from_forward(eta_fwd: float) -> float | None:
    """Proportional-loss model: reverse efficiency (2η-1)/η, self-locks below 0.5.

    This is not a measured Coulomb backdrive torque.
    """
    if eta_fwd <= 0.5:
        return None
    return (2.0 * eta_fwd - 1.0) / eta_fwd


def rim_factor(wall_m: float, module_m: float) -> float:
    """AGMA-like rim backup factor. Backup ratio is wall / whole tooth depth."""
    whole_depth = (ADDENDUM_COEF + DEDENDUM_COEF) * module_m
    mb = wall_m / whole_depth
    if mb >= 1.2:
        return 1.0
    if mb <= 0.15:
        return 4.0
    return 1.6 * math.log(2.242 / mb)


def bending_stress(wall_m: float, w_m: float, r_neutral_m: float) -> float:
    return E_PA * 3.0 * wall_m * w_m / (2.0 * r_neutral_m**2)


# Common published 18Ni-250 age. A starting cycle for the treater, not a result from our furnace.
AGE_CELSIUS = 482.0
AGE_HOURS = 3.0


def aging_budget(design: StrainWaveDesign, min_gap_m: float) -> dict[str, float]:
    """How far aging can move a toothed ring before the first-cut tooth is finished again.

    Lost motion of the joint is still unmeasured. This arc limit is the calculated
    mesh gap. If a tooth space grows or shrinks by that much, the clearance drawn
    on the mesh is gone.
    """
    if min_gap_m < 0.0:
        raise ValueError("a negative mesh gap is interference, not a budget")
    arc = min_gap_m
    r_out = design.r_neutral_m + design.wall_m / 2.0
    r_in = design.r_neutral_m - design.wall_m / 2.0
    area = math.pi * (r_out**2 - r_in**2)
    mass = RHO * area * design.face_m
    return {
        "spacing_arc_m": arc,
        "output_angle_rad": arc / design.r_pitch_m,
        "uniform_radial_m": arc * design.z_flex / (2.0 * math.pi),
        "wall_limit_m": SIGMA_OVAL_ALLOW_PA * 2.0 * design.r_neutral_m**2 / (E_PA * 3.0 * design.w_m),
        "ovality_add_m": design.w_m * (SIGMA_OVAL_ALLOW_PA / design.sigma_oval_pa - 1.0),
        "ring_mass_kg": mass,
        "face_stress_pa": mass * 9.81 / area,
        "age_celsius": AGE_CELSIUS,
        "age_hours": AGE_HOURS,
    }


def _lewis_peak_tooth_force(torque_nm: float, r_pitch_m: float, z: int) -> float:
    f_tangential = torque_nm / r_pitch_m
    n_zone = max(1.0, ZONE_FRACTION * z)
    return HEAVY_ZONE_SHARE * TOOTH_PEAK_OVER_ZONE_AVG * f_tangential / n_zone


def diaphragm_for_sensing(r_neutral_m: float, t_cont_nm: float = T_CONT_NM) -> dict[str, float]:
    """Short tube in series with the ring, sized so 15 N·m is an encoder angle.

    A plain tube at this radius is torsionally stiff. Length and thickness
    below are a compact starting point; the bit-count is whatever that
    stiffness actually requires, not a wish.
    """
    r = max(0.018, r_neutral_m * 0.85)
    t = 0.50e-3
    length = 40e-3
    j_polar = 2.0 * math.pi * r**3 * t
    k = G_PA * j_polar / length
    twist_rad = t_cont_nm / k
    twist_deg = math.degrees(twist_rad)
    # 50 counts at the sustained torque.
    counts_target = 50.0
    rad_per_count_needed = twist_rad / counts_target
    # rad/count = 2π / 2^bits
    if rad_per_count_needed <= 0:
        bits = 24
    else:
        bits = math.ceil(math.log2(2.0 * math.pi / rad_per_count_needed))
    tau = t_cont_nm / (2.0 * math.pi * r**2 * t)
    return {
        "k": k,
        "l": length,
        "t": t,
        "r": r,
        "twist_deg": twist_deg,
        "bits": int(bits),
        "tau_pa": tau,
    }


def evaluate(
    z_flex: int,
    module_m: float,
    wall_m: float,
    face_m: float,
) -> StrainWaveDesign | None:
    if z_flex < 40 or z_flex % 2:
        return None
    z_circ = z_flex + 2
    ratio = z_flex / 2.0
    r_pitch = module_m * z_flex / 2.0
    w = module_m  # two-tooth difference
    r_root = r_pitch - DEDENDUM_COEF * module_m
    r_neutral = r_root - wall_m / 2.0
    if r_neutral <= 0.012 or r_neutral > 0.055:
        return None
    if wall_m < 0.30e-3 or face_m < 6.0 * module_m:
        return None

    sig_oval = bending_stress(wall_m, w, r_neutral)
    kb = rim_factor(wall_m, module_m)
    f_tooth = _lewis_peak_tooth_force(T_PEAK_NM, r_pitch, z_flex)
    sig_tooth = kb * KF_FILLET * f_tooth / (face_m * module_m * LEWIS_Y)
    # Thin-wall torsion of the toothed ring treated as a short sleeve.
    sig_shear = T_PEAK_NM / (2.0 * math.pi * r_neutral**2 * wall_m)

    if sig_oval > SIGMA_OVAL_ALLOW_PA or sig_tooth > SIGMA_TOOTH_ALLOW_PA:
        return None
    if sig_shear > SIGMA_SHEAR_ALLOW_PA:
        return None

    eta = eta_forward(ratio)
    eta_r = eta_reverse_from_forward(eta)
    t_m_cont = T_CONT_NM / (ratio * eta)
    t_m_peak = T_PEAK_NM / (ratio * eta)
    n_m = N_OUT_CONT_RPM * ratio
    heat = P_CONT_W * (1.0 / eta - 1.0)

    r_in = r_root - wall_m
    mass_rim = math.pi * (r_root**2 - r_in**2) * face_m * RHO
    mass_teeth = z_flex * 0.55 * module_m * ((ADDENDUM_COEF + DEDENDUM_COEF) * module_m) * face_m * RHO
    r_pitch_c = module_m * z_circ / 2.0
    r_throat = r_pitch_c - ADDENDUM_COEF * module_m
    t_cs = max(4.0 * module_m, 3.0e-3)
    r_cs_out = r_throat + (ADDENDUM_COEF + DEDENDUM_COEF) * module_m + t_cs
    mass_cs = math.pi * (r_cs_out**2 - r_throat**2) * face_m * RHO * 0.85
    mass = mass_rim + mass_teeth + mass_cs

    dia = diaphragm_for_sensing(r_neutral)
    margins = {
        "ovalization": SIGMA_OVAL_ALLOW_PA / sig_oval,
        "tooth": SIGMA_TOOTH_ALLOW_PA / sig_tooth,
        "shear": SIGMA_SHEAR_ALLOW_PA / sig_shear,
    }
    binding = min(margins, key=margins.get)

    first = module_m >= M_FIRST_ARTICLE_MIN_M - 1e-12 and wall_m >= T_FIRST_ARTICLE_MIN_M - 1e-12
    return StrainWaveDesign(
        ratio=ratio,
        z_flex=z_flex,
        z_circ=z_circ,
        module_m=module_m,
        face_m=face_m,
        wall_m=wall_m,
        r_pitch_m=r_pitch,
        r_neutral_m=r_neutral,
        w_m=w,
        sigma_oval_pa=sig_oval,
        sigma_tooth_peak_pa=sig_tooth,
        sigma_shear_peak_pa=sig_shear,
        kb_rim=kb,
        eta_fwd=eta,
        eta_rev_model=eta_r if eta_r is not None else 0.0,
        t_motor_cont_nm=t_m_cont,
        t_motor_peak_nm=t_m_peak,
        n_motor_cont_rpm=n_m,
        heat_cont_w=heat,
        mass_gearset_kg=mass,
        k_diaphragm_nm_per_rad=dia["k"],
        diaphragm_l_m=dia["l"],
        diaphragm_t_m=dia["t"],
        diaphragm_r_m=dia["r"],
        twist_at_cont_deg=dia["twist_deg"],
        encoder_bits_for_50_counts=dia["bits"],
        first_process=first,
        binding=binding,
    )


def sweep() -> list[StrainWaveDesign]:
    found: list[StrainWaveDesign] = []
    for ratio in (30, 40, 50, 80, 100):
        z = ratio * 2
        for module_mm in (0.30, 0.40, 0.45, 0.50, 0.60, 0.80):
            for t_over in (0.8, 1.0, 1.2, 1.5, 1.8, 2.2):
                for face_mm in (8.0, 10.0, 12.0, 16.0):
                    design = evaluate(z, module_mm * 1e-3, t_over * module_mm * 1e-3, face_mm * 1e-3)
                    if design is not None:
                        found.append(design)
    return found


def select(designs: list[StrainWaveDesign]) -> dict[str, StrainWaveDesign | None]:
    """Lightest first-process part, and the lightest part a finer process would allow."""
    if not designs:
        return {"first": None, "fine": None}

    def key(d: StrainWaveDesign) -> tuple:
        # Prefer lower mass, then lower ovalization, then a ratio near 50
        # because 3000 rpm at the screening speed is an ordinary motor speed.
        return (d.mass_gearset_kg, d.sigma_oval_pa, abs(d.ratio - 50.0))

    first = [d for d in designs if d.first_process]
    fine = list(designs)
    return {
        "first": min(first, key=key) if first else None,
        "fine": min(fine, key=key),
    }


def planetary_baseline() -> dict[str, float]:
    t_m = T_CONT_NM / (PLANETARY_RATIO * PLANETARY_ETA)
    t_pk = T_PEAK_NM / (PLANETARY_RATIO * PLANETARY_ETA)
    heat = P_CONT_W * (1.0 / PLANETARY_ETA - 1.0)
    return {
        "ratio": PLANETARY_RATIO,
        "eta": PLANETARY_ETA,
        "t_motor_cont_nm": t_m,
        "t_motor_peak_nm": t_pk,
        "n_motor_rpm": N_OUT_CONT_RPM * PLANETARY_RATIO,
        "heat_w": heat,
        "inertia_multiplier": PLANETARY_RATIO**2,
    }


def inertia_comparison(design: StrainWaveDesign) -> dict[str, float]:
    """Reflected-inertia comparison. Rotor inertias are labeled assumptions."""
    j_fast = 8.0e-6  # kg m^2, small high-speed rotor, ASSUMED
    j_slow = 1.2e-4  # kg m^2, higher-torque rotor for the 6:1 case, ASSUMED
    mult_h = design.ratio**2
    mult_p = PLANETARY_RATIO**2
    return {
        "j_fast_assumed": j_fast,
        "j_slow_assumed": j_slow,
        "multiplier_harmonic": mult_h,
        "multiplier_planetary": mult_p,
        "j_out_harmonic": j_fast * mult_h,
        "j_out_planetary": j_slow * mult_p,
        "breakeven_j_ratio": mult_p / mult_h,
    }
