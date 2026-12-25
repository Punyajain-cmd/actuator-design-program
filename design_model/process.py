"""Heat treatment, tooth finishing, and the machine sizes those processes need.

Published cycles and published machine practice, not results from our furnace,
our quench tank, or our wire. The aging contraction stays a band until a coupon
from the delivered heat is measured.
"""

from __future__ import annotations

import math

from design_model.strain_wave import StrainWaveDesign

# NASA TM X-53184 ages 18Ni-250 at 482 C (900 F) for 3 h, then air cools.
# ATI publishes 480 to 510 C for 3 to 6 h. Temperature matters more than time.
# The mill supplies the bar solution-annealed. A second anneal moves the size,
# and that movement is anisotropic and cumulative, so we do not repeat it.
MARAGING_AGE_C = 482.0
MARAGING_AGE_H = 3.0
MARAGING_ANNEALED_HRC = 30.0
MARAGING_AGED_HRC = 51.0

# NASA: about 0.05 percent isotropic shrink on aging.
# US mill sheets for 18Ni-250: about 0.09 percent. European mill sheets: about 0.05.
SHRINK_LOW = 0.0005
SHRINK_HIGH = 0.0009

# ASM martensitic hardening of 52100. Crucible: austenitize 815 to 845 C,
# oil quench, temper immediately.
AUSTENITIZE_C = 830.0
AUSTENITIZE_MIN = 30.0
QUENCH = "agitated oil at 60 C, never above 150 C"
OIL_C = 60.0
OIL_LIMIT_C = 150.0
TEMPER_C = 180.0
TEMPER_H = 2.0
HARDNESS_MIN_HRC = 58.0
HARDNESS_MAX_HRC = 62.0

# JMEPEG 2007: 52100 austenitized in air at 899 C for 30 min decarburized 75 um.
# Our cycle is 830 C, so 75 um is a published hotter-cycle figure, not our depth.
# Grind stock on radius starts at 150 um. The first blank is sectioned.
DECARB_PUBLISHED_UM = 75.0
DECARB_PUBLISHED_C = 899.0

# Wire EDM. Rough-cut recast on steel is published up to about 30 um.
# Skim cuts bring it toward 2 to 5 um. The fatigue root still has to be cleared.
RECAST_ROUGH_UM = 30.0
RECAST_SKIM_UM = 5.0
FINISH_REMOVAL_UM = 10.0

# Wire-EDM dielectric and wire, from machine practice, not from our tank.
DIELECTRIC_US_CM_LOW = 15.0
DIELECTRIC_US_CM_HIGH = 25.0
WIRE_TENSION_LOW_N = 8.0
WIRE_TENSION_HIGH_N = 30.0
FLUSH_BAR_LOW = 3.0
FLUSH_BAR_HIGH = 6.0
GUIDE_CLEARANCE_M = 0.002
# Planning side force on the wire during a skim cut. Not a measured force.
WIRE_SIDE_FORCE_N = 0.010

# Quench agitation. Above about 0.5 m/s the vapor blanket on oil breaks up.
# Commercial tanks commonly run 0.25 to 1.5 m/s. We aim at 0.75 m/s.
QUENCH_SPEED_M_S = 0.75
# Rule of thumb for oil quench tanks: one US gallon of oil per pound of steel.
LITRE_PER_KG = 3.785 / 0.4536

# T0 turning. Planning specific cutting force for medium steel, not a measured kc.
KC_N_MM2 = 2500.0
T0_DEPTH_MM = 1.0
T0_FEED_MM = 0.10
T0_DIAMETER_MM = 50.0
T0_RPM = 400.0
T0_DRIVE_EFF = 0.85
T0_MARGIN = 1.25
T0_MOTOR_FITTED_W = 550.0

# H0 survey. AMS 2750 class 4 is plus or minus 10 C. First gate, not a certificate.
FURNACE_UNIFORMITY_C = 10.0
FIBRE_K = 0.2
FIBRE_WALL_M = 0.040
CASE_AREA_M2 = 0.30
ROOM_C = 25.0


def aging_move(sw: StrainWaveDesign, mesh_gap_m: float) -> dict[str, float]:
    """Uniform shrink of one pitch radius, and the arc that shrink produces."""
    pitch_m = sw.module_m * math.pi
    return {
        "shrink_low": SHRINK_LOW,
        "shrink_high": SHRINK_HIGH,
        "radial_low_m": SHRINK_LOW * sw.r_pitch_m,
        "radial_high_m": SHRINK_HIGH * sw.r_pitch_m,
        "arc_low_m": SHRINK_LOW * pitch_m,
        "arc_high_m": SHRINK_HIGH * pitch_m,
        "mesh_gap_m": mesh_gap_m,
        "flex_only_closes_gap": SHRINK_LOW * sw.r_pitch_m > mesh_gap_m,
    }


def furnace_power_w() -> dict[str, float]:
    """Planning heat loss of H0 at the 52100 austenitize temperature.

    Ceramic-fibre conductivity 0.2 W/m.K, wall 40 mm, outside about 0.30 m2,
    inside 830 C, room 25 C. Not a measured furnace.
    """
    delta = AUSTENITIZE_C - ROOM_C
    loss = FIBRE_K * CASE_AREA_M2 * delta / FIBRE_WALL_M
    return {"loss_w": loss, "heater_w": 2.0 * loss}


def lathe_power() -> dict[str, float]:
    """Motor power for one roughing pass on the largest T0 diameter."""
    speed_m_min = math.pi * T0_DIAMETER_MM * T0_RPM / 1000.0
    force_n = KC_N_MM2 * T0_DEPTH_MM * T0_FEED_MM
    cut_w = force_n * speed_m_min / 60.0
    motor_w = cut_w / T0_DRIVE_EFF * T0_MARGIN
    # Spindle nose deflection. 25 mm steel spindle, 40 mm overhang, 250 N.
    diameter_m = 0.025
    overhang_m = 0.040
    inertia = math.pi * diameter_m**4 / 64.0
    deflect_m = force_n * overhang_m**3 / (3.0 * 200e9 * inertia)
    return {
        "force_n": force_n,
        "speed_m_min": speed_m_min,
        "cut_w": cut_w,
        "motor_w": motor_w,
        "deflect_m": deflect_m,
    }


def wire_lag(pitch_uncertainty_m: float) -> dict[str, float]:
    """Wire bow from a planning side force, with the guides close to the faces.

    Bow is F L / (4 T) for a centre load. Flush on a wire machine is along the
    wire. The side force is the uneven part, and it is an assumption until the
    coupon is cut.
    """
    span_m = 0.008 + 2.0 * GUIDE_CLEARANCE_M
    tension_n = WIRE_TENSION_HIGH_N
    bow_m = WIRE_SIDE_FORCE_N * span_m / (4.0 * tension_n)
    return {
        "span_m": span_m,
        "tension_n": tension_n,
        "bow_m": bow_m,
        "inside_pitch_budget": bow_m < pitch_uncertainty_m,
    }


def quench_tank(screw_blank_m: float, roller_count: int) -> dict[str, float]:
    """Oil volume and impeller speed for one screw, its rollers, and the nut."""
    steel = 7800.0
    screw_kg = math.pi * 0.008**2 * screw_blank_m * steel
    roller_kg = roller_count * math.pi * 0.002**2 * 0.025 * steel
    nut_kg = math.pi * (0.016**2 - 0.012**2) * 0.025 * steel
    mass_kg = screw_kg + roller_kg + nut_kg
    oil_l = mass_kg * LITRE_PER_KG
    # Tank 260 x 140 mm, oil depth 100 mm.
    tank_l = 0.260 * 0.140 * 0.100 * 1000.0
    impeller_r_m = 0.018
    # Planning: mean flow is about 0.3 of tip speed. Not a measured pump curve.
    tip_m_s = QUENCH_SPEED_M_S / 0.3
    rpm = tip_m_s / (2.0 * math.pi * impeller_r_m) * 60.0
    return {
        "mass_kg": mass_kg,
        "oil_min_l": oil_l,
        "tank_l": tank_l,
        "speed_m_s": QUENCH_SPEED_M_S,
        "impeller_rpm": rpm,
        "tank_holds_the_charge": tank_l > oil_l,
    }
