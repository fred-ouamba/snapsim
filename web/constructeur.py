"""Tables du constructeur de deck (web/constructeur.js), tirées de deck_score.py et de pretrained/deck_score.json par web/build.py.
Rien n'est recopié à la main : un nouvel évaluateur, une nouvelle carte ou une nouvelle synergie suit à la prochaine construction."""
import re, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R)]
import deck_score as D
from snapsim import CARDS, POOL


def errors():
    """L'erreur mesurée de l'évaluateur, lue dans results/ : None si le texte change de forme (la page se tait alors sur le chiffre)."""
    f = R / "results/deck_score_evaluation.txt"
    t, out = f.read_text(encoding="utf-8") if f.exists() else "", {}
    for key, name in (("connus", "decks connus"), ("varies", "decks variés"), ("favoris", "ses favoris")):
        m = re.search(rf"^ *{name} +n=.*$", t, re.M)
        p = m and re.search(r"erreur ([\d.]+) points", m[0])
        c = m and re.search(r"cubes : erreur ([\d.]+)", m[0])
        out[key] = [float(p[1]) if p else None, float(c[1]) if c else None]
    return out


def tables(s=None):
    s, rank = s or D.Score(), {k: i + 1 for i, k in enumerate(CARDS)}      # rang dans DATA.CARDS (web/build.py)
    heads = ["champ", "gain", "perte"] if "gain" in s.m and "perte" in s.m else ["champ"]
    F = [D.Fast(s, h) for h in heads]
    f, cols = F[0], {i: k for k, i in F[0].at.items()}
    n = f.n.astype(int)
    sides, at = [], {}

    def side(v):                                    # un côté de synergie : combien chaque carte en porte
        k = tuple(np.flatnonzero(v))
        if k not in at:
            at[k] = len(sides); sides.append(n @ v.astype(int))
        return at[k]
    pairs = [[D.PAIRS[i][0], [[side(u), side(v)] for u, v in p[0]], [[g.pairs[i][j] for g in F] for j in (1, 2, 3)]] for i, p in enumerate(f.pairs)]
    assert max(int(v.max()) for v in sides) < 10
    T = dict(tetes=heads, ids=[rank[k] for k in POOL], c=[float(g.c) for g in F], sq=[float(g.sq) for g in F],
             lin=[[round(float(v), 9) for v in g.n @ g.lin + g.p @ g.pw] for g in F],
             slot="".join(str(i) for i in n[:, :6].argmax(1)), cotes=["".join(map(str, v)) for v in sides], paires=pairs,
             courbe=D.CURVE, forces=[k for g, k in s.names if g == "puissance"], puissance=[[round(float(v), 9) for v in r] for r in f.p],
             noms=[list(k) for k in s.names], base=s.m["base"], poids=s.m["champ"]["poids"], erreurs=errors())
    check(T, s)
    return T


def check(T, s, n=30):
    """Refait la note avec ces seules tables : si deck_score.py voit une chose de plus, il faut le savoir ici et pas dans la page."""
    r = np.random.default_rng(0)
    lin, slot, S = np.array(T["lin"]), np.array(list(map(int, T["slot"]))), np.array([list(map(int, v)) for v in T["cotes"]])
    for _ in range(n):
        d = r.choice(len(POOL), 12, False)
        x, c = S[:, d].sum(1), np.bincount(slot[d], minlength=6)
        z = np.array(T["c"]) + lin[:, d].sum(1) + np.array(T["sq"]) * (c ** 2).sum()
        for _, uv, w in T["paires"]:
            v = sum(x[a] * x[b] for a, b in uv)
            z = z + np.array(w[0]) * v + np.array(w[1]) * v ** .5 + np.array(w[2]) * sum(max(0, x[b] - x[a]) for a, b in uv)
        deck = [POOL[i] for i in d]
        want = [s.m[h]["constante"] + s.x(deck) @ np.array(s.m[h]["poids"]) for h in T["tetes"]]
        if not np.allclose(z, want, atol=1e-4):
            raise SystemExit("web/constructeur.py ne suit plus deck_score.py (nouvelle caractéristique ?) : prévenir la session CONSTRUCTEUR.")
