"""2D profiles shared by the solids and the drawings. No CAD kernel here.

Angles are standard: 0 is +X, positive toward +Y. A gear tooth at angle 0
is centered on +X.
"""

from __future__ import annotations

import math

from cad.parameters import RollerScrew, StrainWave


def rot(point: tuple[float, float], angle: float) -> tuple[float, float]:
    x, y = point
    c, s = math.cos(angle), math.sin(angle)
    return (x * c - y * s, x * s + y * c)


def _involute_half_angle(
    radius: float,
    teeth: int,
    base_radius: float,
    inv_alpha: float,
    internal: bool,
) -> float:
    alpha_r = math.acos(max(-1.0, min(1.0, base_radius / radius)))
    inv = math.tan(alpha_r) - alpha_r
    half = math.pi / (2.0 * teeth)
    if internal:
        return half - (inv_alpha - inv)
    return half + (inv_alpha - inv)


def _fillet_points(
    before: tuple[float, float],
    corner: tuple[float, float],
    after: tuple[float, float],
    radius: float,
    n: int = 4,
) -> list[tuple[float, float]]:
    """Circular fillet at `corner`, between the two adjacent points."""
    v1 = (before[0] - corner[0], before[1] - corner[1])
    v2 = (after[0] - corner[0], after[1] - corner[1])
    l1 = math.hypot(*v1)
    l2 = math.hypot(*v2)
    if l1 < 1e-9 or l2 < 1e-9 or radius <= 0:
        return [corner]
    u1 = (v1[0] / l1, v1[1] / l1)
    u2 = (v2[0] / l2, v2[1] / l2)
    cos_phi = max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1]))
    phi = math.acos(cos_phi)
    if phi < 0.05 or phi > math.pi - 0.05:
        return [corner]
    # Distance from the corner to the tangent points.
    t = radius / math.tan(phi / 2.0)
    if t >= l1 * 0.8 or t >= l2 * 0.8:
        return [corner]
    p1 = (corner[0] + u1[0] * t, corner[1] + u1[1] * t)
    p2 = (corner[0] + u2[0] * t, corner[1] + u2[1] * t)
    # Center lies along the bisector.
    bis = (u1[0] + u2[0], u1[1] + u2[1])
    bl = math.hypot(*bis)
    if bl < 1e-9:
        return [corner]
    bis = (bis[0] / bl, bis[1] / bl)
    center_dist = radius / math.sin(phi / 2.0)
    center = (corner[0] + bis[0] * center_dist, corner[1] + bis[1] * center_dist)
    a1 = math.atan2(p1[1] - center[1], p1[0] - center[0])
    a2 = math.atan2(p2[1] - center[1], p2[0] - center[0])
    da = a2 - a1
    while da > math.pi:
        da -= 2 * math.pi
    while da < -math.pi:
        da += 2 * math.pi
    pts = []
    for i in range(n + 1):
        a = a1 + da * i / n
        pts.append((center[0] + radius * math.cos(a), center[1] + radius * math.sin(a)))
    return pts


def tooth_chain(
    teeth: int,
    module: float,
    pressure_angle_deg: float,
    addendum: float,
    dedendum: float,
    npts: int,
    internal: bool,
) -> tuple[list[tuple[float, float]], float, float]:
    """One tooth (external) or one space (internal), from the right root to the left.

    The chain starts on the -angle flank at the root/tip and ends on the +angle flank.
    Returns the chain, the inner radius, and the outer radius of that chain.
    """
    pitch = module * teeth / 2.0
    alpha = math.radians(pressure_angle_deg)
    base = pitch * math.cos(alpha)
    inv_a = math.tan(alpha) - alpha
    if internal:
        r_lo = pitch - addendum * module
        r_hi = pitch + dedendum * module
    else:
        r_lo = pitch - dedendum * module
        r_hi = pitch + addendum * module
    r_lo = max(r_lo, base * 1.002)
    radii = [r_lo + (r_hi - r_lo) * i / (npts - 1) for i in range(npts)]

    def point(radius: float, sign: float) -> tuple[float, float]:
        half = _involute_half_angle(radius, teeth, base, inv_a, internal)
        ang = sign * half
        return (radius * math.cos(ang), radius * math.sin(ang))

    ascending = [point(r, -1.0) for r in radii]
    descending = [point(r, 1.0) for r in reversed(radii)]
    return ascending + descending, r_lo, r_hi


def _arc_delta(r: float, a0: float, delta: float, n: int) -> list[tuple[float, float]]:
    """Arc of signed angle `delta` starting at a0, excluding the endpoints."""
    count = max(2, n)
    return [
        (r * math.cos(a0 + delta * i / count), r * math.sin(a0 + delta * i / count))
        for i in range(1, count)
    ]


def gear_outline(
    teeth: int,
    module: float,
    pressure_angle_deg: float,
    addendum: float,
    dedendum: float,
    npts: int = 10,
    internal: bool = False,
    fillet: float = 0.0,
) -> list[tuple[float, float]]:
    """Closed outline of an external gear, or of the bore of an internal gear.

    The internal outline is the material boundary: it steps out into each groove.
    `fillet` rounds the corner where a flank meets the land, and is clamped so
    it cannot consume that land.
    """
    chain, r_lo, _r_hi = tooth_chain(
        teeth, module, pressure_angle_deg, addendum, dedendum, npts, internal
    )
    land_r = r_lo
    pitch_ang = 2.0 * math.pi / teeth
    start_ang = math.atan2(chain[0][1], chain[0][0])
    end_ang = math.atan2(chain[-1][1], chain[-1][0])
    land_delta = pitch_ang - (end_ang - start_ang)
    if land_delta <= 0.002:
        raise ValueError(
            f"{'Internal' if internal else 'External'} profile for {teeth} teeth "
            f"has no land left (gap {land_delta:.4f} rad). Reduce the dedendum "
            "or the pressure angle."
        )
    use_fillet = min(fillet, 0.35 * land_r * land_delta)
    points: list[tuple[float, float]] = []
    for i in range(teeth):
        tooth = [rot(p, i * pitch_ang) for p in chain]
        if points:
            a0 = math.atan2(points[-1][1], points[-1][0])
            points.extend(_arc_delta(land_r, a0, land_delta, 3))
        if use_fillet > 0 and points:
            land_pt = points[-1]
            ahead = _point_on_land(land_r, math.atan2(tooth[-1][1], tooth[-1][0]), land_delta)
            opening = _fillet_points(land_pt, tooth[0], tooth[1], use_fillet)
            closing = _fillet_points(tooth[-2], tooth[-1], ahead, use_fillet)
            tooth = opening + tooth[1:-1] + closing
        points.extend(tooth)
    a0 = math.atan2(points[-1][1], points[-1][0])
    points.extend(_arc_delta(land_r, a0, land_delta, 3))
    return points


def _point_on_land(radius: float, flank_angle: float, land_delta: float) -> tuple[float, float]:
    ang = flank_angle + land_delta
    return (radius * math.cos(ang), radius * math.sin(ang))


def deflect(points: list[tuple[float, float]], amplitude: float) -> list[tuple[float, float]]:
    """Radial map r -> r + amplitude * cos(2θ). Major axis is +X."""
    out = []
    for x, y in points:
        r = math.hypot(x, y)
        if r < 1e-9:
            out.append((x, y))
            continue
        th = math.atan2(y, x)
        r2 = r + amplitude * math.cos(2.0 * th)
        out.append((r2 * math.cos(th), r2 * math.sin(th)))
    return out


def circle(radius: float, n: int = 90) -> list[tuple[float, float]]:
    return [
        (radius * math.cos(2 * math.pi * i / n), radius * math.sin(2 * math.pi * i / n))
        for i in range(n)
    ]


def ellipse(major: float, minor: float, n: int = 120) -> list[tuple[float, float]]:
    return [
        (major * math.cos(2 * math.pi * i / n), minor * math.sin(2 * math.pi * i / n))
        for i in range(n)
    ]


def flex_outline(sw: StrainWave, fillet: float | None = None) -> list[tuple[float, float]]:
    return gear_outline(
        sw.z_flex,
        sw.module_mm,
        sw.pressure_angle_deg,
        sw.addendum_coef,
        sw.dedendum_coef,
        sw.flank_points,
        internal=False,
        fillet=sw.root_fillet_mm if fillet is None else fillet,
    )


def circ_bore_outline(sw: StrainWave, fillet: float | None = None) -> list[tuple[float, float]]:
    return gear_outline(
        sw.z_circ,
        sw.module_mm,
        sw.pressure_angle_deg,
        sw.addendum_coef,
        sw.dedendum_coef,
        sw.flank_points,
        internal=True,
        fillet=sw.root_fillet_mm if fillet is None else fillet,
    )


def thread_profile(prs: RollerScrew) -> list[tuple[float, float]]:
    """One external ridge in the axial plane. Points are (axial, radial offset).

    Radial offset is from the pitch cylinder, positive outward. Flanks are
    45 degrees, with the crest replaced by an arc of the crown radius when
    that arc fits.
    """
    h = prs.thread_half_depth_mm
    # Half-width of the tooth at the pitch line is pitch/4. The crest flat
    # shrinks by h because each flank runs 45 degrees.
    half_crest = prs.pitch_mm / 4.0 - h
    if half_crest < 0.02:
        half_crest = 0.02
        h = prs.pitch_mm / 4.0 - half_crest
    root = [(-h - half_crest, -h), (-half_crest, h)]
    crest_flat_half = half_crest
    # Crown arc replaces the two flanks plus the flat if the radius is finite.
    # Sample a circular arc from the left pitch-side crest corner area.
    left = ( -half_crest, h)
    right = (half_crest, h)
    crest = _crown_crest(left, right, prs.crown_radius_mm, h)
    return [(-h - half_crest, -h), *crest, (h + half_crest, -h)]


def _crown_crest(
    left: tuple[float, float],
    right: tuple[float, float],
    radius: float,
    height: float,
    n: int = 6,
) -> list[tuple[float, float]]:
    """Arc of the given radius passing through the crest corners and bulging out by a sagitta.

    A large radius (the 12 mm screening crown across a sub-millimetre flat)
    is almost a straight crest. The flanks themselves stay at 45 degrees;
    the crown rounds the crest so the parameter is visible when it is tightened.
    """
    chord = right[0] - left[0]
    if radius <= chord / 2.0 or radius > 500.0:
        return [left, right]
    # Sagitta of a circle through the two crest corners, center below the crest.
    sagitta = radius - math.sqrt(max(0.0, radius * radius - (chord / 2.0) ** 2))
    # Keep the bulge well under the thread depth so the flank angle stays near 45.
    sagitta = min(sagitta, 0.25 * height)
    pts = []
    for i in range(n + 1):
        t = i / n
        x = left[0] + chord * t
        # Parabola matching the sagitta. Same visual result as the shallow arc.
        bulge = 4.0 * sagitta * t * (1.0 - t)
        pts.append((x, left[1] + bulge))
    return pts


def shaft_side_profile(prs: RollerScrew) -> list[tuple[float, float]]:
    """Axial section of the screw blank, (z, radius), for the drawing and the core."""
    z0 = 0.0
    z1 = prs.journal_length_mm
    z2 = z1 + prs.threaded_length
    z3 = z2 + prs.journal_length_mm
    r_j = prs.journal_diameter_mm / 2.0
    r_minor = prs.screw_minor_diameter_mm / 2.0
    return [(z0, 0.0), (z0, r_j), (z1, r_j), (z1, r_minor), (z2, r_minor), (z2, r_j), (z3, r_j), (z3, 0.0)]
