"""Render preview images of FreeCAD models.

Run with FreeCAD's Python:
    python CAD/render_previews.py CAD/FreeCAD site/images 37 39
"""
import json
import sys
from pathlib import Path

import FreeCAD as App
import numpy as np

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
codes = sys.argv[3:]


def render(tris, cols, path, w=960, h=640):
    from PIL import Image
    # Isometric view.
    az, el = np.radians(-50), np.radians(28)
    rz = np.array([[np.cos(az), -np.sin(az), 0], [np.sin(az), np.cos(az), 0], [0, 0, 1]])
    rx = np.array([[1, 0, 0], [0, np.cos(el - np.pi / 2), -np.sin(el - np.pi / 2)], [0, np.sin(el - np.pi / 2), np.cos(el - np.pi / 2)]])
    v = tris @ (rx @ rz).T
    lo, hi = v.reshape(-1, 3).min(0), v.reshape(-1, 3).max(0)
    s = min((w - 80) / (hi[0] - lo[0]), (h - 80) / (hi[1] - lo[1]))
    c = (lo + hi) / 2
    p = np.empty_like(v)
    p[..., 0] = (v[..., 0] - c[0]) * s + w / 2
    p[..., 1] = h / 2 - (v[..., 1] - c[1]) * s
    p[..., 2] = v[..., 2]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    light = np.array([-0.4, 0.6, 0.7])
    light /= np.linalg.norm(light)
    shade = 0.45 + 0.55 * np.abs(n @ light)
    img = np.full((h, w, 3), 255.0)
    zb = np.full((h, w), -np.inf)
    for t, col, sh in zip(p, cols, shade):
        x0, y0 = np.floor(t[:, :2].min(0)).astype(int)
        x1, y1 = np.ceil(t[:, :2].max(0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w - 1), min(y1, h - 1)
        if x1 < x0 or y1 < y0:
            continue
        (ax, ay, az_), (bx, by, bz), (cx, cy, cz) = t
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-9:
            continue
        ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1] + 0.5
        l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
        l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
        l3 = 1 - l1 - l2
        inside = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
        z = l1 * az_ + l2 * bz + l3 * cz
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        m = inside & (z > sub)
        sub[m] = z[m]
        img[y0:y1 + 1, x0:x1 + 1][m] = col * sh
    Image.fromarray(img.astype(np.uint8)).save(path, optimize=True)


for code in codes:
    fc = next(src.glob(code + "_*.FCStd"))
    colors = json.loads(fc.with_suffix(".json").read_text())
    doc = App.openDocument(str(fc))
    tris, cols = [], []
    for name, hexc in colors.items():
        obj = doc.getObject(name)
        if obj is None or obj.Shape.isNull() or not obj.Shape.Solids:
            continue
        size = obj.Shape.BoundBox.DiagonalLength
        pts, faces = obj.Shape.tessellate(max(0.05, size / 150))
        pts = np.array([[q.x, q.y, q.z] for q in pts])
        t = pts[np.array(faces)]
        tris.append(t)
        rgb = np.array([int(hexc[i:i + 2], 16) for i in (0, 2, 4)], float)
        cols.append(np.repeat(rgb[None], len(t), 0))
    render(np.concatenate(tris), np.concatenate(cols), out / (fc.stem + ".png"))
    print("rendered", fc.stem, flush=True)
    App.closeDocument(doc.Name)
