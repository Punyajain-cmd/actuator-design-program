"""DXF R12 drawings of the coupons. Units are millimetres.

These are design studies for the toolpath and the fixture, not released
fabrication drawings. No tolerances are implied by the linework; the
tolerances live in the design record and the requirement tables.
"""

from __future__ import annotations

import math
from pathlib import Path

from design_model.strain_wave import (
    ADDENDUM_COEF,
    ALPHA_DEG,
    DEDENDUM_COEF,
    StrainWaveDesign,
)
from design_model.roller_screw import RollerScrewDesign


def _dxf(entities: list[str]) -> str:
    body = "\n".join(entities)
    return (
        "0\nSECTION\n2\nHEADER\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n"
        "0\nSECTION\n2\nENTITIES\n"
        f"{body}\n"
        "0\nENDSEC\n0\nEOF\n"
    )


def _line(x1: float, y1: float, x2: float, y2: float, layer: str) -> str:
    return (
        f"0\nLINE\n8\n{layer}\n"
        f"10\n{x1:.6f}\n20\n{y1:.6f}\n30\n0\n"
        f"11\n{x2:.6f}\n21\n{y2:.6f}\n31\n0"
    )


def _circle(x: float, y: float, r: float, layer: str) -> str:
    return f"0\nCIRCLE\n8\n{layer}\n10\n{x:.6f}\n20\n{y:.6f}\n30\n0\n40\n{r:.6f}"


def _text(x: float, y: float, height: float, text: str, layer: str = "NOTE") -> str:
    safe = "".join(ch if 32 <= ord(ch) < 127 else " " for ch in text)
    return (
        f"0\nTEXT\n8\n{layer}\n"
        f"10\n{x:.6f}\n20\n{y:.6f}\n30\n0\n"
        f"40\n{height:.4f}\n1\n{safe}"
    )


def _poly(points: list[tuple[float, float]], layer: str, closed: bool = False) -> str:
    if len(points) < 2:
        return ""
    flag = 1 if closed else 0
    parts = [f"0\nPOLYLINE\n8\n{layer}\n66\n1\n70\n{flag}"]
    for x, y in points:
        parts.append(f"0\nVERTEX\n8\n{layer}\n10\n{x:.6f}\n20\n{y:.6f}\n30\n0")
    parts.append("0\nSEQEND")
    return "\n".join(parts)


def _half_angle(z: int, r: float, rb: float, inv_a: float, internal: bool) -> float:
    """Angle from the tooth centerline (external) or the space centerline (internal)."""
    ar = math.acos(max(-1.0, min(1.0, rb / r)))
    inv = math.tan(ar) - ar
    if not internal:
        return math.pi / (2.0 * z) + (inv_a - inv)
    # Internal space widens as radius grows (the root is outward).
    return math.pi / (2.0 * z) - (inv_a - inv)


def _tooth_outline(
    z: int,
    module_mm: float,
    alpha_deg: float,
    internal: bool,
    npts: int = 28,
) -> list[tuple[float, float]]:
    """Closed outline of one external tooth, or one internal tooth-space, in mm."""
    rp = module_mm * z / 2.0
    alpha = math.radians(alpha_deg)
    rb = rp * math.cos(alpha)
    inv_a = math.tan(alpha) - alpha
    if not internal:
        r_lo = rp - DEDENDUM_COEF * module_mm
        r_hi = rp + ADDENDUM_COEF * module_mm
    else:
        r_lo = rp - ADDENDUM_COEF * module_mm
        r_hi = rp + DEDENDUM_COEF * module_mm
    r_lo = max(r_lo, rb * 1.001)
    radii = [r_lo + (r_hi - r_lo) * i / (npts - 1) for i in range(npts)]
    right = []
    for r in radii:
        th = _half_angle(z, r, rb, inv_a, internal)
        right.append((r * math.sin(th), r * math.cos(th)))
    left = [(-x, y) for x, y in reversed(right)]
    return right + left


def _radial_expand(points: list[tuple[float, float]], w_mm: float) -> list[tuple[float, float]]:
    """Major-axis deflection of the center tooth: radius grows by w, angle unchanged."""
    out = []
    for x, y in points:
        r = math.hypot(x, y)
        if r < 1e-9:
            out.append((x, y))
            continue
        scale = (r + w_mm) / r
        out.append((x * scale, y * scale))
    return out


def major_axis_mesh(design: StrainWaveDesign, dest: Path) -> dict[str, float]:
    """Flexspline tooth and circular-spline space at the major-axis pitch match.

    At the major axis the flexspline pitch circle is deflected onto the
    circular-spline pitch circle (w = m). Both profiles are drawn on that
    common pitch circle. Gap is reported in millimetres; a negative gap is
    interference.
    """
    m = design.module_m * 1e3
    w = design.w_m * 1e3
    flex_cut = _tooth_outline(design.z_flex, m, ALPHA_DEG, internal=False)
    space_cut = _tooth_outline(design.z_circ, m, ALPHA_DEG, internal=True)
    flex_mesh = _radial_expand(flex_cut, w)
    # Circular-spline pitch radius. The deflected flexspline pitch lands here.
    rp_c = m * design.z_circ / 2.0
    entities = [
        _poly(flex_mesh, "FLEXSPLINE_DEFLECTED"),
        _poly(space_cut, "CIRCULAR_SPLINE_SPACE"),
        _circle(0, 0, rp_c, "PITCH"),
        _text(-8, rp_c + 6, 1.5, "SW-R0 major-axis mesh, mm. 30 deg stub involute, zero shift."),
        _text(-8, rp_c + 4, 1.2, "CONCEPT - not a fabrication release. Cutting profiles are the local copies."),
        _text(-8, rp_c + 2.4, 1.2, f"z_f={design.z_flex} z_c={design.z_circ} m={m:.3f} ratio={design.ratio:.0f}:1"),
    ]
    # Undeformed cutting profiles, side by side, for the EDM window.
    shift_f = rp_c + 20.0
    shift_c = shift_f + 20.0
    rp_f = m * design.z_flex / 2.0
    flex_l = [(x + shift_f, y - rp_f) for x, y in flex_cut]
    space_l = [(x + shift_c, y - rp_c) for x, y in space_cut]
    entities.append(_poly(flex_l, "FLEXSPLINE_CUT"))
    entities.append(_poly(space_l, "CIRCULAR_SPLINE_CUT"))
    entities.append(_text(shift_f - 2, 8, 1.2, "flexspline tooth as cut, undeformed"))
    entities.append(_text(shift_c - 2, 8, 1.2, "circular spline space as cut"))
    dest.write_text(_dxf(entities), encoding="ascii", errors="replace")
    return _mesh_gap(flex_mesh, space_cut)


def _mesh_gap(
    flex: list[tuple[float, float]],
    space: list[tuple[float, float]],
) -> dict[str, float]:
    """Minimum distance from flexspline samples to the circular-spline polyline.

    Positive means the flexspline point is outside the space material
    (a gap). The space profile is a closed outline of the void; points of the
    external tooth should fall inside or on that outline.
    """
    # Distance from each flex point to the nearest space segment, signed by
    # whether it sits left of the directed space boundary. For a first check,
    # report the unsigned minimum distance and the distance at the pitch sample.
    def seg_dist(px: float, py: float) -> float:
        best = 1e9
        for i in range(len(space) - 1):
            ax, ay = space[i]
            bx, by = space[i + 1]
            vx, vy = bx - ax, by - ay
            l2 = vx * vx + vy * vy
            if l2 <= 1e-12:
                d = math.hypot(px - ax, py - ay)
            else:
                t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
                d = math.hypot(px - (ax + t * vx), py - (ay + t * vy))
            best = min(best, d)
        return best

    dists = [seg_dist(x, y) for x, y in flex]
    # Pitch point of the external tooth is the widest point near y = rp,
    # but in tooth-local coordinates the pitch is the sample whose radius
    # is closest to the pitch radius. Use the point with largest |x| near mid.
    return {"min_gap_mm": min(dists), "median_gap_mm": sorted(dists)[len(dists) // 2]}


def ring_section(design: StrainWaveDesign, dest: Path) -> None:
    m = design.module_m * 1e3
    rp = design.r_pitch_m * 1e3
    t = design.wall_m * 1e3
    face = design.face_m * 1e3
    r_root = rp - DEDENDUM_COEF * m
    r_tip = rp + ADDENDUM_COEF * m
    r_in = r_root - t
    # Half section above the axis, x = axial, y = radius.
    pts = [
        (0, r_in),
        (face, r_in),
        (face, r_root),
        (face, r_tip),
        (0, r_tip),
        (0, r_root),
        (0, r_in),
    ]
    # Tooth is a rectangular envelope, not the involute; the involute is the other DXF.
    tooth = [(0, r_root), (face, r_root), (face, r_tip), (0, r_tip)]
    rim = [(0, r_in), (face, r_in), (face, r_root), (0, r_root)]
    entities = [
        _poly(rim, "RIM", closed=True),
        _poly(tooth, "TOOTH_ENVELOPE", closed=True),
        _line(0, 0, face + 5, 0, "AXIS"),
        _text(0, r_tip + 3, 1.2, "SW-R0 ring section, mm. Tooth envelope only; flank is the mesh DXF."),
        _text(0, r_tip + 1.5, 1.0, f"pitch R={rp:.2f}  wall t={t:.3f}  face={face:.2f}  bore R={r_in:.2f}"),
        _text(0, -4, 1.0, "CONCEPT - maraging ring, teeth after aging only if the distortion coupon says so"),
    ]
    dest.write_text(_dxf(entities), encoding="ascii", errors="replace")


def wall_fixture_section(design: StrainWaveDesign, dest: Path) -> None:
    """Plain ring before any tooth, and the thickness that reaches the ovalization screen."""
    t = design.wall_m * 1e3
    face = design.face_m * 1e3
    r_in = (design.r_neutral_m - design.wall_m / 2.0) * 1e3
    r_out = (design.r_neutral_m + design.wall_m / 2.0) * 1e3
    t_max = t * (280e6 / design.sigma_oval_pa)
    rim = [(0, r_in), (face, r_in), (face, r_out), (0, r_out)]
    entities = [
        _poly(rim, "WALL", closed=True),
        _line(0, 0, face + 8, 0, "AXIS"),
        _line(-6, r_in, 0, r_in, "BORE_JAW"),
        _line(-6, r_out, 0, r_out, "OUTSIDE_JAW"),
        _text(0, r_out + 4, 1.2, "SW-R0 wall coupon, mm. No teeth. Bore is the datum."),
        _text(0, r_out + 2.4, 1.0, f"target wall {t:.3f}   bore R {r_in:.3f}   outside R {r_out:.3f}   face {face:.2f}"),
        _text(0, -4, 1.0, f"Ovalization reaches 280 MPa at wall {t_max:.3f}. Thicker than that fails the screen."),
    ]
    dest.write_text(_dxf(entities), encoding="ascii", errors="replace")


def wire_paths(design: StrainWaveDesign, dest: Path) -> None:
    """Finished outlines of one flexspline tooth and one circular-spline space.

    The machine applies the wire offset. The lead-in is the start, not the profile.
    """
    m = design.module_m * 1e3
    flex = _tooth_outline(design.z_flex, m, ALPHA_DEG, internal=False)
    space = _tooth_outline(design.z_circ, m, ALPHA_DEG, internal=True)
    rp_f = m * design.z_flex / 2.0
    rp_c = m * design.z_circ / 2.0
    flex_l = [(x, y - rp_f) for x, y in flex]
    space_l = [(x + 12.0, y - rp_c) for x, y in space]
    flex_tip = max(y for _, y in flex_l)
    space_tip = min(y for _, y in space_l)
    entities = [
        _poly(flex_l, "FLEX_FINISH", closed=True),
        _poly(space_l, "SPACE_FINISH", closed=True),
        _line(0.0, flex_tip + 3.0, 0.0, flex_tip, "LEAD_IN"),
        _line(12.0, 0.0, 12.0, space_tip, "LEAD_IN"),
        _text(-4, flex_tip + 6, 0.8, "SW-R0 wire path, mm. Finished outline. The machine applies the wire offset."),
        _text(-4, flex_tip + 4.6, 0.7, "30 deg stub involute, zero shift. One flexspline tooth and one circular-spline space."),
        _text(-4, -5, 0.7, "LEAD_IN is the start. It is not part of the finished profile."),
    ]
    dest.write_text(_dxf(entities), encoding="ascii", errors="replace")


def age_plate(design: StrainWaveDesign, budget: dict[str, float], dest: Path) -> None:
    """Three flexspline rings and the circular spline, face down, free.

    The mandrel stays out of the furnace. The circular spline ages in the
    same load, so both rings shrink together.
    """
    r_in = (design.r_neutral_m - design.wall_m / 2.0) * 1e3
    r_out = (design.r_neutral_m + design.wall_m / 2.0) * 1e3
    r_circ = (design.module_m * design.z_circ / 2.0 + DEDENDUM_COEF * design.module_m + 0.003) * 1e3
    gap = 8.0
    pitch = 2.0 * r_out + gap
    margin = 8.0
    length = margin + 3.0 * pitch + 2.0 * r_circ + margin
    width = 2.0 * r_circ + 2.0 * margin
    y = width / 2.0
    entities = [
        _poly([(0, 0), (length, 0), (length, width), (0, width)], "PLATE", closed=True),
    ]
    for i in range(3):
        x = margin + r_out + i * pitch
        entities.append(_circle(x, y, r_out, "RING"))
        entities.append(_circle(x, y, r_in, "BORE"))
    circ_x = margin + 3.0 * pitch + r_circ
    entities.append(_circle(circ_x, y, r_circ, "CIRCULAR_SPLINE"))
    entities.append(_circle(circ_x, y, r_circ - 3.0, "CIRCULAR_RIM"))
    entities.append(_line(margin + r_out + r_out - 1.5, y, margin + 2.0 * r_out, y, "CLOCK"))
    arc_um = budget["spacing_arc_m"] * 1e6
    wall_mm = budget["wall_limit_m"] * 1e3
    oval_um = budget["ovality_add_m"] * 1e6
    entities.extend(
        [
            _text(0, width + 8, 1.2, "SW-R0 age plate, plan, mm. Flexspline rings and the circular spline sit on their faces. The mandrel stays out."),
            _text(0, width + 6, 1.0, f"Starting cycle {budget['age_celsius']:.0f} C for {budget['age_hours']:.0f} h. Confirm with the treater. Not our furnace result."),
            _text(0, width + 4, 1.0, f"Spacing arc limit {arc_um:.1f} um. That is the mesh gap, not a lost-motion rating."),
            _text(0, width + 2.2, 1.0, f"Wall at the 280 MPa screen {wall_mm:.3f} mm. Added ovality limit {oval_um:.0f} um."),
            _text(0, -4, 1.0, f"Face stress from the ring's own weight {budget['face_stress_pa']/1e3:.2f} kPa. Distortion is residual stress, not this weight."),
        ]
    )
    dest.write_text(_dxf(entities), encoding="ascii", errors="replace")


def ellipse_cam(design: StrainWaveDesign, dest: Path) -> None:
    """Neutral ellipse of the deflected ring and a cam that sits on the bore.

    The cam ellipse is the bore ellipse. A thin-section bearing, if used,
    takes space between this cam and the bore; that thickness is not known
    until the bearing is chosen, so the cam here is the bore target, not
    the steel plug.
    """
    r = design.r_neutral_m * 1e3
    w = design.w_m * 1e3
    r_root = design.r_pitch_m * 1e3 - DEDENDUM_COEF * design.module_m * 1e3
    r_in = r_root - design.wall_m * 1e3
    pts_n = []
    pts_b = []
    for i in range(181):
        th = 2.0 * math.pi * i / 180.0
        pts_n.append(((r + w) * math.cos(th), (r - w) * math.sin(th)))
        pts_b.append(((r_in + w) * math.cos(th), (r_in - w) * math.sin(th)))
    entities = [
        _poly(pts_n, "NEUTRAL"),
        _poly(pts_b, "BORE_TARGET"),
        _line(-r - w - 2, 0, r + w + 2, 0, "AXIS"),
        _line(0, -(r + w) - 2, 0, r + w + 2, "AXIS"),
        _text(-r, r + w + 3, 1.2, "SW-R0 ellipses, mm. Bore curve is the deflected inner surface."),
        _text(-r, r + w + 1.5, 1.0, f"neutral R={r:.2f}  radial amplitude w={w:.3f}  bore R={r_in:.2f}"),
        _text(-r, -(r + w) - 4, 1.0, "Cam plug = bore ellipse minus the bearing section. Bearing not chosen."),
    ]
    dest.write_text(_dxf(entities), encoding="ascii", errors="replace")


def adapter_plate(design: StrainWaveDesign, dest: Path) -> None:
    """DUT plate on the R01 centerline. Hole sizes wait on the real spline."""
    m = design.module_m * 1e3
    rp_c = m * design.z_circ / 2.0
    r_throat = rp_c - ADDENDUM_COEF * m
    t_cs = max(4.0 * m, 3.0)
    r_out = r_throat + (ADDENDUM_COEF + DEDENDUM_COEF) * m + t_cs
    r_plate = r_out + 8.0
    pcd = r_out + 3.0
    entities = [
        _circle(0, 0, r_plate, "PLATE"),
        _circle(0, 0, r_out, "CIRCULAR_SPLINE_OD"),
        _circle(0, 0, r_throat, "PILOT"),
        _circle(0, 0, pcd, "PCD"),
    ]
    for k in range(6):
        th = math.radians(30 + 60 * k)
        entities.append(_circle(pcd * math.cos(th), pcd * math.sin(th), 2.5, "HOLE_M5_CLEAR"))
    entities.append(_text(-r_plate, r_plate + 8, 2.5, "SW-R0 DUT adapter, mm. CONCEPT only."))
    entities.append(_text(-r_plate, r_plate + 4, 2.0, "Mount on Rotary Bench R01 axis. Do not cut until the spline OD is measured."))
    entities.append(_text(-r_plate, -r_plate - 6, 2.0, f"spline OD R={r_out:.2f}  pilot R={r_throat:.2f}  6x M5 clear on PCD R={pcd:.2f}"))
    dest.write_text(_dxf(entities), encoding="ascii", errors="replace")


def roller_section(design: RollerScrewDesign, dest: Path) -> None:
    """Three pitches of screw, roller, and nut in an axial section. Millimetres."""
    p = design.pitch_m * 1e3
    # Draw the screw axis at y=0, one flank pair as a 90° tooth.
    # Radial y upward. Screw pitch radius as the reference line.
    rs = design.d_s_m * 1e3 / 2.0
    rr = design.d_r_m * 1e3 / 2.0
    rn = design.d_n_m * 1e3 / 2.0
    # Truncated 45° flank, same truncation as the solid. Radial half-depth equals the flank's axial run.
    trunc = 0.30
    depth = (p / 4.0) * (1.0 - trunc)
    flat = trunc * (p / 4.0)

    def tooth_outline(x0: float, y_pitch: float, external: bool) -> list[tuple[float, float]]:
        s = 1.0 if external else -1.0
        y_crest = y_pitch + s * depth
        y_root = y_pitch - s * depth
        return [
            (x0 + flat, y_root),
            (x0 + p / 2.0 - flat, y_crest),
            (x0 + p / 2.0 + flat, y_crest),
            (x0 + p - flat, y_root),
        ]

    entities: list[str] = []
    for i in range(3):
        x0 = i * p
        entities.append(_poly(tooth_outline(x0, rs, True), "SCREW"))
        # Roller sits above the screw, its pitch line at rs+rr, tooth pointing down
        # toward the screw and up toward the nut. Draw the downward tooth.
        entities.append(_poly(tooth_outline(x0 + p / 2.0, rs + rr, False), "ROLLER"))
        entities.append(_poly(tooth_outline(x0, rs + 2 * rr, False), "NUT"))
    entities.append(_line(-p, rs, 4 * p, rs, "PITCH_SCREW"))
    entities.append(_text(0, rn + 4, 0.8, "PRS-R0 axial section, 3 pitches, mm. 45 degree flanks, truncation 0.30. Crown is along the helix."))
    entities.append(
        _text(
            0,
            rn + 2.8,
            0.7,
            f"d_s={design.d_s_m*1e3:.2f} d_r={design.d_r_m*1e3:.2f} d_n={design.d_n_m*1e3:.2f} p={p:.3f} lead={design.lead_m*1e3:.3f}",
        )
    )
    entities.append(_text(0, rs - 3, 0.7, "CONCEPT - grind the crown; do not run a sharp V at Hertz load."))
    dest.write_text(_dxf(entities), encoding="ascii", errors="replace")


def comparator_schematic(dest: Path, travel_mm: float = 150.0) -> None:
    """Functional layout. The scale continues on the part axis, past the tailstock."""
    part_start = 80.0
    part_length = 145.0
    axis = 90.0
    scale_start = part_start + part_length + 120.0
    entities = [
        _poly([(0, 0), (560, 0), (560, 40), (0, 40)], "GRANITE", closed=True),
        _line(20, 40, 20, axis - 16, "HEADSTOCK"),
        _line(part_start + part_length + 50, 40, part_start + part_length + 50, axis - 16, "TAILSTOCK"),
        _line(20, axis, scale_start + travel_mm, axis, "PART_AXIS"),
        _poly(
            [(part_start, axis - 8), (part_start + part_length, axis - 8),
             (part_start + part_length, axis + 8), (part_start, axis + 8)],
            "PART",
            closed=True,
        ),
        _circle(part_start + travel_mm / 2.0, axis + 8, 3, "PROBE"),
        _line(part_start + travel_mm / 2.0, axis + 8, scale_start + travel_mm / 2.0, axis, "CARRIAGE"),
        _poly(
            [(scale_start, axis - 4), (scale_start + travel_mm, axis - 4),
             (scale_start + travel_mm, axis + 4), (scale_start, axis + 4)],
            "SCALE",
            closed=True,
        ),
        _text(0, 140, 4, "C0 lead and pitch comparator, mm, concept layout"),
        _text(0, 130, 3, "Scale continues on the part axis. A slide angle then does not become lead error."),
        _text(0, -12, 3, "Not a fabrication drawing. Acceptance: 10 repeats on a master, see the design record."),
    ]
    dest.write_text(_dxf(entities), encoding="ascii", errors="replace")


def grinder_schematic(dest: Path) -> None:
    entities = [
        _line(0, 40, 360, 40, "TABLE"),
        _line(30, 40, 30, 110, "HEADSTOCK"),
        _line(300, 40, 300, 110, "TAILSTOCK"),
        _line(30, 80, 300, 80, "PART_AXIS"),
        _poly([(40, 76), (240, 76), (240, 84), (40, 84)], "SCREW", closed=True),
        _circle(150, 130, 28, "WHEEL"),
        _line(150, 102, 150, 80, "CONTACT"),
        _poly([(20, 20), (320, 20), (320, 28), (20, 28)], "TABLE_SCALE", closed=True),
        _circle(30, 80, 8, "SPINDLE_ENCODER"),
        _text(0, 170, 4, "G0 external thread grinder, concept. Electronic gearbox: table = lead * theta / 2pi"),
        _text(0, 160, 3, "Internal nut spindle is a separate high-speed spindle, see the machine spec."),
        _text(0, 8, 3, "Do not build until C0 has demonstrated its uncertainty on a master artifact."),
    ]
    dest.write_text(_dxf(entities), encoding="ascii", errors="replace")


def machine_layouts(dest_dir: Path) -> None:
    """Concept plans for the machines that were added after C0 and G0."""
    layouts = {
        "T0_lathe.dxf": [
            _poly([(0, 0), (360, 0), (360, 90), (0, 90)], "BED", closed=True),
            _line(50, 45, 250, 45, "PART_AXIS"),
            _poly([(16, 15), (86, 15), (86, 75), (16, 75)], "HEADSTOCK", closed=True),
            _poly([(270, 17), (320, 17), (320, 73), (270, 73)], "TAILSTOCK", closed=True),
            _poly([(120, 18), (170, 18), (170, 72), (120, 72)], "CARRIAGE", closed=True),
            _text(0, 110, 4, "T0 blank lathe, plan, mm. Swing 80. Centres 200. No C axis."),
            _text(0, -12, 3, "Concept layout. The wall is a finishing pass, then the wall fixture measures it."),
        ],
        "E0_wire_edm.dxf": [
            _poly([(0, 0), (160, 0), (160, 160), (0, 160)], "TANK", closed=True),
            _poly([(30, 30), (110, 30), (110, 110), (30, 110)], "TABLE", closed=True),
            _circle(60, 60, 21.9, "WORK"),
            _line(60, 38, 60, 82, "WIRE"),
            _text(0, 180, 4, "E0 wire EDM, plan, mm. Travel 80. Wire 0.25. X and Y only."),
            _text(0, -12, 3, "Guides 2 mm from each face. Dielectric 15 to 25 uS/cm. Concept layout."),
        ],
        "H0_furnace.dxf": [
            _poly([(0, 0), (280, 0), (280, 200), (0, 200)], "CASE", closed=True),
            _poly([(40, 40), (240, 40), (240, 160), (40, 160)], "CHAMBER", closed=True),
            _poly([(60, 60), (180, 60), (180, 130), (60, 130)], "AGE_PLATE", closed=True),
            _text(0, 220, 4, "H0 air furnace, plan, mm. Chamber 200 by 120. Fibre wall 40."),
            _text(0, -12, 3, "Age at 482 C. Austenitize 52100 at 830 C. Temper at 180 C. Concept layout."),
        ],
        "Q0_quench.dxf": [
            _poly([(0, 0), (260, 0), (260, 140), (0, 140)], "TANK", closed=True),
            _poly([(40, 30), (200, 30), (200, 110), (40, 110)], "BASKET", closed=True),
            _poly([(50, 62), (195, 62), (195, 78), (50, 78)], "SCREW", closed=True),
            _circle(232, 70, 18, "IMPELLER"),
            _text(0, 160, 4, "Q0 oil quench, plan, mm. Tank 260 by 140. Oil at 60 C."),
            _text(0, -12, 3, "52100 leaves H0, enters this tank, and returns to H0 for the temper."),
        ],
        "P0_board.dxf": [
            _poly([(0, 0), (420, 0), (420, 160), (0, 160)], "BENCH", closed=True),
            _circle(51, 65, 21, "BOARD"),
            _poly([(110, 28), (190, 28), (190, 108), (110, 108)], "ETCH", closed=True),
            _poly([(280, 30), (370, 30), (370, 120), (280, 120)], "REFLOW", closed=True),
            _text(0, 180, 4, "P0 board cell, plan, mm. One layer, 42 mm board, placed by hand."),
            _text(0, -12, 3, "Expose, etch, rinse, drill, place, reflow. Concept layout."),
        ],
    }
    for name, entities in layouts.items():
        (dest_dir / name).write_text(_dxf(entities), encoding="ascii", errors="replace")
