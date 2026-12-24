"""v9 : 356 cartes, dont les deux lots du 24 décembre (Objectifs, vol, fusions, cartes endormies, Horde). Part de v8 ;
9 M de décisions, environ 375 000 parties. 40 % de decks connus (55, les 28 derniers comptent double), 30 % modifiés, 30 % au hasard.
Mesures avec réflexion, contre le finisher et contre v8. Reprenable, même dans une autre machine : l'avancement est sur la branche v9-en-cours.

    python run_v9.py              # ou --essai pour vérifier que tout marche, en 3 minutes et sans rien envoyer
"""
import json, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np
import torch
from run_v3 import COMMON
from session_tools import backup, every, publish, restore
from snapsim import DECKS, FRESH, HELD_OUT, LATE, META, TRAIN, Brain
from snapsim.model import export, load, save

TRY = "--essai" in sys.argv
GOAL, GAMES = (100_000, 20) if TRY else (9_000_000, 400)
D, BRANCH = Path("models/v9-essai" if TRY else "models/v9"), "v9-en-cours"
LAST, RES = D / "latest.pt", D / "v9.json"
SETS = {"55 decks d'entraînement": {**TRAIN, **META, **FRESH, **LATE}, "28 decks des deux lots": LATE,
        "27 decks de v8": {**TRAIN, **META, **FRESH}, f"{len(HELD_OUT)} decks jamais vus": HELD_OUT}


def main():
    if TRY:
        shutil.rmtree(D, ignore_errors=True)
    elif restore(BRANCH, D):
        print("reprise de l'avancement", flush=True)
    D.mkdir(parents=True, exist_ok=True)
    if not TRY:
        every(8, lambda: backup(BRANCH, [LAST, RES]))
    t = time.time()
    if not LAST.exists() or torch.load(LAST, weights_only=True)["st"]["decisions"] < GOAL:
        subprocess.run([sys.executable, "-u", "train.py", "--dir", str(D), "--start", "pretrained/v8.pt", "--span", f"0,{GOAL}", "--lr", "2e-3",
                        "--hide-ids", "0.15", "--random-decks", "0.3", "--mutate-decks", "0.3", *COMMON, "--decks", "v9", "--look", "2"], check=True)
        print(f"entraînement fini en {(time.time() - t) / 60:.0f} min", flush=True)
    save(load(LAST)[0], D / "v9.pt")
    if not TRY:
        backup(BRANCH, [LAST, RES])
    res = json.loads(RES.read_text()) if RES.exists() else {}
    every_deck, gaps = list(DECKS.values()), []
    brains = {n: Brain(list(export(load(p)[0], None))) for n, p in (("v9", D / "v9.pt"), ("v8", "pretrained/v8.pt"))}
    for name, decks in SETS.items():
        if name not in res:
            r = {n: np.array(b.versus(list(decks.values()), every_deck, GAMES, beam=6, changed=3, seed=11, bot="finisher")) for n, b in brains.items()}
            d, pm = r["v9"] - r["v8"], lambda x: round(196 * float(x.std()) / len(x) ** 0.5, 1)
            res[name] = {**{n: [round(100 * float(x.mean()), 1), pm(x)] for n, x in r.items()}, "écart": [round(100 * float(d.mean()), 1), pm(d)]}
            RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
        print(name, "| avec réflexion contre le finisher |", res[name], flush=True)
        gaps.append(res[name]["écart"][0])
    if "duel" not in res:                               # IA contre IA : mêmes decks des deux côtés, 3 cartes changées, aucune mise
        A, B, no = brains["v9"], brains["v8"], (9.0, -9.0)
        x = (np.sign(A.cubes(A, no, B, B, no, every_deck, every_deck, 20 if TRY else 800, plans=16, worlds=16, changed=3, seed=12)) + 1) / 2
        res["duel"] = {"v9 contre v8": [round(100 * float(x.mean()), 1), round(196 * float(x.std()) / len(x) ** 0.5, 1)]}
        RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print("avec réflexion des deux côtés |", res["duel"], flush=True)
    # v9 devient la meilleure si elle n'est pas moins bonne, sur l'ensemble des decks appris et jamais vus
    res["retenu"] = bool(gaps[0] + gaps[3] >= 0)
    res["décisions"] = GOAL
    RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print("v9 retenue :", res["retenu"], flush=True)
    if not TRY:
        Path("results").mkdir(exist_ok=True)
        shutil.copy(D / "v9.pt", "pretrained/v9.pt"); shutil.copy(RES, "results/v9.json")
        with open("results/v9_journal.jsonl", "w") as f:
            f.write((D / "log.jsonl").read_text() if (D / "log.jsonl").exists() else "")
        publish(["pretrained/v9.pt", "results/v9.json", "results/v9_journal.jsonl"], "v9 : entraînée sur les 356 cartes et 55 decks", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
