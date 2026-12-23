"""Mesure réaliste de la réflexion : le deck adverse a des cartes changées, donc il n'est jamais dans la liste de l'IA.

    python realistic.py --model pretrained/v2.pt --games 1500 --bot finisher
"""
import argparse, time
import numpy as np
from snapsim import DECKS, TRAIN, HELD_OUT, Brain
from snapsim.model import export, load

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="pretrained/v2.pt")
ap.add_argument("--games", type=int, default=1500)
ap.add_argument("--bot", default="finisher")
ap.add_argument("--changed", type=int, default=3)
ap.add_argument("--decks", default="train", help="train ou held_out")
ap.add_argument("--only", default="", help="numéros des réglages, par exemple 1,2")
a = ap.parse_args()
brain = Brain(list(export(load(a.model)[0], None)))
every = list(DECKS.values())
blind = [DECKS["move"][:6] + DECKS["discard"][:6]]      # une « liste » sans rapport : l'IA n'a aucune idée du deck
runs = [("plans du modèle, deck deviné", every, 0), ("+ plans du planner, deck deviné", every, 6),
        ("+ plans du planner, aucune idée du deck", blind, 6), ("+ plans du planner, liste connue (triche)", [], 6)]
ref = None
for i, (name, known, beam) in enumerate(runs):
    if a.only and str(i) not in a.only.split(","):
        continue
    t = time.time()
    r = np.array(brain.versus(list((TRAIN if a.decks == "train" else HELD_OUT).values()), known, a.games, beam=beam, changed=a.changed, seed=11, bot=a.bot))
    d = "" if ref is None else f"   écart {100 * (r - ref).mean():+.1f} ±{196 * (r - ref).std() / len(r) ** 0.5:.1f}"
    ref = r if ref is None else ref
    print(f"{name:<44} {r.mean():.1%} ±{1.96 * r.std() / len(r) ** 0.5:.1%}{d}   ({time.time() - t:.0f} s)", flush=True)
