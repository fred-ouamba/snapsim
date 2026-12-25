"""Piste non retenue : v8 apprend de ses propres parties avec réflexion (expert.py). Trois manches : 13 minutes de parties, puis apprentissage sur
toutes les parties vues. expert n'est retenue que si elle bat v8 en duel, avec réflexion des deux côtés. Environ 1 h.
Reprenable : le modèle de chaque manche est sur la branche expert-en-cours. --essai : quelques minutes, sans rien envoyer.

Essais préparatoires (24 décembre) : 4 400 parties, une manche : 48,4 % ±3,3 contre v9. Pas de gain à cette petite échelle."""
import json, sys, time
from pathlib import Path
import numpy as np
from expert import gather, join, learn
from session_tools import backup, publish, restore
from snapsim import DECKS, Brain
from snapsim.model import export, load, save

TRY, BRANCH = "--essai" in sys.argv, "expert-en-cours"
D = Path("models/expert-essai" if TRY else "models/expert")
ROUNDS, MINUTES, DUEL = (2, 0.3, 40) if TRY else (3, 13, 1500)


def main():
    D.mkdir(parents=True, exist_ok=True)
    if TRY:
        for f in D.glob("*"):
            f.unlink()
    elif restore(BRANCH, D):
        print("reprise de l'avancement", flush=True)
    note, parts = D / "expert.json", []
    res = json.loads(note.read_text()) if note.exists() else {"manches": []}
    log = lambda *a: print(*a, flush=True)
    for r in range(ROUNDS):
        f = D / f"manche_{r + 1}.pt"
        if f.exists():
            continue
        net, t = load(D / f"manche_{r}.pt" if r else "pretrained/v8.pt")[0], time.time()
        data, games = gather(net, DECKS, MINUTES, 10 ** 6 * (r + 1), plans=6, worlds=4)
        parts.append(data)
        log(f"manche {r + 1} : {games} parties, {len(data['note'])} décisions, {(time.time() - t) / 60:.1f} min")
        end = learn(net, join(parts), lr=3e-4, seed=r, log=log)
        res["manches"].append(dict(parties=games, décisions=len(data["note"]), **{k: float(v) for k, v in end.items()}))
        save(net, f)
        note.write_text(json.dumps(res, ensure_ascii=False, indent=1))
        if not TRY:
            backup(BRANCH, [*D.glob("*.pt"), note])
    A, B = (Brain(list(export(load(p)[0], None))) for p in (D / f"manche_{ROUNDS}.pt", "pretrained/v8.pt"))
    no, known = (9.0, -9.0), list(DECKS.values())
    x = (np.sign(A.cubes(A, no, B, B, no, known, known, DUEL, plans=16, worlds=16, changed=0, seed=77)) + 1) / 2
    p, m = 100 * float(x.mean()), 196 * float(x.std()) / DUEL ** 0.5
    res.update(duel={"expert contre v8": [round(p, 1), round(m, 1)]}, retenu=p - m > 50)
    log("avec réflexion des deux côtés |", res["duel"], "| retenue :", res["retenu"])
    note.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    if not TRY:
        save(load(D / f"manche_{ROUNDS}.pt")[0], "pretrained/expert.pt")
        Path("results/expert.json").write_text(note.read_text())
        publish(["pretrained/expert.pt", "results/expert.json"], "expert : apprise de ses parties avec réflexion", BRANCH)
    log("TERMINÉ")


if __name__ == "__main__":
    main()
