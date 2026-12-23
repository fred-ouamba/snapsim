"""Mesure l'IA avec réflexion.  python arena.py --model pretrained/v1.pt --games 1000 --plans 16 --worlds 16"""
import argparse, time
import numpy as np
import torch
from snapsim import DECKS, STARTER, VecEnv
from snapsim.model import choose, load
from snapsim.search import Searcher


def match(net, decks, opponent, n, seed, player, other=None):
    """player(env, idx) contre un bot ("greedy", "random") ou contre le modèle `other` sans réflexion.
    Renvoie les résultats (1, 0,5, 0) et le deck joué. Une seule partie comptée par environnement."""
    env = VecEnv(n, list(decks.values()), seed=seed, opponent="self" if other else opponent)
    o = env.observe()
    seat = np.arange(n) % 2 if other else o["player"].copy()
    dk, res, got = o["decks"].copy(), np.zeros(n), np.zeros(n, bool)
    while not got.all():
        a = np.full(n, 21, np.int64)                    # les parties déjà comptées passent leur tour
        mine = np.flatnonzero((o["player"] == seat) & ~got)
        if len(mine):
            a[mine] = player(env, mine.tolist())
        if other:
            t = np.flatnonzero((o["player"] != seat) & ~got)
            if len(t):
                a[t] = choose(other, {k: v[t] for k, v in o.items()}, True)
        o = env.step(a)
        new = o["done"] & ~got
        res[new] = (o["reward"][new, seat[new]] + 1) / 2
        got |= new
    return res, dk[np.arange(n), seat]


def show(name, res, dk, decks, t):
    n = len(res)
    by = " ".join(f"{k} {res[dk == i].mean():.1%}" for i, k in enumerate(decks) if (dk == i).any())
    print(f"{name:<44} {res.mean():.1%} ±{1.96 * res.std() / n ** 0.5:.1%}   {1000 * t / n:5.0f} ms/partie   {by}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="pretrained/v2.pt")
    ap.add_argument("--games", type=int, default=1000)
    ap.add_argument("--plans", type=int, default=16)
    ap.add_argument("--worlds", type=int, default=16)
    ap.add_argument("--rollouts", type=int, default=1)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    net = load(a.model)[0]
    kw = dict(plans=a.plans, worlds=a.worlds, rollouts=a.rollouts)
    for opp in ("greedy", "random", "modèle seul"):
        t = time.time()
        r = match(net, STARTER, opp, a.games, a.seed, Searcher(net, **kw), net if opp == "modèle seul" else None)
        show(f"réflexion contre {opp}", *r, STARTER, time.time() - t)
