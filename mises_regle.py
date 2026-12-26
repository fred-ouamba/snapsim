"""Cherche une meilleure règle de snap et de fuite, sans entraînement : sur des parties déjà jouées (run_mises.py), les cartes ne dépendent pas de la
mise, donc chaque règle s'y rejoue exactement.

Une règle, selon les tours restants t (0 = dernier tour) et ce que l'autre a fait :
  snap[t][o]  : snappe au-dessus de ces chances ; o = 1 si l'autre a déjà snappé
  top[t][o]   : mais pas au-dessus de celles-ci (il fuirait, mieux vaut attendre)
  flee[t][k]  : fuit en dessous ; k = 0 il n'a pas snappé, 1 il vient de snapper, 2 il a snappé avant
Les chances sont les vraies (Calib). La règle est réglée contre une population : la règle actuelle, des joueurs caricaturaux, et ses propres versions
précédentes, pour qu'elle ne soit pas facile à exploiter.
"""
import json
from pathlib import Path
import numpy as np
import bets

T = bets.T
GRID = np.r_[-1, np.arange(.05, .96, .025), 2]


def rule(snap, flee0, flee1, flee2=None, top=2.):
    f = lambda x: np.broadcast_to(np.asarray(x, float), (T,)).copy()
    s = f(snap)
    return dict(snap=np.stack([s, s], 1), top=np.full((T, 2), top), flee=np.stack([f(flee0), f(flee1), f(flee0 if flee2 is None else flee2)], 1))


NOW = rule(bets.SNAP, *bets.FLEE)
OLD = {"règle actuelle": NOW,
       "prudent": rule(.8, [.35] + [.15] * 7, [.5, .45] + [.4] * 6),
       "agressif": rule(.52, [.2] + [-1] * 7, [.25, .2] + [.15] * 6),
       "ne fuit jamais": rule(.65, -1, -1),
       "ne snappe jamais": rule(2, [.25] + [-1] * 7, [.375, .3] + [.27] * 6),
       "bluffeur": rule(.4, [.25] + [-1] * 7, [.375, .3] + [.27] * 6)}


def cubes(Q, R, a, b):
    """Cubes du joueur 0 (règle a) contre le joueur 1 (règle b), par partie."""
    n, ru = len(Q), (a, b)
    c, over, out, sn = np.ones(n), np.zeros(n, bool), np.zeros(n), np.zeros((n, 2), bool)
    for t in range(T - 1, -1, -1):
        on = ~np.isnan(Q[:, t, 0]) & ~over
        s = np.zeros((n, 2), bool)
        for i in (0, 1):
            o, q = sn[:, 1 - i].astype(int), np.nan_to_num(Q[:, t, i])
            s[:, i] = on & ~sn[:, i] & (q > ru[i]["snap"][t][o]) & (q <= ru[i]["top"][t][o])
        f = np.zeros((n, 2), bool)
        for i in (0, 1):
            k = np.where(s[:, 1 - i], 1, np.where(sn[:, 1 - i], 2, 0))
            f[:, i] = on & (np.nan_to_num(Q[:, t, i], nan=1) < ru[i]["flee"][t][k])
        sn |= s
        out += np.where(f[:, 1] & ~f[:, 0], c, 0) - np.where(f[:, 0] & ~f[:, 1], c, 0)
        over |= f.any(1)
        on &= ~over
        c = np.where(on, np.minimum(c * 2.0 ** s.sum(1), 8), c)
        if t == 0:
            out += np.where(on, np.minimum(2 * c, 8) * (2 * R[:, 0] - 1), 0)
    return out


def score(data, a, pop):
    return sum(w * cubes(Q, R, a, b).mean() for Q, R in data for b, w in pop) / len(data) / sum(w for _, w in pop)


def improve(data, a, pop, sweeps=3):
    """Un seuil à la fois ; les tours 3 et plus partagent les mêmes seuils, pour ne pas coller au hasard."""
    a = {k: v.copy() for k, v in a.items()}
    best = score(data, a, pop)
    for _ in range(sweeps):
        was = best
        for name, cols in (("flee", 3), ("snap", 2), ("top", 2)):
            for t in ([0], [1], [2], list(range(3, T))):
                for j in range(cols):
                    keep = a[name][t, j].copy()
                    v = []
                    for x in GRID:
                        a[name][t, j] = x
                        v.append(score(data, a, pop))
                    v = np.convolve(np.pad(v, 1, "edge"), [.25, .5, .25], "valid")      # un plateau plutôt qu'un pic de chance
                    a[name][t, j] = GRID[int(v.argmax())]
                    z = score(data, a, pop)
                    if z > best + 1e-4:
                        best = z
                    else:
                        a[name][t, j] = keep
        if best < was + 1e-3:
            break
    return a, best


def search(data, rounds=5):
    pop, a = [(r, 3. if k == "règle actuelle" else .5) for k, r in OLD.items()], NOW
    for i in range(rounds):
        a, z = improve(data, a, pop)
        print(f"  tour {i + 1} : {z:+.3f} cube contre la population", flush=True)
        pop.append((a, 2.))
    return a


def load(files):
    games = [g for f in files for g in json.loads(Path(f).read_text())]
    P, R = bets.grid(games)
    me = np.array([g[0] for g in games])
    for z in (P, R):
        z[me == 1] = z[me == 1][..., ::-1].copy()
    return P, R


def calib(P, R):
    return [bets.Calib(np.stack([P[..., i]] * 2, -1), np.stack([R[:, i]] * 2, -1)) for i in (0, 1)]


def seats(P, R, own):
    """Les deux points de vue : chaque IA joue la règle étudiée à son tour."""
    Q = np.stack([own[i](P)[..., i] for i in (0, 1)], -1)
    return [(Q, R), (Q[..., ::-1], R[:, ::-1])]


def compare(data, a, name=""):
    print(f"{name:22s} nouvelle        actuelle        écart")
    for k, b in OLD.items():
        x, y = (np.mean([cubes(Q, R, r, b) for Q, R in data], 0).reshape(-1, 2).mean(1) for r in (a, NOW))
        m = lambda v: "%+.3f ±%.3f" % (v.mean(), 1.96 * v.std() / len(v) ** .5)
        print(f"  {k:20s} {m(x)}  {m(y)}  {m(x - y)}")


def show(a):
    for k, v in a.items():
        print(" ", k, [[round(float(x), 3) for x in v[t]] for t in range(4)])


if __name__ == "__main__":
    files = sorted(Path("models/mises").glob("v11_v8_*.json"))
    h = len(files) // 2
    P, R = load(files[:h]); own = calib(P, R); A = seats(P, R, own)
    B = seats(*load(files[h:]), own)
    a = search(A); show(a)
    compare(A, a, "parties du réglage"); compare(B, a, "parties jamais vues")
