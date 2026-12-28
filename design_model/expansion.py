"""Run the module-level studies and write them under design/expansion."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from design_model import electromech, family, geometry, metrology, module, production, robot, sensing, sensitivity, strain_wave


def _csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (float(f"{v:.6g}") if isinstance(v, float) and math.isfinite(v) else v) for k, v in r.items()})


def _table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _mm(x: float, n: int = 1) -> str:
    return f"{x * 1e3:.{n}f}"


def _drawings(dxf: Path, r: dict, lin: dict) -> None:
    g = geometry
    mm = lambda v: v * 1e3
    # Rotary output flange.
    fr = mm(r["tube_out_m"]) + 2.0
    br = mm(r["flange_bolt_r_m"])
    ents = [g._circle(0, 0, fr, "FLANGE"), g._circle(0, 0, 6.0, "BORE"), g._circle(0, 0, br, "PCD")]
    for i in range(6):
        a = math.radians(60 * i)
        ents.append(g._circle(br * math.cos(a), br * math.sin(a), 1.7, "M3_CLEAR"))
    for i in range(3):
        a = math.radians(30 + 120 * i)
        ents.append(g._circle(br * math.cos(a), br * math.sin(a), 2.0, "DOWEL_4"))
    ents.append(g._text(-fr, fr + 4, 2.0, f"SW-M0 output flange, 6x M3 and 3x 4 mm dowel on R{br:.2f}. CONCEPT"))
    (dxf / "SW-M0_output_flange.dxf").write_text(g._dxf(ents), encoding="ascii")

    # Rotary module side layout.
    rg = module.ROTARY
    ml, mr = mm(r["motor_l_m"]), mm(r["motor_r_m"])
    hr, hl = mm(r["housing_out_m"]), mm(r["housing_len_m"])
    z0 = -ml - rg["adapter"]

    def rect(x, y, w, h, layer):
        return g._poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], layer, True)

    ents = [
        rect(z0, -mr, ml, 2 * mr, "MOTOR"),
        rect(-rg["adapter"], -mr, rg["adapter"], 2 * mr, "ADAPTER"),
        rect(0, -hr, hl, 2 * hr, "HOUSING"),
        rect(hl, -fr, rg["flange"], 2 * fr, "FLANGE"),
        g._line(z0 - 5, 0, hl + rg["flange"] + 5, 0, "AXIS"),
        g._text(z0, mr + 5, 2.5, f"SW-M0 layout, length {mm(r['total_len_m']):.1f} mm, OD {mm(r['outer_d_m']):.1f} mm. CONCEPT"),
    ]
    (dxf / "SW-M0_layout.dxf").write_text(g._dxf(ents), encoding="ascii")

    c = lin["chosen"]
    lg = module.LINEAR
    cm_r, cm_l = mm(c["housing_m"]) / 2, mm(c["length_m"])
    tr, tl = mm(lin["tube_out_m"]), mm(lin["tube_len_m"])
    rr, rl = mm(lin["rod_out_m"]), mm(lin["rod_len_m"])
    start = -(cm_l + lg["coupling"] + lg["thrust_width"] + lg["end_cap"])
    ents = [
        rect(start, -cm_r, cm_l, 2 * cm_r, "MOTOR"),
        rect(start + cm_l, -tr, lg["coupling"], 2 * tr, "REDUCTION"),
        rect(-(lg["thrust_width"] + lg["end_cap"]), -tr, lg["thrust_width"] + lg["end_cap"], 2 * tr, "THRUST"),
        rect(0, -tr, tl, 2 * tr, "BODY"),
        rect(20, -rr, rl, 2 * rr, "ROD"),
        g._line(start - 5, 0, 25 + rl, 0, "AXIS"),
        g._text(start, cm_r + 5, 3.0, f"PRS-M0 layout, body OD {2*tr:.1f} mm, {c['ratio']:.0f}:1 reduction. CONCEPT"),
    ]
    (dxf / "PRS-M0_layout.dxf").write_text(g._dxf(ents), encoding="ascii")


def run(out: Path, sw, prs, spacing_arc_m: float, transmission_costs: list[dict]) -> str:
    module.self_check(sw, prs)
    electromech.self_check()
    sensing.self_check()
    metrology.self_check()
    robot.self_check()
    sensitivity.self_check()

    ex = out / "expansion"
    r = module.rotary(sw)
    lin = module.linear(prs)
    c = lin["chosen"]
    d_rot = electromech.drive(sw.t_motor_cont_nm, sw.t_motor_peak_nm, sw.n_motor_cont_rpm)
    d_lin = electromech.drive(c["torque_nm"], c["peak_nm"], c["rpm"])
    w_rot = electromech.winding(sw.t_motor_cont_nm, sw.n_motor_cont_rpm)
    w_lin = electromech.winding(c["torque_nm"], c["rpm"])

    rot_motor_loss = d_rot["shaft_cont_w"] * (1 / d_rot["motor_eta"] - 1)
    lin_motor_loss = d_lin["shaft_cont_w"] * (1 / d_lin["motor_eta"] - 1)
    rot_heat = sw.heat_cont_w + rot_motor_loss
    lin_heat = prs.heat_cont_w + c["extra_heat_w"] + lin_motor_loss
    th_rot = electromech.thermal(rot_heat, r["surface_m2"], r["mass_kg"])
    th_lin = electromech.thermal(lin_heat, lin["surface_m2"], lin["mass_kg"])

    sens = sensing.study(sw, spacing_arc_m)
    met = metrology.budgets(sw, prs, spacing_arc_m)
    arm = robot.arm(r["mass_kg"])
    knee = robot.knee()
    fam_r = family.rotary_family()
    fam_l = family.linear_family(prs)

    pre = transmission_costs[-1]
    bom_r = production.rotary_bom(sw, r, d_rot, pre["sw_inr_per_accepted_gearset"])
    bom_l = production.linear_bom(prs, lin, d_lin, pre["prs_inr_per_accepted_excluding_grinder"])
    route = production.routing(prs)
    cost = production.costs(bom_r, bom_l, transmission_costs)
    cap = production.capacity(route)

    _csv(ex / "module_rotary.csv", [{"quantity": k, "value": v} for k, v in r.items()])
    _csv(ex / "module_linear.csv", [{"quantity": k, "value": v} for k, v in lin.items() if not isinstance(v, (list, dict))])
    _csv(ex / "linear_reduction_options.csv", lin["options"])
    _csv(ex / "motor_candidates.csv",
         [{"module": "SW-M0", **m} for m in electromech.motor_candidates(sw.t_motor_cont_nm, sw.n_motor_cont_rpm)]
         + [{"module": "PRS-M0", **m} for m in electromech.motor_candidates(c["torque_nm"], c["rpm"])])
    _csv(ex / "winding_estimate.csv", [{"module": "SW-M0", **w_rot}, {"module": "PRS-M0", **w_lin}])
    _csv(ex / "drive_duty.csv", [{"module": "SW-M0", **d_rot}, {"module": "PRS-M0", **d_lin}])
    _csv(ex / "thermal_sensitivity.csv", [{"module": "SW-M0", "heat_w": rot_heat, **t} for t in th_rot]
         + [{"module": "PRS-M0", "heat_w": lin_heat, **t} for t in th_lin])
    _csv(ex / "family_rotary.csv", fam_r)
    _csv(ex / "family_linear.csv", fam_l)
    _csv(ex / "sw_r1_encoder.csv", [{"element": "R0 diaphragm", **e} for e in sens["base_rows"]]
         + [{"element": "softer element", **e} for e in sens["soft_rows"]])
    met_rows = []
    for name, (b, target, unit, scale) in met["budgets"].items():
        for row in b["rows"]:
            met_rows.append({"budget": name, "term": row["term"], "u": row["u"] * scale, "unit": unit,
                             "variance_share_pct": row["share_pct"], "basis": row["basis"]})
        met_rows.append({"budget": name, "term": "combined standard", "u": b["u"] * scale, "unit": unit,
                         "variance_share_pct": 100.0, "basis": "root sum square"})
        met_rows.append({"budget": name, "term": "expanded k=2", "u": b["u95"] * scale, "unit": unit,
                         "variance_share_pct": "", "basis": f"target {target*scale:.3f} {unit}"})
    _csv(ex / "uncertainty_budgets.csv", met_rows)
    _csv(ex / "arm_torque_map.csv", robot.arm_map(r["mass_kg"]))
    _csv(ex / "knee_linkage.csv", knee["rows"])
    _csv(ex / "knee_lever_options.csv", robot.lever_options())
    _csv(ex / "sensitivity_efficiency.csv", sensitivity.efficiency(sw, prs))
    _csv(ex / "sensitivity_tooth_share.csv", sensitivity.tooth_share(sw))
    mismatch = sensitivity.roller_mismatch(prs)
    _csv(ex / "sensitivity_roller_mismatch.csv", mismatch)
    _csv(ex / "bom_sw_m0.csv", bom_r)
    _csv(ex / "bom_prs_m0.csv", bom_l)
    _csv(ex / "routing.csv", route)
    _csv(ex / "module_cost.csv", cost)
    _csv(ex / "machine_capacity.csv", cap)
    spares = [{"p_good_roller": p, "chance_all_good": production.roller_yield(prs.n_rollers, p),
               "grind_for_90pct": production.spares_for(prs.n_rollers, p)} for p in (0.7, 0.8, 0.9, 0.95, 0.98)]
    _csv(ex / "roller_spares.csv", spares)

    reqs = [
        ("SW-M0-01", "Module housing fits the T0 swing", f"{_mm(2*r['housing_out_m'])} mm", "<= 80 mm"),
        ("SW-M0-02", "Output bearing radial load case", f"{r['radial_case_n']:.0f} N", "bearing to be selected"),
        ("SW-M0-03", "Output flange dowel shear at peak", f"{r['dowel_shear_pa']/1e6:.0f} MPa", f"<= {module.SHAFT_SHEAR_ALLOW/1e6:.0f} MPa"),
        ("PRS-M0-01", "Thrust pair static capacity", f"{lin['thrust_static_n']/1e3:.1f} kN", "bearing to be selected"),
        ("PRS-M0-02", "Output rod buckling safety at peak", f"{lin['rod_buckle_safety']:.1f}", ">= 3"),
        ("PRS-M0-03", "Motor duty with reduction", f"{c['torque_nm']:.2f} N.m at {c['rpm']:.0f} rpm", "measure on the bought motor"),
        ("DRV-01", "SW-M0 bus current", f"{d_rot['bus_cont_a']:.1f} A cont, {d_rot['bus_peak_a']:.1f} A peak", f"{electromech.BUS_V:.0f} V planning bus"),
        ("DRV-02", "PRS-M0 bus current", f"{d_lin['bus_cont_a']:.1f} A cont, {d_lin['bus_peak_a']:.1f} A peak", f"{electromech.BUS_V:.0f} V planning bus"),
        ("TH-01", "Housing temperature rise at screening load", "unmeasured", "record on R2 and L2"),
        ("SW-R1-01", "Dual-encoder torque against the bench sensor", "later revision", "bench sensor is ground truth"),
    ]
    _csv(ex / "module_requirements.csv", [{"id": i, "requirement": q, "calculated": v, "limit": l, "state": "OPEN"} for i, q, v, l in reqs])
    _drawings(out / "dxf", r, lin)

    summary = {
        "rotary": {k: v for k, v in r.items()},
        "linear": {k: v for k, v in lin.items() if k not in ("options",)},
        "drive": {"SW-M0": d_rot, "PRS-M0": d_lin},
        "heat_w": {"SW-M0": rot_heat, "PRS-M0": lin_heat},
        "arm": arm,
        "knee": {k: v for k, v in knee.items() if k != "rows"},
        "cost": cost,
    }
    (ex / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    def thermal_rows(name, rows):
        return [[name, f"{t['h_w_m2k']:.0f}", f"{t['rise_k']:.0f}", f"{t['tau_s']/60:.0f}", f"{100*t['duty_share']:.0f}%",
                 "never" if math.isinf(t["time_to_compare_s"]) else f"{t['time_to_compare_s']/60:.1f}"] for t in rows]

    met_table = []
    for name, (b, target, unit, scale) in met["budgets"].items():
        top = max(b["rows"], key=lambda row: row["u"])
        met_table.append([name, f"{b['u95']*scale:.3f} {unit}", f"{target*scale:.3f} {unit}",
                          "inside" if b["u95"] <= target else "over", top["term"]])

    fam_r_rows = [[f["cont_nm"], f"{f['ratio']:.0f}:1", f["module_mm"], f["wall_mm"], f["face_mm"], f["pitch_d_mm"], f["gearset_g"], f["motor_nm"], f["motor_housing_mm"]]
                  for f in fam_r if f["ratio"] != ""]
    fam_l_rows = [[f"{f['cont_n']/1e3:.1f}", f["screw_d_mm"], f["lead_mm"], f["rollers"], f["pmax_cont_mpa"], f["lead_limit_um"], f["roller_match_um"], f["screw_nm"]]
                  for f in fam_l if f["screw_d_mm"] != ""]
    missing = [f"{f['cont_nm']} N.m" for f in fam_r if f["ratio"] == ""] + [f"{f['cont_n']} N" for f in fam_l if f["screw_d_mm"] == ""]

    base, soft = sens["base"], sens["soft"]
    enc = {e["output_bits"]: e for e in sens["base_rows"]}
    enc_s = {e["output_bits"]: e for e in sens["soft_rows"]}
    share = sensitivity.tooth_share(sw)
    worst_share = min(share, key=lambda s: s["margin"])

    return f"""
## Complete actuator modules

SW-R0 and PRS-R0 stay the first transmissions to build. SW-M0 and PRS-M0 wrap those same transmissions in a housing, bearings, a motor, and a drive, so the loads have a path into a robot. Bearing figures are the loads a purchased bearing has to carry. No catalog part is chosen.

### SW-M0 rotary module

{_table(["Item", "Value"], [
    ["Housing outside diameter", f"{_mm(2*r['housing_out_m'])} mm"],
    ["Module outside diameter", f"{_mm(r['outer_d_m'])} mm"],
    ["Module length", f"{_mm(r['total_len_m'])} mm"],
    ["Output tube", f"{_mm(2*r['tube_out_m'], 2)} mm OD, {module.ROTARY['output_tube_wall']:.1f} mm wall"],
    ["Output bearing envelope", f"{_mm(2*r['tube_out_m'], 2)} x {_mm(2*r['bearing_out_m'], 2)} x {module.ROTARY['bearing_width']:.0f} mm"],
    ["Bearing load case", f"{r['radial_case_n']:.0f} N radial, {r['bearing_moment_nm']:.1f} N·m moment"],
    ["Input shaft shear at peak", f"{r['shaft_shear_pa']/1e6:.0f} MPa"],
    ["Output tube shear at peak", f"{r['tube_shear_pa']/1e6:.0f} MPa"],
    ["Flange clamp friction", f"{r['clamp_nm']:.0f} N·m from six M3"],
    ["Flange dowel shear at peak", f"{r['dowel_shear_pa']/1e6:.0f} MPa on three 4 mm dowels"],
    ["Planning mass", f"{r['mass_kg']:.2f} kg, motor {r['motor_mass_kg']:.2f} kg"],
])}

The six M3 screws hold {r['clamp_nm']:.0f} N·m by friction against the {strain_wave.T_PEAK_NM:.0f} N·m peak. Three dowels are sized to carry the whole peak torque on their own.

### PRS-M0 linear module

{_table(["Item", "Value"], [
    ["Body tube", f"{_mm(2*lin['tube_out_m'])} mm OD, {_mm(lin['tube_len_m'], 0)} mm long"],
    ["Output rod", f"{_mm(2*lin['rod_out_m'])} mm OD tube, {_mm(lin['rod_len_m'], 0)} mm long"],
    ["Rod stress and buckling at peak", f"{lin['rod_stress_pa']/1e6:.0f} MPa, safety {lin['rod_buckle_safety']:.0f}"],
    ["Screw journal shear at peak", f"{lin['journal_shear_pa']/1e6:.0f} MPa"],
    ["Anti-rotation key force at peak", f"{lin['key_force_n']:.0f} N"],
    ["Thrust pair static capacity", f"{lin['thrust_static_n']/1e3:.1f} kN"],
    ["Thrust pair dynamic capacity", f"{lin['thrust_dynamic_n']/1e3:.1f} kN for {lin['thrust_hours']:.0f} h at the continuous point"],
    ["Axial stiffness", f"{lin['k_total_n_per_m']/1e6:.0f} N/µm, {lin['deflection_cont_m']*1e6:.0f} µm at 5 kN"],
    ["Planning mass", f"{lin['mass_kg']:.2f} kg, motor {lin['motor_mass_kg']:.2f} kg"],
])}

A motor coupled straight to the screw is the largest part of the actuator. A reduction stage trades motor torque for motor speed.

{_table(["Reduction", "Motor N·m", "Peak N·m", "Motor rpm", "Housing mm", "Extra heat W"],
        [[f"{o['ratio']:.0f}:1", f"{o['torque_nm']:.2f}", f"{o['peak_nm']:.2f}", f"{o['rpm']:.0f}", _mm(o['housing_m']), f"{o['extra_heat_w']:.0f}"] for o in lin['options']])}

PRS-M0 uses the {c['ratio']:.0f}:1 stage at an assumed efficiency of {module.REDUCTION_ETA:.2f}.

## Motors and drives

Candidate motor types at the continuous duty. Shear and efficiency are assumptions for small machines.

{_table(["Module", "Type", "Shear kPa", "Rotor mm", "Housing mm", "Loss W"],
        [[n, m['type'], f"{m['shear_kpa']:.0f}", f"{m['rotor_mm']:.1f}", f"{m['housing_mm']:.1f}", f"{m['loss_w']:.0f}"]
         for n, t, s in (("SW-M0", sw.t_motor_cont_nm, sw.n_motor_cont_rpm), ("PRS-M0", c['torque_nm'], c['rpm']))
         for m in electromech.motor_candidates(t, s)])}

A first-cut ferrite winding on a {electromech.BUS_V:.0f} V bus, {w_rot['slots']} slots and {w_rot['poles']} poles:

{_table(["Module", "Turns per coil", "Wire mm", "Phase A rms", "Phase ohm", "Copper loss W"],
        [[n, w['turns_coil'], f"{w['wire_d_m']*1e3:.2f}", f"{w['i_phase_rms_a']:.1f}", f"{w['r_phase_ohm']:.3f}", f"{w['copper_loss_w']:.1f}"]
         for n, w in (("SW-M0", w_rot), ("PRS-M0", w_lin))])}

Drive duty on the same bus, with motor efficiency {d_rot['motor_eta']:.2f} and drive efficiency {electromech.DRIVE_ETA:.2f}:

{_table(["Module", "Input W cont", "Input W peak", "Bus A cont", "Bus A peak", "Drive loss W", "Bus capacitance µF"],
        [[n, f"{d['input_cont_w']:.0f}", f"{d['input_peak_w']:.0f}", f"{d['bus_cont_a']:.1f}", f"{d['bus_peak_a']:.1f}", f"{d['drive_loss_w']:.0f}", f"{d['c_bus_f']*1e6:.0f}"]
         for n, d in (("SW-M0", d_rot), ("PRS-M0", d_lin))])}

## Thermal sensitivity

One thermal node per module, cooled only by air from its own surface. SW-M0 sheds {rot_heat:.0f} W and PRS-M0 sheds {lin_heat:.0f} W at the continuous point, transmission and motor loss together. The {electromech.COMPARE_RISE_K:.0f} K rise below only compares cases. It is not a D0 trip temperature, and both D0 thresholds stay unset.

{_table(["Module", "h W/m²K", "Steady rise K", "Time constant min", "Duty share for 50 K", "Minutes to 50 K"],
        thermal_rows("SW-M0", th_rot) + thermal_rows("PRS-M0", th_lin))}

At 10 W/m²K, holding 50 K at full continuous load would take {electromech.fins_for(rot_heat, r['surface_m2'])*1e4:.0f} cm² more surface on SW-M0 and {electromech.fins_for(lin_heat, lin['surface_m2'])*1e4:.0f} cm² more on PRS-M0. The bench run decides whether the screening load can be continuous.

## Sensitivity to the assumptions

- Strain-wave tooth stress reaches {worst_share['tooth_mpa']} MPa if only {worst_share['zone_fraction']*100:.0f}% of the teeth mesh and one zone carries {worst_share['heavy_zone_share']*100:.0f}% of the torque. Margin {worst_share['margin']}.
- With roller offsets spread across the full match limit, the worst roller carries {mismatch[3]['worst_over_mean']:.2f} times the mean and sees {mismatch[3]['pmax_mpa']} MPa.
- Efficiency from 0.60 to 0.90 is tabulated in `design/expansion/sensitivity_efficiency.csv`.

## Later size families

Candidates from the same models, on a wider grid than the R0 sweep. They wait until R0 is measured. The rotary candidates keep the motor at or below 3600 rpm and the face at least as wide, relative to the pitch diameter, as SW-R0. The strain-wave model checks bending and shear only, so the larger rotary sizes still need a tooth-contact check. The 5 kN row is PRS-R0.

{_table(["Cont N·m", "Ratio", "Module", "Wall", "Face", "Pitch Ø", "Gearset g", "Motor N·m", "Motor housing mm"], fam_r_rows)}

{_table(["Cont kN", "Screw Ø", "Lead", "Rollers", "MPa", "Lead limit µm", "Match µm", "Screw N·m"], fam_l_rows)}
{('Outside the model range: ' + ', '.join(missing) + '.') if missing else ''}

## SW-R1 torque sensing

A later revision. The bench torque sensor remains the ground truth.

{_table(["Element", "Wall mm", "Length mm", "Stiffness N·m/rad", "Peak shear MPa", "18-bit N·m/count", "20-bit N·m/count", "Resonance Hz"], [
    ["R0 diaphragm", _mm(base['wall_m'], 2), _mm(base['length_m'], 0), f"{base['k']:.0f}", f"{base['tau_peak_pa']/1e6:.0f}", f"{enc[18]['torque_per_count_nm']:.2f}", f"{enc[20]['torque_per_count_nm']:.2f}", f"{sens['f_base_hz']:.0f}"],
    ["Softer element", _mm(soft['wall_m'], 2), _mm(soft['length_m'], 0), f"{soft['k']:.0f}", f"{soft['tau_peak_pa']/1e6:.0f}", f"{enc_s[18]['torque_per_count_nm']:.2f}", f"{enc_s[20]['torque_per_count_nm']:.2f}", f"{sens['f_soft_hz']:.0f}"],
])}

A transmission error equal to the spacing gate reads as {sens['false_torque_base_nm']:.1f} N·m on the R0 diaphragm and {sens['false_torque_soft_nm']:.1f} N·m on the softer element. SW-R1 therefore needs a measured transmission-error map before its torque estimate means anything. Resonance uses an assumed {sens['link_inertia']} kg·m² link.

## Measurement uncertainty budgets

Planning allocations, combined by root sum square and expanded by 2.

{_table(["Budget", "Expanded", "Target", "Result", "Largest term"], met_table)}

The rotary torque arm is calibrated with {met['weight_kg']:.2f} kg on a {_mm(met['arm_m'], 0)} mm arm for 15 N·m.

## Robot integration

A two-joint arm with {robot.ARM['upper_m']*1e3:.0f} mm links and a {robot.ARM['payload_kg']:.1f} kg payload needs {arm['shoulder_nm']:.1f} N·m at the shoulder and {arm['elbow_nm']:.1f} N·m at the elbow when held horizontal. The shoulder reaches the 15 N·m screening torque at a payload of {arm['max_payload_kg']:.2f} kg.

A knee linkage with a {robot.KNEE['lever_m']*1e3:.0f} mm lever over {robot.KNEE['range_deg']:.0f}° needs {_mm(knee['stroke_m'], 0)} mm of stroke. At {robot.KNEE['joint_nm']:.0f} N·m continuous and {robot.KNEE['joint_peak_nm']:.0f} N·m peak at the joint, the worst actuator force is {knee['worst_force_n']:.0f} N continuous and {knee['worst_peak_n']:.0f} N peak.

## Module production

{_table(["Volume", "SW-M0 ₹ per accepted module", "PRS-M0 ₹ per accepted module"], [[x['volume'], f"{x['sw_m0_per_accepted_inr']:,}", f"{x['prs_m0_per_accepted_inr']:,}"] for x in cost])}

These include the motor, drive, encoder, bearings, assembly, and test as planning allowances. The busiest station is {cap[0]['machine']} at {cap[0]['hours_per_pair']:.1f} h for one of each module, about {cap[0]['pairs_per_week']:.1f} pairs a week on one 40 h shift. If 90% of ground rollers are good, grinding {production.spares_for(prs.n_rollers, 0.9)} gives a 90% chance of a full set of {prs.n_rollers}.
"""
