"""Dernier tour : l'IA cherche les combos et imagine un adversaire qui réfléchit (Budget.wide et reply). IA contre IA, v8 des deux côtés, réflexion.

    python dernier_tour.py justesse 1500        # chances annoncées au dernier tour, avant et après, contre le résultat
    python dernier_tour.py duel 24 6 2000       # victoires de la nouvelle façon contre l'ancienne, en aller-retour
    python dernier_tour.py tour 24,6 0,0 1500 7 # la même chose, le dernier tour seulement : plus précis
"""
import sys, time
import numpy as np
from run_duel import summary
from snapsim import DECKS, Brain
from snapsim.model import export, load

B, K, t = Brain(list(export(load("pretrained/v8.pt")[0], None))), list(DECKS.values()), time.time()
if sys.argv[1] == "justesse":
    x = np.array(B.last_turn(K, K, int(sys.argv[2]), (24, 6), seed=5))
    for i, name in enumerate(("avant", "après")):
        q, y = x[:, i], x[:, 2]
        print(name, "| écart de Brier", round(float(((q - y) ** 2).mean()), 4), "| annoncé", round(100 * q.mean(), 1), "réel", round(100 * y.mean(), 1))
        for a, b in ((0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, .9), (.9, .99), (.99, 1.01)):
            m = (q >= a) & (q < b)
            if m.any():
                print(f"   annoncé {100 * q[m].mean():5.1f} % : réel {100 * y[m].mean():5.1f} % ({m.sum()})")
elif sys.argv[1] == "tour":
    a, b, n, s = [int(v) for v in sys.argv[2].split(",")], [int(v) for v in sys.argv[3].split(",")], int(sys.argv[4]), int(sys.argv[5])
    x = np.array(B.last_duel(K, K, n, tuple(a), tuple(b), seed=s))
    print(a, "contre", b, "|", 2 * n, "derniers tours |", round(100 * x.mean(), 2), "% ±", round(196 * x.std() / n ** 0.5, 2))
else:
    w, r, n = map(int, sys.argv[2:5])
    x = np.array(B.cubes(B, (9.0, -9.0), B, B, (9.0, -9.0), K, K, n, plans=16, worlds=16, changed=0, seed=int(sys.argv[5]) if len(sys.argv) > 5 else 31, back=True, smart=(w, r)))
    print(w, r, summary((np.sign(x) + 1) / 2))
print(f"{time.time() - t:.0f} s")
