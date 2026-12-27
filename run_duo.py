"""Essai « duo », pas une nouvelle version : une IA partie de v7 qui ne s'entraîne qu'à jouer 2 decks, Arishem et le n° 1 de l'évaluateur, contre
elle-même. Puis des parties aller-retour contre v8 (celle de la page) avec ces 2 decks seulement, réflexion des deux côtés : la même partie est jouée
deux fois en échangeant les IA. Tout tient en moins de 4 h : les parties s'arrêtent à MAX_GAMES ou à la limite de temps.
Reprenable : l'avancement est sur la branche duo-en-cours. La page garde v8.

    python run_duo.py             # ou --essai, sans rien envoyer
"""
import json, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np
import torch
sys.path.insert(0, "reference")
from pysnap.rng import M, Rng
from run_duel import summary
from run_v3 import COMMON
from session_tools import backup, every, publish, restore
from snapsim import DECKS, Brain
from snapsim.model import export, load, save
from train import DUO

TRY, BRANCH = "--essai" in sys.argv, "duo-en-cours"
GOAL, HOURS, PART, MAX_GAMES = (100_000, 1, 40, 80) if TRY else (14_000_000, 3.75, 200, 6000)
D = Path("models/duo-essai" if TRY else "models/duo")
LAST, START = D / "latest.pt", D / "debut.txt"
NAMES = ["Arishem", "n° 1 de l'évaluateur"]
saved = lambda: [START, LAST, *sorted(D.glob("duo_v8_*.npy"))]


def decks_of(seed, n):
    """Les decks (siège 0, siège 1) de chaque aller-retour : les deux premiers tirages de `cubes`."""
    out = []
    for i in range(n // 2):
        r = Rng(seed ^ (i * 0xD1342543DE82EF95 & M))
        out.append((r.randrange(2), r.randrange(2)))
    return np.array(out)


def main():
    if TRY:
        shutil.rmtree(D, ignore_errors=True)
    elif restore(BRANCH, D):
        print("reprise de l'avancement", flush=True)
    D.mkdir(parents=True, exist_ok=True)
    if not START.exists():
        START.write_text(str(time.time()))
    end = float(START.read_text()) + 3600 * HOURS
    if not TRY:
        every(8, lambda: backup(BRANCH, saved()))
    t = time.time()
    if not LAST.exists() or torch.load(LAST, weights_only=True)["st"]["decisions"] < GOAL:
        subprocess.run([sys.executable, "-u", "train.py", "--dir", str(D), "--start", "pretrained/v7.pt", "--span", f"0,{GOAL}", "--lr", "2e-3",
                        *COMMON, "--decks", "duo", "--look", "2"], check=True)
        print(f"entraînement fini en {(time.time() - t) / 60:.0f} min", flush=True)
    save(load(LAST)[0], D / "duo.pt")
    if not TRY:
        backup(BRANCH, saved())
    A, B = (Brain(list(export(load(p)[0], None))) for p in (D / "duo.pt", "pretrained/v8.pt"))
    no, pool, known, res = (9.0, -9.0), list(DUO.values()), [*DECKS.values(), DUO["numero1"]], {}
    for k in range(MAX_GAMES // PART):
        f, seed = D / f"duo_v8_{k:02d}.npy", 9000011 * (k + 1)
        if not f.exists():
            if time.time() > end and k >= 5:
                print("limite de temps atteinte", flush=True)
                break
            x = A.cubes(A, no, B, B, no, pool, known, PART, plans=16, worlds=16, changed=0, seed=seed, back=True)
            np.save(f, ((np.sign(x) + 1) / 2).astype(np.float32))
        x = np.concatenate([np.load(D / f"duo_v8_{j:02d}.npy") for j in range(k + 1)])
        d = np.concatenate([decks_of(9000011 * (j + 1), PART) for j in range(k + 1)])
        res = {"tout": summary(x)}
        pairs = x.reshape(-1, 2)                                     # la nouvelle IA est au siège 0, puis au siège 1
        for q, name in enumerate(NAMES):
            same = (d == q).all(1)
            res[f"{name} contre lui-même"] = summary(pairs[same].ravel())
            y = np.concatenate([pairs[(d[:, 0] == q) & ~same, 0], pairs[(d[:, 1] == q) & ~same, 1]])
            res[f"elle joue {name}, v8 joue l'autre"] = dict(parties=len(y), victoires=round(100 * float(y.mean()), 1), marge=round(196 * float(y.std()) / max(1, len(y)) ** 0.5, 1))
        mixed = d[:, 0] != d[:, 1]
        res["les 2 decks l'un contre l'autre"] = summary(pairs[mixed].ravel())
        print(f"IA duo contre v8, {len(x)} parties :", res["tout"], flush=True)
    print(json.dumps(res, ensure_ascii=False, indent=1), flush=True)
    if not TRY:
        Path("results").mkdir(exist_ok=True)
        shutil.copy(D / "duo.pt", "pretrained/essai_duo.pt")
        Path("results/duo_v8.json").write_text(json.dumps(dict(decks=DUO, décisions=GOAL, **res), ensure_ascii=False, indent=1))
        Path("results/duo_journal.jsonl").write_text((D / "log.jsonl").read_text() if (D / "log.jsonl").exists() else "")
        publish(["pretrained/essai_duo.pt", "results/duo_v8.json", "results/duo_journal.jsonl"], "Essai : une IA qui ne joue que 2 decks, contre v8", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
