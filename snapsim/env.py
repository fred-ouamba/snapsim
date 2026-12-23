"""Environnement self-play. À chaque étape, env.player doit choisir une action.

obs = {
  card_ids   (43,)      index de carte (0 = vide) : 7 main, 12 mon plateau, 12 plateau adverse, 12 mon deck
  card_feats (43, 6)    présent, coût, puissance, révélée, neutralisée, jouable
  loc_ids    (3,)       0 = pas encore révélé
  loc_feats  (3, 4)     ma puissance, puissance adverse, mes places, places adverses
  glob       (12,)
  mask       (24,)      actions légales
}
Les cartes passent par leur index : utilise un embedding, et ajouter une carte ne change pas la forme de l'obs.
"""
import random
import numpy as np
from .decks import DECKS
from .engine import Game, N_ACTIONS, MAX_HAND, SLOTS

N_CARDS_OBS, N_FEATS, N_GLOB = MAX_HAND + 2 * 3 * SLOTS + 12, 6, 12


class SnapEnv:
    def __init__(self, decks=None, snap=False, seed=None):
        """snap=False : récompense ±1. snap=True : snap/fuite actifs, récompense = cubes / 8."""
        self.decks = list((decks or DECKS).values())
        self.snap = snap
        self.rng = random.Random(seed)

    def reset(self, deck0=None, deck1=None):
        self.g = Game(deck0 or self.rng.choice(self.decks), deck1 or self.rng.choice(self.decks),
                      self.rng.getrandbits(48))
        self.player = self.rng.randrange(2)     # ordre de décision aléatoire, sans effet sur les règles
        return self.obs(self.player)

    def step(self, a):
        """-> obs du prochain décideur, récompenses [j0, j1], fini"""
        g, turn = self.g, self.g.turn
        if not self.snap and a > 21:
            raise ValueError("snap et fuite sont désactivés")
        g.act(self.player, int(a))
        if g.done:
            r = [0.0, 0.0]
            if g.winner is not None:
                v = g.cubes / 8 if self.snap else 1.0
                r[g.winner], r[1 - g.winner] = v, -v
            return self.obs(self.player), r, True
        if g.turn != turn:
            self.player = self.rng.randrange(2)
        elif g.passed[self.player]:
            self.player = 1 - self.player
        return self.obs(self.player), [0.0, 0.0], False

    def obs(self, p):
        g, o = self.g, 1 - p
        ids = np.zeros(N_CARDS_OBS, np.int64)
        f = np.zeros((N_CARDS_OBS, N_FEATS), np.float32)
        mask = np.zeros(N_ACTIONS, bool)
        mask[g.legal_actions(p, self.snap)] = True

        def put(i, c, cost, power, playable=0.0):
            ids[i] = c.d.idx
            f[i] = (1, cost / 6, power / 10, c.revealed, c.silenced, playable)

        for i, c in enumerate(g.hand[p]):
            put(i, c, g.cost(c), c.perm, mask[i * 3:i * 3 + 3].any())
        lf = np.zeros((3, 4), np.float32)
        lid = np.zeros(3, np.int64)
        for l in range(3):
            if g.open[l]:
                lid[l] = g.locs[l].idx
            for k, c in enumerate(g.board[l][p]):
                put(MAX_HAND + l * SLOTS + k, c, c.cost, g.power(c))
            opp = g.revealed(l, o)              # les cartes adverses non révélées restent cachées
            for k, c in enumerate(opp):
                put(MAX_HAND + 12 + l * SLOTS + k, c, c.cost, g.power(c))
            lf[l] = (g.loc_power(l, p) / 20, g.loc_power(l, o) / 20,
                     (SLOTS - len(g.board[l][p])) / 4, (SLOTS - len(opp)) / 4)
        for k, c in enumerate(sorted(g.deck[p], key=lambda c: c.d.idx)):    # trié : l'ordre reste caché
            put(MAX_HAND + 24 + k, c, c.cost, c.perm)
        glob = np.array([
            g.turn / 6, g.energy[p] / 6, g.next_energy[p] / 6, g.priority == p,
            (len(g.hand[o]) + len(g.staged[o])) / 7, len(g.deck[o]) / 12,
            g.destroyed_count / 10, g.destroyed_power / 30,
            g.cubes / 8, g.pending / 2, g.snapped[p], g.snapped[o]], np.float32)
        return dict(card_ids=ids, card_feats=f, loc_ids=lid, loc_feats=lf, glob=glob, mask=mask)
