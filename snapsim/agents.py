"""Adversaires de référence. agent(game, joueur, actions_légales) -> action"""
import math
import random
from .engine import END_TURN, SNAP, RETREAT


class RandomAgent:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def __call__(self, g, p, legal):
        a = [x for x in legal if x not in (SNAP, RETREAT)]
        plays = [x for x in a if x != END_TURN]
        return self.rng.choice(plays) if plays and self.rng.random() < 0.9 else END_TURN


class GreedyAgent:
    """Joue le coup qui améliore le plus le plateau après sa résolution, sans voir le jeu adverse."""
    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    @staticmethod
    def value(g, p):
        v = 0.0
        for l in range(3):
            d = g.loc_power(l, p) - g.loc_power(l, 1 - p)
            v += 1 / (1 + math.exp(-max(-60, min(60, d / 4)))) + 0.005 * d
        return v

    def __call__(self, g, p, legal):
        base = g.determinize(p, self.rng.getrandbits(32))
        best, best_v = END_TURN, -1e9
        for a in legal:
            if a in (SNAP, RETREAT):
                continue
            s = base.clone(1)
            spent = 0.0
            if a != END_TURN:
                before = s.energy[p]
                s.act(p, a)
                spent = before - s.energy[p]
            s.resolve()
            v = self.value(s, p) + 0.01 * spent
            if v > best_v:
                best, best_v = a, v
        return best


def play_game(deck0, deck1, a0, a1, seed=None):
    from .engine import Game
    g = Game(deck0, deck1, seed)
    ag = (a0, a1)
    while not g.done:
        for p in (0, 1):
            while not g.done and not g.passed[p]:
                t = g.turn
                g.act(p, ag[p](g, p, g.legal_actions(p)))
                if g.turn != t:
                    break
    return g
