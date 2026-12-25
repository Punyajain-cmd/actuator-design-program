"""Launch the STEP export. Extra arguments are assembly prefixes, for example 27 31."""
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
args = [a for a in sys.argv if a != sys.argv[0] and not str(a).endswith(".py")]
source = root / "CAD" / "FreeCAD"
out = root / "CAD" / "STEP"
codes = []
for arg in args:
    if arg[:2].isdigit():
        codes.append(arg)
    elif Path(arg).exists() or arg.endswith("STEP") or arg.endswith("FreeCAD"):
        if "STEP" in Path(arg).name or arg.endswith("STEP"):
            out = Path(arg)
        else:
            source = Path(arg)
script = root / "export_step.py"
sys.argv = ["export_step.py", str(source), str(out), *codes]
exec(compile(script.read_text(encoding="utf-8"), str(script), "exec"), {"__name__": "__main__", "__file__": str(script)})
