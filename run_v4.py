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


def run(name, start, *more):
    D = Path("models") / name
    D.mkdir(parents=True, exist_ok=True)
    p = D / "latest.pt"
    if not p.exists() or torch.load(p, weights_only=True)["st"]["decisions"] < GOAL:
        subprocess.run([sys.executable, "train.py", "--dir", str(D), "--start", f"pretrained/{start}.pt", "--span", f"0,{GOAL}",
                        "--lr", "2e-3", "--hide-ids", "0.15", "--random-decks", "0.3", "--mutate-decks", "0.3",
                        *COMMON, "--decks", "train+meta", *more], check=True)
    new, old = load(p)[0], load(f"pretrained/{start}.pt")[0]
    save(new, D / f"{name}.pt")
    res = {}

    def note(k, v):
        res[k] = v
        print(k, v, flush=True)
        (D / "resultats.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    sets = (("9 decks de v3", TRAIN, {}), (f"{len(HELD_OUT)} decks jamais vus", HELD_OUT, {}), ("decks récents", META, {}),
            ("cartes au hasard", TRAIN, dict(random_decks=1.0)))
    for g, decks, _ in sets[:2]:
        note(f"duel {name} contre {start}, {g}", duel(new, old, decks, 8000))
    for bot, n in (("greedy", 8000), ("finisher", 4000)):
        for g, decks, kw in sets:
            note(f"{g}, {bot}", {nm: round(evaluate(net, decks, bot, n, seed=99, **kw)[0], 4) for nm, net in ((name, new), (start, old))})
    print("terminé", flush=True)


if __name__ == "__main__":
    run("v4", "v3")
