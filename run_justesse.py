"""Les pourcentages de la page sont-ils justes ? v8 joue contre elle-même, réglée comme sur la page, avec les decks connus. À chaque tour on note ce
qu'elle annonce, puis si elle gagne. Aucun entraînement. Reprenable : l'avancement est sur la branche justesse-en-cours.

    python run_justesse.py        # ou --essai, sans rien envoyer
"""
import json, sys, time
from pathlib import Path
import numpy as np
from session_tools import backup, every, publish, restore
from snapsim import DECKS, Brain
from snapsim.model import export, load

TRY, BRANCH = "--essai" in sys.argv, "justesse-en-cours"
D = Path("models/justesse-essai" if TRY else "models/justesse")
PART, PARTS, HOURS = (20, 1, 1) if TRY else (100, 24, 1.75)
START = D / "debut.txt"


def table(x):
    """Par tours restants : (annoncé moyen, réel, marge, nombre), en 10 groupes de même taille."""
    out = {}
    for left in sorted(set(x[:, 1])):
        y = x[x[:, 1] == left]
        y = y[np.argsort(y[:, 2], kind="stable")]
        out[int(left)] = [[round(float(g[:, 2].mean()), 3), round(float(g[:, 3].mean()), 3), round(1.96 * float(g[:, 3].std()) / len(g) ** 0.5, 3), len(g)] for g in np.array_split(y, 10) if len(g)]
    return out


def main():
    D.mkdir(parents=True, exist_ok=True)
    if not TRY:
        if restore(BRANCH, D):
            print("reprise de l'avancement", flush=True)
        every(8, lambda: backup(BRANCH, [START, *sorted(D.glob("dit_*.npy"))]))
    if not START.exists():
        START.write_text(str(time.time()))
    end = float(START.read_text()) + 3600 * HOURS
    B, K = Brain(list(export(load("pretrained/v8.pt")[0], None))), list(DECKS.values())
    for k in range(PARTS):
        f, t = D / f"dit_{k:02d}.npy", time.time()
        if not f.exists():
            if time.time() > end and k >= 8:
                print("limite de temps atteinte", flush=True)
                break
            x = np.array(B.said(K, K, PART, (24, 6, 4, 24), seed=6000011 * (k + 1)), np.float32)
            x[:, 0] += k * PART
            np.save(f, x)
        print(f"{(k + 1) * PART} parties, {time.time() - t:.0f} s", flush=True)
    x = np.concatenate([np.load(f) for f in sorted(D.glob("dit_*.npy"))])
    res = dict(parties=int(len(set(x[:, 0]))), tours_restants=table(x))
    for left, rows in res["tours_restants"].items():
        print("tours restants :", left, "|", "  ".join(f"{100 * a:.0f}→{100 * b:.0f}" for a, b, *_ in rows), flush=True)
    if not TRY:
        Path("results").mkdir(exist_ok=True)
        np.save("results/justesse.npy", x)
        Path("results/justesse.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        publish(["results/justesse.json", "results/justesse.npy"], "Justesse des pourcentages annoncés, tour par tour", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
