"""Full-module BOM, routing, and cost per accepted module.

Money figures are planning allowances. Purchased motors, drives, encoders,
and bearings are allowances for a class of part, not a selected part number.
"""

from __future__ import annotations

import math

from design_model.roller_screw import RollerScrewDesign
from design_model.strain_wave import StrainWaveDesign

TURN_INR_H = 800.0
EDM_INR_H = 1800.0
GRIND_INR_H = 2000.0
ASSEMBLY_INR_H = 600.0
TEST_INR_H = 700.0
ALU_INR_KG = 450.0
STEEL_INR_KG = 250.0

# Purchased-part allowances at 10 units, and the factor at 100 and 1000.
BUY_SCALE = {10: 1.0, 100: 0.8, 1000: 0.6}


def _row(pn, name, qty, mob, spec, process, inspect, inr):
    return {
        "part_number": pn,
        "name": name,
        "qty": qty,
        "make_or_buy": mob,
        "spec": spec,
        "process": process,
        "inspection": inspect,
        "planning_inr_each": round(inr),
        "status": "planning allowance, not a quote",
    }


def rotary_bom(sw: StrainWaveDesign, r: dict, d: dict, gearset_inr: float) -> list[dict]:
    return [
        _row("SW-M0-001", "SW-R0 gearset", 1, "make", f"{sw.ratio:.0f}:1, module {sw.module_m*1e3:.2f} mm", "SW-R0 route", "SW-R0 traveler", gearset_inr),
        _row("SW-M0-002", "Module housing", 1, "make", f"6082, OD {2e3*r['housing_out_m']:.1f} mm", "T0 turn, drill", "bearing bore, spline pilot", 0.4 * ALU_INR_KG + 1.5 * TURN_INR_H),
        _row("SW-M0-003", "Motor adapter", 1, "make", f"6082, OD {1e3*r['outer_d_m']:.1f} mm", "T0 turn, drill", "pilot concentricity", 0.2 * ALU_INR_KG + 1.0 * TURN_INR_H),
        _row("SW-M0-004", "Output tube", 1, "make", f"4140, OD {2e3*r['tube_out_m']:.1f} mm", "T0 turn", "bearing seat", 0.2 * STEEL_INR_KG + 1.0 * TURN_INR_H),
        _row("SW-M0-005", "Output flange", 1, "make", "4140, six M3 and three dowels", "T0 turn, drill on index plate", "bolt circle", 0.2 * STEEL_INR_KG + 1.0 * TURN_INR_H),
        _row("SW-M0-006", "Input shaft", 1, "make", "4140, 8 mm", "T0 turn", "runout", 0.1 * STEEL_INR_KG + 0.5 * TURN_INR_H),
        _row("SW-M0-007", "Output bearing", 1, "buy", f"bore {2e3*r['tube_out_m']:.1f} mm, OD {2e3*r['bearing_out_m']:.1f} mm, radial {r['radial_case_n']:.0f} N", "purchase", "radial play", 4000),
        _row("SW-M0-008", "Input bearing", 1, "buy", "8 mm bore", "purchase", "fit", 300),
        _row("SW-M0-009", "Motor", 1, "buy", f"{sw.t_motor_cont_nm:.2f} N.m cont, {sw.t_motor_peak_nm:.2f} N.m peak, {sw.n_motor_cont_rpm:.0f} rpm", "purchase", "MOTOR traveler", 9000),
        _row("SW-M0-010", "Motor drive", 1, "buy", f"{d['bus_v']:.0f} V, {d['bus_peak_a']:.1f} A peak", "purchase", "current limit", 7000),
        _row("SW-M0-011", "Motor encoder", 1, "buy", "14 bit", "purchase", "counts per turn", 1500),
        _row("SW-M0-012", "D0 thermal board", 1, "make", "42 mm, one layer", "P0", "D0 traveler", 800),
        _row("SW-M0-013", "Fasteners and dowels", 1, "buy", "M3, M4, 4 mm dowels", "purchase", "torque", 400),
    ]


def linear_bom(prs: RollerScrewDesign, lin: dict, d: dict, screw_inr: float) -> list[dict]:
    c = lin["chosen"]
    return [
        _row("PRS-M0-001", "PRS-R0 screw set", 1, "make", f"{prs.d_s_m*1e3:.0f} mm, lead {prs.lead_m*1e3:.0f} mm", "PRS-R0 route", "PRS-R0 traveler", screw_inr),
        _row("PRS-M0-002", "Body tube", 1, "make", f"6082, OD {2e3*lin['tube_out_m']:.1f} mm, length {1e3*lin['tube_len_m']:.0f} mm", "T0 turn", "bore straightness", 0.6 * ALU_INR_KG + 1.5 * TURN_INR_H),
        _row("PRS-M0-003", "Output rod", 1, "make", f"4140 tube, OD {2e3*lin['rod_out_m']:.1f} mm", "T0 turn", "straightness", 0.6 * STEEL_INR_KG + 1.0 * TURN_INR_H),
        _row("PRS-M0-004", "Bearing housing", 1, "make", "6082", "T0 turn", "bearing seat", 0.3 * ALU_INR_KG + 1.0 * TURN_INR_H),
        _row("PRS-M0-005", "End cap and rod guide", 1, "make", "6082 with bushing", "T0 turn", "guide clearance", 0.2 * ALU_INR_KG + 0.75 * TURN_INR_H),
        _row("PRS-M0-006", "Anti-rotation key", 1, "make", f"4140, {lin['key_force_n']:.0f} N at peak", "E0 wire EDM", "fit in slot", 0.5 * EDM_INR_H),
        _row("PRS-M0-007", "Thrust bearing pair", 1, "buy", f"static {lin['thrust_static_n']/1e3:.1f} kN, dynamic {lin['thrust_dynamic_n']/1e3:.1f} kN for {lin['thrust_hours']:.0f} h", "purchase", "preload", 6000),
        _row("PRS-M0-008", "Reduction stage", 1, "buy", f"{c['ratio']:.0f}:1, output {lin['screw_torque_peak_nm']:.1f} N.m peak", "purchase", "backlash", 5000),
        _row("PRS-M0-009", "Motor", 1, "buy", f"{c['torque_nm']:.2f} N.m cont, {c['peak_nm']:.2f} N.m peak, {c['rpm']:.0f} rpm", "purchase", "MOTOR traveler", 14000),
        _row("PRS-M0-010", "Motor drive", 1, "buy", f"{d['bus_v']:.0f} V, {d['bus_peak_a']:.1f} A peak", "purchase", "current limit", 10000),
        _row("PRS-M0-011", "Motor encoder", 1, "buy", "14 bit", "purchase", "counts per turn", 1500),
        _row("PRS-M0-012", "Rod eye and rear clevis", 2, "make", "4140", "T0 turn, E0", "pin bore", 0.2 * STEEL_INR_KG + 0.75 * TURN_INR_H),
        _row("PRS-M0-013", "D0 thermal board", 1, "make", "42 mm, one layer", "P0", "D0 traveler", 800),
        _row("PRS-M0-014", "Fasteners and seals", 1, "buy", "steel, wiper", "purchase", "torque", 600),
    ]


def routing(prs: RollerScrewDesign) -> list[dict]:
    steps = [
        ("SW-M0", 10, "Receiving", "Check maraging bar hardness and certificate", "Hardness tester", 0.3),
        ("SW-M0", 20, "T0", "Turn flexspline and circular spline blanks", "T0", 2.0),
        ("SW-M0", 30, "Inspect", "Map the flexspline wall", "Wall fixture", 0.5),
        ("SW-M0", 40, "E0", "Wire-EDM teeth and cam ellipse", "E0", 6.0),
        ("SW-M0", 50, "H0", "Age flexspline and circular spline together", "H0", 3.5),
        ("SW-M0", 60, "Inspect", "Remeasure wall and tooth spacing", "C0 index plate", 1.0),
        ("SW-M0", 70, "T0", "Turn housing, adapter, output tube, flange, shaft", "T0", 5.0),
        ("SW-M0", 80, "P0", "Build and check the D0 board", "P0", 1.5),
        ("SW-M0", 90, "Assembly", "Assemble gearset, bearings, motor, and board", "Bench", 2.0),
        ("SW-M0", 100, "R2", "Run-in, torque, heat, and lost motion", "R2", 2.0),
        ("PRS-M0", 10, "Receiving", "Check 52100 bar", "Hardness tester", 0.3),
        ("PRS-M0", 20, "T0", "Turn screw, nut, and roller blanks", "T0", 3.0),
        ("PRS-M0", 30, "H0", "Austenitize", "H0", 1.0),
        ("PRS-M0", 40, "Q0", "Oil quench", "Q0", 0.2),
        ("PRS-M0", 50, "H0", "Temper immediately", "H0", 2.5),
        ("PRS-M0", 60, "G0", "Grind screw and nut threads", "G0", 3.0),
        ("PRS-M0", 70, "G0", f"Grind {prs.n_rollers} rollers plus spares", "G0", 0.4 * (prs.n_rollers + 4)),
        ("PRS-M0", 80, "C0", "Measure lead and sort rollers into a matched set", "C0", 1.5),
        ("PRS-M0", 90, "E0", "Wire-EDM timing gears and anti-rotation key", "E0", 2.5),
        ("PRS-M0", 100, "T0", "Turn body tube, rod, housings, and eyes", "T0", 5.0),
        ("PRS-M0", 110, "Assembly", "Phase the nut, preload the thrust pair, fit motor", "Bench", 3.0),
        ("PRS-M0", 120, "L2", "Run-in, force, heat, and lost motion", "L2", 2.0),
    ]
    return [{"module": m, "op": op, "station": st, "operation": what, "machine": mach, "planning_h": round(h, 2)}
            for m, op, st, what, mach, h in steps]


def costs(rot_bom: list[dict], lin_bom: list[dict], transmission: list[dict]) -> list[dict]:
    rows = []
    for t in transmission[:3]:
        v = t["volume"]
        scale = BUY_SCALE[v]
        labor_scale = {10: 1.0, 100: 0.7, 1000: 0.5}[v]
        module_yield = {10: 0.90, 100: 0.95, 1000: 0.98}[v]

        def total(bom, trans, assy_h, test_h):
            parts = 0.0
            for p in bom[1:]:
                f = scale if p["make_or_buy"] == "buy" else labor_scale
                parts += p["qty"] * p["planning_inr_each"] * f
            labor = (assy_h * ASSEMBLY_INR_H + test_h * TEST_INR_H) * labor_scale
            return trans, parts, labor, (trans + parts + labor) / module_yield

        rt, rp, rl, rtot = total(rot_bom, t["sw_inr_per_accepted_gearset"], 2.0, 2.0)
        lt, lp, ll, ltot = total(lin_bom, t["prs_inr_per_accepted_excluding_grinder"], 3.0, 2.0)
        rows.append({
            "volume": v,
            "sw_m0_transmission_inr": round(rt),
            "sw_m0_other_parts_inr": round(rp),
            "sw_m0_assembly_test_inr": round(rl),
            "sw_m0_per_accepted_inr": round(rtot),
            "prs_m0_transmission_inr": round(lt),
            "prs_m0_other_parts_inr": round(lp),
            "prs_m0_assembly_test_inr": round(ll),
            "prs_m0_per_accepted_inr": round(ltot),
            "module_yield_assumed": module_yield,
            "note": "planning allowances, not quotes; grinder amortization excluded",
        })
    return rows


def capacity(route: list[dict], hours_per_week: float = 40.0) -> list[dict]:
    load: dict[str, float] = {}
    for r in route:
        load[r["machine"]] = load.get(r["machine"], 0.0) + r["planning_h"]
    return [{"machine": m, "hours_per_pair": round(h, 2), "pairs_per_week": round(hours_per_week / h, 1)}
            for m, h in sorted(load.items(), key=lambda kv: -kv[1])]


def roller_yield(n: int, p_good: float) -> float:
    """Chance that n ground rollers are all inside the match band."""
    return p_good**n


def spares_for(n: int, p_good: float, confidence: float = 0.9) -> int:
    """Rollers to grind so that at least n are good with the given confidence."""
    for total in range(n, 10 * n):
        p = sum(math.comb(total, k) * p_good**k * (1 - p_good) ** (total - k) for k in range(n, total + 1))
        if p >= confidence:
            return total
    return 10 * n
