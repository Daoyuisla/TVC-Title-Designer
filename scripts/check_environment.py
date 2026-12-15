import sys
import importlib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
errors = []
print("TVC 2.0.0 | Python", sys.version.split()[0], sys.executable)
for name in ("PIL.Image", "numpy"):
    try:
        mod = importlib.import_module(name)
        if name == "PIL.Image":
            mod.Resampling.LANCZOS
        print(name, mod.__version__)
    except Exception as e:
        errors.append(str(e))
for file in ("SKILL.md","references/design.md","references/generation.md","references/studies.png","scripts/compose.py","scripts/validate_output.py","requirements.txt"):
    if not (root/file).is_file():
        errors.append("Missing "+file)
if errors:
    raise SystemExit("\n".join(errors)+"\nCheck package and install requirements.txt")
print("Local dependencies OK. Host image generation, image viewing and file access require separate checks.")

