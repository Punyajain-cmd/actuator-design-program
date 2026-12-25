"""Choose remounts that distinguish part-fixed and station-fixed profile errors.

Run with Python 3 and NumPy: python -m design_model.index_fixture
Analyse four scans: python -m design_model.index_fixture scans.csv
Headerless CSV rows: integer shift, followed by readings for teeth 0 through N-1.
The last row is reserved for blind validation. All values use the same units.
Readings are arranged as rows of scans, columns of part-fixed tooth indices.
Positive offsets place tooth j at station position (j + offset) modulo N.
"""
from itertools import combinations
import numpy as np


def singular_values(count, offsets):
    """Small singular value for each non-DC two-column Fourier system."""
    orders = np.arange(1, count)
    shifts = np.asarray(offsets)
    phase = np.exp(2j * np.pi * np.outer(orders, shifts) / count)
    eigenvalues = len(shifts) - np.abs(phase.sum(axis=1))
    return np.sqrt(np.where(eigenvalues < 1e-12, 0, eigenvalues))


def choose(count, scans=3):
    """Maximise worst non-DC singular value, then minimise index travel."""
    if not 2 <= scans <= count:
        raise ValueError("Need between two and N distinct scans")
    def score(offsets):
        worst = singular_values(count, offsets).min()
        return round(float(worst), 10), -offsets[-1]
    candidates = ((0,) + x for x in combinations(range(1, count), scans - 1))
    return max(candidates, key=score)


def separate(scans, offsets):
    """Return zero-mean ring and fixture maps, and mean of each scan.

    Absolute size and datum must be established with a separate reference.
    """
    y = np.asarray(scans, dtype=float)
    if y.ndim != 2 or y.shape[0] != len(offsets) or y.shape[1] < 2:
        raise ValueError("Expected one row per index position and N tooth samples")
    if not np.isfinite(y).all():
        raise ValueError("Missing readings need a new scan")
    count = y.shape[1]
    if singular_values(count, offsets).min() == 0:
        raise ValueError("Some non-DC orders cannot be separated at these offsets")
    spectrum = np.fft.fft(y, axis=1)
    maps = np.zeros((2, count), dtype=complex)
    for order in range(1, count):
        phases = np.exp(2j * np.pi * order * np.asarray(offsets) / count)
        basis = np.column_stack((np.ones(len(offsets)), phases))
        maps[:, order] = np.linalg.lstsq(basis, spectrum[:, order], rcond=None)[0]
    part, station = np.fft.ifft(maps, axis=1).real
    return part, station, y.mean(axis=1)


def check(count, offsets):
    rng = np.random.default_rng(34)
    part, station = rng.normal(size=(2, count))
    observed = np.stack([part + np.roll(station, -s) + s for s in offsets])
    a, b, _ = separate(observed, offsets)
    np.testing.assert_allclose(a, part - part.mean(), atol=1e-10)
    np.testing.assert_allclose(b, station - station.mean(), atol=1e-10)
    unseen = count // 2
    predicted = a + np.roll(b, -unseen)
    actual = part + np.roll(station, -unseen)
    np.testing.assert_allclose(predicted, actual - actual.mean(), atol=1e-10)


def analyze(path):
    import sys

    data = np.loadtxt(path, delimiter=",", ndmin=2)
    if data.shape[0] < 4 or data.shape[1] < 3 or not np.isfinite(data).all():
        raise ValueError("Use three or more complete scans plus a blind scan")
    count = data.shape[1] - 1
    shifts = data[:, 0]
    if not np.all(shifts == np.floor(shifts)) or len(np.unique(shifts % count)) != len(shifts):
        raise ValueError("Use distinct whole-tooth offsets, including the blind scan")
    shifts = shifts.astype(int) % count
    part, fixture, _ = separate(data[:-1, 1:], shifts[:-1])
    predicted = part + np.roll(fixture, -shifts[-1])
    observed = data[-1, 1:]
    residual = observed - observed.mean() - predicted
    print(f"Blind RMS error = {np.sqrt(np.mean(residual**2)):.6g}", file=sys.stderr)
    np.savetxt(sys.stdout, np.column_stack((np.arange(count), part, fixture, residual)),
               delimiter=",", header="index,part,station,blind_residual", comments="",
               fmt=["%d", "%.9g", "%.9g", "%.9g"])


def demonstrate():
    for n in (80, 82):
        best = choose(n)
        check(n, best)
        for shifts in [(0, n // 4, n // 2), (0, 1, 2), best]:
            values = singular_values(n, shifts)
            angles = [round(s * 360 / n, 5) for s in shifts]
            print(f"N={n}, offsets={shifts}, degrees={angles}, "
                  f"unresolved bins={np.sum(values == 0)}, "
                  f"minimum singular value={values.min():.6f}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scans", nargs="?")
    args = parser.parse_args()
    if args.scans:
        analyze(args.scans)
    else:
        demonstrate()
