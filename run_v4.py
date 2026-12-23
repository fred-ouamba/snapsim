"""v4 : toutes les cartes jouables et des decks aléatoires. Part de v3 ; 7 M de décisions, environ 290 000 parties.
À chaque partie, chaque joueur reçoit : 40 % un deck de la liste (les 9 de v3 + Doomsday), 30 % un de ces decks avec 1 à 6
cartes changées, 30 % douze cartes au hasard. Reprenable : relancer la même commande continue où on s'était arrêté.

    python run_v4.py
"""
import json, subprocess, sys
from pathlib import Path
import torch
from snapsim import HELD_OUT, META, TRAIN
from snapsim.model import load, save
from run_v3 import COMMON, duel
from train import evaluate

GOAL = 7_000_000
D = Path("models/v4")
if __name__ == "__main__":
    D.mkdir(parents=True, exist_ok=True)
    p = D / "latest.pt"
    if not p.exists() or torch.load(p, weights_only=True)["st"]["decisions"] < GOAL:
        subprocess.run([sys.executable, "train.py", "--dir", str(D), "--start", "pretrained/v3.pt", "--span", f"0,{GOAL}",
                        "--lr", "2e-3", "--hide-ids", "0.15", "--random-decks", "0.3", "--mutate-decks", "0.3",
                        *COMMON, "--decks", "train+meta"], check=True)
    new, old = load(p)[0], load("pretrained/v3.pt")[0]
    res, N = {}, 8000
    for g, decks, kw in (("9 decks de v3", TRAIN, {}), ("6 decks jamais vus", HELD_OUT, {}), ("Doomsday", META, {}),
                         ("cartes au hasard", TRAIN, dict(random_decks=1.0))):
        for bot in ("greedy", "finisher"):
            x, y = (evaluate(net, decks, bot, N, seed=99, **kw)[0] for net in (new, old))
            res[f"{g}, {bot}"] = dict(v4=round(x, 4), v3=round(y, 4))
            print(g, bot, res[f"{g}, {bot}"], flush=True)
    for g, decks in (("9 decks de v3", TRAIN), ("6 decks jamais vus", HELD_OUT)):
        res[f"duel v4 contre v3, {g}"] = duel(new, old, decks, 4000)
        print("duel", g, res[f"duel v4 contre v3, {g}"], flush=True)
    save(new, D / "v4.pt")
    (D / "resultats.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print("terminé", flush=True)
