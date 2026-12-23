"""Vitesse du moteur et matrice de matchups avec l'agent glouton.  python benchmark.py [parties_par_matchup]"""
import sys, time
from snapsim import DECKS
from snapsim.agents import GreedyAgent, RandomAgent, play_game
from snapsim.env import SnapEnv
import numpy as np

n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
t = time.time()
for s in range(1000):
    play_game(DECKS["destroy"], DECKS["ongoing"], RandomAgent(s), RandomAgent(s + 1), s)
print(f"moteur seul : {1000 / (time.time() - t):.0f} parties/s")
env, t, steps = SnapEnv(seed=0), time.time(), 0
for _ in range(300):
    o, done = env.reset(), False
    while not done:
        o, _, done = env.step(env.rng.choice(np.flatnonzero(o["mask"])))
        steps += 1
dt = time.time() - t
print(f"avec observations : {300 / dt:.0f} parties/s, {steps / dt:.0f} décisions/s")
w = sum(play_game(d, d, GreedyAgent(s * 7 + 50), RandomAgent(s * 7 + 53), 10**6 + s).winner == 0 for d in DECKS.values() for s in range(n))
print(f"glouton contre hasard, même deck : {w / n / len(DECKS):.0%} de victoires")
print("\nVictoires de la ligne contre la colonne (glouton des deux côtés, nul = 0,5)")
print(" " * 9 + "".join(f"{k:>9}" for k in DECKS))
for a, da in DECKS.items():
    row = ""
    for b, db in DECKS.items():
        r = [play_game(da, db, GreedyAgent(s * 7 + 50), GreedyAgent(s * 7 + 53), 10**6 + s).winner for s in range(n)]
        row += f"{sum(0.5 if x is None else x == 0 for x in r) / n:>9.0%}"
    print(f"{a:<9}{row}")
