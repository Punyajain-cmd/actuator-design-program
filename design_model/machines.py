"""Minimum machines for SW-R0 and PRS-R0, derived from the part tolerances.

A process stays only when it closes a tolerance or an acceptance measurement.
The length scale, the probe, the rotary encoder, the spindle bearings, the
grinding wheel, the EDM wire, and the motor of the first robot unit stay
purchased. Those are references or wear elements, not machines.
"""

from __future__ import annotations

from design_model.roller_screw import RollerScrewDesign
from design_model.strain_wave import DEDENDUM_COEF, StrainWaveDesign

# Housing in the wrist model is a turned ring of this outside diameter.
HOUSING_OD_M = 0.050
# Screw blank, journals included, matches the C0 master length.
SCREW_BLANK_M = 0.145
# First furnace is air. Grind stock is confirmed on one sectioned blank.
GRIND_STOCK_M = 0.15e-3


def circular_spline_od_m(sw: StrainWaveDesign) -> float:
    rim_m = 0.003
    radius = sw.module_m * sw.z_circ / 2.0 + DEDENDUM_COEF * sw.module_m + rim_m
    return 2.0 * radius


def machine_set(
    sw: StrainWaveDesign,
    prs: RollerScrewDesign,
    spacing_arc_m: float,
    lead_uncertainty_m: float,
    match_uncertainty_m: float,
) -> dict:
    spline_od = circular_spline_od_m(sw)
    swing = 0.080
    if swing <= max(spline_od, HOUSING_OD_M):
        raise ValueError("T0 swing does not clear the circular spline or the housing")
    furnace_length = 0.200
    if furnace_length <= SCREW_BLANK_M:
        raise ValueError("H0 chamber is shorter than the screw blank")
    edm_travel = 0.080
    if edm_travel <= spline_od:
        raise ValueError("E0 travel does not clear the circular spline")
    return {
        "edm_pitch_uncertainty_m": spacing_arc_m / 4.0,
        "lead_uncertainty_m": lead_uncertainty_m,
        "match_uncertainty_m": match_uncertainty_m,
        "spline_od_m": spline_od,
        "housing_od_m": HOUSING_OD_M,
        "t0_swing_m": swing,
        "t0_centers_m": 0.200,
        "e0_travel_m": edm_travel,
        "e0_wire_m": 0.25e-3,
        "h0_chamber_m": furnace_length,
        "h0_max_c": 900.0,
        "h0_age_c": 482.0,  # NASA TM X-53184, 900 F. Same cycle as process.MARAGING_AGE_C.
        "p0_board_m": 0.042,
        "grind_stock_m": GRIND_STOCK_M,
        "screw_blank_m": SCREW_BLANK_M,
        "internal_rpm": 25.0 / (3.141592653589793 * 0.6 * (prs.d_n_m - prs.pitch_m)) * 60.0,
        "built": [
            ("C0", "Lead and pitch comparator", "Scale on the part axis. The index plate mounts here."),
            ("T0", "Blank lathe", "Walls, bores, journals, housing. No C axis."),
            ("E0", "Wire EDM", "Teeth, timing gears, and the cam ellipse. X and Y only."),
            ("H0", "Air furnace", "Maraging age, then 52100 austenitize and temper."),
            ("Q0", "Oil quench tank", "Agitated oil, at or below 150 C, immediately after the 52100 austenitize."),
            ("G0", "Thread machine", "Single-point tool first, grinding wheel after the lead is measured."),
            ("P0", "Board cell", "Expose, etch, drill, hand place, reflow. One layer."),
            ("R2", "Rotary dyno", "15 N.m and 40 N.m. Torque arm calibrated with a weight."),
            ("L2", "Linear bench", "5 kN and 15 kN."),
        ],
        "removed": [
            ("C-axis lathe", "G0 cuts the unhardened thread with a single-point tool."),
            ("CNC mill", "The housing is turned and drilled. The cam ellipse is wire-EDM."),
            ("Centerless grinder", "G0 grinds the roller diameters between centers."),
            ("Jig borer", "Carrier holes are drilled on T0 against the index plate."),
            ("Hobber", "Timing gears stay on E0 until cycle time is the limit."),
            ("Separate index machine", "The index plate mounts on C0."),
            ("Nut-phasing machine", "An indicator sets the nut angle during assembly."),
            ("Atmosphere furnace", "Air first. Add atmosphere only if decarb on a sectioned blank exceeds the grind stock."),
            ("Multilayer board and pick-and-place", "The first board is one layer, placed by hand."),
            ("Winding, potting, balancing", "The first robot unit uses a bought motor."),
            ("Thermal press, liquid jacket, calibration stand", "They do not close a tolerance on the path to a working actuator."),
            ("Separate cam-bore grinder", "T0 turns the cam bore."),
        ],
    }
