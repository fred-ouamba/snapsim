"""v10 : 519 cartes et 191 lieux. Part de v9 ; 18 M de décisions, environ 750 000 parties. 40 % de decks connus (87, les 32 derniers
comptent double), 30 % modifiés, 30 % au hasard. Mesures IA contre IA, avec réflexion des deux côtés, contre v8 (celle de la page).
Reprenable, même dans une autre machine : l'avancement est sur la branche v10-en-cours.

    python run_v10.py             # ou --essai pour vérifier que tout marche, en quelques minutes et sans rien envoyer
"""
import json, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np
import torch
from run_v3 import COMMON
from session_tools import backup, every, publish, restore
from snapsim import DECKS, FRESH, HELD_OUT, LATE, META, RECENT, TRAIN, Brain
from snapsim.model import export, load, save

TRY = "--essai" in sys.argv
GOAL, GAMES = (100_000, 20) if TRY else (18_000_000, 600)
D, BRANCH = Path("models/v10-essai" if TRY else "models/v10"), "v10-en-cours"
LAST, RES = D / "latest.pt", D / "v10.json"
SETS = {"tous les decks": DECKS, "32 decks récents appris": RECENT, f"{len(HELD_OUT)} decks jamais vus": HELD_OUT,
        "55 decks plus anciens": {**TRAIN, **META, **FRESH, **LATE}}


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
        subprocess.run([sys.executable, "-u", "train.py", "--dir", str(D), "--start", "pretrained/v9.pt", "--span", f"0,{GOAL}", "--lr", "2e-3",
                        "--hide-ids", "0.15", "--random-decks", "0.3", "--mutate-decks", "0.3", *COMMON, "--decks", "v10", "--look", "2"], check=True)
        print(f"entraînement fini en {(time.time() - t) / 60:.0f} min", flush=True)
    save(load(LAST)[0], D / "v10.pt")
    if not TRY:
        backup(BRANCH, [LAST, RES])
    res = json.loads(RES.read_text()) if RES.exists() else {}
    brains, no = {n: Brain(list(export(load(p)[0], None))) for n, p in (("v10", D / "v10.pt"), ("v8", "pretrained/v8.pt"))}, (9.0, -9.0)
    for i, (name, decks) in enumerate(SETS.items()):   # mêmes decks des deux côtés, sans mise
        if name not in res:
            A, B, d = brains["v10"], brains["v8"], list(decks.values())
            x = (np.sign(A.cubes(A, no, B, B, no, d, d, GAMES * (2 if i == 0 else 1), plans=16, worlds=16, changed=0, seed=21 + i)) + 1) / 2
            res[name] = [round(100 * float(x.mean()), 1), round(196 * float(x.std()) / len(x) ** 0.5, 1)]
            RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
            if not TRY:
                backup(BRANCH, [LAST, RES])
        print("v10 contre v8, avec réflexion |", name, "|", res[name], flush=True)
    res["retenu"] = bool(res["tous les decks"][0] > 50)
    res["décisions"] = GOAL
    RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print("v10 retenue :", res["retenu"], flush=True)
    if not TRY:
        Path("results").mkdir(exist_ok=True)
        shutil.copy(D / "v10.pt", "pretrained/v10.pt"); shutil.copy(RES, "results/v10.json")
        with open("results/v10_journal.jsonl", "w") as f:
            f.write((D / "log.jsonl").read_text() if (D / "log.jsonl").exists() else "")
        publish(["pretrained/v10.pt", "results/v10.json", "results/v10_journal.jsonl"], "v10 : entraînée sur les 519 cartes et 191 lieux", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
