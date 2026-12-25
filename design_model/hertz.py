"""Elliptical Hertz contact using the Brewe–Hamrock fits.

E' is the combined modulus used by Hamrock:
    E' = 2 / ((1-ν1^2)/E1 + (1-ν2^2)/E2)
For two identical steels that is E / (1-ν^2), about 230.8 GPa, not the
107–115 GPa reduced modulus. Semi-axes and peak pressure reduce to the
classical sphere solution when the elliptic integrals are exact and Rx = Ry.
The Brewe–Hamrock power fit is within a few percent for Ry/Rx near 1 and
is the form used for the elongated contacts on a crowned roller.
"""

from __future__ import annotations

import math


def combined_modulus(e_pa: float, nu: float) -> float:
    """Hamrock E' for two bodies of the same E and ν, in pascals."""
    return e_pa / (1.0 - nu * nu)


def contact(
    force_n: float,
    rx_m: float,
    ry_m: float,
    e_prime_pa: float,
) -> dict[str, float]:
    """Peak pressure and semi-axes for a normal force F.

    Rx, Ry are the relative principal radii of curvature, both positive
    (convex-convex or the net convex curvature of a convex-concave pair).
    The major semi-axis `a` lies along the less-curved principal direction.
    """
    if force_n <= 0.0:
        return {"pmax_pa": 0.0, "a_m": 0.0, "b_m": 0.0, "delta_m": 0.0, "k": 1.0}
    if rx_m <= 0.0 or ry_m <= 0.0:
        raise ValueError("relative radii must be positive")
    if ry_m < rx_m:
        rx_m, ry_m = ry_m, rx_m

    ratio = ry_m / rx_m
    r_eq = 1.0 / (1.0 / rx_m + 1.0 / ry_m)
    # Sphere limit: use the exact solution. The power fit is defined for
    # elongated contacts and is slightly off at ratio = 1 (k = 1.034).
    if ratio < 1.02:
        # E* = E'/2. a = (3 F R / (4 E*))^(1/3) = (3 F R / (2 E'))^(1/3)
        # Here the sphere radius R satisfies R_eq = R/2, so R = 2 R_eq,
        # and a = (3 F R_eq / E')^(1/3).
        a = (3.0 * force_n * r_eq / e_prime_pa) ** (1.0 / 3.0)
        pmax = 3.0 * force_n / (2.0 * math.pi * a * a)
        # δ = a^2 / R = a^2 / (2 R_eq)
        delta = a * a / (2.0 * r_eq)
        return {"pmax_pa": pmax, "a_m": a, "b_m": a, "delta_m": delta, "k": 1.0}

    k = 1.0339 * ratio**0.6360
    ellip_e = 1.0003 + 0.5968 / ratio
    ellip_k = 1.5277 + 0.6023 * math.log(ratio)
    b = (6.0 * ellip_e * force_n * r_eq / (math.pi * k * e_prime_pa)) ** (1.0 / 3.0)
    a = k * b
    pmax = 3.0 * force_n / (2.0 * math.pi * a * b)
    # Approach that is exact for a sphere when k = 1 and K = E = π/2:
    # δ = 3 F K / (π E' a). E* = E'/2 is already folded in.
    delta = 3.0 * force_n * ellip_k / (math.pi * e_prime_pa * a)
    return {"pmax_pa": pmax, "a_m": a, "b_m": b, "delta_m": delta, "k": k}


def sphere_on_flat_check(force_n: float = 100.0, radius_m: float = 0.005) -> dict[str, float]:
    """Closed-form check: steel sphere on a steel flat. Returns relative errors."""
    e = 210e9
    nu = 0.30
    e_prime = combined_modulus(e, nu)
    e_star = e_prime / 2.0
    a_exact = (3.0 * force_n * radius_m / (4.0 * e_star)) ** (1.0 / 3.0)
    p_exact = (6.0 * force_n * e_star**2 / (math.pi**3 * radius_m**2)) ** (1.0 / 3.0)
    # Flat => infinite Ry is not the sphere case. Equal radii Rx = Ry = R
    # is the sphere-equivalent contact (R_eq = R/2).
    got = contact(force_n, radius_m, radius_m, e_prime)
    return {
        "a_rel_err": abs(got["a_m"] - a_exact) / a_exact,
        "p_rel_err": abs(got["pmax_pa"] - p_exact) / p_exact,
        "a_exact_m": a_exact,
        "p_exact_pa": p_exact,
    }
