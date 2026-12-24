"""v8 : 271 cartes, les fins de tour, Thanos, les évolutions. Part de v7 ; 9 M de décisions, environ 375 000 parties.
40 % de decks connus (27, ceux de fin de tour comptent triple), 30 % modifiés, 30 % au hasard.
Mesures avec réflexion contre le finisher. Reprenable, même dans une autre machine : l'avancement est sur la branche v8-en-cours.

    python run_v8.py              # ou --essai pour vérifier que tout marche, en 3 minutes et sans rien envoyer
"""
import json, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np
import torch
from run_v3 import COMMON
from session_tools import backup, every, publish, restore
from snapsim import DECKS, FRESH, HELD_OUT, META, TRAIN, Brain
from snapsim.model import export, load, save

TRY = "--essai" in sys.argv
GOAL, GAMES = (100_000, 20) if TRY else (9_000_000, 500)
D, BRANCH = Path("models/v8-essai" if TRY else "models/v8"), "v8-en-cours"
LAST, RES = D / "latest.pt", D / "v8.json"
SETS = {"27 decks d'entraînement": {**TRAIN, **META, **FRESH}, "fins de tour": {k: DECKS[k] for k in ("endturn", "firststeps")},
        "9 decks ajoutés": FRESH, f"{len(HELD_OUT)} decks jamais vus": HELD_OUT}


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
        subprocess.run([sys.executable, "-u", "train.py", "--dir", str(D), "--start", "pretrained/v7.pt", "--span", f"0,{GOAL}", "--lr", "2e-3",
                        "--hide-ids", "0.15", "--random-decks", "0.3", "--mutate-decks", "0.3", *COMMON, "--decks", "v8", "--look", "2"], check=True)
        print(f"entraînement fini en {(time.time() - t) / 60:.0f} min", flush=True)
    save(load(LAST)[0], D / "v8.pt")
    if not TRY:
        backup(BRANCH, [LAST, RES])
    res = json.loads(RES.read_text()) if RES.exists() else {}
    every_deck, gaps = list(DECKS.values()), []
    brains = {n: Brain(list(export(load(p)[0], None))) for n, p in (("v8", D / "v8.pt"), ("v7", "pretrained/v7.pt"))}
    for name, decks in SETS.items():
        if name not in res:
            r = {n: np.array(b.versus(list(decks.values()), every_deck, GAMES, beam=6, changed=3, seed=11, bot="finisher")) for n, b in brains.items()}
            d, pm = r["v8"] - r["v7"], lambda x: round(196 * float(x.std()) / len(x) ** 0.5, 1)
            res[name] = {**{n: [round(100 * float(x.mean()), 1), pm(x)] for n, x in r.items()}, "écart": [round(100 * float(d.mean()), 1), pm(d)]}
            RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
        print(name, "| avec réflexion contre le finisher |", res[name], flush=True)
        gaps.append(res[name]["écart"][0])
    # v8 devient la meilleure si elle n'est pas moins bonne, sur l'ensemble des decks appris et jamais vus
    res["retenu"] = bool(gaps[0] + gaps[3] >= 0)
    res["décisions"] = GOAL
    RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print("v8 retenue :", res["retenu"], flush=True)
    if not TRY:
        Path("results").mkdir(exist_ok=True)
        shutil.copy(D / "v8.pt", "pretrained/v8.pt"); shutil.copy(RES, "results/v8.json")
        with open("results/v8_journal.jsonl", "w") as f:
            f.write((D / "log.jsonl").read_text() if (D / "log.jsonl").exists() else "")
        publish(["pretrained/v8.pt", "results/v8.json", "results/v8_journal.jsonl"], "v8 : entraînée sur les 271 cartes et 27 decks", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
