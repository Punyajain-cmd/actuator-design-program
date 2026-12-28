"""Offline simulation of one SW-M0 joint and one PRS-M0 axis.

    python -m control.joint

Nothing here talks to hardware. The plant uses the calculated transmission
values. The D0 gate is applied as it stands today, so a gated run commands
zero torque. The ungated runs show the controller on the calculated plant.
"""

from __future__ import annotations

import csv
import math
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "board"))
import report  # noqa: E402


@dataclass
class Joint:
    ratio: float = 40.0
    eta: float = 0.81
    rotor_inertia: float = 8.0e-6
    load_inertia: float = 0.05
    stiffness: float = 32768.0
    damping: float = 2.0
    friction_nm: float = 0.3
    torque_limit: float = 40.0


@dataclass
class Impedance:
    kp: float = 60.0
    kd: float = 2.5
    feedforward: float = 0.0


def d0_limit(line: str | None) -> float:
    """Torque allowed by a D0 report. A missing or malformed report allows none."""
    if line is None:
        return 0.0
    try:
        reason, torque = report.parse(line)
    except ValueError:
        return 0.0
    if reason in ("UNMEASURED", "SENSOR") or not math.isfinite(torque) or torque < 0:
        return 0.0
    return torque


def simulate(joint: Joint, ctrl: Impedance, target: float = 0.5, duration: float = 0.6, dt: float = 2e-5,
             limit: float | None = None, disturbance: float = 0.0) -> list[dict]:
    cap = joint.torque_limit if limit is None else min(joint.torque_limit, limit)
    j_m = joint.rotor_inertia * joint.ratio**2
    th_m = w_m = th_l = w_l = 0.0
    rows = []
    steps = int(duration / dt)
    for i in range(steps):
        t = i * dt
        cmd = ctrl.kp * (target - th_l) - ctrl.kd * w_l + ctrl.feedforward
        cmd = max(-cap, min(cap, cmd))
        drive = cmd * joint.eta
        twist = th_m - th_l
        spring = joint.stiffness * twist + joint.damping * (w_m - w_l)
        fric = joint.friction_nm * math.tanh(w_l / 0.05)
        w_m += (drive - spring) / j_m * dt
        w_l += (spring - fric - disturbance) / joint.load_inertia * dt
        th_m += w_m * dt
        th_l += w_l * dt
        if i % 50 == 0:
            rows.append({"t_s": round(t, 4), "angle_rad": th_l, "speed_rad_s": w_l, "command_nm": cmd,
                         "spring_nm": spring, "twist_mrad": twist * 1e3})
    return rows


def metrics(rows: list[dict], target: float) -> dict:
    peak = max(r["angle_rad"] for r in rows)
    final = rows[-1]["angle_rad"]
    settle = 0.0
    for r in rows:
        if abs(r["angle_rad"] - target) > 0.02 * abs(target):
            settle = r["t_s"]
    return {
        "overshoot_pct": max(0.0, (peak - target) / target * 100),
        "final_error_mrad": (target - final) * 1e3,
        "settle_s": settle,
        "peak_spring_nm": max(abs(r["spring_nm"]) for r in rows),
    }


@dataclass
class Axis:
    lead_m: float = 0.005
    eta: float = 0.81
    reduction: float = 3.0
    reduction_eta: float = 0.95
    rotor_inertia: float = 6.0e-5
    load_kg: float = 20.0
    stroke_m: float = 0.100
    force_limit: float = 15000.0


def simulate_axis(axis: Axis, target: float = 0.05, duration: float = 1.5, dt: float = 1e-4,
                  kp: float = 1.0e6, kd: float = 2.0e4, vmax: float = 0.05) -> list[dict]:
    """Position move with a speed-limited reference."""
    ratio_m = axis.lead_m / (2 * math.pi * axis.reduction)
    m_eff = axis.load_kg + axis.rotor_inertia / ratio_m**2
    kd = max(kd, 1.6 * math.sqrt(kp * m_eff))
    x = v = ref = 0.0
    rows = []
    for i in range(int(duration / dt)):
        step = max(-vmax * dt, min(vmax * dt, target - ref))
        ref = max(0.0, min(axis.stroke_m, ref + step))
        f = max(-axis.force_limit, min(axis.force_limit, kp * (ref - x) + kd * (step / dt - v)))
        v += f / m_eff * dt
        x += v * dt
        if i % 50 == 0:
            rows.append({"t_s": round(i * dt, 4), "ref_mm": ref * 1e3, "x_mm": x * 1e3, "v_mm_s": v * 1e3,
                         "force_n": f, "motor_nm": f * ratio_m / (axis.eta * axis.reduction_eta)})
    return rows


def torque_estimate(motor_angle: float, output_angle: float, ratio: float, stiffness: float, error_map: float = 0.0) -> float:
    """SW-R1 estimate. The output turns opposite to the motor on SW-R0."""
    expected = -motor_angle / ratio
    return stiffness * (expected - output_angle - error_map)


def _write(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (float(f"{v:.6g}") if isinstance(v, float) else v) for k, v in r.items()})


def self_check() -> None:
    assert d0_limit("D0 UNMEASURED 0.0") == 0.0
    assert d0_limit("D0 SENSOR 0.0") == 0.0
    assert d0_limit(None) == 0.0
    assert d0_limit("garbage") == 0.0
    assert d0_limit("D0 HOLD nan") == 0.0
    gated = simulate(Joint(), Impedance(), duration=0.05, limit=d0_limit("D0 UNMEASURED 0.0"))
    assert all(r["command_nm"] == 0.0 for r in gated)
    assert abs(torque_estimate(-40.0 * 0.1, 0.1 - 1e-4, 40.0, 30000.0) - 3.0) < 1e-6


def main() -> None:
    self_check()
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    joint = Joint()
    summary = []
    for kp, kd in ((30.0, 1.5), (60.0, 2.5), (120.0, 4.0), (200.0, 6.0)):
        rows = simulate(joint, Impedance(kp, kd))
        summary.append({"case": f"kp {kp:.0f} kd {kd}", **metrics(rows, 0.5)})
    rows = simulate(joint, Impedance())
    _write(out / "joint_step.csv", rows)
    held = simulate(joint, Impedance(), target=0.5, disturbance=5.0)
    _write(out / "joint_disturbance.csv", held)
    summary.append({"case": "kp 60 kd 2.5 with 5 N.m load", **metrics(held, 0.5)})
    gated = simulate(joint, Impedance(), duration=0.1, limit=d0_limit("D0 UNMEASURED 0.0"))
    _write(out / "joint_d0_gated.csv", gated)
    _write(out / "joint_summary.csv", summary)
    axis = simulate_axis(Axis())
    _write(out / "axis_move.csv", axis)
    print(f"joint settle {summary[1]['settle_s']:.3f} s, overshoot {summary[1]['overshoot_pct']:.1f}%")
    print(f"axis reached {axis[-1]['x_mm']:.2f} mm")
    print("D0 gated run commands 0 N.m")


if __name__ == "__main__":
    main()
