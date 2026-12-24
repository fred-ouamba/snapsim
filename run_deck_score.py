"""Réapprend le score de deck avec les 271 cartes et la meilleure IA : parties, apprentissage, vérification avec réflexion.
Reprenable : l'avancement est sur la branche score-en-cours.

    python run_deck_score.py              # ou --essai pour vérifier que tout marche, en quelques minutes et sans rien envoyer
"""
import json, subprocess, sys, time
from pathlib import Path
import numpy as np
from session_tools import backup, every, git, publish, restore

TRY, BRANCH, DATA = "--essai" in sys.argv, "score-en-cours", Path("data")
GAMES, THINK = (0.5, 0.2) if TRY else (28, 10)                  # minutes


def best_ai(wait=100):
    """Attend v8 sur main, puis choisit la meilleure des deux d'après ses mesures."""
    for i in range(1 if TRY else wait):
        try:
            git("fetch", "-q", "origin", "main")
            kept = json.loads(git("show", "origin/main:results/v8.json"))["retenu"]
            blob = subprocess.run(["git", "show", "origin/main:pretrained/v8.pt"], check=True, capture_output=True).stdout
            if kept:
                Path("pretrained/v8.pt").write_bytes(blob)
            return "v8" if kept else "v7"
        except subprocess.CalledProcessError:
            if i % 5 == 0:
                print("v8 n'est pas encore arrivée", flush=True)
            time.sleep(0 if TRY else 60)
    return "v7"


def files():
    return [*sorted(DATA.glob("*.npy")), *DATA.glob("*.json")]


def step(*a, out=None):
    p = subprocess.Popen([sys.executable, "-u", "deck_score.py", *a], stdout=subprocess.PIPE, text=True)
    lines = []
    for line in p.stdout:
        print(line, end="", flush=True); lines.append(line)
    if p.wait():
        raise SystemExit(f"deck_score.py {' '.join(a)} a échoué")
    if out:
        Path("results").mkdir(exist_ok=True)
        (Path("results") / out).write_text("".join(lines))


def main():
    if not TRY and restore(BRANCH, DATA):
        print("reprise de l'avancement", flush=True)
    note = DATA / "ia.json"                                       # la même IA du début à la fin, même après une reprise
    ai = json.loads(note.read_text()) if note.exists() else best_ai()
    DATA.mkdir(exist_ok=True)
    if note.exists() and ai == "v8" and not Path("pretrained/v8.pt").exists():
        best_ai()
    note.write_text(json.dumps(ai))
    if ai == "v7":
        Path("pretrained/v8.pt").unlink(missing_ok=True)
    print("IA qui joue les parties :", ai, flush=True)
    if not TRY:
        every(8, lambda: backup(BRANCH, files()))
    done = len(list(DATA.glob("parties_*.npy")))                  # une tranche dure environ 25 secondes
    step("parties", "--minutes", str(GAMES if TRY else max(1, GAMES - 0.45 * done)))
    step("apprendre")
    step("reflexion", "--minutes", str(THINK))
    step("evaluer", out="deck_score_evaluation.txt")
    step("echanges", out="deck_score_echanges.txt")
    step("classement", out="deck_score_classement.txt")
    # taux mesurés des decks connus : ils font foi
    from deck_score import K, KNOWN, pool, rates
    p, n = rates(len(pool()["decks"]))
    real = {k: [round(100 * float(p[i]), 1), round(196 * float((p[i] * (1 - p[i]) / n[i]) ** 0.5), 1)] for i, k in enumerate(KNOWN)}
    real = dict(sorted(real.items(), key=lambda x: -x[1][0]))
    print("taux mesurés, sans réflexion :", json.dumps(real), flush=True)
    if not TRY:
        Path("results/deck_score_mesures.json").write_text(json.dumps(dict(ia=ai, parties=int(n.sum() / 2), taux=real), ensure_ascii=False, indent=1))
        G = [np.load(f) for f in sorted(DATA.glob("parties_????.npy"))]
        np.savez_compressed("results/deck_score_parties.npz", parties=np.concatenate(G))
        (Path("results") / "deck_score_decks.json").write_text((DATA / "decks.json").read_text())
        publish(["pretrained/deck_score.json", *Path("results").glob("deck_score_*")], "Score de deck réappris avec les 271 cartes", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
