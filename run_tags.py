"""Les étiquettes servent-elles ? Même entraînement que le départ A de run_v3.py (même modèle de départ, mêmes réglages,
7 M de décisions, environ 290 000 parties), avec en plus l'identité de 15 % des cartes cachée à chaque collecte.
Reprenable : relancer la même commande continue où on s'était arrêté.

    python run_tags.py --against chemin/vers/v3a/latest.pt
"""
import argparse, json, subprocess, sys
from pathlib import Path
import numpy as np
import torch
from snapsim import HELD_OUT, TRAIN
from snapsim.model import load, save
from run_v3 import COMMON, duel
from train import evaluate

ap = argparse.ArgumentParser()
ap.add_argument("--against", required=True)
ap.add_argument("--decisions", type=int, default=7_000_000)
ap.add_argument("--hide-ids", type=float, default=0.15)
a = ap.parse_args()
D = Path("models/tags")
D.mkdir(parents=True, exist_ok=True)
p = D / "latest.pt"
if not p.exists() or torch.load(p, weights_only=True)["st"]["decisions"] < a.decisions:
    subprocess.run([sys.executable, "train.py", "--dir", str(D), "--start", "pretrained/v2.pt", "--span", f"0,{a.decisions}",
                    "--lr", "2.5e-3", "--hide-ids", str(a.hide_ids), *COMMON], check=True)
tags, ref = load(p)[0], load(a.against)[0]
res, N = {}, 10000
for g, decks in (("entraînement", TRAIN), ("jamais vus", HELD_OUT)):
    for bot in ("greedy", "finisher"):
        x, y = (evaluate(net, decks, bot, N, seed=99)[0] for net in (tags, ref))
        res[f"{g} {bot}"] = dict(avec=round(x, 4), sans=round(y, 4), ecart=round(x - y, 4))
        print(g, bot, res[f"{g} {bot}"], "marge ±%.3f" % (1.96 * (0.5 / N) ** 0.5), flush=True)
    res[f"duel {g}"] = duel(tags, ref, decks)
    print("duel", g, res[f"duel {g}"], flush=True)
save(tags, D / "tags.pt")
(D / "resultats.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print("terminé", flush=True)
