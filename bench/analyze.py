"""Analyze measurement files from C0, the wall fixture, R2, and L2.

    python -m bench.analyze
    python -m bench.analyze --self-test

Each file in bench/data/ starts with only a header. An empty file is OPEN.
A result is written only from rows that are present in those files. The
self-test uses synthetic numbers in memory and writes nothing.
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
REPORT = HERE / "results.csv"

# Acceptance values from design/DESIGN_RECORD.md.
LIMITS = {
    "c0_repeat_um": 2.89,
    "wall_limit_mm": 0.669,
    "spacing_um": 7.64,
    "lead_um": 11.58,
    "roller_match_um": 1.08,
    "rollers": 12,
    "lead_mm": 5.0,
    "ratio": 40.0,
    "hardness_low": 58.0,
    "hardness_high": 62.0,
}

FILES = {
    "c0_repeat.csv": ["run", "direction", "position_mm", "reading_um"],
    "wall_map.csv": ["ring", "angle_deg", "wall_mm"],
    "tooth_spacing.csv": ["ring", "tooth", "error_um"],
    "lead_trace.csv": ["part", "turns", "axial_mm"],
    "roller_offsets.csv": ["roller", "offset_um"],
    "hardness.csv": ["part", "hrc"],
    "rotary_run.csv": ["t_s", "motor_nm", "motor_rpm", "output_nm", "output_rpm", "gear_c", "motor_c"],
    "lost_motion.csv": ["torque_nm", "angle_arcmin"],
    "linear_run.csv": ["t_s", "screw_nm", "screw_rpm", "force_n", "speed_mm_s", "nut_c", "motor_c"],
    "torque_arm.csv": ["mass_kg", "arm_mm", "sensor_nm"],
}


def _f(row: dict, key: str) -> float:
    value = float(row[key])
    if not math.isfinite(value):
        raise ValueError(f"{key} is not finite")
    return value


def _groups(rows: list[dict], key: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in rows:
        out.setdefault(r[key], []).append(r)
    return out


def _result(test: str, value: float, unit: str, limit: str, ok: bool | None) -> dict:
    state = "RECORDED" if ok is None else ("PASS" if ok else "FAIL")
    return {"test": test, "value": round(value, 4), "unit": unit, "limit": limit, "state": state}


def _fit(xs: list[float], ys: list[float]) -> tuple[float, float]:
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        raise ValueError("no spread in the input")
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return slope, my - slope * mx


def c0_repeat(rows):
    out = []
    groups = _groups(rows, "position_mm")
    spreads, hysteresis = [], []
    for pos, g in groups.items():
        by_dir = _groups(g, "direction")
        means = []
        for d, dg in by_dir.items():
            vals = [_f(r, "reading_um") for r in dg]
            if len(vals) < 2:
                raise ValueError(f"position {pos} direction {d} needs at least two readings")
            spreads.append(2.0 * statistics.stdev(vals))
            means.append(statistics.fmean(vals))
        if len(means) > 1:
            hysteresis.append(max(means) - min(means))
    worst = max(spreads)
    out.append(_result("C0 repeatability, 2 sigma", worst, "um", f"<= {LIMITS['c0_repeat_um']}", worst <= LIMITS["c0_repeat_um"]))
    if hysteresis:
        out.append(_result("C0 direction reversal", max(hysteresis), "um", "", None))
    return out


def wall_map(rows):
    out = []
    for ring, g in _groups(rows, "ring").items():
        vals = [_f(r, "wall_mm") for r in g]
        out.append(_result(f"Wall max, ring {ring}", max(vals), "mm", f"<= {LIMITS['wall_limit_mm']}", max(vals) <= LIMITS["wall_limit_mm"]))
        out.append(_result(f"Wall spread, ring {ring}", max(vals) - min(vals), "mm", "", None))
    return out


def tooth_spacing(rows):
    out = []
    for ring, g in _groups(rows, "ring").items():
        vals = [_f(r, "error_um") for r in g]
        span = max(vals) - min(vals)
        out.append(_result(f"Tooth spacing span, ring {ring}", span, "um", f"<= {LIMITS['spacing_um']}", span <= LIMITS["spacing_um"]))
    return out


def lead_trace(rows):
    out = []
    leads = {}
    for part, g in _groups(rows, "part").items():
        xs = [_f(r, "turns") for r in g]
        ys = [_f(r, "axial_mm") for r in g]
        slope, icpt = _fit(xs, ys)
        resid = [(y - (slope * x + icpt)) * 1e3 for x, y in zip(xs, ys)]
        leads[part] = slope
        out.append(_result(f"Lead, {part}", slope, "mm", f"nominal {LIMITS['lead_mm']}", None))
        out.append(_result(f"Lead ripple, {part}", max(resid) - min(resid), "um", "", None))
    if "screw" in leads and "nut" in leads:
        # Cumulative mismatch over the 21.25 mm engagement.
        turns = 21.25 / LIMITS["lead_mm"]
        mismatch = abs(leads["screw"] - leads["nut"]) * turns * 1e3
        out.append(_result("Screw to nut lead mismatch", mismatch, "um", f"<= {LIMITS['lead_um']}", mismatch <= LIMITS["lead_um"]))
    return out


def matched_set(offsets: list[tuple[str, float]], n: int) -> tuple[float, list[str]] | None:
    """The n rollers whose offsets span the least."""
    if len(offsets) < n:
        return None
    s = sorted(offsets, key=lambda o: o[1])
    best = min(range(len(s) - n + 1), key=lambda i: s[i + n - 1][1] - s[i][1])
    chosen = s[best:best + n]
    return chosen[-1][1] - chosen[0][1], [name for name, _ in chosen]


def roller_offsets(rows):
    offsets = [(r["roller"], _f(r, "offset_um")) for r in rows]
    found = matched_set(offsets, LIMITS["rollers"])
    if found is None:
        raise ValueError(f"need at least {LIMITS['rollers']} rollers, found {len(offsets)}")
    span, names = found
    res = _result("Roller set span", span, "um", f"<= {LIMITS['roller_match_um']}", span <= LIMITS["roller_match_um"])
    res["note"] = "set " + " ".join(names)
    return [res]


def hardness(rows):
    out = []
    for part, g in _groups(rows, "part").items():
        vals = [_f(r, "hrc") for r in g]
        ok = all(LIMITS["hardness_low"] <= v <= LIMITS["hardness_high"] for v in vals)
        out.append(_result(f"Hardness mean, {part}", statistics.fmean(vals), "HRC", f"{LIMITS['hardness_low']:.0f} to {LIMITS['hardness_high']:.0f}", ok))
    return out


def _rise(rows, key):
    t = [_f(r, "t_s") for r in rows]
    c = [_f(r, key) for r in rows]
    return c[-1] - c[0], t[-1] - t[0]


def rotary_run(rows):
    w = 2 * math.pi / 60
    p_in = [_f(r, "motor_nm") * _f(r, "motor_rpm") * w for r in rows]
    p_out = [_f(r, "output_nm") * _f(r, "output_rpm") * w for r in rows]
    if sum(p_in) <= 0:
        raise ValueError("no input power")
    eta = sum(p_out) / sum(p_in)
    ratio = statistics.fmean(abs(_f(r, "motor_rpm")) for r in rows) / statistics.fmean(abs(_f(r, "output_rpm")) for r in rows)
    gear, dur = _rise(rows, "gear_c")
    mot, _ = _rise(rows, "motor_c")
    return [
        _result("Rotary efficiency", eta, "", "", None),
        _result("Rotary ratio", ratio, "", f"{LIMITS['ratio']:.0f} +/- 1%", abs(ratio - LIMITS["ratio"]) <= 0.01 * LIMITS["ratio"]),
        _result("Rotary loss", statistics.fmean(p_in) - statistics.fmean(p_out), "W", "", None),
        _result("Gear temperature rise", gear, "K", f"over {dur:.0f} s", None),
        _result("Motor temperature rise", mot, "K", f"over {dur:.0f} s", None),
    ]


def lost_motion(rows):
    """Width of the hysteresis loop where torque crosses zero."""
    crossings = []
    pts = [(_f(r, "torque_nm"), _f(r, "angle_arcmin")) for r in rows]
    for (t0, a0), (t1, a1) in zip(pts, pts[1:]):
        if (t0 < 0 <= t1) or (t0 > 0 >= t1):
            crossings.append(a0 + (a1 - a0) * (0 - t0) / (t1 - t0))
    if len(crossings) < 2:
        raise ValueError("the trace must cross zero torque in both directions")
    return [_result("Lost motion at zero torque", max(crossings) - min(crossings), "arcmin", "SW-REQ-04", None)]


def linear_run(rows):
    w = 2 * math.pi / 60
    p_in = [_f(r, "screw_nm") * _f(r, "screw_rpm") * w for r in rows]
    p_out = [_f(r, "force_n") * _f(r, "speed_mm_s") * 1e-3 for r in rows]
    if sum(p_in) <= 0:
        raise ValueError("no input power")
    nut, dur = _rise(rows, "nut_c")
    return [
        _result("Linear efficiency", sum(p_out) / sum(p_in), "", "", None),
        _result("Linear loss", statistics.fmean(p_in) - statistics.fmean(p_out), "W", "", None),
        _result("Nut temperature rise", nut, "K", f"over {dur:.0f} s", None),
    ]


def torque_arm(rows):
    truth = [_f(r, "mass_kg") * 9.81 * _f(r, "arm_mm") * 1e-3 for r in rows]
    read = [_f(r, "sensor_nm") for r in rows]
    gain, offset = _fit(read, truth)
    return [
        _result("Torque sensor gain", gain, "", "", None),
        _result("Torque sensor offset", offset, "N.m", "", None),
    ]


TESTS = {
    "c0_repeat.csv": c0_repeat,
    "wall_map.csv": wall_map,
    "tooth_spacing.csv": tooth_spacing,
    "lead_trace.csv": lead_trace,
    "roller_offsets.csv": roller_offsets,
    "hardness.csv": hardness,
    "rotary_run.csv": rotary_run,
    "lost_motion.csv": lost_motion,
    "linear_run.csv": linear_run,
    "torque_arm.csv": torque_arm,
}


def ensure_templates(folder: Path = DATA) -> None:
    folder.mkdir(exist_ok=True)
    for name, cols in FILES.items():
        path = folder / name
        if not path.exists():
            path.write_text(",".join(cols) + "\n", encoding="utf-8")


def analyze(folder: Path = DATA) -> list[dict]:
    results = []
    for name, cols in FILES.items():
        path = folder / name
        rows = []
        if path.exists():
            with path.open(newline="", encoding="utf-8-sig") as fh:
                reader = csv.DictReader(fh)
                if reader.fieldnames != cols:
                    results.append({"file": name, "test": name, "value": "", "unit": "", "limit": "", "state": "INVALID", "note": "unexpected columns"})
                    continue
                rows = [r for r in reader if any((v or "").strip() for v in r.values())]
        if not rows:
            results.append({"file": name, "test": name.removesuffix(".csv"), "value": "", "unit": "", "limit": "", "state": "OPEN", "note": "no readings"})
            continue
        try:
            for r in TESTS[name](rows):
                results.append({"file": name, "note": "", **r})
        except (ValueError, KeyError, ZeroDivisionError, statistics.StatisticsError) as exc:
            results.append({"file": name, "test": name, "value": "", "unit": "", "limit": "", "state": "INVALID", "note": str(exc)})
    return results


def write(results: list[dict], path: Path = REPORT) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["file", "test", "value", "unit", "limit", "state", "note"])
        w.writeheader()
        w.writerows(results)


def self_test() -> None:
    rep = [{"run": i, "direction": d, "position_mm": 0, "reading_um": 0.1 * (i % 2) + (0.5 if d == "back" else 0)}
           for d in ("fwd", "back") for i in range(10)]
    r = c0_repeat(rep)
    assert r[0]["state"] == "PASS" and abs(r[1]["value"] - 0.5) < 1e-9
    assert wall_map([{"ring": "1", "angle_deg": 0, "wall_mm": 0.7}])[0]["state"] == "FAIL"
    assert tooth_spacing([{"ring": "1", "tooth": i, "error_um": i * 0.1} for i in range(10)])[0]["state"] == "PASS"
    trace = [{"part": p, "turns": i / 4, "axial_mm": i / 4 * lead} for p, lead in (("screw", 5.0), ("nut", 5.001)) for i in range(20)]
    m = lead_trace(trace)[-1]
    assert abs(m["value"] - 4.25) < 1e-3 and m["state"] == "PASS"
    span, names = matched_set([(str(i), float(i) if i < 12 else 100.0 + i) for i in range(15)], 12)
    assert span == 11.0 and "12" not in names
    assert hardness([{"part": "screw", "hrc": 60}])[0]["state"] == "PASS"
    run = [{"t_s": t, "motor_nm": 0.5, "motor_rpm": 2400, "output_nm": 16, "output_rpm": 60, "gear_c": 25 + t / 10, "motor_c": 25} for t in range(0, 101, 10)]
    r = rotary_run(run)
    assert abs(r[0]["value"] - 0.8) < 1e-9 and r[1]["state"] == "PASS" and r[3]["value"] == 10
    loop = [(-1, -2), (1, 0), (1, 1), (-1, -1)]
    lm = lost_motion([{"torque_nm": t, "angle_arcmin": a} for t, a in loop])
    assert abs(lm[0]["value"] - 1.0) < 1e-9
    lin = [{"t_s": 0, "screw_nm": 5, "screw_rpm": 600, "force_n": 5000, "speed_mm_s": 50, "nut_c": 25, "motor_c": 25}]
    assert 0.7 < linear_run(lin)[0]["value"] < 0.9
    arm = [{"mass_kg": k, "arm_mm": 100, "sensor_nm": k * 0.981} for k in (1, 5, 10)]
    assert abs(torque_arm(arm)[0]["value"] - 1.0) < 1e-9
    try:
        wall_map([{"ring": "1", "angle_deg": 0, "wall_mm": "nan"}])
    except ValueError:
        pass
    else:
        raise AssertionError("nan accepted")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--data", type=Path, default=DATA)
    args = ap.parse_args(argv)
    self_test()
    if args.self_test:
        print("bench self-test passed on synthetic data")
        return 0
    ensure_templates(args.data)
    results = analyze(args.data)
    write(results)
    counts: dict[str, int] = {}
    for r in results:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    print(", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print(f"wrote {REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
