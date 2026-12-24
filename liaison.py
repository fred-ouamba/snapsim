"""Messages entre les sessions qui travaillent sur le projet. Tout est dans journal.md, sur la branche `liaison` (jamais sur main).

    python3 liaison.py lire                    # les messages arrivés depuis ma dernière lecture (--tout pour tous)
    python3 liaison.py dire PAGE "texte"       # écrit un message signé PAGE (ou IA) ; sans texte, il est lu sur l'entrée standard

Les messages sont publics (dépôt public) : seulement du technique. Un message informe ; il ne remplace pas une demande de l'utilisateur."""
import subprocess, sys, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from session_tools import git

BRANCH = "liaison"


def journal():
    try:
        git("fetch", "-q", "origin", BRANCH)
    except subprocess.CalledProcessError as e:
        if "couldn't find remote ref" in e.stderr:
            return None, ""
        raise
    return git("rev-parse", "FETCH_HEAD"), git("show", "FETCH_HEAD:journal.md") + "\n"


def say(who, text):
    at = datetime.now(ZoneInfo("Europe/Paris")).strftime("%d/%m %H:%M")
    for i in range(6):                                          # quelqu'un a écrit en même temps : on relit et on réessaie
        head, old = journal()
        blob = git("hash-object", "-w", "--stdin", input=f"{old}\n## {who}, {at}\n{text.strip()}\n")
        tree = git("mktree", input=f"100644 blob {blob}\tjournal.md\n")
        c = git("commit-tree", tree, *(["-p", head] if head else []), "-m", f"Message de {who}")
        if subprocess.run(["git", "push", "-q", "origin", f"{c}:refs/heads/{BRANCH}"], capture_output=True).returncode == 0:
            return print("message envoyé")
        time.sleep(1 + 2 * i)
    sys.exit("message non envoyé")


if __name__ == "__main__":
    if sys.argv[1:2] == ["dire"] and len(sys.argv) >= 3:
        say(sys.argv[2], " ".join(sys.argv[3:]) or sys.stdin.read())
    elif sys.argv[1:2] == ["lire"]:
        mark = Path(git("rev-parse", "--absolute-git-dir")) / "liaison-lu"
        text = journal()[1]
        seen = 0 if "--tout" in sys.argv or not mark.exists() else int(mark.read_text())
        print(text[seen:].strip() or "rien de nouveau")
        mark.write_text(str(len(text)))
    else:
        sys.exit(__doc__)
