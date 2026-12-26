"""v11 : les 145 étiquettes (75 avant) et des decks à thème. Part de v10, qui joue comme v8 mais a déjà vu les 519 cartes ; 18 M de
décisions, environ 750 000 parties. Decks : 87 connus et 600 à thème, un sur quatre modifié, un sur dix au hasard ; une carte sur quatre réduite à ses étiquettes. Mesures IA contre IA, avec réflexion des deux côtés, contre v8 (celle de la page).
Reprenable, même dans une autre machine : l'avancement est sur la branche v11-en-cours.

    python run_v11.py             # ou --essai pour vérifier que tout marche, en quelques minutes et sans rien envoyer
"""
import json, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np
import torch
from deck_score import themed_decks
from run_v3 import COMMON
from session_tools import backup, every, publish, restore
from snapsim import DECKS, FRESH, HELD_OUT, LATE, META, RECENT, TRAIN, Brain
from snapsim.model import export, load, save

TRY = "--essai" in sys.argv
GOAL, GAMES = (100_000, 20) if TRY else (18_000_000, 600)
D, BRANCH = Path("models/v11-essai" if TRY else "models/v11"), "v11-en-cours"
LAST, RES = D / "latest.pt", D / "v11.json"
SETS = {"tous les decks": DECKS, "32 decks récents appris": RECENT, f"{len(HELD_OUT)} decks jamais vus": HELD_OUT,
        "55 decks plus anciens": {**TRAIN, **META, **FRESH, **LATE},
        "120 decks à thème jamais vus": {f"t{i}": d for i, d in enumerate(themed_decks(120, 4040))}}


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
        subprocess.run([sys.executable, "-u", "train.py", "--dir", str(D), "--start", "pretrained/v10.pt", "--span", f"0,{GOAL}", "--lr", "2e-3",
                        "--hide-ids", "0.25", "--random-decks", "0.1", "--mutate-decks", "0.25", *COMMON, "--decks", "v11", "--look", "2"], check=True)
        print(f"entraînement fini en {(time.time() - t) / 60:.0f} min", flush=True)
    save(load(LAST)[0], D / "v11.pt")
    if not TRY:
        backup(BRANCH, [LAST, RES])
    res = json.loads(RES.read_text()) if RES.exists() else {}
    brains, no = {n: Brain(list(export(load(p)[0], None))) for n, p in (("v11", D / "v11.pt"), ("v8", "pretrained/v8.pt"))}, (9.0, -9.0)
    for i, (name, decks) in enumerate(SETS.items()):   # mêmes decks des deux côtés, sans mise
        if name not in res:
            A, B, d = brains["v11"], brains["v8"], list(decks.values())
            x = (np.sign(A.cubes(A, no, B, B, no, d, d, GAMES * (4 if i == 0 else 1), plans=16, worlds=16, changed=0, seed=21 + i)) + 1) / 2
            res[name] = [round(100 * float(x.mean()), 1), round(196 * float(x.std()) / len(x) ** 0.5, 1)]
            RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
            if not TRY:
                backup(BRANCH, [LAST, RES])
        print("v11 contre v8, avec réflexion |", name, "|", res[name], flush=True)
    x, m = res["tous les decks"]
    res["retenu"] = bool(x - m > 50)                    # meilleure au-delà du hasard des parties
    res["décisions"] = GOAL
    RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print("v11 retenue :", res["retenu"], flush=True)
    if not TRY:
        Path("results").mkdir(exist_ok=True)
        shutil.copy(D / "v11.pt", "pretrained/v11.pt"); shutil.copy(RES, "results/v11.json")
        with open("results/v11_journal.jsonl", "w") as f:
            f.write((D / "log.jsonl").read_text() if (D / "log.jsonl").exists() else "")
        publish(["pretrained/v11.pt", "results/v11.json", "results/v11_journal.jsonl"], "v11 : 145 étiquettes et decks à thème", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
