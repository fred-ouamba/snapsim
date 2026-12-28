"""Courbes « annoncé → réel » pour l'affichage des chances (web/index.html, REEL), depuis results/justesse.npy. Vérifiées par parties mises de côté."""
import json
import numpy as np

X = np.load("results/justesse.npy")


def curve(q, y, n=10):
    """Moyennes par tranche de même taille, rendues croissantes (isotone), reliées par des droites."""
    o = np.argsort(q, kind="stable")
    b = [[q[g].mean(), y[g].mean(), len(g)] for g in np.array_split(o, n)]
    out = []
    for x in b:
        out.append(x)
        while len(out) > 1 and (out[-2][1] >= out[-1][1] or out[-1][0] - out[-2][0] < .01):
            u, v = out.pop(), out.pop()
            w = u[2] + v[2]
            out.append([(u[0] * u[2] + v[0] * v[2]) / w, (u[1] * u[2] + v[1] * v[2]) / w, w])
    return [(0.0, 0.0)] + [(a, c) for a, c, _ in out if a > .01] + ([(1.0, out[-1][1] + (1 - out[-1][0] if out[-1][0] < .98 else 0))] if out[-1][0] < 1 else [])


use = lambda c, q: np.interp(q, *zip(*c))
if __name__ == "__main__":
    res = []
    for left in range(6):
        x = X[X[:, 1] == left] if left < 5 else X[X[:, 1] >= 5]
        fold, p = x[:, 0].astype(int) % 5, np.zeros(len(x))
        for k in range(5):
            p[fold == k] = use(curve(x[fold != k, 2], x[fold != k, 3]), x[fold == k, 2])
        q, y = x[:, 2], x[:, 3]
        print(left, "tours restants | Brier", round(float(((q - y) ** 2).mean()), 4), "→", round(float(((p - y) ** 2).mean()), 4), "| annoncé", round(100 * q.mean(), 1), "→", round(100 * p.mean(), 1), "réel", round(100 * y.mean(), 1))
        res.append([[round(100 * float(a), 1), round(100 * float(b), 1)] for a, b in curve(q, y)])
    print(json.dumps(res[:4], default=float).replace(" ", ""))
