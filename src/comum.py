import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CFG = json.loads((RAIZ / "config" / "config.json").read_text(encoding="utf-8"))
