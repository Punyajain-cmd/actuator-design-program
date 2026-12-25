"""Export STEP solids from the editable FreeCAD models.

The FCStd stays the master. Change 00 | Parameters there, then export again.
"""
import sys
from pathlib import Path

import FreeCAD as App
import Import

root = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=True)
codes = sys.argv[3:]
files = sorted(root.glob("*.FCStd"))
if codes:
    files = [path for path in files if path.name[:2] in codes]
if not files:
    raise SystemExit(f"no FCStd files in {root}")

for path in files:
    doc = App.openDocument(str(path))
    colors = {}
    sidecar = path.with_suffix(".json")
    if sidecar.exists():
        import json
        colors = json.loads(sidecar.read_text(encoding="utf-8"))
    solids = []
    for obj in doc.Objects:
        if colors and obj.Name not in colors:
            continue
        if not hasattr(obj, "Shape"):
            continue
        if obj.TypeId.startswith("TechDraw"):
            continue
        shape = obj.Shape
        if shape.isNull() or not shape.Solids:
            continue
        solids.append(obj)
    if not solids:
        App.closeDocument(doc.Name)
        raise SystemExit(f"no solids in {path.name}")
    target = out / (path.stem + ".step")
    Import.export(solids, str(target))
    print(path.stem, len(solids), "solids", target.stat().st_size, "bytes", flush=True)
    App.closeDocument(doc.Name)
