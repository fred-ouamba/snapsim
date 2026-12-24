"""Réapprend le score de deck avec les 356 cartes et la meilleure IA, en deux étapes : parties rapides, puis corrections avec des
parties IA contre IA avec réflexion où le score fait jouer ses decks favoris. Environ 1 h.
Reprenable : l'avancement est sur la branche score2-en-cours.

    python run_deck_score.py              # ou --essai pour vérifier que tout marche, en quelques minutes et sans rien envoyer
"""
import json, subprocess, sys, time
from pathlib import Path
import numpy as np
from session_tools import backup, every, git, publish, restore

TRY, BRANCH, DATA = "--essai" in sys.argv, "score2-en-cours", Path("data")
GAMES = 0.5 if TRY else 13                                      # minutes de parties rapides


def best_ai(wait=100):
    """Attend v9 sur main, puis choisit la meilleure des deux d'après ses mesures."""
    for i in range(1 if TRY else wait):
        try:
            git("fetch", "-q", "origin", "main")
            kept = json.loads(git("show", "origin/main:results/v9.json"))["retenu"]
            blob = subprocess.run(["git", "show", "origin/main:pretrained/v9.pt"], check=True, capture_output=True).stdout
            if kept:
                Path("pretrained/v9.pt").write_bytes(blob)
            return "v9" if kept else "v8"
        except subprocess.CalledProcessError:
            if i % 5 == 0:
                print("v9 n'est pas encore arrivée", flush=True)
            time.sleep(0 if TRY else 60)
    return "v8"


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
    if note.exists() and ai == "v9" and not Path("pretrained/v9.pt").exists():
        best_ai()
    note.write_text(json.dumps(ai))
    if ai == "v8":
        Path("pretrained/v9.pt").unlink(missing_ok=True)
    print("IA qui joue les parties :", ai, flush=True)
    if not TRY:
        every(8, lambda: backup(BRANCH, files()))
    more = ["--essai"] if TRY else []
    done = len(list(DATA.glob("parties_*.npy")))                  # une tranche dure environ 25 secondes
    if not list(DATA.glob("pense_*.npy")):
        step("parties", "--minutes", str(GAMES if TRY else max(1, GAMES - 0.45 * done)))
    step("corriger", *more, out=None if TRY else "deck_score_evaluation.txt")
    step("tester", *more, out=None if TRY else "deck_score_top.txt")
    step("classement", out=None if TRY else "deck_score_classement.txt")
    if not TRY:
        real = json.loads((DATA / "mesures.json").read_text())
        Path("results/deck_score_mesures.json").write_text(json.dumps(dict(ia=ai, reflexion=True, taux=real), ensure_ascii=False, indent=1))
        old = [f for f in (Path("results/deck_score_echanges.txt"), Path("results/deck_score_parties.npz"), Path("results/deck_score_decks.json")) if f.exists()]
        if old:                                                   # mesures sans réflexion de l'ancien score
            git("rm", "-q", *map(str, old))
        publish(["pretrained/deck_score.json", *Path("results").glob("deck_score_*")], "Score de deck réappris avec des parties avec réflexion (356 cartes)", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
