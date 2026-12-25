"""Les mises, rejouées sur des parties déjà jouées sans mise.

Une partie = les chances que chaque joueur se donne à chaque tour (`Brain.tracks`) et le gagnant. On en déduit ce que valent vraiment ces
chances (`Calib`), puis les cubes gagnés avec la règle de snap et de fuite de l'IA (`cubes`). Les cartes jouées ne dépendent pas de la mise.
"""
import numpy as np

T = 8                                            # derniers tours gardés : la colonne t = t tours avant le dernier
# Règle de la page, en chances réelles. Snap au-dessus ; fuite en dessous, sans snap en attente puis avec.
SNAP = np.array([.63, .64, .68] + [.66] * (T - 3))
FLEE = np.array([.30] + [-1.] * (T - 1)), np.array([.40, .32] + [.27] * (T - 2))


def grid(games):
    """Chances annoncées (n, T, 2), vides hors partie, et résultat de chaque siège (n, 2) : 1 gagné, 0,5 nul, 0 perdu."""
    P = np.full((len(games), T, 2), np.nan, np.float32)
    for i, (_, _, t) in enumerate(games):
        for left, a, b in t:
            if 0 <= left < T:
                P[i, left] = (a + 1) / 2, (b + 1) / 2
    w = np.array([g[1] for g in games])
    return P, np.where(w[:, None] < 0, .5, w[:, None] == [[0, 1]]).astype(np.float32)


class Calib:
    """Chances annoncées -> chances réelles, selon les tours restants. L'IA se croit trop forte à la fin."""
    def __init__(self, P, R, bins=15):
        self.at = []
        for t in range(T):
            p, r = P[:, t].ravel(), R.ravel()
            k = np.flatnonzero(~np.isnan(p))
            if len(k) < 20 * bins:
                self.at.append(self.at[-1] if self.at else ([0, 1], [0, 1])); continue
            b = np.array_split(k[np.argsort(p[k], kind="stable")], bins)
            self.at.append(([float(p[i].mean()) for i in b], [float(v) for v in np.maximum.accumulate([r[i].mean() for i in b])]))

    def __call__(self, P):
        out = P.copy()
        for t, (x, y) in enumerate(self.at):
            out[:, t] = np.where(np.isnan(P[:, t]), np.nan, np.interp(P[:, t], x, y))
        return out


def cubes(Q, R):
    """Cubes gagnés par le siège 0 dans chaque partie, les deux joueurs suivant la règle. Q : chances réelles."""
    n = len(Q)
    c, over, out, snapped = np.ones(n), np.zeros(n, bool), np.zeros(n), np.zeros((n, 2), bool)
    for t in range(T - 1, -1, -1):
        on = ~np.isnan(Q[:, t, 0]) & ~over
        s = on[:, None] & ~snapped & (np.nan_to_num(Q[:, t]) > SNAP[t])
        snapped |= s
        wait = s.sum(1)
        f = on[:, None] & (np.nan_to_num(Q[:, t], nan=1) < np.where(wait > 0, FLEE[1][t], FLEE[0][t])[:, None])
        out += np.where(f[:, 1] & ~f[:, 0], c, 0) - np.where(f[:, 0] & ~f[:, 1], c, 0)
        over |= f.any(1)
        on &= ~over
        c = np.where(on, np.minimum(c * 2.0 ** wait, 8), c)
        if t == 0:
            out += np.where(on, np.minimum(2 * c, 8) * (2 * R[:, 0] - 1), 0)
    return out
