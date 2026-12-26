"""Deux IA en parties aller-retour, avec réflexion, comparées en cubes. Les parties se jouent sans mise en gardant, à chaque tour, les chances que
chaque IA se donne ; les mises se rejouent ensuite avec la règle de la page (bets.py). Reprenable : une tranche = un fichier dans models/mises.

    python run_mises.py v11 v8 5000
"""
import json, sys
from pathlib import Path
import numpy as np
import bets
from snapsim import DECKS, Brain
from snapsim.model import export, load

D, PART = Path("models/mises"), 500


def play(a, b, n):
    D.mkdir(parents=True, exist_ok=True)
    x, y = (Brain(list(export(load(f"pretrained/{k}.pt")[0], None))) for k in (a, b))
    d, out = list(DECKS.values()), []
    for i in range(n // PART):
        f = D / f"{a}_{b}_{i:02d}.json"
        if not f.exists():
            f.write_text(json.dumps(x.tracks(d, d, PART, plans=16, worlds=16, seed=7000003 * (i + 1), other=y, back=True)))
            print(f.name, flush=True)
        out += json.loads(f.read_text())
    return out


def study(games):
    """Cubes par partie de la première IA. Q[:, :, 0] : ses chances, Q[:, :, 1] : celles de l'autre."""
    P, R = bets.grid(games)
    me = np.array([g[0] for g in games])
    for z in (P, R):
        z[me == 1] = z[me == 1][..., ::-1].copy()
    pair = lambda v: "%+.3f ±%.3f" % (v.mean(), 1.96 * v.reshape(-1, 2).mean(1).std() / (len(v) / 2) ** .5)
    print("victoires, en points :", pair(100 * (R[:, 0] - .5)))
    own = [bets.Calib(np.stack([P[..., i]] * 2, -1), np.stack([R[:, i]] * 2, -1)) for i in (0, 1)]       # chaque IA traduite par ses propres parties
    Q = np.stack([own[i](P)[..., i] for i in (0, 1)], -1)
    for name, q in (("règle réglée pour chaque IA", Q), ("même règle, celle réglée sur la deuxième", own[1](P))):
        c = bets.cubes(q, R)
        print(f"cubes par partie, {name} :", pair(c), "| par victoire %.2f, par défaite %.2f" % (c[c > 0].mean(), -c[c < 0].mean()))
    for i, n in enumerate(("première", "deuxième")):
        snap = [(np.nan_to_num(Q[..., i]) > bets.SNAP).any(1), ]
        s = snap[0]
        k = ~np.isnan(P[..., i])
        print(f"{n} IA : snappe dans {100 * s.mean():.1f} % des parties, en gagne {100 * R[s, i].mean():.1f} % ; erreur de ses chances (Brier) :",
              " ".join(f"{t} t : {np.mean((Q[k[:, t], t, i] - R[k[:, t], i]) ** 2):.4f}" for t in range(6)))
    e = [(Q[..., i] - R[:, None, i]) ** 2 for i in (0, 1)]
    print("erreur de la première moins celle de la deuxième (négatif = elle juge mieux) :", " ".join(f"{t} t : {np.nanmean(e[0][:, t] - e[1][:, t]):+.4f} ±{1.96 * np.nanstd(e[0][:, t] - e[1][:, t]) / len(P) ** .5:.4f}" for t in range(6)))


if __name__ == "__main__":
    study(play(sys.argv[1], sys.argv[2], int(sys.argv[3])))
