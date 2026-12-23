"""Entraînement v3 complet, reprenable : relancer la même commande continue où on s'était arrêté.

1. départ A : self-play seul, 7 M de décisions        2. départ B : bots forts d'abord, puis self-play, 7 M
3. duel A contre B, le gagnant continue jusqu'à 20 M  4. mesures finales, écrites dans models/v3/resultats.json
"""
import json, shutil, subprocess, sys
from pathlib import Path
import numpy as np
import torch
from snapsim import HELD_OUT, TRAIN, VecEnv
from snapsim.model import choose, load, save

M = Path("models")
OUT = M / "v3"
OUT.mkdir(parents=True, exist_ok=True)
RES = OUT / "resultats.json"
res = json.loads(RES.read_text()) if RES.exists() else {}
COMMON = ["--decks", "train", "--batch", "2048", "--ent", "0.02", "--eval-every", "400"]


def note(k, v):
    res[k] = v
    RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(k, json.dumps(v, ensure_ascii=False), flush=True)

def decisions(d):
    p = M / d / "latest.pt"
    return torch.load(p, weights_only=True)["st"]["decisions"] if p.exists() else 0

def stage(d, a, b, lr, *more):
    if decisions(d) < b:
        subprocess.run([sys.executable, "train.py", "--dir", str(M / d), "--span", f"{a},{b}", "--lr", str(lr), *COMMON, *more], check=True)
    note("décisions " + d, decisions(d))

def duel(x, y, decks, n=8000, seed=4242):
    env = VecEnv(n, list(decks.values()), seed=seed, look=max(x.look, y.look))
    o, r, got, seat = env.observe(), np.zeros(n), np.zeros(n, bool), np.arange(n) % 2
    while not got.all():
        o = env.step(np.where(o["player"] == seat, choose(x, o, True), choose(y, o, True)))
        new = o["done"] & ~got
        r[new] = (o["reward"][new, seat[new]] + 1) / 2
        got |= new
    return round(float(r.mean()), 4)


if __name__ == "__main__":
    from train import evaluate
    start = ("--start", "pretrained/v2.pt")
    stage("v3a", 0, 7_000_000, 2.5e-3, *start)
    stage("v3b", 0, 7_000_000, 2.5e-3, *start, "--bots", "self:0.4,planner:0.45,finisher:0.15", "--bots-until", "0.5")
    if "gagnant" not in res:
        a, b = (load(M / d / "latest.pt")[0] for d in ("v3a", "v3b"))
        note("duel A contre B (decks d'entraînement)", duel(a, b, TRAIN))
        note("duel A contre B (decks jamais vus)", duel(a, b, HELD_OUT))
        for nm, net in (("A", a), ("B", b)):
            note(f"{nm} après 7 M", {f"{g} {bot}": round(evaluate(net, D, bot, 4000, seed=99)[0], 4)
                                    for g, D in (("entraînement", TRAIN), ("jamais vus", HELD_OUT)) for bot in ("greedy", "finisher")})
        note("gagnant", "v3a" if res["duel A contre B (decks d'entraînement)"] >= 0.5 else "v3b")
    if not (M / "v3c/latest.pt").exists():
        (M / "v3c").mkdir(exist_ok=True)
        for f in (M / res["gagnant"]).glob("*.pt"):
            shutil.copy(f, M / "v3c")
    stage("v3c", 7_000_000, 20_000_000, 1.5e-3)
    net, ck = load(M / "v3c/latest.pt")
    save(net, OUT / "v3.pt", st=ck["st"])
    note("v3 finale", {f"{g} {bot}": evaluate(net, D, bot, 10000, seed=2027)[:2]
                       for g, D in (("entraînement", TRAIN), ("jamais vus", HELD_OUT)) for bot in ("greedy", "planner", "finisher")})
    v2 = load("pretrained/v2.pt")[0]
    note("v3 contre v2", {"entraînement": duel(net, v2, TRAIN), "jamais vus": duel(net, v2, HELD_OUT)})
    note("terminé", True)
