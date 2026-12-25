"""Offline comparison of torque residual models on previously unseen build lots.

Run: python -m design_model.reversal_study bench.csv

CSV header names are in COLUMNS. Supply aligned samples in a fixed reversal
window, one row per timestamp. "unit" is unique across lots. Each assembly
orientation for that unit has a distinct "build". The physical baseline and
the short-sweep estimate must be frozen before loaded reference measurements.
The two map values are signed Fourier coefficients in micrometres from
independent metrology, expressed at the gear phase used by the drive.
Use the same preselected harmonic, direction, and phase zero for every build.
Only compare trials collected under matched duty and sampling conditions.
"""
import argparse
import csv
from pathlib import Path

import numpy as np


COLUMNS = (
    "lot", "unit", "build", "phase_rad", "speed_rad_s", "case_c", "iq_a",
    "physics_nm", "sweep_residual_nm", "map_cos_um", "map_sin_um", "reference_nm",
)


def read_samples(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        missing = set(COLUMNS).difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing fields: {sorted(missing)}")
        rows = list(reader)
    if not rows:
        raise ValueError("No measurement rows")
    if any(not (row[name] or "").strip() for row in rows for name in COLUMNS):
        raise ValueError("Blank identifiers or samples")
    lot, unit, build = (np.array([row[name].strip() for row in rows]) for name in COLUMNS[:3])
    values = np.array([[float(row[name]) for name in COLUMNS[3:]] for row in rows])
    if not np.isfinite(values).all():
        raise ValueError("All samples must be finite")
    if len(np.unique(lot)) < 3:
        raise ValueError("Use at least three build lots for this pilot")
    for name in np.unique(unit):
        if len(np.unique(lot[unit == name])) != 1:
            raise ValueError(f"Unit {name} occurs in multiple lots")
    return lot, unit, build, values


def shuffle_maps(lot, unit, build, maps, rng):
    # Exchange complete build maps within each lot. No reference data move.
    result = np.empty_like(maps)
    for group in np.unique(lot):
        ids = sorted(set(zip(unit[lot == group], build[lot == group])))
        if len(ids) < 2:
            raise ValueError("At least two builds per lot are needed for a shuffle control")
        masks = [(unit == u) & (build == b) for u, b in ids]
        for mask in masks:
            if not np.allclose(maps[mask], maps[mask][0], rtol=0, atol=1e-9):
                raise ValueError("Map coefficients must be constant within a build")
        order = rng.permutation(len(ids))
        for dest, src in zip(order, np.roll(order, 1)):
            result[masks[dest]] = maps[masks[src]][0]
    return result


def fit_predict(x, target, train):
    # Fit feature scales only on training lots. Each sample has equal weight.
    center = x[train].mean(axis=0)
    scale = x[train].std(axis=0)
    z = (x - center) / np.where(scale > 1e-9, scale, 1.)
    design = np.column_stack((np.ones(len(z)), z))
    a = design[train]
    penalty = np.eye(a.shape[1])
    penalty[0, 0] = 0
    weights = np.linalg.solve(a.T @ a + penalty, a.T @ target[train])
    return design[~train] @ weights


def compare(lot, unit, build, values):
    phase, speed, temp, current, physics, sweep, mc, ms, reference = values.T
    cos, sin = np.cos(phase), np.sin(phase)
    direction = np.sign(speed)
    base = np.column_stack((cos, sin, speed, direction, temp, current, sweep,
                            temp * direction, current * temp))
    maps = np.column_stack((mc, ms))
    rng = np.random.default_rng(461)
    swapped = shuffle_maps(lot, unit, build, maps, rng)
    designs = {"sweep": base}
    for label, coefficients in [("paired", maps), ("shuffled", swapped)]:
        profile = coefficients[:, 0] * cos + coefficients[:, 1] * sin
        designs[label] = np.column_stack((base, profile, profile * direction,
                                          profile * (temp - 25), profile * current))
    errors = {"physics": np.abs(reference - physics)}
    for name, design in designs.items():
        prediction = physics.copy()
        for held_out in np.unique(lot):
            train = lot != held_out
            prediction[~train] += fit_predict(design, reference - physics, train)
        errors[name] = np.abs(reference - prediction)
    return {name: np.array([np.percentile(error[unit == u], 95)
                            for u in np.unique(unit)]) for name, error in errors.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    samples = read_samples(parser.parse_args().samples)
    results = compare(*samples)
    print("P95 absolute reversal error (N m), held out by lot")
    print("Units in order:", ", ".join(np.unique(samples[1])))
    for name, scores in results.items():
        print(f"{name:10} median {np.median(scores):.5g}   worst {scores.max():.5g}   "
              f"per unit {np.array2string(scores, precision=5)}")


if __name__ == "__main__":
    main()
