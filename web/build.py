"""Écrit web/dist : la page, les textes des cartes et des lieux, le moteur compilé et le modèle."""
import base64, json, shutil, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "reference")]
from pysnap.locations import LOCATIONS
from snapsim import CARDS, DECKS, FAMILIES, FRESH, META, TRAIN
from snapsim.etiquettes import DE_DECK
from snapsim.model import export, load
from constructeur import tables

out = R / "web/dist"
out.mkdir(exist_ok=True)
data = dict(
    CARDS=[["", "", 0, 0, ""]] + [[c["name"], c["text"], c["cost"], c["power"], k, int(c["token"]), " ".join(DE_DECK.get(k, c["tags"]))] for k, c in CARDS.items()],
    LOCS=[["?", "Pas encore révélé", "?"]] + [[l.name, l.text, k] for k, l in LOCATIONS.items()],
    DECKS=DECKS, FAMILIES=FAMILIES, TRAINED=[*TRAIN, *META, *FRESH], SCORE=tables())
(out / "data.js").write_text("window.DATA=" + json.dumps(data, ensure_ascii=False, indent=0) + ";\n", encoding="utf-8")
b64 = lambda b: base64.b64encode(b).decode()
wasm = (R / "target/web/wasm32-unknown-unknown/release/_core.wasm").read_bytes()
brain = export(load(R / "pretrained/v8.pt")[0], None)
(out / "engine.js").write_text(f'window.ENGINE="{b64(wasm)}";\nwindow.BRAIN="{b64(brain)}";\n')
(out / "fonts.css").write_text("".join(f"@font-face{{font-family:'{n}';font-weight:1 1000;font-display:swap;src:url(data:font/woff2;base64,{b64((R / 'web/fonts' / f).read_bytes())}) format('woff2')}}\n"
                                       for n, f in (("Sofia Sans", "sofia.woff2"), ("Sofia Sans Extra Condensed", "sofia-condensed.woff2"), ("Federo", "federo.woff2"), ("Shrikhand", "shrikhand.woff2"))))
for f in ("index.html", "tuteur.js", "habits.css", "habits.js", "constructeur.js", "icon.svg", "icon-180.png"):
    shutil.copy(R / "web" / f, out / f)
print({p.name: p.stat().st_size for p in out.iterdir()})
