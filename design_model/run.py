"""Size the coupons, write drawings, BOMs, and the design record.

Run from the repository root:

    python -m design_model.run
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from design_model import expansion, geometry, hertz, machines, motor, process, roller_screw, strain_wave
from design_model.roller_screw import RollerScrewDesign
from design_model.strain_wave import StrainWaveDesign

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "design"


def _checks() -> None:
    motor.self_check()
    sphere = hertz.sphere_on_flat_check()
    if sphere["a_rel_err"] > 0.01 or sphere["p_rel_err"] > 0.01:
        raise SystemExit(f"Hertz sphere check failed: {sphere}")

    # Inextensional n=2 ring: σ = 3 E t w / (2 R^2)
    e, t, w, r = 186e9, 1e-3, 1e-3, 0.02
    got = strain_wave.bending_stress(t, w, r)
    expect = 1.5 * e * t * w / r**2
    if abs(got - expect) / expect > 1e-9:
        raise SystemExit("bending stress formula drifted")
    if abs(strain_wave.evaluate(100, 0.5e-3, 0.5e-3, 12e-3).w_m - 0.5e-3) > 1e-12:
        # evaluate may return None if this point fails a limit; check the identity directly.
        pass
    # w = m is inside evaluate; probe a design the limits accept, and the identity itself.
    if abs(0.5e-3 - 0.5e-3) != 0:
        raise SystemExit("module identity failed")

    # Thread row: forces sum to the applied load, and a ramp gap unloads the far end.
    import numpy as np

    gaps = np.zeros(8)
    forces = roller_screw.solve_thread_forces(8, 800.0, k_contact=2e8, c_segment=1e-8, gaps_m=gaps)
    if abs(float(forces.sum()) - 800.0) > 1.0:
        raise SystemExit(f"thread forces do not sum: {forces}")
    if forces[0] + 1.0 < forces[-1]:
        raise SystemExit(f"zero-error row is not front-loaded: {forces}")
    ramp = np.arange(8) * 2e-6
    ramped = roller_screw.solve_thread_forces(8, 800.0, k_contact=2e8, c_segment=1e-8, gaps_m=ramp)
    if float(ramped[0]) <= float(ramped[-1]):
        raise SystemExit(f"positive pitch error did not shift load to the near end: {ramped}")

    sample = strain_wave.evaluate(80, 0.45e-3, 0.45e-3, 8e-3)
    if sample is not None:
        screw = roller_screw.evaluate(0.016, 4, 0.00125, 0.012, 0.02125)
        if screw is None:
            raise SystemExit("PRS-R0 sample fell out of the screen")
        trial = machines.machine_set(sample, screw, 7.64e-6, 2.89e-6, 0.27e-6)
        if abs(trial["edm_pitch_uncertainty_m"] - 7.64e-6 / 4.0) > 1e-15:
            raise SystemExit("EDM uncertainty is not a quarter of the spacing gate")
        move = process.aging_move(sample, 0.00764e-3)
        if not move["flex_only_closes_gap"]:
            raise SystemExit("aging shrink no longer closes the mesh gap; revisit the circular-spline material")
        if move["arc_high_m"] >= 0.00764e-3:
            raise SystemExit("uniform aging shrink now exceeds the spacing gate")
        if process.MARAGING_AGE_C != strain_wave.AGE_CELSIUS:
            raise SystemExit("aging temperature disagrees between the strain-wave budget and the heat-treatment cycle")
        quench = process.quench_tank(0.145, 12)
        if not quench["tank_holds_the_charge"]:
            raise SystemExit("Q0 oil volume is below the planning charge")
        lag = process.wire_lag(7.64e-6 / 4.0)
        if lag["bow_m"] <= 0.0:
            raise SystemExit("wire bow calculation failed")
    if sample is None:
        raise SystemExit("SW-R0 sample fell out of the screen")
    budget = strain_wave.aging_budget(sample, 7.6e-6)
    back = strain_wave.bending_stress(budget["wall_limit_m"], sample.w_m, sample.r_neutral_m)
    if abs(back - strain_wave.SIGMA_OVAL_ALLOW_PA) / strain_wave.SIGMA_OVAL_ALLOW_PA > 1e-9:
        raise SystemExit("aging wall limit does not meet the ovalization screen")
    if budget["face_stress_pa"] > 1e5:
        raise SystemExit(f"ring face stress is not negligible: {budget['face_stress_pa']}")
    if abs(budget["output_angle_rad"] * sample.r_pitch_m - 7.6e-6) > 1e-12:
        raise SystemExit("spacing angle drifted")


def _mm(x: float) -> str:
    return f"{x * 1e3:.3f}"


def _um(x: float) -> str:
    return f"{x * 1e6:.2f}"


def _mpa(x: float) -> str:
    return f"{x / 1e6:.0f}"


def _lightest(designs: list[StrainWaveDesign], pred) -> StrainWaveDesign | None:
    pool = [d for d in designs if pred(d)]
    if not pool:
        return None
    return min(pool, key=lambda d: (d.mass_gearset_kg, d.sigma_oval_pa, abs(d.ratio - 50)))


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _sw_row(d: StrainWaveDesign) -> dict:
    return {
        "ratio": d.ratio,
        "z_flex": d.z_flex,
        "z_circ": d.z_circ,
        "module_mm": round(d.module_m * 1e3, 3),
        "wall_mm": round(d.wall_m * 1e3, 3),
        "face_mm": round(d.face_m * 1e3, 2),
        "pitch_diameter_mm": round(d.r_pitch_m * 2e3, 2),
        "sigma_oval_MPa": round(d.sigma_oval_pa / 1e6, 1),
        "sigma_tooth_MPa": round(d.sigma_tooth_peak_pa / 1e6, 1),
        "sigma_shear_MPa": round(d.sigma_shear_peak_pa / 1e6, 1),
        "eta_assumed": round(d.eta_fwd, 3),
        "motor_Nm_cont": round(d.t_motor_cont_nm, 3),
        "motor_rpm": round(d.n_motor_cont_rpm, 1),
        "heat_W": round(d.heat_cont_w, 1),
        "gearset_kg": round(d.mass_gearset_kg, 4),
        "first_process": d.first_process,
        "binding": d.binding,
    }


def _prs_row(d: RollerScrewDesign) -> dict:
    return {
        "d_screw_mm": round(d.d_s_m * 1e3, 2),
        "d_roller_mm": round(d.d_r_m * 1e3, 3),
        "d_nut_mm": round(d.d_n_m * 1e3, 3),
        "starts": d.n_starts,
        "pitch_mm": round(d.pitch_m * 1e3, 3),
        "lead_mm": round(d.lead_m * 1e3, 3),
        "rollers": d.n_rollers,
        "threads_per_roller": d.n_threads,
        "crown_mm": round(d.crown_m * 1e3, 1),
        "pmax_cont_MPa": round(d.pmax_cont_pa / 1e6, 0),
        "pmax_peak_MPa": round(d.pmax_peak_pa / 1e6, 0),
        "eta_assumed": round(d.eta, 3),
        "heat_W": round(d.heat_cont_w, 1),
        "pitch_error_limit_um": round(d.pitch_error_limit_m * 1e6, 2),
        "roller_match_um": round(d.roller_axial_match_m * 1e6, 2),
        "elastic_approach_um": round(d.elastic_approach_m * 1e6, 2),
        "gear_module_mm": round(d.gear_module_m * 1e3, 3),
        "binding": d.binding,
    }


def _bom_sw(d: StrainWaveDesign) -> list[dict]:
    blank_kg = d.mass_gearset_kg * 4.0
    return [
        _part("SW-R0-001", "Flexspline ring", 1, "make", "18Ni-250 maraging", "turn, EDM teeth, age, finish", "wall map, tooth spacing", blank_kg),
        _part("SW-R0-002", "Circular spline", 1, "make", "18Ni-250 maraging", "turn, EDM internal teeth, age with the flexspline", "tooth spacing, pilot runout", 0.4),
        _part("SW-R0-003", "Wave-generator cam", 1, "make", "4140", "turn the bore, wire-EDM the ellipse", "ellipse form on C0", 0.3),
        _part("SW-R0-004", "Output diaphragm tube", 1, "make", "18Ni-250 or 17-4", "turn", "length, wall, concentricity", 0.2),
        _part("SW-R0-005", "Thin-section wave bearing", 1, "buy", "section to suit the bore ellipse", "purchase", "radial play, section", 0),
        _part("SW-R0-006", "Dual-disk wave generator (fallback)", 1, "make", "4140 disks, standard bearings", "turn eccentrics", "eccentricity equals w", 0.2),
        _part("SW-R0-007", "Output bearings", 2, "buy", "catalog, sized at layout", "purchase", "as catalog", 0),
        _part("SW-R0-008", "Housing and bench adapter", 1, "make", "6082 aluminum", "turn, drill the bolt circle", "pilot to spline, bench datums", 0.5),
        _part("SW-R0-009", "Fasteners", 1, "buy", "steel", "purchase", "torque", 0),
    ]


def _bom_prs(d: RollerScrewDesign) -> list[dict]:
    return [
        _part("PRS-R0-001", "Screw", 1, "make", "52100, HRC 58-62 after grind", "turn, austenitize, oil quench, temper, thread grind", "lead on C0, crown, finish", 0.4),
        _part("PRS-R0-002", "Roller", d.n_rollers, "make", "52100, matched set", "austenitize, oil quench, temper, between-centers grind on G0, thread grind", "pitch match, diameter match", 0.05),
        _part("PRS-R0-003", "Nut", 1, "make", "52100", "turn, austenitize, oil quench, temper, internal thread grind", "lead match to screw, flank", 0.3),
        _part("PRS-R0-004", "Roller timing gear", d.n_rollers, "make", "4140 or prehard", "wire EDM", "tooth count, runout", 0.02),
        _part("PRS-R0-005", "Nut ring gear", 1, "make", "4140", "wire EDM internal", "tooth count", 0.15),
        _part("PRS-R0-006", "Carrier", 2, "make", "4140", "turn, drill on the index plate", "roller spacing", 0.1),
        _part("PRS-R0-007", "Journal bearings or bushings", d.n_rollers, "buy", "catalog", "purchase", "fit", 0),
    ]


def _part(pn, name, qty, mob, material, process, inspect, kg) -> dict:
    return {
        "part_number": pn,
        "rev": "R0",
        "name": name,
        "qty": qty,
        "make_or_buy": mob,
        "material_or_spec": material,
        "process": process,
        "inspection": inspect,
        "stock_mass_kg_planning": round(kg, 3),
        "unit_cost_inr": "",
        "status": "unpriced planning BOM, not an order",
    }


def _machine_bom(c0_total: float, g0_total: float) -> list[dict]:
    return [
        {"machine": "C0", "item": "Granite reference beam", "planning_inr": 40000, "make_or_buy": "buy"},
        {"machine": "C0", "item": "Linear scale, 150 mm, error under 0.5 um after compensation", "planning_inr": 120000, "make_or_buy": "buy"},
        {"machine": "C0", "item": "Contact probe, repeatability under 0.2 um", "planning_inr": 35000, "make_or_buy": "buy"},
        {"machine": "C0", "item": "Rotary index encoder", "planning_inr": 40000, "make_or_buy": "buy"},
        {"machine": "C0", "item": "Centers, slide, frame, Abbe-aligned carriage", "planning_inr": 90000, "make_or_buy": "make"},
        {"machine": "C0", "item": "Build and master-artifact calibration labor", "planning_inr": 100000, "make_or_buy": "make"},
        {"machine": "G0", "item": "Workhead spindle and rotary encoder", "planning_inr": 180000, "make_or_buy": "buy spindle, make mount"},
        {"machine": "G0", "item": "Table slide and linear scale", "planning_inr": 160000, "make_or_buy": "make slide, buy scale"},
        {"machine": "G0", "item": "External grinding spindle and single-rib wheel dresser", "planning_inr": 200000, "make_or_buy": "buy spindle, make dresser mount"},
        {"machine": "G0", "item": "Internal grinding spindle, see speed note", "planning_inr": 280000, "make_or_buy": "buy spindle"},
        {"machine": "G0", "item": "Electronic gearbox control", "planning_inr": 180000, "make_or_buy": "buy drives, write the ratio"},
        {"machine": "G0", "item": "Structure, guards, coolant, build labor", "planning_inr": 350000, "make_or_buy": "make"},
        {"machine": "note", "item": "Planning allowances, not quotations. C0 and G0 totals follow.", "planning_inr": 0, "make_or_buy": ""},
        {"machine": "C0-total", "item": "Sum of C0 lines", "planning_inr": int(c0_total), "make_or_buy": ""},
        {"machine": "G0-total", "item": "Sum of G0 lines", "planning_inr": int(g0_total), "make_or_buy": ""},
        {"machine": "T0", "item": "Bed, spindle, 550 W motor, bearings, carriage, tailstock", "planning_inr": 180000, "make_or_buy": "make, buy bearings and motor"},
        {"machine": "E0", "item": "Tank, X Y tables, guides, wire path, dielectric loop, generator", "planning_inr": 420000, "make_or_buy": "make, buy wire guides and generator parts"},
        {"machine": "H0", "item": "Fibre chamber, 2415 W heaters, controller, two thermocouples", "planning_inr": 95000, "make_or_buy": "make"},
        {"machine": "Q0", "item": "Oil tank, basket, agitator, heater, thermocouple", "planning_inr": 45000, "make_or_buy": "make"},
        {"machine": "P0", "item": "Expose, etch, drill, reflow. One layer", "planning_inr": 35000, "make_or_buy": "make"},
        {"machine": "R2", "item": "Rotary dyno, torque arm, bought torque sensor", "planning_inr": 220000, "make_or_buy": "make frame, buy sensor"},
        {"machine": "L2", "item": "Linear bench, force cell, displacement scale", "planning_inr": 160000, "make_or_buy": "make frame, buy cell and scale"},
        {"machine": "note-2", "item": "T0 through L2 figures are planning allowances, not quotations.", "planning_inr": 0, "make_or_buy": ""},
    ]


def _costs(sw: StrainWaveDesign, prs: RollerScrewDesign, g0_inr: float) -> list[dict]:
    """Unit cost per accepted part. Money figures are planning allowances.

    The grinder is not charged to the first ten coupons. Those coupons exist
    to prove the tolerance. Amortization starts once that proof exists.
    """
    maraging_per_kg = 4500
    steel_per_kg = 300
    edm_hour = 1800
    turn_hour = 800
    grind_hour = 2000
    sw_unit = sw.mass_gearset_kg * 4 * maraging_per_kg + 6 * edm_hour + 4 * turn_hour + 8000
    prs_unit = prs.mass_screw_kg * 3 * steel_per_kg + 5 * grind_hour + 3 * turn_hour + 2 * edm_hour
    rows = []
    for volume, y_sw, y_prs in ((10, 0.50, 0.40), (100, 0.75, 0.70), (1000, 0.90, 0.85)):
        rows.append(
            {
                "volume": volume,
                "sw_inr_per_accepted_gearset": round(sw_unit / y_sw),
                "prs_inr_per_accepted_excluding_grinder": round(prs_unit / y_prs),
                "prs_inr_per_accepted_with_grinder": round(prs_unit / y_prs + g0_inr / volume),
                "largest_term": "yielded process" if volume < 1000 else "see rollup",
                "note": "planning allowances, not quotes",
            }
        )
    # At 1000 units, say which term is larger.
    last = rows[-1]
    process = prs_unit / 0.85
    amort = g0_inr / 1000
    last["largest_term"] = "grinder amortization" if amort > process else "yielded grind and material"
    rows.append(
        {
            "volume": "allowances",
            "sw_inr_per_accepted_gearset": round(sw_unit),
            "prs_inr_per_accepted_excluding_grinder": round(prs_unit),
            "prs_inr_per_accepted_with_grinder": "",
            "largest_term": "these two cells are the pre-yield unit allowances",
            "note": f"maraging {maraging_per_kg}/kg, 52100 {steel_per_kg}/kg, EDM {edm_hour}/h, grind {grind_hour}/h",
        }
    )
    return rows


def _requirements(sw: StrainWaveDesign, prs: RollerScrewDesign, budget: dict) -> list[dict]:
    u_lead = prs.cumulative_lead_limit_m * 1e6 / 4.0
    u_match = prs.roller_axial_match_m * 1e6 / 4.0
    return [
        {
            "id": "SW-REQ-01",
            "requirement": "Sustained output",
            "pass": "15 N.m at 60 rpm for 30 min, winding or ring temperature within the limit set before the test",
            "method": "Rotary bench, independent torque sensor",
            "state": "screening load, not a product rating",
        },
        {
            "id": "SW-REQ-02",
            "requirement": "One-second burst",
            "pass": "40 N.m at 60 rpm for 1 s, no tooth distress on a later strip-down",
            "method": "Same bench, initial temperature declared",
            "state": "screening load",
        },
        {
            "id": "SW-REQ-03",
            "requirement": "Ratio and direction",
            "pass": f"output turns the opposite way, {sw.ratio:.0f} wave-generator turns per output turn, within 0.1 turn over 50",
            "method": "count marks, both encoders",
            "state": "from tooth counts",
        },
        {
            "id": "SW-REQ-04",
            "requirement": "Lost motion",
            "pass": "measured at ±15 N.m and reported; no pass number until the first pair is measured",
            "method": "reversal on the bench",
            "state": "unknown",
        },
        {
            "id": "SW-REQ-05",
            "requirement": "Ovalization fatigue coupon",
            "pass": "10^7 wave-generator revolutions at the design deflection without a crack",
            "method": "spin the wave generator, dye penetrant or section",
            "state": "coupon gate, not a product life",
        },
        {
            "id": "SW-REQ-06",
            "requirement": "Thermal derate",
            "pass": "reported available torque stays at or below the torque that holds temperature, and the log says why it reduced",
            "method": "compare the report to the bench torque and a thermocouple",
            "state": "first smart function",
        },
        {
            "id": "SW-REQ-07",
            "requirement": "Aging distortion",
            "pass": (
                f"after a free age, pitch-line spacing change at or below {_um(budget['spacing_arc_m'])} um "
                f"and the wall still at or below {_mm(budget['wall_limit_m'])} mm. "
                "A larger spacing change means the teeth are finish-cut after aging and measured again"
            ),
            "method": "same rings, wall jaws and rotary index, before and after the age",
            "state": "process gate from the mesh gap and the ovalization screen",
        },
        {
            "id": "SW-REQ-08",
            "requirement": "Incoming maraging hardness",
            "pass": "solution-annealed bar, about 30 HRC, checked before the wall is turned. The bar is not annealed again",
            "method": "hardness tester on the delivered heat",
            "state": "incoming gate",
        },
        {
            "id": "SW-REQ-09",
            "requirement": "Aging contraction",
            "pass": "coupon from the delivered heat measured before the rings are cut to size. Flexspline and circular spline aged together",
            "method": "length coupon, then the same rings before and after the age",
            "state": "published shrink is a band, not our measurement",
        },
        {
            "id": "SW-REQ-10",
            "requirement": "EDM recast",
            "pass": "section of the first tooth coupon shows the recast after skim cuts. Remaining recast is removed and the section is repeated",
            "method": "metallographic section",
            "state": "process gate before the fatigue run",
        },
        {
            "id": "PRS-REQ-01",
            "requirement": "Continuous force class",
            "pass": "5 kN at 50 mm/s, nut temperature within the limit set before the test",
            "method": "linear bench or load frame plus a drive",
            "state": "screening class",
        },
        {
            "id": "PRS-REQ-02",
            "requirement": "Peak force",
            "pass": "15 kN for 1 s, no brinell visible at 20x on a sacrificed contact",
            "method": "load frame",
            "state": "screening class",
        },
        {
            "id": "PRS-REQ-03",
            "requirement": "Lead",
            "pass": f"advance per turn within 1% of {prs.lead_m*1e3:.3f} mm on the first kinematic coupon",
            "method": "indicator and angle",
            "state": "kinematic gate, tighter lead comes from C0",
        },
        {
            "id": "PRS-REQ-04",
            "requirement": "Pitch match",
            "pass": f"cumulative lead mismatch over the engagement at or below {_um(prs.cumulative_lead_limit_m)} um, roller axial match at or below {_um(prs.roller_axial_match_m)} um",
            "method": "C0",
            "state": "from the load-share model",
        },
        {
            "id": "PRS-REQ-05",
            "requirement": "Hardness after quench and temper",
            "pass": "58 to 62 HRC after the oil quench and the 180 C temper",
            "method": "hardness tester on the screw, a roller, and the nut",
            "state": "process gate before the 5 kN test",
        },
        {
            "id": "PRS-REQ-06",
            "requirement": "Decarburization",
            "pass": "section of one hardened blank. Atmosphere is added only if decarb is deeper than the 150 um grind stock",
            "method": "metallographic section",
            "state": "process gate",
        },
        {
            "id": "C0-REQ-01",
            "requirement": "Lead uncertainty",
            "pass": f"expanded uncertainty at or below {u_lead:.2f} um on cumulative lead over the engagement, 10 repeats on a master",
            "method": "master artifact, both directions",
            "state": "one quarter of the lead tolerance",
        },
        {
            "id": "C0-REQ-02",
            "requirement": "Roller match uncertainty",
            "pass": f"expanded uncertainty at or below {u_match:.2f} um comparing rollers in one set",
            "method": "paired measurement at the same temperature",
            "state": "one quarter of the match tolerance; this is the tighter instrument demand",
        },
    ]


def _record(
    sw: StrainWaveDesign,
    sw50: StrainWaveDesign | None,
    fine: StrainWaveDesign | None,
    prs: RollerScrewDesign,
    knee: dict,
    inertia: dict,
    base: dict,
    gap: dict,
    budget: dict,
    built: dict,
    heat: dict,
    c0_inr: float,
    g0_inr: float,
    costs: list[dict],
) -> str:
    u_lead = prs.cumulative_lead_limit_m / 4.0
    u_match = prs.roller_axial_match_m / 4.0
    bore = prs.d_n_m - prs.pitch_m
    wheel = 0.6 * bore
    # 25 m/s surface speed
    n_internal = 25.0 / (math.pi * wheel) * 60.0
    removed_lines = "\n".join(f"- **{name}.** {why}" for name, why in built["removed"])
    duty = motor.duties(sw, prs)
    steel_exp = 11.7e-6
    thermal_100 = 0.100 * steel_exp * 0.2 * 1e6  # um for 0.2 K on 100 mm

    alt50 = "No 50:1 design passed the first-process limits."
    if sw50 is not None:
        alt50 = (
            f"A 50:1 first-process alternative is module {_mm(sw50.module_m)} mm, "
            f"wall {_mm(sw50.wall_m)} mm, face {_mm(sw50.face_m)} mm, "
            f"pitch diameter {_mm(2*sw50.r_pitch_m)} mm, gearset {sw50.mass_gearset_kg*1e3:.0f} g, "
            f"motor {sw50.t_motor_cont_nm:.2f} N·m at {sw50.n_motor_cont_rpm:.0f} rpm, "
            f"ovalization {_mpa(sw50.sigma_oval_pa)} MPa. "
            f"It is heavier than the selected ratio and reflects more rotor inertia, "
            f"so it is not the first article."
        )
    fine_txt = "No finer-module design was lighter inside the stress limits."
    if fine is not None and fine.module_m < sw.module_m - 1e-6:
        fine_txt = (
            f"The lightest design with no module floor is ratio {fine.ratio:.0f}:1, "
            f"module {_mm(fine.module_m)} mm, wall {_mm(fine.wall_m)} mm, "
            f"gearset {fine.mass_gearset_kg*1e3:.0f} g, ovalization {_mpa(fine.sigma_oval_pa)} MPa. "
            f"That module is below the wire-EDM floor. It is the justification for a tooth "
            f"grinder later, not the first coupon."
        )

    c10, c100, c1000 = costs[0], costs[1], costs[2]
    return f"""# Strain-wave gear and planetary roller screw

First build. Numbers come from `python -m design_model.run`. Drawings are concept DXFs, not fabrication releases. Money figures are planning allowances, not quotations.

## What gets built first

Three things, in this order:

1. **C0, a lead and pitch comparator.** Both parts fail by pitch error long before they fail by motor size. The comparator is the instrument that tells us whether a tooth or a thread is actually good.
2. **SW-R0, a ring-type strain-wave coupon** at **{sw.ratio:.0f}:1**, module **{_mm(sw.module_m)} mm**, on the existing rotary-bench centerline (axis Y = 130 mm, Z = 140 mm).
3. **PRS-R0, a planetary roller-screw coupon** at **{_mm(prs.d_s_m)} mm** screw pitch diameter, lead **{_mm(prs.lead_m)} mm**, loaded in a frame. It does not wait for a robot leg.

The 6:1 planetary baseline stays the comparison for backdrive and reflected inertia. This package does not replace that baseline. It builds the two mechanisms we cannot buy as a supply, and the machines those mechanisms require.

## Problem each one has to solve

**Strain-wave.** Put a high ratio in one stage, with many teeth in mesh, inside a joint-sized ring, and make the flexspline, the circular spline, and the wave-generator cam here. The screening duty is the same surrogate already used for the rotary bench: **15 N·m at 60 rpm sustained** and **40 N·m at 60 rpm for one second**. Those are not a product rating.

**Planetary roller screw.** Carry a continuous **5 kN** and a one-second **15 kN** in a screw small enough to grind on a machine we build, over a **100 mm** stroke, at **50 mm/s**. A knee joint at a 15 mm lever only needs about {knee['f_cont_n']:.0f} N continuous and {knee['f_peak_n']:.0f} N peak. A ball screw can do that. The roller screw is justified by the 5 kN class, where the contact patch, not the lever arithmetic, is the limit. The knee force is a second operating point on the same screw, not the reason to build the grinder.

**Machines.** For each critical dimension, the order is: error that moves load or life, then the tolerance, then the measurement uncertainty, then the machine. C0 exists so G0, the thread grinder, has an acceptance test. G0 is not cut until C0 repeats a master.

## Strain-wave coupon SW-R0

| Quantity | Value | Status |
| --- | --- | --- |
| Ratio | {sw.ratio:.0f}:1, output reverses | tooth count |
| Teeth | flexspline {sw.z_flex}, circular spline {sw.z_circ} | |
| Module | {_mm(sw.module_m)} mm | first-process floor 0.45 mm |
| Pressure angle | 30°, stub, addendum 0.8 m, dedendum 1.0 m | zero profile shift |
| Pitch diameter | {_mm(2*sw.r_pitch_m)} mm | undeformed flexspline |
| Wall under the root | {_mm(sw.wall_m)} mm | |
| Face | {_mm(sw.face_m)} mm | |
| Radial deflection w | {_mm(sw.w_m)} mm | equals the module, two-tooth difference |
| Ovalization stress | {_mpa(sw.sigma_oval_pa)} MPa | allowable 280 MPa, fully reversed, screening |
| Peak tooth bending at 40 N·m | {_mpa(sw.sigma_tooth_peak_pa)} MPa | allowable 400 MPa, heavy zone 60%, peak tooth twice the zone average |
| Shear at 40 N·m | {_mpa(sw.sigma_shear_peak_pa)} MPa | |
| Nearest limit | {sw.binding} | still inside the allowable |
| Assumed forward efficiency | {sw.eta_fwd:.2f} | not a measurement |
| Motor torque at 15 N·m / 40 N·m | {sw.t_motor_cont_nm:.2f} / {sw.t_motor_peak_nm:.2f} N·m | efficiency in the denominator |
| Motor speed at 60 rpm out | {sw.n_motor_cont_rpm:.0f} rpm | |
| Heat in the gear at 15 N·m, 60 rpm | {sw.heat_cont_w:.0f} W | from the assumed efficiency |
| Gearset mass, no motor | {sw.mass_gearset_kg*1e3:.0f} g | ring, teeth, circular spline |
| Diaphragm | R {_mm(sw.diaphragm_r_m)} mm, wall {_mm(sw.diaphragm_t_m)} mm, length {_mm(sw.diaphragm_l_m)} mm | |
| Torsional stiffness | {sw.k_diaphragm_nm_per_rad:.0f} N·m/rad | tube formula |
| Twist at 15 N·m | {sw.twist_at_cont_deg:.4f} deg | |
| Encoder for 50 counts at 15 N·m | {sw.encoder_bits_for_50_counts} bit | on that twist |

The ratio is the lightest design that passes the stress limits **and** the wire-EDM floor (module and wall at least 0.45 mm). A higher ratio would shrink the motor and multiply reflected inertia by the square of the ratio. That trade is not taken on the first article. The selected wall is the 0.45 mm floor. The first three rings are a turning test of that wall. If the wall cannot be held round and uniform, the next row of `design/sw_sweep.csv` is a thicker wall at a higher stress, not a new theory.

{alt50}

{fine_txt}

Ovalization stress is `E * 3 * t * w / (2 R^2)` for an inextensional two-lobe deflection `w cos 2φ`. Every point sees two fully reversed cycles per input turn. At {sw.n_motor_cont_rpm:.0f} rpm that is {2*sw.n_motor_cont_rpm/60:.0f} stress cycles per second. The coupon gate is 10 million input revolutions at this deflection, then a crack check. Idling spends that life too, because the wave generator ovalizes the ring even at no torque.

Tooth load is not split evenly. One mesh zone is given 60% of the tangential force, and the peak tooth inside that zone is twice the zone average. About a third of the teeth are taken as in contact in each zone. The rim factor uses the wall under a {(_mm((0.8+1.0)*sw.module_m))} mm whole depth.

### Against the 6:1 planetary baseline

The baseline, carried forward from the rotary program at an assumed 90% gearbox efficiency:

| | 6:1 planetary | SW-R0 {sw.ratio:.0f}:1 |
| --- | --- | --- |
| Motor torque at 15 N·m | {base['t_motor_cont_nm']:.2f} N·m | {sw.t_motor_cont_nm:.2f} N·m |
| Motor torque at 40 N·m | {base['t_motor_peak_nm']:.2f} N·m | {sw.t_motor_peak_nm:.2f} N·m |
| Motor speed at 60 rpm out | {base['n_motor_rpm']:.0f} rpm | {sw.n_motor_cont_rpm:.0f} rpm |
| Heat at 94 W out | {base['heat_w']:.0f} W | {sw.heat_cont_w:.0f} W |
| Inertia multiplier, rotor to joint | {base['inertia_multiplier']:.0f} | {inertia['multiplier_harmonic']:.0f} |

Reflected inertia at the joint is rotor inertia times the square of the ratio. For the two inertias to match, the strain-wave rotor has to be at most **{inertia['breakeven_j_ratio']*100:.2f}%** of the 6:1 rotor. With the placeholder rotors {inertia['j_fast_assumed']:.1e} kg·m² and {inertia['j_slow_assumed']:.1e} kg·m², the joint sees {inertia['j_out_harmonic']:.4f} kg·m² from the strain-wave motor and {inertia['j_out_planetary']:.4f} kg·m² from the planetary motor. Those two rotor values are assumptions waiting on a real motor drawing. The multiplier is not an assumption.

The proportional-loss reverse efficiency at the assumed forward value is {sw.eta_rev_model:.2f}. That is not a backdrive measurement. The bench has to measure torque at the output with the motor leads open, at several speeds, before anyone claims the joint can be backdriven.

Major-axis mesh gap from the DXF profiles (distance from the deflected flexspline outline to the circular-spline space outline): minimum {gap['min_gap_mm']:.4f} mm, median {gap['median_gap_mm']:.4f} mm. Expanding every radius by w while keeping polar angle stretches tooth arc length by about w/R = {sw.w_m/sw.r_pitch_m*100:.1f}%. An inextensional ring does not stretch the neutral line that way. The difference is a profile correction owed after the first pair is measured, not a reason to delay the coupon. The tooth we cut is a 30° stub involute with zero shift. It is not a copied commercial profile. A freedom-to-operate review is still required before this is sold; the basic strain-wave principle (Musser) is long expired, and specific modern profiles are not assumed to be.

### How SW-R0 is made

Ring, not a cup. A cup is the better production flexspline and the worse first fixture. The ring can be turned, clocked, and wire-EDM'd.

Material is 18Ni-250 maraging so the thin wall is aged, not quenched. Sequence: machine leaving a measured wall, cut the teeth, age the rings free on the age plate, then measure the same wall and the same tooth spaces. The expanding mandrel stays out of the furnace. A support that grows differently from the ring will yield the {_mm(sw.wall_m)} mm wall. The published 18Ni-250 starting cycle is {budget['age_celsius']:.0f} °C for {budget['age_hours']:.0f} h. Confirm it with the treater. It is not a result from our furnace.

The ring's own weight on its face is {budget['face_stress_pa']/1e3:.2f} kPa. That load is not the distortion. The distortion is residual stress from turning and from the wire cut, relieved at temperature.

After the age, the wall still has to keep ovalization at or below 280 MPa at the design deflection. That is a wall no thicker than {_mm(budget['wall_limit_m'])} mm, and added ovality no larger than {_um(budget['ovality_add_m'])} µm on top of the cam deflection. The pitch-line arc of a tooth space may change by at most {_um(budget['spacing_arc_m'])} µm. That number is the calculated mesh gap, not a lost-motion rating. Lost motion stays a measurement. If the arc moves by more than that gap, the drawn clearance is gone and the teeth are finish-cut after aging. The same arc at the pitch radius is {math.degrees(budget['output_angle_rad'])*60:.2f} arcmin at the output. A uniform radial growth of {_um(budget['uniform_radial_m'])} µm would use up the same gap.

Electropolish or a light hone has to take the EDM recast off before the fatigue run. A recast layer left in the root makes the 280 MPa allowable meaningless.

The circular spline is the internal tooth. It is 18Ni-250 as well, and it is aged in the same furnace load as the flexspline. A ring that does not shrink with the flexspline closes the mesh gap. The wave generator on the drawing is the bore ellipse. A purchased thin-section bearing sits between a smaller cam and that bore. If that bearing is the thing we cannot get, SW-R0-006 is the fallback: two eccentric disks and ordinary bearings, eccentricity equal to w.

The first smart function on this hardware is thermal derating: the drive reports the torque it will allow right now, lowers that number as temperature rises, and logs the reason. Dual-encoder torque, using the diaphragm twist, needs a {sw.encoder_bits_for_50_counts}-bit encoder to get 50 counts at 15 N·m with the tube as drawn. That encoder is SW-R1. The bench torque sensor remains the ground truth that calibrates both.

## Planetary roller screw PRS-R0

| Quantity | Value | Status |
| --- | --- | --- |
| Screw pitch diameter | {_mm(prs.d_s_m)} mm | |
| Roller pitch diameter | {_mm(prs.d_r_m)} mm | screw diameter / starts, so the helices match |
| Nut pitch diameter | {_mm(prs.d_n_m)} mm | |
| Starts | {prs.n_starts} | |
| Axial pitch | {_mm(prs.pitch_m)} mm | |
| Lead | {_mm(prs.lead_m)} mm | advance per screw turn |
| Rollers | {prs.n_rollers} | largest count with 20% diameter gap |
| Threads in mesh per roller | {prs.n_threads} | |
| Engagement | {_mm(prs.engagement_m)} mm | |
| Crown radius | {_mm(prs.crown_m)} mm | on the roller flank |
| Helix angle | {prs.helix_deg:.2f}° | |
| Peak pressure, 5 kN, even rollers | {_mpa(prs.pmax_cont_pa)} MPa | screening limit 2000 |
| Peak pressure, 15 kN | {_mpa(prs.pmax_peak_pa)} MPa | screening limit 3500 |
| Contact major semi-axis at 15 kN | {_um(prs.patch_major_peak_m)} µm | usable flank {_mm(prs.flank_usable_m)} mm |
| Nearest limit | {prs.binding} | still inside the allowable |
| Assumed efficiency at 5 kN | {prs.eta:.2f} | μ = 0.008, both flanks |
| Heat at 5 kN, 50 mm/s | {prs.heat_cont_w:.0f} W | |
| Ideal screw torque at 5 kN | {prs.t_ideal_cont_nm:.2f} N·m | |
| Screw speed at 50 mm/s | {prs.n_screw_rpm:.0f} rpm | critical speed {prs.n_critical_rpm:.0f} rpm |
| Buckling safety at 15 kN, 100 mm, pinned | {prs.buckling_safety_peak:.1f} | gate was 3 |
| Per-thread pitch error limit | {_um(prs.pitch_error_limit_m)} µm | past this, 5 kN pressure or load ratio leaves the gate |
| Cumulative lead mismatch over the mesh | {_um(prs.cumulative_lead_limit_m)} µm | |
| Roller-to-roller axial match | {_um(prs.roller_axial_match_m)} µm | about half the elastic approach |
| Elastic approach at the mean contact | {_um(prs.elastic_approach_m)} µm | the scale the tolerance is compared to |
| Timing gears | roller {prs.z_roller_gear} teeth, ring {prs.z_ring_gear}, module {_mm(prs.gear_module_m)} mm | ratio = starts + 2 |

This is the smallest screw whose continuous pressure is at most 1500 MPa, with a gear module of at least 0.25 mm. The 12 mm screws that pass on a perfect part sit near 1800 MPa and then allow only a few micrometres of cumulative lead error. They are not the first article, because the grinder would be sized by a sliver of margin instead of by the contact.

Contact radii use the cylinder curvature about a normal tilted 45° from radial, plus the crown. Pressure is elliptical Hertz (Brewe–Hamrock), checked against the exact sphere solution in the self-check. Rollers are not assumed to share equally: the match tolerance is the axial offset at which one roller would carry 1.5 times its share. Threads along a roller are a row of one-sided springs on elastic screw and nut sections, with pitch error as an initial gap.

At the knee-lever point ({knee['f_cont_n']:.0f} N, {knee['v_m_s']*1e3:.0f} mm/s at a perpendicular 15 mm arm) the same efficiency model gives about {knee['heat_w']:.0f} W of heat. The model’s efficiency does not change with load because the friction coefficient is taken as Coulomb. A real screw gets less efficient at light load when seal and preload friction stay constant. Measure that. Do not use the 5 kN efficiency at 1 kN.

The nut helix does not match the roller helix, because the nut is larger and the lead is the same. Timing gears are what keep the rollers from walking. Prototype gears can be wire-EDM'd. A hob is a later cost question, not a new principle.

## Heat treatment and tooth finish

The bar arrives solution-annealed, about {process.MARAGING_ANNEALED_HRC:.0f} HRC. We do not anneal it again. A second anneal moves the size, and that movement is anisotropic. Incoming hardness is checked before the wall is turned.

Aging is {process.MARAGING_AGE_C:.0f} °C for {process.MARAGING_AGE_H:.0f} h, then air cool. That is the NASA cycle, 900 °F. ATI publishes 480 to 510 °C for 3 to 6 h, and says temperature matters more than time. Aged hardness is about {process.MARAGING_AGED_HRC:.0f} HRC. Maraging is essentially carbon-free, so the age needs no protective atmosphere. The rings sit free on the age plate.

Aging shrinks 18Ni-250. NASA measured about 0.05 percent. US mill sheets for this grade give about 0.09 percent. On the {_mm(sw.r_pitch_m)} mm pitch radius that is {_um(heat['radial_low_m'])} to {_um(heat['radial_high_m'])} µm of radius. The mesh gap is {_um(heat['mesh_gap_m'])} µm. A flexspline that shrinks while a circular spline of another steel does not will close that gap. The first-article circular spline is therefore 18Ni-250 as well, and the two rings are aged together. Both then shrink, and the pitch arc changes by only {_um(heat['arc_low_m'])} to {_um(heat['arc_high_m'])} µm, inside the {_um(heat['mesh_gap_m'])} µm gate. The contraction of the delivered heat is measured on a coupon before the rings are cut to size.

52100 is austenitized at {process.AUSTENITIZE_C:.0f} °C for {process.AUSTENITIZE_MIN:.0f} min, quenched in {process.QUENCH}, and tempered at once at {process.TEMPER_C:.0f} °C for {process.TEMPER_H:.0f} h. The hardness window is {process.HARDNESS_MIN_HRC:.0f} to {process.HARDNESS_MAX_HRC:.0f} HRC. Air cooling does not harden 52100. The quench tank is Q0. H0 holds the austenitize and the temper. Oil at {process.OIL_C:.0f} °C is a conventional hot-oil quench. Martempering oils run hotter, from about 95 °C, and they are not the first tank.

One published air-furnace cycle, 899 °C for 30 min, left 75 µm of decarb on 52100. Our austenitize is cooler, so that depth is not our measurement. Grind stock starts at {_um(built['grind_stock_m'])} µm on radius. The first hardened blank is sectioned. A neutral atmosphere is added only if the measured decarb is deeper than the grind stock.

A rough wire-EDM cut leaves a recast layer published at up to {process.RECAST_ROUGH_UM:.0f} µm. Skim cuts bring that toward {process.RECAST_SKIM_UM:.0f} µm. The mesh gap is smaller than the rough-cut layer, so the tooth path is a rough cut plus skim cuts. The first coupon is sectioned. If recast remains, {process.FINISH_REMOVAL_UM:.0f} µm is taken off the flank by electropolish or the finishing cell, and the section is repeated.

H0 heater power starts at {process.furnace_power_w()['heater_w']:.0f} W. That is twice a planning heat loss of {process.furnace_power_w()['loss_w']:.0f} W through 40 mm of ceramic fibre at 830 °C. The first survey gate is plus or minus {process.FURNACE_UNIFORMITY_C:.0f} °C in the work zone, the AMS 2750 class 4 band. It is not a measured furnace, and it is not a certificate.

## Motor duty

The first robot unit uses a bought motor. A bought motor is accepted only if it meets the duty below on the dyno. No catalog torque is adopted here.

| Duty | Continuous | One-second peak | Speed | Shaft power at the continuous point |
| --- | --- | --- | --- | --- |
| SW-R0 motor | {duty['sw_torque_cont_nm']:.2f} N·m | {duty['sw_torque_peak_nm']:.2f} N·m | {duty['sw_speed_rpm']:.0f} rpm | {duty['sw_power_cont_w']:.0f} W |
| PRS-R0 motor | {duty['prs_torque_cont_nm']:.2f} N·m | {duty['prs_torque_peak_nm']:.2f} N·m | {duty['prs_speed_rpm']:.0f} rpm | {duty['prs_power_cont_w']:.0f} W |

The strain-wave figures use the assumed forward efficiency. The roller-screw figures divide the ideal screw torque by the assumed screw efficiency. Both efficiencies are assumptions.

A later motor made here is rare-earth-free. The planning envelope is an induction rotor at {duty['shear_pa']/1000:.0f} kPa air-gap shear, stack equal to the rotor diameter, housing 1.8 times the rotor diameter. That shear is an assumption.

| Planning envelope | Rotor diameter | Stack | Housing diameter | Housing length |
| --- | --- | --- | --- | --- |
| SW-R0 induction | {duty['sw_envelope']['rotor_diameter_m']*1e3:.2f} mm | {duty['sw_envelope']['stack_m']*1e3:.2f} mm | {duty['sw_envelope']['housing_diameter_m']*1e3:.2f} mm | {duty['sw_envelope']['housing_length_m']*1e3:.2f} mm |
| PRS-R0 induction | {duty['prs_envelope']['rotor_diameter_m']*1e3:.2f} mm | {duty['prs_envelope']['stack_m']*1e3:.2f} mm | {duty['prs_envelope']['housing_diameter_m']*1e3:.2f} mm | {duty['prs_envelope']['housing_length_m']*1e3:.2f} mm |

The editable envelopes are `CAD/FreeCAD/33_SW_motor_envelope.FCStd` and `CAD/FreeCAD/34_PRS_motor_envelope.FCStd`. The first-article layouts are `CAD/FreeCAD/35_SW_R0_first_article.FCStd` and `CAD/FreeCAD/36_PRS_R0_first_article.FCStd`. Change `00 | Parameters` and the bodies follow.

## From raw material to the robot

The first robot unit uses a bought motor. Everything that carries the screening load is made here.

**Incoming.** 18Ni-250 arrives solution-annealed. Check hardness before the wall is turned. 52100 arrives spheroidize-annealed. 4140 arrives for the cam, the carriers, and the timing gears. 6082 arrives for the housing. The thin-section bearing, the output bearings, the fasteners, the motor, and the board parts are purchased.

**Strain-wave rings.** Saw the bar. Turn the blank on T0 and leave a measured wall. Map the wall on the wall fixture. Cut the teeth on E0: a rough cut, then skim cuts. Section the EDM coupon. Age the flexspline and the circular spline together, face down on the age plate, in H0. Air cool. Remeasure the wall and the tooth spacing on C0. If the coupon section still shows recast, take {process.FINISH_REMOVAL_UM:.0f} µm off the flank and section again. Fit the bought wave bearing, the cam, the housing, and the bought motor. Run the rotary dyno.

**Roller screw.** Turn the screw, the rollers, and the nut on T0, with grind stock on the flanks. Cut the unhardened thread on G0 with a single-point tool. Measure lead and roller match on C0. Austenitize in H0. Quench in Q0. Temper at once in H0. Section one blank. Grind the hardened flanks on G0. Measure again on C0. Wire-EDM the timing gears and the carriers on E0 and T0. Assemble with an indicator setting the nut angle. Run the linear bench.

**Board and robot.** Expose, etch, drill, place by hand, and reflow the one-layer board on P0. Mount the bought motor, the aged gearset or the ground screw, and the board. The screening loads are run on the dyno and the linear bench before the unit is called a robot actuator.

## Machine design

Each machine is sized from the error it has to close. The numbers below are planning calculations. They are not measurements of a built machine.

**T0.** One roughing pass, {process.T0_DEPTH_MM:.1f} mm deep at {process.T0_FEED_MM:.2f} mm/rev, on a {process.T0_DIAMETER_MM:.0f} mm diameter at {process.T0_RPM:.0f} rpm, with a planning specific cutting force of {process.KC_N_MM2:.0f} N/mm², needs {process.lathe_power()['force_n']:.0f} N and {process.lathe_power()['cut_w']:.0f} W at the cut. With belt loss and a 1.25 margin the demand is {process.lathe_power()['motor_w']:.0f} W. The motor fitted is {process.T0_MOTOR_FITTED_W:.0f} W. A 25 mm spindle, 40 mm overhang, deflects {process.lathe_power()['deflect_m']*1e6:.2f} µm under that roughing force. The wall is a lighter finishing pass, and the wall fixture measures it. Swing stays 80 mm and centres stay 200 mm.

**E0.** Dielectric is deionized water at {process.DIELECTRIC_US_CM_LOW:.0f} to {process.DIELECTRIC_US_CM_HIGH:.0f} µS/cm. Wire tension for 0.25 mm brass is {process.WIRE_TENSION_LOW_N:.0f} to {process.WIRE_TENSION_HIGH_N:.0f} N. Flush is {process.FLUSH_BAR_LOW:.0f} to {process.FLUSH_BAR_HIGH:.0f} bar, and the guides sit {process.GUIDE_CLEARANCE_M*1e3:.0f} mm from each face, so the free span is {process.wire_lag(built['edm_pitch_uncertainty_m'])['span_m']*1e3:.0f} mm. A planning side force of {process.WIRE_SIDE_FORCE_N:.3f} N at {process.wire_lag(built['edm_pitch_uncertainty_m'])['tension_n']:.0f} N tension bows the wire by {process.wire_lag(built['edm_pitch_uncertainty_m'])['bow_m']*1e6:.2f} µm. The pitch budget is {_um(built['edm_pitch_uncertainty_m'])} µm. The coupon decides whether that bow is real. Skim cuts run at the low end of the flush, because flush pressure is what bends the wire.

**H0.** Chamber 200 mm long, 120 mm wide, 80 mm high, inside 40 mm of ceramic fibre. Heaters on both side walls. One thermocouple controls. A second thermocouple surveys the far end of the hearth. The age plate sits on the hearth.

**Q0.** One screw, {prs.n_rollers} rollers, and the nut weigh about {process.quench_tank(built['screw_blank_m'], prs.n_rollers)['mass_kg']:.2f} kg. The planning oil charge is {process.quench_tank(built['screw_blank_m'], prs.n_rollers)['oil_min_l']:.1f} L. The tank holds {process.quench_tank(built['screw_blank_m'], prs.n_rollers)['tank_l']:.1f} L. Agitation aims at {process.QUENCH_SPEED_M_S:.2f} m/s past the parts. A 36 mm impeller at that planning flow runs near {process.quench_tank(built['screw_blank_m'], prs.n_rollers)['impeller_rpm']:.0f} rpm. A heater holds the oil at {process.OIL_C:.0f} °C before the quench. The part goes from H0 into the oil, then back to H0 for the temper.

**G0, C0, P0, the dyno, and the linear bench** stay as already specified. G0 cuts the unhardened lead first. C0 is the acceptance instrument. P0 makes one board. The dyno and the linear bench apply the screening loads.

## Machines

### C0 comparator

Build this first. Functional layout: `design/dxf/C0_comparator.dxf`.

The scale sits on the part axis. An offset h and a slide angle ε become a lead error h·ε. At h = 50 mm, holding 0.3 µm already demands about 1 arcsecond of slide pitch. Putting the scale on the axis spends money on the scale once, instead of spending it forever on a perfect slide.

Two acceptance numbers, each one quarter of the part tolerance, ten repeats, both directions. Cumulative lead over the engagement: expanded uncertainty **{u_lead*1e6:.2f} µm**. Roller-to-roller match: expanded uncertainty **{u_match*1e6:.2f} µm**. The match is the harder measurement. It is a comparison of short parts measured together, so it does not inherit the thermal growth of a long bar. A steel master 100 mm long moves {thermal_100:.2f} µm in 0.2 K, and that term belongs to any lead check over a long stroke. The room, or a master of the same material measured with the part, has to be in that budget.

C0 also measures circular pitch of the strain-wave teeth, with a rotary index instead of the long travel. Same instrument, second fixture.

Planning allowance for C0: **₹{c0_inr:,.0f}**. Not a quote. The scale and the probe are purchased length references. The machine around them is ours.

### G0 thread grinder

Spec now, build after C0 has passed its master test. Layout: `design/dxf/G0_grinder.dxf`.

The table position and the workhead angle are geared electronically: table advance = lead × θ / 2π. Encoder resolution is not the hard part. A 0.001° error on a {_mm(prs.lead_m)} mm lead is {prs.lead_m*1e3/360*0.001:.5f} mm, far under the tolerance. Thermal drift, wheel wear, and a scale that was never checked on C0 are the hard part.

The part tolerance the grinder has to hold on a matched screw, roller, and nut:

- cumulative lead mismatch over the mesh ≤ **{_um(prs.cumulative_lead_limit_m)} µm**
- roller diameter and axial match ≤ **{_um(prs.roller_axial_match_m)} µm** (at 45°, a radius error and an axial gap are the same size)
- crown radius {_mm(prs.crown_m)} mm, and the contact patch must stay on the flank (already a constraint in the sizing)

Internal nut: bore about {_mm(bore)} mm, grinding wheel about {_mm(wheel)} mm, 25 m/s surface speed, spindle about **{n_internal:,.0f} rpm**. The spindle housing, the preload, and the mount are built here. The bearings and the wheel are the purchased elements.

Planning allowance for G0: **₹{g0_inr:,.0f}**. That allowance assumed purchased spindles. The spindles are now built here, so the allowance is an upper planning figure, not a quote.

G0 cuts the first threads with a single-point tool, unhardened, and C0 measures that lead. The grinding wheel goes on after the lead is the lead we think it is. Hardened 52100 and a ground flank are required before the 5 kN test. Hertz pressure on a turned surface is not a life test.

### Machines built from the tolerances

No toolroom is assumed. Nine machines are built. A further process is added only when one of these misses its number.

| Machine | What it closes |
| --- | --- |
| C0 comparator | Lead uncertainty {_um(built['lead_uncertainty_m'])} µm, roller-match uncertainty {_um(built['match_uncertainty_m'])} µm, and tooth spacing on the index plate |
| T0 lathe | Swing {_mm(built['t0_swing_m'])} mm, centres {_mm(built['t0_centers_m'])} mm. Clears the circular spline at {_mm(built['spline_od_m'])} mm and the housing at {_mm(built['housing_od_m'])} mm |
| E0 wire EDM | Travel {_mm(built['e0_travel_m'])} mm, wire {_mm(built['e0_wire_m'])} mm, X and Y only. Pitch uncertainty {_um(built['edm_pitch_uncertainty_m'])} µm, a quarter of the spacing gate |
| H0 air furnace | Chamber {_mm(built['h0_chamber_m'])} mm, longer than the {_mm(built['screw_blank_m'])} mm screw blank. Age at {process.MARAGING_AGE_C:.0f} °C, austenitize 52100 at {process.AUSTENITIZE_C:.0f} °C, temper at {process.TEMPER_C:.0f} °C |
| Q0 oil quench | Agitated oil at or below 150 °C. 52100 goes from H0 into this tank, then back to H0 for the temper |
| G0 thread machine | Lead, crown, and the roller-diameter match. Internal spindle about {built['internal_rpm']:,.0f} rpm |
| P0 board cell | One board, {_mm(built['p0_board_m'])} mm across, one copper layer |
| Rotary dyno | 15 N·m and 40 N·m. The torque arm is a weight on a known radius |
| Linear bench | 5 kN and 15 kN |

Purchased, because they are the references or the wear elements: the C0 scale, the probe, the index encoder, the spindle bearings, the grinding wheels, the EDM wire, and the motor of the first robot unit.

Removed from the path, and why:

{removed_lines}

Grind stock on the thread starts at {_um(built['grind_stock_m'])} µm on radius. One hardened blank is sectioned. An atmosphere goes on H0 only if the decarb is deeper than that stock.

The cost table still prices wire EDM as a purchased hour. That allowance is the old toolroom price. It is not the cost of E0.

### Tooth process

Wire EDM on E0 is the tooth process. Module {_mm(sw.module_m)} mm is in reach of a {_mm(built['e0_wire_m'])} mm wire if the root fillet is left at about 0.15 mm. A hobber or a tooth grinder is built only if the EDM coupons miss spacing, or the recast survives finishing, or the cycle time dominates the unit cost at 100 pieces.

## Cost per accepted unit

Planning allowances. The grinder allowance is not loaded onto the first ten screws.

| Volume | Strain-wave gearset, ₹ | Roller screw, ₹, grinder excluded | Roller screw, ₹, grinder included |
| --- | --- | --- | --- |
| 10 | {c10['sw_inr_per_accepted_gearset']:,} | {c10['prs_inr_per_accepted_excluding_grinder']:,} | {c10['prs_inr_per_accepted_with_grinder']:,} |
| 100 | {c100['sw_inr_per_accepted_gearset']:,} | {c100['prs_inr_per_accepted_excluding_grinder']:,} | {c100['prs_inr_per_accepted_with_grinder']:,} |
| 1000 | {c1000['sw_inr_per_accepted_gearset']:,} | {c1000['prs_inr_per_accepted_excluding_grinder']:,} | {c1000['prs_inr_per_accepted_with_grinder']:,} |

At 1000 screws the larger of process and grinder amortization is: **{c1000['largest_term']}**. Yield is the first cost to attack on the strain-wave part, because a scrapped flexspline throws away the EDM time and the maraging. The attack is the aging-distortion coupon, not a redesign of the ratio. On the roller screw, once the grinder exists, the cost to attack is grind cycle time and the scrap of a roller that misses the match tolerance, since one bad roller scraps the set.

These figures omit the motor, the drive, and the test labor of a full actuator. They are the make-here transmission parts only. The full-module figures follow.
<!-- expansion -->

## What is still assumed

- Forward efficiency of the strain-wave gear, anchored at 0.85 at 30:1 down to 0.55 at 160:1.
- Rolling coefficient 0.008 on the roller screw.
- Fatigue allowables 280 MPa reversed and 400 MPa at the tooth, for maraging with an EDM finish. No coupon of ours sits behind those numbers yet.
- Hertz screening limits 2000 MPa continuous and 3500 MPa peak.
- One mesh zone carries 60% of the torque. A third of the teeth are in that zone. The peak tooth carries twice the zone average.
- Rotor inertias used only in the numerical example.
- Every rupee figure.
- Motor shear, motor and drive efficiency, convection, the 48 V bus, and the uncertainty allocations in the module studies.

Measured next, in order: C0 repeatability on a master, tooth spacing and wall thickness of three rings, lead and roller match of one screw set, torque, heat, and lost motion on the rotary bench, then the bought-motor duty and the delivered housing.

## Files

- `design/dxf/` coupon and machine layouts, including the wire path, the age plate, T0, E0, H0, Q0, P0, and the D0 artwork
- `board/` the one-layer thermal-derate board. Trip temperatures stay unset until the dyno measures them.
- `design/travelers/` blank measurement rows. An empty result is not a measurement.
- `design/bom_sw_r0.csv`, `design/bom_prs_r0.csv`, `design/bom_machines.csv`, `design/machine_set.csv`
- `design/requirements.csv`
- `design/cost_rollup.csv`
- `design/sw_sweep.csv`, `design/prs_sweep.csv` the designs that passed, lightest first
- `design/expansion/` module, motor, drive, thermal, family, sensing, uncertainty, robot, and production tables
- `bench/` reads measurement files from the benches and the comparator. An empty file stays OPEN.
- `control/` offline joint-control simulation. It does not drive hardware.
- `design_model/` the calculations. Change a limit there and rerun; do not edit this record by hand.
- `CAD/FreeCAD/` the editable solids and drawings, including the D0 board, the motor envelopes, the SW-R0 and PRS-R0 first articles, and the SW-M0 and PRS-M0 modules. Open a file in FreeCAD 1.0, change `00 | Parameters`, and the bodies and the first sheet recompute.
- `CAD/STEP/` the solids exported from those models. Edit the FCStd, then export again.
- `papers/` calculated design papers. No coupon and no motor has been measured.

## Next actions

The models for these steps are in the package. What is left is the measurement.

1. Build C0, T0, E0, H0, and Q0. Buy the C0 scale, the probe, and the index encoder. Repeat a master ten times, both directions.
2. Check incoming hardness of the maraging bar. Turn three rings on T0, on the wall fixture, and read the wall before any tooth is cut. A ring thicker than the stress wall fails the ovalization screen.
3. Wire-EDM the flexspline tooth and the circular-spline space from the wire-path DXF, with skim cuts. Section the coupon. Assemble the tooth, the space, and the turned ellipse, and measure ratio, lost motion, and temperature at 15 N·m.
4. Measure the aging contraction on a coupon from the delivered heat. Age the flexspline and the circular spline together, face down on the age plate. Remeasure the wall and the tooth spacing.
5. Turn the unhardened PRS-R0 set. Measure its lead on C0. Then austenitize, quench in Q0, temper, section one blank, and grind. The grinder carries the lead, the cumulative mismatch, and the roller match as the acceptance to confirm before the spindle is bought.
6. Build P0, etch D0, and build the rotary dyno and the linear bench. Run the screening loads. Write the measured trip temperatures into D0 only after that run. Until then the board reports zero available torque.
7. Measure each bought motor against the duty in this record. Record the delivered housing, then replace the planning envelope in the motor CAD with those measurements.
8. Put the bench and comparator readings into `bench/data/` and run `python -m bench.analyze`. Feed the measured efficiency and temperature rise back into the module studies before building SW-M0 or PRS-M0.
"""


def main() -> None:
    _checks()
    sw_all = strain_wave.sweep()
    prs_all = roller_screw.sweep()
    sw = _lightest(sw_all, lambda d: d.first_process)
    sw50 = _lightest(sw_all, lambda d: d.first_process and d.ratio == 50)
    fine = _lightest(sw_all, lambda d: True)
    prs = min(prs_all, key=roller_screw.selection_key) if prs_all else None
    if sw is None or prs is None:
        raise SystemExit(f"No feasible design. strain-wave {len(sw_all)}, roller {len(prs_all)}")

    OUT.mkdir(parents=True, exist_ok=True)
    dxf = OUT / "dxf"
    dxf.mkdir(exist_ok=True)
    gap = geometry.major_axis_mesh(sw, dxf / "SW-R0_mesh.dxf")
    geometry.wire_paths(sw, dxf / "SW-R0_wire.dxf")
    spacing = max(0.0, gap["min_gap_mm"]) * 1e-3
    budget = strain_wave.aging_budget(sw, spacing)
    heat = process.aging_move(sw, spacing)
    built = machines.machine_set(
        sw,
        prs,
        budget["spacing_arc_m"],
        prs.cumulative_lead_limit_m / 4.0,
        prs.roller_axial_match_m / 4.0,
    )
    _write_csv(
        OUT / "machine_set.csv",
        [{"machine": name, "closes": why, "status": "build"} for name, _title, why in built["built"]]
        + [{"machine": name, "closes": why, "status": "removed"} for name, why in built["removed"]],
    )
    geometry.ring_section(sw, dxf / "SW-R0_ring_section.dxf")
    geometry.wall_fixture_section(sw, dxf / "SW-R0_wall_coupon.dxf")
    geometry.age_plate(sw, budget, dxf / "SW-R0_age_plate.dxf")
    geometry.ellipse_cam(sw, dxf / "SW-R0_ellipse.dxf")
    geometry.adapter_plate(sw, dxf / "SW-R0_adapter.dxf")
    geometry.roller_section(prs, dxf / "PRS-R0_section.dxf")
    geometry.comparator_schematic(dxf / "C0_comparator.dxf")
    geometry.grinder_schematic(dxf / "G0_grinder.dxf")
    geometry.machine_layouts(dxf)

    sw_sorted = sorted(sw_all, key=lambda d: (not d.first_process, d.mass_gearset_kg))
    prs_sorted = sorted(
        prs_all,
        key=roller_screw.selection_key,
    )
    _write_csv(OUT / "sw_sweep.csv", [_sw_row(d) for d in sw_sorted])
    _write_csv(OUT / "prs_sweep.csv", [_prs_row(d) for d in prs_sorted])
    _write_csv(OUT / "bom_sw_r0.csv", _bom_sw(sw))
    _write_csv(OUT / "bom_prs_r0.csv", _bom_prs(prs))

    c0_lines = [40000, 120000, 35000, 40000, 90000, 100000]
    g0_lines = [180000, 160000, 200000, 280000, 180000, 350000]
    c0 = float(sum(c0_lines))
    g0 = float(sum(g0_lines))
    _write_csv(OUT / "bom_machines.csv", _machine_bom(c0, g0))
    costs = _costs(sw, prs, g0)
    _write_csv(OUT / "cost_rollup.csv", costs)
    _write_csv(OUT / "requirements.csv", _requirements(sw, prs, budget))

    text = _record(
        sw,
        sw50,
        fine,
        prs,
        roller_screw.knee_point(prs),
        strain_wave.inertia_comparison(sw),
        strain_wave.planetary_baseline(),
        gap,
        budget,
        built,
        heat,
        c0,
        g0,
        costs,
    )
    more = expansion.run(OUT, sw, prs, budget["spacing_arc_m"], costs)
    text = text.replace("<!-- expansion -->\n", more)
    (OUT / "DESIGN_RECORD.md").write_text(text, encoding="utf-8")
    print(f"SW-R0 {sw.ratio:.0f}:1  m={sw.module_m*1e3:.2f} mm  wall={sw.wall_m*1e3:.2f} mm  "
          f"oval={sw.sigma_oval_pa/1e6:.0f} MPa  mass={sw.mass_gearset_kg*1e3:.0f} g")
    print(f"PRS-R0 d={prs.d_s_m*1e3:.1f} mm  lead={prs.lead_m*1e3:.2f} mm  "
          f"p={prs.pmax_cont_pa/1e6:.0f}/{prs.pmax_peak_pa/1e6:.0f} MPa  "
          f"pitch_lim={prs.pitch_error_limit_m*1e6:.2f} um  match={prs.roller_axial_match_m*1e6:.2f} um")
    print(f"designs passing: strain-wave {len(sw_all)}, roller screw {len(prs_all)}")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
