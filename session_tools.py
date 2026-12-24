"""Pour les entraînements lancés dans une session à part : tout passe par GitHub.

Une branche temporaire garde l'avancement (un seul commit, remplacé à chaque fois), pour reprendre après une coupure.
"""
import subprocess, threading, time
from pathlib import Path


def git(*a, **kw):
    return subprocess.run(["git", *a], check=True, capture_output=True, text=True, **kw).stdout.strip()


def backup(branch, files):
    """Envoie ces fichiers, à plat, sur une branche temporaire, sans toucher au dossier de travail."""
    files = [Path(f) for f in files if Path(f).exists()]
    if files:
        tree = "".join(f"100644 blob {git('hash-object', '-w', str(f))}\t{f.name}\n" for f in files)
        c = git("commit-tree", git("mktree", input=tree), "-m", "Avancement (branche temporaire)")
        git("push", "-q", "-f", "origin", f"{c}:refs/heads/{branch}")


def restore(branch, folder):
    """Récupère l'avancement s'il existe. Ne remplace pas un fichier déjà là."""
    Path(folder).mkdir(parents=True, exist_ok=True)
    try:
        git("fetch", "-q", "origin", branch)
    except subprocess.CalledProcessError:
        return False
    for name in git("ls-tree", "--name-only", "FETCH_HEAD").split("\n"):
        f = Path(folder) / name
        if not f.exists():
            f.write_bytes(subprocess.run(["git", "show", f"FETCH_HEAD:{name}"], check=True, capture_output=True).stdout)
    return True


def every(minutes, fn):
    """Appelle fn régulièrement, en fond. Un échec d'envoi n'arrête pas l'entraînement."""
    def loop():
        while True:
            time.sleep(60 * minutes)
            try:
                fn()
                print("  avancement envoyé", flush=True)
            except Exception as e:
                print("  envoi raté :", getattr(e, "stderr", "") or e, flush=True)
    threading.Thread(target=loop, daemon=True).start()


def publish(files, message, branch=None):
    """Un commit sur main avec ces fichiers seulement, puis suppression de la branche temporaire."""
    git("add", "-f", *map(str, files))
    git("commit", "-q", "-m", message)
    for i in range(5):
        try:
            git("pull", "-q", "--rebase", "--autostash", "origin", "main")
            git("push", "-q", "origin", "HEAD:main")
            break
        except subprocess.CalledProcessError as e:
            print("  envoi raté, nouvel essai :", e.stderr, flush=True)
            time.sleep(5 * 2 ** i)
    else:
        raise SystemExit("impossible d'envoyer sur main")
    if branch:
        subprocess.run(["git", "push", "-q", "origin", "--delete", branch], capture_output=True)
    print("envoyé sur main :", git("rev-parse", "--short", "HEAD"), flush=True)
