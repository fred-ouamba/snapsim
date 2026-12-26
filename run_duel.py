"""Parties aller-retour entre deux IA, avec réflexion des deux côtés : chaque duel se joue deux fois, avec les mêmes decks, les mêmes mélanges
et les mêmes lieux, et les IA changent de siège. Trois matchs : v11 contre v8, et deux repères, v8 contre elle-même (le hasard pur) et
v3, une version ancienne, contre v8 (un vrai écart). Environ 2 h 30. Reprenable : l'avancement est sur la branche duel-en-cours.

    python run_duel.py            # ou --essai, sans rien envoyer
"""
import json, sys
from pathlib import Path
import numpy as np
from session_tools import backup, every, publish, restore
from snapsim import DECKS, Brain
from snapsim.model import export, load

TRY, BRANCH, D = "--essai" in sys.argv, "duel-en-cours", Path("models/duel-essai" if "--essai" in sys.argv else "models/duel")
PART = 20 if TRY else 500
MATCHES = [("v11", "v8", 20), ("v8", "v8", 6), ("v3", "v8", 6)]     # et le nombre de tranches de PART parties


def summary(x):
    """x : résultats de la première IA (1, 0.5 ou 0), par duels de deux parties."""
    m = x.reshape(-1, 2).mean(1)
    pct = lambda v: round(100 * float(v), 1)
    return dict(parties=len(x), victoires=pct(m.mean()), marge=pct(1.96 * m.std() / len(m) ** 0.5), gagne_les_deux=pct((m > 0.5).mean()), partage=pct((m == 0.5).mean()), perd_les_deux=pct((m < 0.5).mean()))


def main():
    D.mkdir(parents=True, exist_ok=True)
    if not TRY:
        if restore(BRANCH, D):
            print("reprise de l'avancement", flush=True)
        every(8, lambda: backup(BRANCH, sorted(D.glob("*.npy"))))
    net = {k: Brain(list(export(load(f"pretrained/{k}.pt")[0], None))) for k in {x for a, b, _ in MATCHES for x in (a, b)}}
    no, d, res = (9.0, -9.0), list(DECKS.values()), {}
    for a, b, n in MATCHES:
        for i in range(1 if TRY else n):
            f = D / f"{a}_{b}_{i:02d}.npy"
            if not f.exists():
                x = net[a].cubes(net[a], no, net[b], net[b], no, d, d, PART, plans=16, worlds=16, changed=0, seed=1000003 * (i + 1), back=True)
                np.save(f, ((np.sign(x) + 1) / 2).astype(np.float32))
            res[f"{a} contre {b}"] = summary(np.concatenate([np.load(g) for g in sorted(D.glob(f"{a}_{b}_*.npy"))]))
            print(a, "contre", b, res[f"{a} contre {b}"], flush=True)
    if not TRY:
        Path("results").mkdir(exist_ok=True)
        Path("results/duel_v11_v8.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        publish(["results/duel_v11_v8.json"], "v11 contre v8 en parties aller-retour", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
