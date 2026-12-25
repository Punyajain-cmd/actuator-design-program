"""Build the FreeCAD models. Extra arguments are assembly prefixes, for example 02 06 09."""
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
print("launcher", sys.argv, flush=True)
args = [a for a in sys.argv if a != sys.argv[0] and not str(a).endswith(".py")]
out = root / "CAD" / "FreeCAD_R1"
codes = []
for arg in args:
    if arg[:2].isdigit():
        codes.append(arg)
    else:
        out = Path(arg)
out.mkdir(parents=True, exist_ok=True)
script_path = root / "CAD" / "build.py"
script = script_path.read_text(encoding="utf-8")
sys.argv = ["build.py", str(out), *codes]
exec(compile(script, str(script_path), "exec"), {"__name__": "__main__", "__file__": str(script_path)})
