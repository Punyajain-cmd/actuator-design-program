"""Synthetic design experiment for a three-zone thermal assembly fixture.

Run with Python 3 and NumPy: python -m design_model.thermal_press
Each row is one independent virtual article. No measured data or drive limits.
"""
from dataclasses import dataclass
import numpy as np


# Relative pad forces, assuming equal contact areas and constant total force.
RECIPES = np.array([[1, 1, 1], [1.4, .8, .8], [.8, 1.4, .8], [.8, .8, 1.4]])


@dataclass
class Lot:
    conductance: np.ndarray  # W/K per contact at nominal force
    exponent: np.ndarray     # sensitivity to compression
    capacity: np.ndarray     # J/K per heater sector
    lateral: np.ndarray      # W/K between each pair of sectors
    sink: np.ndarray         # K/W common case-to-ambient resistance


def sample(rng, count, *, stress=False):
    shape = (count, 3)
    return Lot(
        conductance=rng.uniform(.30, .80, shape),
        exponent=rng.uniform(.02, .18, shape) if stress else rng.uniform(.30, .85, shape),
        capacity=rng.uniform(10., 18., shape),
        lateral=rng.uniform(.04, .20, count),
        sink=rng.uniform(.7, 1.5, count),
    )


def conductance_matrix(lot, recipe):
    # Every sector exchanges heat with both neighbours and the common case.
    identity = np.eye(3)
    contact = lot.conductance * recipe ** lot.exponent
    return (contact[:, :, None] * identity
            + lot.lateral[:, None, None] * (3 * identity - np.ones((3, 3))))


def plate_test(lot, rng, seconds, noise):
    """Observe a 6 W/sector step on a fixture held at constant plate temperature."""
    matrix = conductance_matrix(lot, RECIPES[0])
    scale = 1 / np.sqrt(lot.capacity)
    rates, modes = np.linalg.eigh(matrix * scale[:, :, None] * scale[:, None, :])
    source = np.einsum('nji,nj->ni', modes, 6 * scale)
    samples = []
    for time in (seconds / 3, seconds):
        modal = source * (-np.expm1(-rates * time)) / rates
        rise = scale * np.einsum('nij,nj->ni', modes, modal)
        samples.append(rise + rng.normal(0, noise, rise.shape))
    return np.column_stack(samples)


def steady(lot, recipe):
    """Hottest steady sector above ambient for the same 18 W total heat."""
    matrix = conductance_matrix(lot, recipe)
    heat = np.full(lot.capacity.shape, 6.)
    rise = np.linalg.solve(matrix, heat[..., None])[..., 0]
    return rise.max(axis=1) + 18 * lot.sink


def labels(lot):
    temps = np.column_stack([steady(lot, recipe) for recipe in RECIPES])
    # Fit the change in hottest temperature. Common sink rise cancels.
    return temps - temps[:, :1]


def features(x):
    i, j = np.triu_indices(x.shape[1])
    return np.column_stack((np.ones(len(x)), x, x[:, i] * x[:, j]))


def learn(train, targets, test):
    center, scale = train.mean(axis=0), train.std(axis=0)
    design = features((train - center) / scale)
    penalty = np.eye(design.shape[1]) * .1
    penalty[0, 0] = 0
    weights = np.linalg.solve(design.T @ design + penalty, design.T @ targets)
    return features((test - center) / scale) @ weights


def evaluate(seconds, noise, stress, seed=461):
    rng = np.random.default_rng(seed)
    train = sample(rng, 3000)
    test = sample(rng, 1000, stress=stress)
    train_x = plate_test(train, rng, seconds, noise)
    test_x = plate_test(test, rng, seconds, noise)
    train_y, test_y = labels(train), labels(test)
    predicted = learn(train_x, train_y, test_x)
    pick = predicted.argmin(axis=1)
    # The threshold is an illustrative abstention rule, not a validated bound.
    conservative = np.where(predicted.min(axis=1) < -.5, pick, 0)
    hottest = test_x[:, 3:].argmax(axis=1) + 1
    # Only transfer force where a distinct hot sector is resolved.
    ranked = np.sort(test_x[:, 3:], axis=1)
    choices = {
        "Uniform": np.zeros(len(test_x), dtype=int),
        "Hottest": hottest,
        "Gap > 1 K": np.where(ranked[:, 2] - ranked[:, 1] > 1., hottest, 0),
        "Ridge": pick,
        "Ridge > 0.5 K": conservative,
        "Shuffled ridge": rng.permutation(conservative),
        "Oracle": test_y.argmin(axis=1),
    }
    rows = {}
    for name, action in choices.items():
        gain = -test_y[np.arange(len(test_x)), action]
        rows[name] = (gain.mean(), np.percentile(gain, 5),
                      100 * np.mean(gain < -.1), 100 * np.mean(action != 0))
    return rows


if __name__ == "__main__":
    assert np.allclose(RECIPES.sum(axis=1), 3)
    uniform = Lot(np.full((1, 3), .5), np.full((1, 3), .5),
                  np.full((1, 3), 15.), np.array([.1]), np.array([1.]))
    assert np.isclose(steady(uniform, RECIPES[0])[0], 30.)
    trace = plate_test(uniform, np.random.default_rng(1), 30., 0.)
    assert np.allclose(trace[:, 3:], 12 * (1 - np.exp(-1)))
    for seconds, noise, stress in [(15, .1, False), (60, .1, False),
                                   (60, .5, False), (60, .1, True)]:
        print(f"\nPulse {seconds}s, noise SD {noise} K, low response = {stress}")
        print("Method             mean K     p05 K    worse %    change %")
        for name, stats in evaluate(seconds, noise, stress).items():
            print(f"{name:16s}" + "".join(f"{value:10.3f}" for value in stats))
