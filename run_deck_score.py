"""Réapprend le score de deck avec les 519 cartes, 191 lieux, 123 decks connus et v8, l'IA de la page, en deux étapes : parties rapides, puis corrections avec des
parties IA contre IA avec réflexion où le score fait jouer ses decks favoris. Chaque deck reçoit des
chances de gagner et des cubes par partie : les parties se jouent sans mise, et les mises se rejouent ensuite (bets.py). Environ 2 h 30.
Repart des parties de l'évaluateur précédent (pretrained/deck_socle.npz), avec les nouvelles étiquettes et synergies et des decks à thème.
Reprenable : l'avancement est sur la branche score5-en-cours.

    python run_deck_score.py              # ou --essai pour vérifier que tout marche, en quelques minutes et sans rien envoyer
"""
import json, subprocess, sys
from pathlib import Path
from session_tools import backup, every, git, publish, restore

TRY, BRANCH, DATA = "--essai" in sys.argv, "score5-en-cours", Path("data")
GAMES = 0.5 if TRY else 13                                      # minutes de parties rapides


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
    ai = "v8"
    DATA.mkdir(exist_ok=True)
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
        publish(["pretrained/deck_score.json", *Path("results").glob("deck_score_*")], "Évaluateur : 145 étiquettes, 58 synergies, decks à thème", BRANCH)
    print("TERMINÉ", flush=True)


if __name__ == "__main__":
    main()
