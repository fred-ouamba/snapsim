"""v11 contre v8, seulement avec les 3 decks Arishem, réflexion des deux côtés. Parties aller-retour : la même partie (mêmes decks, mêmes 12 cartes
créées par Arishem, mêmes mélanges, mêmes lieux) est jouée deux fois en échangeant les IA, puis on passe à une autre. Repère : v8 contre elle-même,
donc le hasard pur. Reprenable : l'avancement est sur la branche arishem-en-cours. Aucun entraînement.

    python run_arishem.py         # ou --essai, sans rien envoyer
"""
import json, sys, time
from pathlib import Path
import numpy as np
from run_duel import summary
from session_tools import backup, every, publish, restore
from snapsim import DECKS, Brain
from snapsim.decks import JUDGE
from snapsim.model import export, load

TRY, BRANCH = "--essai" in sys.argv, "arishem-en-cours"
D = Path("models/arishem-essai" if TRY else "models/arishem")
PART = 60 if TRY else 500
MATCHES = [("v11", "v8", 20), ("v8", "v8", 8)]                       # et le nombre de tranches de PART parties


def main():
    D.mkdir(parents=True, exist_ok=True)
    if not TRY:
        if restore(BRANCH, D):
            print("reprise de l'avancement", flush=True)
        every(8, lambda: backup(BRANCH, sorted(D.glob("*.npy"))))
    net = {k: Brain(list(export(load(f"pretrained/{k}.pt")[0], None))) for k in ("v11", "v8")}
    no, known, res = (9.0, -9.0), list(DECKS.values()), {}           # sans snap ni fuite : on compte les victoires
    for a, b, n in MATCHES:
        for i in range(1 if TRY else n):
            f, t = D / f"{a}_{b}_{i:02d}.npy", time.time()
            if not f.exists():
                x = net[a].cubes(net[a], no, net[b], net[b], no, list(JUDGE.values()), known, PART, plans=16, worlds=16, changed=0, seed=7000003 * (i + 1), back=True)
                np.save(f, ((np.sign(x) + 1) / 2).astype(np.float32))
            res[f"{a} contre {b}"] = summary(np.concatenate([np.load(g) for g in sorted(D.glob(f"{a}_{b}_*.npy"))]))
            print(a, "contre", b, res[f"{a} contre {b}"], f"{time.time() - t:.0f} s", flush=True)
    if not TRY:
        Path("results").mkdir(exist_ok=True)
        Path("results/arishem_v11_v8.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        publish(["results/arishem_v11_v8.json"], "v11 contre v8 avec les decks Arishem, aller-retour", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
