"""Environnement self-play. À chaque étape, env.player doit choisir une action.

obs = {
  card_ids   (59,)      index de carte (0 = vide) : 7 main, 12 mon plateau, 12 plateau adverse,
                        20 mon deck (trié), 8 dernières cartes que j'ai défaussées
  text_ids   (59,)      index du texte actif (diffère après Mystique, Rogue, Absorbing Man)
  card_feats (59, 11)   présent, coût, puissance, révélée, neutralisée, jouable, déplaçable, activable,
                        action déjà prévue ce tour, capacité Activate déjà utilisée, Quickdraw actif
  loc_ids    (3,)       0 = pas encore révélé
  loc_feats  (3, 5)     ma puissance, puissance adverse, mon avance, mes places, places adverses
  glob       (18,)
  mask       (72,)      actions légales
}
Les cartes passent par leur index : utilise un embedding, et ajouter une carte ne change pas la forme de l'obs.
"""
import numpy as np
from .engine import Game, N_ACTIONS, MAX_HAND, SLOTS, SNAP, RETREAT, MOVE0, ACTIVATE0
from .rng import Rng

DECK_SLOTS, DISCARD_SLOTS = 20, 8
OFF_OPP, OFF_DECK = MAX_HAND + 12, MAX_HAND + 24
OFF_DISCARD = OFF_DECK + DECK_SLOTS
N_CARDS_OBS, N_FEATS, N_GLOB = OFF_DISCARD + DISCARD_SLOTS, 11, 18


class SnapEnv:
    def __init__(self, decks, snap=False, seed=None):
        """snap=False : récompense ±1. snap=True : snap/fuite actifs, récompense = cubes / 8."""
        self.decks = list((decks).values())
        self.snap = snap
        self.rng = Rng(seed)

    def reset(self, deck0=None, deck1=None):
        self.g = Game(deck0 or self.rng.choice(self.decks), deck1 or self.rng.choice(self.decks),
                      self.rng.getrandbits(48))
        self.player = self.rng.randrange(2)     # ordre de décision aléatoire, sans effet sur les règles
        return self.obs(self.player)

    def step(self, a):
        """-> obs du prochain décideur, récompenses [j0, j1], fini"""
        g, turn = self.g, self.g.turn
        if not self.snap and a in (SNAP, RETREAT):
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
        ids, tids = np.zeros(N_CARDS_OBS, np.int64), np.zeros(N_CARDS_OBS, np.int64)
        f = np.zeros((N_CARDS_OBS, N_FEATS), np.float32)
        mask = np.zeros(N_ACTIONS, bool)
        mask[g.legal_actions(p, self.snap)] = True
        moving = {c.uid for c, to in g.staged[p] if to is not None}

        def clip(x, scale, hi=10.0):            # certaines combos donnent des puissances énormes
            return max(-hi, min(hi, x / scale))

        zone = g.hand[p] + g.played_cards(p)     # main et cartes posées ce tour

        def put(i, c, cost, power, playable=0.0, movable=0.0, activable=0.0, planned=0.0):
            ids[i], tids[i] = c.d.idx, c.t.idx
            f[i] = (1, cost / 6, clip(power, 10), c.revealed, c.silenced, playable, movable, activable, planned, c.used,
                    c.quick == g.turn and c in zone and c.has("quickdraw"))

        for i, c in enumerate(g.hand[p]):
            put(i, c, g.cost(c), c.perm, mask[i * 3:i * 3 + 3].any())
        lf, lid = np.zeros((3, 5), np.float32), np.zeros(3, np.int64)
        for l in range(3):
            if g.open[l]:
                lid[l] = g.locs[l].idx
            for k, c in enumerate(g.board[l][p]):
                if k >= SLOTS:                  # posée à la place d'une carte qui s'en va
                    k = g.leaving(l, p)[k - SLOTS]
                m = MOVE0 + (l * SLOTS + k) * 3
                put(MAX_HAND + l * SLOTS + k, c, c.cost, g.power(c), 0, mask[m:m + 3].any(),
                    mask[ACTIVATE0 + l * SLOTS + k], c.uid in moving)
            opp = g.revealed(l, o)              # les cartes adverses non révélées restent cachées
            for k, c in enumerate(opp):
                put(OFF_OPP + l * SLOTS + k, c, c.cost, g.power(c))
            lf[l] = (clip(g.loc_power(l, p), 20), clip(g.loc_power(l, o), 20), clip(g.margin(l, p), 20),
                     max(0, SLOTS - len(g.board[l][p])) / 4, (SLOTS - len(opp) - len(g.sleeping(l, o))) / 4)
        # deck trié : l'ordre reste caché
        for k, c in enumerate(sorted((c for c in g.deck[p] if not c.fog), key=lambda c: (c.d.idx, c.t.idx, c.perm, c.cost))[:DECK_SLOTS]):
            put(OFF_DECK + k, c, c.cost, c.perm)
        for k, c in enumerate(g.discarded[p][-DISCARD_SLOTS:]):
            put(OFF_DISCARD + k, c, c.cost, c.perm)
        cloak = g.flags.get("cloak", (0, 0))
        glob = np.array([
            g.turn / 6, g.last_turn / 6, g.energy[p] / 6, g.next_energy[p] / 6, g.priority == p,
            (len(g.hand[o]) + len(g.played_cards(o))) / 7, len(g.deck[o]) / 12,
            g.destroyed_count / 10, clip(g.destroyed_power, 30),
            g.discard_count[p] / 5, g.discard_count[o] / 5,
            len(g.next_fx[p]) / 2, len(g.next_fx[o]) / 2, (cloak[0] == g.turn) * (cloak[1] + 1) / 3,
            g.cubes / 8, g.pending / 2, g.snapped[p], g.snapped[o]], np.float32)
        return dict(card_ids=ids, text_ids=tids, card_feats=f, loc_ids=lid, loc_feats=lf, glob=glob, mask=mask)
