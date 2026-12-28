"""Write the module-level papers from design/expansion."""

import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EX = ROOT / "design" / "expansion"
DATE = "28 December 2026"


def rows(name):
    with (EX / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def table(head, body):
    out = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in body]
    return "\n".join(out)


def f(v, n=1, s=1.0):
    return f"{float(v) * s:.{n}f}"


def head(title, status):
    return f"# {title}\n\nPunya Jain  \nDesign record date: {DATE}  \nStatus: {status}\n\n"


def main():
    s = json.loads((EX / "summary.json").read_text(encoding="utf-8"))
    r, l = s["rotary"], s["linear"]
    c = l["chosen"]
    dr, dl = s["drive"]["SW-M0"], s["drive"]["PRS-M0"]

    red = rows("linear_reduction_options.csv")
    p = head("SW-M0 and PRS-M0 actuator modules", "calculated module design. No module has been built or measured.")
    p += f"""## Abstract

SW-M0 and PRS-M0 carry the SW-R0 strain-wave gear and the PRS-R0 planetary roller screw into complete actuator modules. Each module adds a housing, bearings, shafts, a motor, and a drive. The transmissions themselves are unchanged and remain the first articles to build. SW-M0 is {f(r['outer_d_m'], 1, 1e3)} mm across and {f(r['total_len_m'], 1, 1e3)} mm long. PRS-M0 has a {f(l['tube_out_m'], 1, 2e3)} mm body and uses a {c['ratio']:.0f}:1 reduction between the motor and the screw.

## Rotary module

The circular spline sits in an aluminum housing. The output tube sleeves over the flexspline neck and runs in an output bearing. An adapter joins the housing to the motor.

{table(["Item", "Value"], [
    ["Housing outside diameter", f(r['housing_out_m'], 1, 2e3) + " mm"],
    ["Output tube", f(r['tube_out_m'], 2, 2e3) + " mm outside, " + f(r['tube_in_m'], 2, 2e3) + " mm bore"],
    ["Output bearing envelope", f(r['tube_out_m'], 1, 2e3) + " x " + f(r['bearing_out_m'], 1, 2e3) + " x 10 mm"],
    ["Bearing load case", f"{r['radial_case_n']:.0f} N radial, {r['bearing_moment_nm']:.1f} N·m moment"],
    ["Input shaft shear at 40 N·m", f(r['shaft_shear_pa'], 0, 1e-6) + " MPa"],
    ["Output tube shear at 40 N·m", f(r['tube_shear_pa'], 0, 1e-6) + " MPa"],
    ["Flange friction capacity, six M3", f"{r['clamp_nm']:.0f} N·m"],
    ["Dowel shear, three 4 mm dowels", f(r['dowel_shear_pa'], 0, 1e-6) + " MPa"],
    ["Planning mass", f"{r['mass_kg']:.2f} kg"],
])}

The clamp friction of the flange screws is below the 40 N·m peak, so the dowels are sized to carry the full peak torque.

## Linear module

The screw is held by a thrust bearing pair. The nut drives a hollow output rod, and a key keeps the nut from turning.

{table(["Item", "Value"], [
    ["Body tube", f(l['tube_out_m'], 1, 2e3) + " mm outside, " + f(l['tube_len_m'], 0, 1e3) + " mm long"],
    ["Output rod", f(l['rod_out_m'], 1, 2e3) + " mm outside, " + f(l['rod_len_m'], 0, 1e3) + " mm long"],
    ["Rod stress at 15 kN", f(l['rod_stress_pa'], 0, 1e-6) + " MPa"],
    ["Rod buckling safety", f"{l['rod_buckle_safety']:.0f}"],
    ["Journal shear at peak", f(l['journal_shear_pa'], 0, 1e-6) + " MPa"],
    ["Anti-rotation key force", f"{l['key_force_n']:.0f} N"],
    ["Thrust pair static capacity", f(l['thrust_static_n'], 1, 1e-3) + " kN"],
    ["Thrust pair dynamic capacity", f(l['thrust_dynamic_n'], 1, 1e-3) + " kN for 1000 h"],
    ["Axial stiffness", f(l['k_total_n_per_m'], 0, 1e-6) + " N/µm"],
    ["Planning mass", f"{l['mass_kg']:.2f} kg"],
])}

## Reduction choice

{table(["Reduction", "Motor N·m", "Peak N·m", "rpm", "Housing mm"], [[f(o['ratio'], 0) + ":1", f(o['torque_nm'], 2), f(o['peak_nm'], 2), f(o['rpm'], 0), f(o['housing_m'], 1, 1e3)] for o in red])}

The 3:1 stage shrinks the planning motor housing from {f(red[0]['housing_m'], 0, 1e3)} mm to {f(c['housing_m'], 0, 1e3)} mm and adds about {c['extra_heat_w']:.0f} W of loss at an assumed stage efficiency of 0.95.

## Files

`CAD/FreeCAD/37_SW_M0_module.FCStd`, `38_SW_M0_parts.FCStd`, and `39_PRS_M0_module.FCStd`. The calculations are in `design_model/module.py`.
"""
    (HERE / "actuator_modules.md").write_text(p, encoding="utf-8")

    mot = rows("motor_candidates.csv")
    win = rows("winding_estimate.csv")
    th = rows("thermal_sensitivity.csv")
    p = head("Motors, drives, and heat in the actuator modules", "calculated study with assumed coefficients. No motor has been measured.")
    p += f"""## Abstract

Four motor types are compared at the continuous duty of each module. A first-cut ferrite winding and the drive current on a 48 V bus follow. A one-node thermal model shows that neither module can shed its continuous loss from its own surface in still air. The D0 trip temperatures remain unset until the dyno measures them.

## Motor candidates

{table(["Module", "Type", "Shear kPa", "Rotor mm", "Housing mm", "Loss W"], [[m['module'], m['type'], f(m['shear_kpa'], 0), f(m['rotor_mm']), f(m['housing_mm']), f(m['loss_w'], 0)] for m in mot])}

## Ferrite winding

Twelve slots and eight poles, with an assumed 0.35 T air-gap flux density and 6 A/mm² in the copper.

{table(["Module", "Turns per coil", "Wire mm", "Phase A", "Phase ohm", "Copper W"], [[w['module'], w['turns_coil'], f(w['wire_d_m'], 2, 1e3), f(w['i_phase_rms_a']), f(w['r_phase_ohm'], 3), f(w['copper_loss_w'])] for w in win])}

## Drive duty

{table(["Module", "Input W", "Peak W", "Bus A", "Peak A", "Drive loss W"], [[n, f(d['input_cont_w'], 0), f(d['input_peak_w'], 0), f(d['bus_cont_a']), f(d['bus_peak_a']), f(d['drive_loss_w'], 0)] for n, d in (("SW-M0", dr), ("PRS-M0", dl))])}

## Thermal sensitivity

SW-M0 loses {s['heat_w']['SW-M0']:.0f} W and PRS-M0 loses {s['heat_w']['PRS-M0']:.0f} W at the continuous point. The 50 K rise is only a point of comparison.

{table(["Module", "h W/m²K", "Rise K", "Time constant min", "Duty share"], [[t['module'], f(t['h_w_m2k'], 0), f(t['rise_k'], 0), f(t['tau_s'], 0, 1 / 60), f(t['duty_share'], 0, 100) + "%"] for t in th])}

Conduction into the robot structure, fins, or forced air will lower these rises. The bench run has to measure the real rise before any continuous rating is claimed.

## Files

`design_model/electromech.py`, `CAD/FreeCAD/41_SW_ferrite_motor.FCStd`, `42_PRS_ferrite_motor.FCStd`, and `43_Drive_enclosure.FCStd`.
"""
    (HERE / "motors_drives_and_heat.md").write_text(p, encoding="utf-8")

    enc = rows("sw_r1_encoder.csv")
    ub = rows("uncertainty_budgets.csv")
    budgets = {}
    for u in ub:
        b = budgets.setdefault(u["budget"], {"terms": []})
        if u["term"] == "expanded k=2":
            b["u95"], b["unit"], b["target"] = u["u"], u["unit"], u["basis"].removeprefix("target ")
        elif u["term"] != "combined standard":
            b["terms"].append(u)
    ctrl = list(csv.DictReader((ROOT / "control" / "results" / "joint_summary.csv").open(encoding="utf-8")))
    p = head("Sensing, measurement uncertainty, and joint control", "calculated study and offline simulation. No measurement has been taken.")
    p += f"""## Abstract

SW-R1 would estimate output torque from two encoders. This note sizes that estimate, allocates measurement uncertainty for the comparator, the wire EDM, the thread grinder, and both benches, and simulates a joint controller offline. The bench torque sensor remains the ground truth.

## Dual-encoder resolution

{table(["Element", "Output bits", "N·m per count", "Counts at 15 N·m"], [[e['element'], e['output_bits'], f(e['torque_per_count_nm'], 2), f(e['counts_at_cont'], 0)] for e in enc if e['output_bits'] in ('16', '18', '20', '22')])}

The R0 diaphragm is 0.50 mm thick and 40 mm long. The softer element is 0.30 mm thick and 60 mm long. A transmission error as large as the 7.64 µm spacing gate appears as 13.9 N·m on the R0 diaphragm, so SW-R1 needs a measured transmission-error map.

## Uncertainty budgets

{table(["Budget", "Expanded k=2", "Target", "Largest term"], [[k, f(v['u95'], 3) + " " + v['unit'], v['target'], max(v['terms'], key=lambda t: float(t['u']))['term']] for k, v in budgets.items()])}

## Bench analysis

`python -m bench.analyze` reads ten measurement files in `bench/data/`. It reports comparator repeatability, wall thickness, tooth spacing, lead mismatch, the best matched roller set, hardness, efficiency, temperature rise, lost motion, and torque-sensor calibration. An empty file stays OPEN.

## Offline joint control

{table(["Case", "Overshoot %", "Final error mrad", "Settle s", "Peak spring N·m"], [[x['case'], f(x['overshoot_pct']), f(x['final_error_mrad'], 2), f(x['settle_s'], 3), f(x['peak_spring_nm'])] for x in ctrl])}

The stiffer gains push the spring torque above the 40 N·m command limit because the rotor inertia rings against the transmission stiffness. A run gated by the current D0 report commands zero torque. `python -m control.joint` reruns the simulation.
"""
    (HERE / "sensing_metrology_and_control.md").write_text(p, encoding="utf-8")

    fr, fl = rows("family_rotary.csv"), rows("family_linear.csv")
    lev = rows("knee_lever_options.csv")
    a, k = s["arm"], s["knee"]
    p = head("Actuator size families and robot integration", "calculated candidates. They wait on measurements of SW-R0 and PRS-R0.")
    p += f"""## Abstract

The SW-R0 and PRS-R0 sizing models are rerun across a range of loads. The resulting candidates share every assumption of the first articles. Two integration cases, a two-joint arm and a knee linkage, show how the modules would be used.

## Rotary candidates

{table(["N·m", "Ratio", "Module", "Wall", "Face", "Pitch Ø", "Mass g", "Motor N·m"], [[x['cont_nm'], f(x['ratio'], 0) + ":1", x['module_mm'], x['wall_mm'], x['face_mm'], x['pitch_d_mm'], x['gearset_g'], x['motor_nm']] for x in fr])}

The model checks ovalization, tooth bending, and shear. Tooth contact is not checked, so the larger candidates need that check before they are built.

## Linear candidates

{table(["kN", "Screw Ø", "Lead", "Rollers", "MPa", "Lead limit µm", "Match µm"], [[f(x['cont_n'], 1, 1e-3), x['screw_d_mm'], x['lead_mm'], x['rollers'], x['pmax_cont_mpa'], x['lead_limit_um'], x['roller_match_um']] for x in fl])}

## Two-joint arm

With 300 mm links and a 1 kg payload held horizontally, the shoulder carries {a['shoulder_nm']:.1f} N·m and the elbow {a['elbow_nm']:.1f} N·m. The shoulder reaches 15 N·m at {a['max_payload_kg']:.2f} kg of payload.

## Knee linkage

A 40 mm lever over 90 degrees needs {f(k['stroke_m'], 0, 1e3)} mm of stroke. The joint load is 60 N·m continuous and 160 N·m peak.

{table(["Lever mm", "Stroke mm", "Force N", "Peak N", "Speed mm/s"], [[x['lever_mm'], x['stroke_mm'], x['worst_force_n'], x['worst_peak_n'], x['speed_mm_s_at_2rad_s']] for x in lev])}

## Files

`design_model/family.py`, `design_model/robot.py`, and `CAD/FreeCAD/44_Two_joint_arm.FCStd` through `47_PRS_family.FCStd`.
"""
    (HERE / "families_and_robot_integration.md").write_text(p, encoding="utf-8")

    cost = rows("module_cost.csv")
    cap = rows("machine_capacity.csv")
    sp = rows("roller_spares.csv")
    p = head("Production and cost of the actuator modules", "planning allowances. No quotes have been obtained.")
    p += f"""## Abstract

The earlier cost figures covered only the transmission parts. This note adds the housing, bearings, motor, drive, encoder, assembly, and test, and lays out the route each module takes through the machines.

## Cost per accepted module

{table(["Volume", "SW-M0 INR", "PRS-M0 INR", "Module yield"], [[x['volume'], f"{int(x['sw_m0_per_accepted_inr']):,}", f"{int(x['prs_m0_per_accepted_inr']):,}", x['module_yield_assumed']] for x in cost])}

Grinder amortization is excluded. Purchased parts are allowances for a class of part.

## Machine load

{table(["Station", "Hours per pair", "Pairs per 40 h week"], [[x['machine'], x['hours_per_pair'], x['pairs_per_week']] for x in cap])}

## Roller spares

{table(["Share of good rollers", "Chance all 12 are good", "Rollers to grind for 90%"], [[x['p_good_roller'], f(x['chance_all_good'], 2), x['grind_for_90pct']] for x in sp])}

## Files

`design/expansion/bom_sw_m0.csv`, `bom_prs_m0.csv`, `routing.csv`, and `module_cost.csv`.
"""
    (HERE / "module_production_and_cost.md").write_text(p, encoding="utf-8")
    print("wrote module papers")


if __name__ == "__main__":
    main()
