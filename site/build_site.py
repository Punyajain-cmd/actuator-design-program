"""Build the interactive overview page from the design outputs.

    python site/build_site.py
"""

import csv
import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EX = ROOT / "design" / "expansion"

PAPERS = [
    ("SW-R0_strain_wave_coupon", "SW-R0 strain-wave coupon"),
    ("PRS-R0_planetary_roller_screw", "PRS-R0 planetary roller screw"),
    ("machines_from_part_tolerance", "Machines from part tolerance"),
    ("D0_thermal_derate_board", "D0 thermal-derate board"),
    ("motor_duty_and_envelope", "Motor duty and envelope"),
    ("actuator_modules", "SW-M0 and PRS-M0 actuator modules"),
    ("motors_drives_and_heat", "Motors, drives, and heat"),
    ("sensing_metrology_and_control", "Sensing, uncertainty, and control"),
    ("families_and_robot_integration", "Size families and robot integration"),
    ("module_production_and_cost", "Production and cost"),
]

IMAGES = [
    ("37_SW_M0_module", "SW-M0 rotary module"),
    ("39_PRS_M0_module", "PRS-M0 linear module, body cut away"),
    ("40_SW_R1_sensing", "SW-R1 dual-encoder sensing layout"),
    ("41_SW_ferrite_motor", "Ferrite motor candidate"),
    ("44_Two_joint_arm", "Two-joint arm with SW-M0 modules"),
    ("45_Knee_linkage", "Knee linkage driven by PRS-M0"),
    ("46_SW_family", "Strain-wave size candidates"),
    ("47_PRS_family", "Roller-screw size candidates"),
]


def rows(path):
    with path.open(encoding="utf-8") as fh:
        out = []
        for r in csv.DictReader(fh):
            d = {}
            for k, v in r.items():
                try:
                    d[k] = float(v)
                except ValueError:
                    d[k] = v
            out.append(d)
        return out


def data():
    s = json.loads((EX / "summary.json").read_text(encoding="utf-8"))
    step = rows(ROOT / "control" / "results" / "joint_step.csv")[::5]
    return {
        "summary": s,
        "reduction": rows(EX / "linear_reduction_options.csv"),
        "motors": rows(EX / "motor_candidates.csv"),
        "thermal": rows(EX / "thermal_sensitivity.csv"),
        "familyR": rows(EX / "family_rotary.csv"),
        "familyL": rows(EX / "family_linear.csv"),
        "encoder": rows(EX / "sw_r1_encoder.csv"),
        "cost": rows(EX / "module_cost.csv"),
        "bomR": rows(EX / "bom_sw_m0.csv"),
        "bomL": rows(EX / "bom_prs_m0.csv"),
        "route": rows(EX / "routing.csv"),
        "eff": rows(EX / "sensitivity_efficiency.csv"),
        "step": [[r["t_s"], r["angle_rad"]] for r in step],
        "cad": sorted(p.stem for p in (ROOT / "CAD" / "FreeCAD").glob("*.FCStd")),
    }


TEMPLATE = (HERE / "template.html").read_text(encoding="utf-8") if (HERE / "template.html").exists() else ""


def page(papers_prefix="../papers/", images_prefix="images/", home=None, canonical="https://punyajain.vercel.app/actuator-design/", record="../design/DESIGN_RECORD.md"):
    papers = "\n".join(
        f'<li><a href="{papers_prefix}{stem}.pdf">{html.escape(title)}</a> <a class="alt" href="{papers_prefix}{stem}.md">text</a></li>'
        for stem, title in PAPERS)
    images = "\n".join(
        f'<figure><img loading="lazy" src="{images_prefix}{stem}.png" alt="{html.escape(cap)} design model" width="960" height="640"><figcaption>{html.escape(cap)}</figcaption></figure>'
        for stem, cap in IMAGES if (HERE / "images" / f"{stem}.png").exists())
    back = f'<a href="{home}">Back to the portfolio</a>' if home else ""
    rec = f'<a href="{record}">Design record</a>' if record else ""
    blob = json.dumps(data(), separators=(",", ":")).replace("</", "<\\/")
    return (TEMPLATE.replace("{{PAPERS}}", papers).replace("{{IMAGES}}", images).replace("{{BACK}}", back)
            .replace("{{RECORD}}", rec).replace("{{CANONICAL}}", canonical).replace("{{DATA}}", blob))


if __name__ == "__main__":
    (HERE / "index.html").write_text(page(), encoding="utf-8")
    print("wrote site/index.html")
