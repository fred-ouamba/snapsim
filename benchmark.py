"""Vitesse, équité entre les deux joueurs et matchups de l'agent glouton.  python benchmark.py [parties_par_matchup]"""
import os, sys, time
import numpy as np
from snapsim import DECKS, VecEnv, play_many

n = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
print(f"{os.cpu_count()} coeurs")
t = time.time()
play_many(DECKS["destroy"], DECKS["ongoing"], "random", "random", 200_000)
print(f"moteur seul, hasard : {200_000 / (time.time() - t):,.0f} parties/s")
t = time.time()
play_many(DECKS["destroy"], DECKS["ongoing"], "greedy", "greedy", 10_000)
print(f"glouton contre glouton : {10_000 / (time.time() - t):,.0f} parties/s")
env, rng = VecEnv(4096, list(DECKS.values())), np.random.default_rng(0)
o, dt, games = env.observe(), 0, 0
for _ in range(100):
    a = (o["mask"] * rng.random(o["mask"].shape)).argmax(1)
    t = time.time()
    o = env.step(a)
    dt += time.time() - t
    games += o["done"].sum()
print(f"VecEnv(4096), observations comprises : {409_600 / dt:,.0f} décisions/s, {games / dt:,.0f} parties/s\n")

def score(a, b, x, y, n, seed=0):
    w = play_many(DECKS[a], DECKS[b], x, y, n, seed)
    return (w[0] + w[2] / 2) / n

print(f"équité : le joueur 0 gagne {np.mean([score(d, d, 'greedy', 'greedy', 20_000) for d in DECKS]):.1%} des miroirs")
print(f"glouton contre hasard, même deck : {np.mean([score(d, d, 'greedy', 'random', n) for d in DECKS]):.1%}\n")
print("Victoires de la ligne contre la colonne (glouton des deux côtés, nul = 0,5)")
print(" " * 9 + "".join(f"{k:>9}" for k in DECKS))
for a in DECKS:
    print(f"{a:<9}" + "".join(f"{score(a, b, 'greedy', 'greedy', n, 1):>9.0%}" for b in DECKS))
