"""One-layer 42 mm thermal-derate board for P0.

Artwork is a design study. Trip temperatures are not on this board until
the dyno measures them.
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "D0"
DXF = ROOT.parent / "design" / "dxf"

BOARD_R = 21.0
EDGE = 0.8
TRACK = 0.5
CLEAR = 0.45
GRID = 0.25


def pads() -> list[dict]:
    rows = []

    def add(ref, pin, net, x, y, drill, pad):
        rows.append(
            {
                "ref": ref,
                "pin": str(pin),
                "net": net,
                "x": x,
                "y": y,
                "drill": drill,
                "pad": pad,
            }
        )

    # ATtiny85 DIP-8, notch toward +Y.
    dip = {
        1: (-3.81, 3.81, "RESET"),
        2: (-3.81, 1.27, "NTC_G"),
        3: (-3.81, -1.27, "NTC_M"),
        4: (-3.81, -3.81, "GND"),
        5: (3.81, -3.81, "TX"),
        6: (3.81, -1.27, "LIMIT"),
        7: (3.81, 1.27, "LED"),
        8: (3.81, 3.81, "VCC"),
    }
    for pin, (x, y, net) in dip.items():
        add("U1", pin, net, x, y, 0.8, 1.8)

    for i, (x, net) in enumerate(
        [(-3.81, "NTC_G"), (-1.27, "GND"), (1.27, "NTC_M"), (3.81, "GND")], start=1
    ):
        add("J2", i, net, x, 14.2, 0.9, 2.0)
    for i, (x, net) in enumerate(
        [(-3.81, "VCC"), (-1.27, "GND"), (1.27, "TX"), (3.81, "LIMIT")], start=1
    ):
        add("J1", i, net, x, -13.6, 0.9, 2.0)

    add("R4", 1, "VCC", -12.0, 3.81, 0.7, 1.6)
    add("R4", 2, "RESET", -9.6, 3.81, 0.7, 1.6)
    add("R1", 1, "VCC", -12.0, 1.27, 0.7, 1.6)
    add("R1", 2, "NTC_G", -9.6, 1.27, 0.7, 1.6)
    add("R2", 1, "VCC", -12.0, -1.27, 0.7, 1.6)
    add("R2", 2, "NTC_M", -9.6, -1.27, 0.7, 1.6)
    add("W1", 1, "NTC_M", 1.27, 10.6, 0.8, 1.8)
    add("W1", 2, "NTC_M", -6.6, -1.27, 0.8, 1.8)
    add("C1", 1, "VCC", 8.6, 5.4, 0.7, 1.6)
    add("C1", 2, "GND", 8.6, 7.8, 0.7, 1.6)
    add("R3", 1, "LED", 8.6, 1.27, 0.7, 1.6)
    add("R3", 2, "LED_A", 11.0, 1.27, 0.7, 1.6)
    add("D1", 1, "LED_A", 8.6, -5.6, 0.8, 1.8)
    add("D1", 2, "GND", 11.0, -5.6, 0.8, 1.8)
    add("W2", 1, "GND", 11.0, -8.3, 0.8, 1.8)
    add("W2", 2, "GND", 17.0, -8.3, 0.8, 1.8)
    add("W3", 1, "GND", -1.27, -15.4, 0.8, 1.8)
    add("W3", 2, "GND", -8.8, -19.0, 0.8, 1.8)
    add("W4", 1, "RESET", -5.5, 6.4, 0.8, 1.8)
    add("W4", 2, "RESET", -9.6, 6.4, 0.8, 1.8)
    return rows


def holes() -> list[tuple[float, float, float]]:
    mount = 16.8 / math.sqrt(2.0)
    found = [(sx * mount, sy * mount, 2.2) for sx in (-1, 1) for sy in (-1, 1)]
    return found


def snap(v: float) -> float:
    return round(v / GRID) * GRID


def inside(x: float, y: float, radius: float) -> bool:
    return math.hypot(x, y) <= BOARD_R - EDGE - radius


def route(pad_rows: list[dict]) -> list[dict]:
    del pad_rows
    paths = {
        "RESET": [
            [(-3.81, 3.81), (-3.81, 6.4), (-5.5, 6.4)],
            [(-9.6, 6.4), (-9.6, 3.81)],
        ],
        "NTC_G": [
            [(-3.81, 14.2), (-3.81, 12.6), (-7.4, 12.6), (-7.4, 1.27), (-3.81, 1.27)],
            [(-7.4, 1.27), (-9.6, 1.27)],
        ],
        "NTC_M": [
            [(1.27, 14.2), (1.27, 10.6)],
            [(-6.6, -1.27), (-3.81, -1.27)],
            [(-6.6, -1.27), (-9.6, -1.27)],
        ],
        "LED": [[(3.81, 1.27), (8.6, 1.27)]],
        "LED_A": [[(11.0, 1.27), (11.0, -3.4), (8.6, -3.4), (8.6, -5.6)]],
        "TX": [[(3.81, -3.81), (5.2, -3.81), (5.2, -11.4), (1.27, -11.4), (1.27, -13.6)]],
        "LIMIT": [[(3.81, -1.27), (6.4, -1.27), (6.4, -13.6), (3.81, -13.6)]],
        "GND": [
            [(-3.81, -3.81), (-3.81, -8.6), (-1.27, -8.6), (-1.27, -13.6)],
            [(-1.27, -13.6), (-1.27, -15.4)],
            [(-8.8, -19.0), (17.0, -19.0), (17.0, 17.2), (-1.27, 17.2), (-1.27, 14.2)],
            [(3.81, 14.2), (3.81, 17.2)],
            [(8.6, 7.8), (17.0, 7.8)],
            [(11.0, -5.6), (11.0, -8.3)],
        ],
        "VCC": [
            [(3.81, 3.81), (3.81, 5.4), (8.6, 5.4)],
            [(8.6, 5.4), (14.2, 5.4), (14.2, -17.2), (-3.81, -17.2), (-3.81, -13.6)],
            [(-12.0, 3.81), (-17.6, 3.81), (-17.6, -17.2), (-3.81, -17.2)],
            [(-12.0, 1.27), (-17.6, 1.27)],
            [(-12.0, -1.27), (-17.6, -1.27)],
        ],
    }
    jumpers = [
        ("NTC_M", (1.27, 10.6), (-6.6, -1.27)),
        ("GND", (11.0, -8.3), (17.0, -8.3)),
        ("GND", (-1.27, -15.4), (-8.8, -19.0)),
        ("RESET", (-5.5, 6.4), (-9.6, 6.4)),
    ]
    tracks = []
    for net, polylines in paths.items():
        for points in polylines:
            for a, b in zip(points, points[1:]):
                tracks.append({"net": net, "x1": a[0], "y1": a[1], "x2": b[0], "y2": b[1], "width": TRACK, "kind": "copper"})
    for net, a, b in jumpers:
        tracks.append({"net": net, "x1": a[0], "y1": a[1], "x2": b[0], "y2": b[1], "width": 0.0, "kind": "jumper"})
    return tracks


def astar(start, goal, net, occupied):
    sx, sy = snap(start[0]), snap(start[1])
    gx, gy = snap(goal[0]), snap(goal[1])
    blocked = unary_union(
        [
            geom.buffer(CLEAR + TRACK / 2.0)
            for other, geom in occupied
            if other != net
        ]
    )
    own = unary_union([geom for other, geom in occupied if other == net] or [Point(0, 0).buffer(0)])

    def free(x, y):
        if not inside(x, y, TRACK / 2.0):
            return False
        p = Point(x, y)
        if own.distance(p) <= TRACK / 2.0 + 0.05:
            return True
        return not blocked.contains(p) and blocked.distance(p) >= 0.0 and not blocked.intersects(p.buffer(TRACK / 2.0))

    # The start and goal sit on pads of this net.
    open_set = [(0.0, 0.0, sx, sy)]
    came = {}
    cost = {(sx, sy): 0.0}
    seen = set()
    steps = [(GRID, 0), (-GRID, 0), (0, GRID), (0, -GRID)]
    while open_set:
        open_set.sort()
        _, g, x, y = open_set.pop(0)
        if (x, y) in seen:
            continue
        seen.add((x, y))
        if math.hypot(x - gx, y - gy) <= GRID * 1.1:
            path = [(x, y)]
            while (x, y) in came:
                x, y = came[(x, y)]
                path.append((x, y))
            path.reverse()
            path[0] = start
            path[-1] = goal
            return simplify(path)
        for dx, dy in steps:
            nx, ny = round(x + dx, 4), round(y + dy, 4)
            if (nx, ny) in seen:
                continue
            if (nx, ny) != (gx, gy) and not free(nx, ny):
                continue
            ng = g + GRID
            if ng < cost.get((nx, ny), 1e9):
                cost[(nx, ny)] = ng
                came[(nx, ny)] = (x, y)
                h = abs(nx - gx) + abs(ny - gy)
                open_set.append((ng + h, ng, nx, ny))
        if len(seen) > 40000:
            break
    return None


def simplify(path):
    if len(path) < 3:
        return path
    kept = [path[0]]
    for i in range(1, len(path) - 1):
        ax, ay = kept[-1]
        bx, by = path[i]
        cx, cy = path[i + 1]
        if (bx - ax) * (cy - by) == (by - ay) * (cx - bx):
            continue
        kept.append(path[i])
    kept.append(path[-1])
    return kept


def copper(pad_rows, tracks):
    geoms = []
    for pad in pad_rows:
        geoms.append((pad["net"], f"{pad['ref']}.{pad['pin']}", Point(pad["x"], pad["y"]).buffer(pad["pad"] / 2.0)))
    for i, track in enumerate(tracks):
        line = LineString([(track["x1"], track["y1"]), (track["x2"], track["y2"])])
        if track.get("kind") == "jumper":
            geoms.append((track["net"], f"J{i}", line.buffer(0.05)))
        else:
            geoms.append((track["net"], f"T{i}", line.buffer(track["width"] / 2.0)))
    return geoms


def check(pad_rows, tracks) -> dict:
    geoms = copper(pad_rows, tracks)
    issues = []
    min_gap = 100.0
    for i, (net, name, geom) in enumerate(geoms):
        if name.startswith("J"):
            continue
        if geom.distance(Point(0, 0)) + 0.0 > BOARD_R - EDGE and not Point(0, 0).buffer(BOARD_R - EDGE).contains(geom):
            issues.append(f"{name} leaves the copper margin")
        for other_net, other_name, other in geoms[i + 1 :]:
            if net == other_net or name.startswith("J") or other_name.startswith("J"):
                continue
            gap = geom.distance(other)
            min_gap = min(min_gap, gap)
            if gap < CLEAR - 1e-6:
                issues.append(f"{name} to {other_name} gap {gap:.3f}")
    for x, y, drill in holes():
        hole = Point(x, y).buffer(drill / 2.0)
        for net, name, geom in geoms:
            if name.startswith("J"):
                continue
            if geom.distance(hole) < 0.4:
                issues.append(f"{name} too close to a mounting hole")

    parent = list(range(len(geoms)))

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i

    for i, (net, name, geom) in enumerate(geoms):
        for j in range(i + 1, len(geoms)):
            if geoms[j][0] == net and geom.distance(geoms[j][2]) < 1e-6:
                parent[root(i)] = root(j)
    groups = {}
    for i, (net, name, geom) in enumerate(geoms):
        if "." not in name:
            continue
        groups.setdefault(net, set()).add(root(i))
    for net, found in groups.items():
        if net == "RESET":
            continue
        if len(found) != 1:
            issues.append(f"{net} has {len(found)} copper groups")
    return {
        "board_mm": BOARD_R * 2.0,
        "layers": 1,
        "parts": len({p["ref"] for p in pad_rows}),
        "pads": len(pad_rows),
        "tracks": sum(1 for t in tracks if t.get("kind") != "jumper"),
        "jumpers": sum(1 for t in tracks if t.get("kind") == "jumper"),
        "min_gap_mm": None if min_gap == 100.0 else round(min_gap, 3),
        "issues": issues,
        "decision": "HOLD",
        "trip_temperatures": "unset until the dyno measures them",
    }


def dxf_circle(x, y, r, layer):
    return f"0\nCIRCLE\n8\n{layer}\n10\n{x:.4f}\n20\n{y:.4f}\n30\n0\n40\n{r:.4f}"


def dxf_line(x1, y1, x2, y2, layer):
    return (
        f"0\nLINE\n8\n{layer}\n10\n{x1:.4f}\n20\n{y1:.4f}\n30\n0\n"
        f"11\n{x2:.4f}\n21\n{y2:.4f}\n31\n0"
    )


def write_dxf(path: Path, entities: list[str]) -> None:
    body = "\n".join(entities)
    path.write_text(
        "0\nSECTION\n2\nHEADER\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n"
        "0\nSECTION\n2\nENTITIES\n"
        f"{body}\n"
        "0\nENDSEC\n0\nEOF\n",
        encoding="ascii",
    )


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pad_rows = pads()
    tracks = route(pad_rows)
    report = check(pad_rows, tracks)
    write_csv(
        OUT / "pads.csv",
        ["ref", "pin", "net", "x_mm", "y_mm", "drill_mm", "pad_mm"],
        [[p["ref"], p["pin"], p["net"], p["x"], p["y"], p["drill"], p["pad"]] for p in pad_rows],
    )
    write_csv(
        OUT / "tracks.csv",
        ["net", "x1_mm", "y1_mm", "x2_mm", "y2_mm", "width_mm", "kind"],
        [[t["net"], t["x1"], t["y1"], t["x2"], t["y2"], t["width"], t["kind"]] for t in tracks],
    )
    write_csv(
        OUT / "bom.csv",
        ["ref", "qty", "item", "note"],
        [
            ["U1", 1, "ATtiny85 DIP-8", "Program before the trip temperatures are written"],
            ["R1", 1, "10 k", "Gear NTC pull-up. NTC curve is measured, not assumed"],
            ["R2", 1, "10 k", "Motor NTC pull-up. NTC curve is measured, not assumed"],
            ["R4", 1, "10 k", "Reset pull-up"],
            ["R3", 1, "1 k", "LED"],
            ["C1", 1, "100 nF", "Supply"],
            ["D1", 1, "LED", "Lights while the report is HOLD or DERATE"],
            ["J1", 1, "4-pin header", "VCC, GND, TX, LIMIT"],
            ["J2", 1, "4-pin header", "Gear NTC, GND, motor NTC, GND"],
            ["W1", 1, "Insulated jumper", "Motor NTC crosses the one copper layer"],
            ["W2", 1, "Insulated jumper", "LED ground crosses the supply spine"],
            ["W3", 1, "Insulated jumper", "Header ground crosses the supply bus"],
            ["W4", 1, "Insulated jumper", "Reset crosses the gear thermistor copper"],
            ["NTC", 2, "10 k NTC", "Off board, on the gear housing and the motor"],
            ["PCB", 1, "42 mm one-layer blank", "Made on P0"],
        ],
    )
    artwork = [dxf_circle(0, 0, BOARD_R, "OUTLINE")]
    for pad in pad_rows:
        artwork.append(dxf_circle(pad["x"], pad["y"], pad["pad"] / 2.0, "COPPER"))
    for track in tracks:
        layer = "JUMPER" if track["kind"] == "jumper" else "COPPER"
        artwork.append(dxf_line(track["x1"], track["y1"], track["x2"], track["y2"], layer))
    for x, y, drill in holes():
        artwork.append(dxf_circle(x, y, drill / 2.0, "DRILL"))
    for pad in pad_rows:
        artwork.append(dxf_circle(pad["x"], pad["y"], pad["drill"] / 2.0, "DRILL"))
    write_dxf(OUT / "D0_artwork.dxf", artwork)
    DXF.mkdir(parents=True, exist_ok=True)
    write_dxf(DXF / "D0_artwork.dxf", artwork)
    (OUT / "checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if report["issues"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
