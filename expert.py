"""Apprendre de sa propre réflexion : l'IA joue contre elle-même avec la recherche, le modèle apprend à imiter les plans
retenus et à prévoir le résultat, puis on recommence avec le modèle amélioré.

    python expert.py --model pretrained/v1.pt --rounds 5 --minutes 10
"""
import argparse, json, time
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from snapsim import DECKS, STARTER, VecEnv
from snapsim.model import KEYS, load, save
from snapsim.search import Searcher
from train import evaluate

SMALL = {"card_ids": np.int16, "text_ids": np.int16, "card_feats": np.float16, "loc_ids": np.int16,
         "loc_feats": np.float16, "glob": np.float16, "mask": bool, "a": np.int16, "y": np.float32}


def generate(net, decks, minutes, n, seed, **kw):
    """Parties en self-play avec réflexion des deux côtés. Une case par décision."""
    env, S = VecEnv(n, list(decks.values()), seed=seed), None
    o, t0, live, out, games = env.observe(), time.time(), [[] for _ in range(n)], [], 0
    S = [Searcher(net, **kw), Searcher(net, **kw)]              # une file de plans par joueur
    while time.time() - t0 < minutes * 60:
        a, pl = np.zeros(n, np.int64), o["player"]
        for p in (0, 1):
            ix = np.flatnonzero(pl == p)
            if len(ix):
                a[ix] = S[p](env, ix.tolist())
        rows = {k: o[k].astype(SMALL[k]) for k in KEYS}
        forced = o["mask"].sum(1) == 1
        for i in range(n):
            if not forced[i]:
                live[i].append((rows, i, pl[i], a[i], S[pl[i]].note[i]))
        o = env.step(a)
        for i in np.flatnonzero(o["done"]):
            games += 1
            for rw, j, p, act, q in live[i]:                    # cible de valeur : moitié résultat, moitié réflexion
                out.append(({k: rw[k][j] for k in KEYS}, act, 0.5 * o["reward"][i, p] + 0.5 * q))
            live[i] = []
    data = {k: np.stack([x[0][k] for x in out]) for k in KEYS}
    data["a"] = np.array([x[1] for x in out], np.int16)
    data["y"] = np.array([x[2] for x in out], np.float32)
    return data, games


def fit(net, data, epochs, lr, batch=2048):
    n = len(data["a"])
    val = np.zeros(n, bool)
    val[-n // 20:] = True                                       # les dernières parties servent de contrôle
    tr = np.flatnonzero(~val)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-3)
    steps, k = epochs * (len(tr) // batch), 0

    def losses(b):
        o = {x: torch.from_numpy(data[x][b].astype(bool if x == "mask" else np.int32 if x.endswith("ids") else np.float32)) for x in KEYS}
        lg, v = net(o)
        return (F.cross_entropy(lg, torch.from_numpy(data["a"][b].astype(np.int64))),
                F.mse_loss(v, torch.from_numpy(data["y"][b])))
    for _ in range(epochs):
        for b in np.array_split(np.random.permutation(tr), max(1, len(tr) // batch)):
            for g in opt.param_groups:
                g["lr"] = lr * min(1, (k + 1) / 50) * max(0.05, 1 - k / steps)
            ce, mse = losses(b)
            opt.zero_grad(set_to_none=True)
            (ce + mse).backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            k += 1
    with torch.no_grad():
        L = np.mean([[x.item() for x in losses(b)] for b in np.array_split(np.flatnonzero(val), max(1, val.sum() // 4096))], 0)
    return round(float(L[0]), 3), round(1 - float(L[1]) / float(data["y"][val].var()), 3)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="pretrained/v2.pt")
    ap.add_argument("--dir", default="models/expert")
    ap.add_argument("--decks", default="starter")
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--minutes", type=float, default=10, help="de jeu par manche")
    ap.add_argument("--envs", type=int, default=512)
    ap.add_argument("--plans", type=int, default=16)
    ap.add_argument("--worlds", type=int, default=16)
    ap.add_argument("--rollouts", type=int, default=1)
    ap.add_argument("--tau", type=float, default=0.06)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--keep", type=int, default=3, help="manches gardées pour l'apprentissage")
    a = ap.parse_args()
    decks = STARTER if a.decks == "starter" else DECKS if a.decks == "all" else {k: DECKS[k] for k in a.decks.split(",")}
    d = Path(a.dir)
    d.mkdir(parents=True, exist_ok=True)
    net, mem = load(a.model)[0], []
    print("départ", evaluate(net, decks, "greedy", 6000, seed=31)[:2], flush=True)
    for r in range(1, a.rounds + 1):
        t = time.time()
        data, games = generate(net, decks, a.minutes, a.envs, int(t), plans=a.plans, worlds=a.worlds, rollouts=a.rollouts, tau=a.tau)
        mem = (mem + [data])[-a.keep:]
        t1 = time.time()
        allm = {k: np.concatenate([m[k] for m in mem]) for k in data}
        ce, ev = fit(net, allm, a.epochs, a.lr)
        t2 = time.time()
        wr, by, use = evaluate(net, decks, "greedy", 6000, seed=31)
        row = dict(manche=r, parties=games, decisions=len(data["a"]), jeu_min=round((t1 - t) / 60, 1), appr_min=round((t2 - t1) / 60, 1),
                   erreur_imitation=ce, valeur_expliquee=ev, glouton_sans_reflexion=round(wr, 3), par_deck=by, activate=round(use, 3))
        print(json.dumps(row, ensure_ascii=False), flush=True)
        save(net, d / f"round_{r}.pt")
