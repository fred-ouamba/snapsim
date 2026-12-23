"""Écrit web/dist : la page, les textes des cartes et des lieux, le moteur compilé et le modèle."""
import base64, json, shutil, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "reference")]
from pysnap.locations import LOCATIONS
from snapsim import CARDS, DECKS, META, TRAIN
from snapsim.model import export, load

out = R / "web/dist"
out.mkdir(exist_ok=True)
data = dict(
    CARDS=[["", "", 0, 0, ""]] + [[c["name"], c["text"], c["cost"], c["power"], k, int(c["token"])] for k, c in CARDS.items()],
    LOCS=[["?", "Pas encore révélé"]] + [[l.name, l.text] for l in LOCATIONS.values()],
    DECKS=DECKS, TRAINED=[*TRAIN, *META])
(out / "data.js").write_text("window.DATA=" + json.dumps(data, ensure_ascii=False, indent=0) + ";\n", encoding="utf-8")
b64 = lambda b: base64.b64encode(b).decode()
wasm = (R / "target/web/wasm32-unknown-unknown/release/_core.wasm").read_bytes()
brain = export(load(R / "pretrained/v7.pt")[0], None)
(out / "engine.js").write_text(f'window.ENGINE="{b64(wasm)}";\nwindow.BRAIN="{b64(brain)}";\n')
shutil.copy(R / "web/index.html", out / "index.html")
print({p.name: p.stat().st_size for p in out.iterdir()})
