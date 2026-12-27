"""PPO en self-play, sur processeur.

    python train.py --minutes 30                 # démarre, ou reprend models/latest.pt
    python train.py --eval-only                  # mesure le modèle
    python train.py --start pretrained/v2.pt --decisions 7e6 --decks train \
                    --bots self:0.4,planner:0.45,finisher:0.15 --bots-until 0.5     # bots d'abord, puis self-play
"""
import argparse, json, os, time
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from snapsim import DECKS, FRESH, LATE, META, RECENT, STARTER, TRAIN, VecEnv
from snapsim.model import KEYS, Net, choose, load, save, to_torch


# v8 : 27 decks, et ceux de fin de tour trois fois, car l'IA les joue mal
V8 = {**TRAIN, **META, **FRESH, **{f"{k}_{i}": DECKS[k] for k in ("endturn", "firststeps") for i in (2, 3)}}

# v9 : 55 decks ; ceux des deux derniers lots comptent double, pour apprendre leurs 85 cartes
V9 = {**TRAIN, **META, **FRESH, **LATE, **{f"{k}_2": d for k, d in LATE.items()}}

# v10 : 87 decks ; ceux des trois derniers lots comptent double, pour apprendre leurs cartes
V10 = {**TRAIN, **META, **FRESH, **LATE, **RECENT, **{f"{k}_2": d for k, d in RECENT.items()}}


def v11():
    """87 decks connus, comptés cinq fois, et 600 decks à thème, pour que les nouvelles étiquettes soient vues dans des decks qui s'en servent."""
    from deck_score import themed_decks
    return {**{f"{k}_{i}" if i else k: d for i in range(5) for k, d in {**TRAIN, **META, **FRESH, **LATE, **RECENT}.items()}, **{f"theme{i}": d for i, d in enumerate(themed_decks(600, 5050))}}


# essai « duo » : une IA qui ne joue que ces 2 decks, Arishem et le n° 1 de l'évaluateur (results/deck_score_top.txt)
DUO = {"arishem": DECKS["arishem"], "numero1": "captainbritain novafrankie caliban arthurpendragon doctordoom2099 dragonlord gilgamesh kluh thanosff sirpercy finfangfoom monstro".split()}


def evaluate(net, decks, opponent, games=2000, seed=123, greedy=True, **kw):
    """Taux de victoire (nul = 0,5) contre un bot, global et par deck joué. Biais de durée évité : on compte
    la première partie de chaque environnement seulement."""
    env = VecEnv(games, list(decks.values()), seed=seed, opponent=opponent, look=net.look, **kw)
    o, res, got = env.observe(), np.zeros(games), np.zeros(games, bool)
    seat, dk = o["player"].copy(), o["decks"].copy()
    used = can = 0
    while not got.all():
        a = choose(net, o, greedy)
        m = o["mask"][:, 60:].any(1) & ~got
        can += m.sum(); used += (m & (a >= 60)).sum()
        o = env.step(a)
        new = o["done"] & ~got
        res[new] = (o["reward"][new, seat[new]] + 1) / 2
        got |= new
    mine = dk[np.arange(games), seat]
    by = {k: round(float(res[mine == i].mean()), 3) for i, k in enumerate(decks) if (mine == i).any()}
    return float(res.mean()), by, float(used / max(can, 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--decisions", type=float, default=0, help="arrête après ce nombre de décisions plutôt qu'après --minutes")
    ap.add_argument("--span", help="tranche de décisions A,B : une reprise continue exactement où elle en était")
    ap.add_argument("--start", help="modèle de départ, si --dir n'en contient pas")
    ap.add_argument("--bots", default="", help="adversaires du début, par exemple self:0.4,planner:0.45,finisher:0.15")
    ap.add_argument("--bots-until", type=float, default=0.5, help="part de l'entraînement avec ces adversaires")
    ap.add_argument("--dir", default="models")
    ap.add_argument("--decks", default="starter", help="starter, train, all, ou des noms séparés par des virgules")
    ap.add_argument("--envs", type=int, default=1024)
    ap.add_argument("--steps", type=int, default=32)
    ap.add_argument("--batch", type=int, default=4096)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--ent", type=float, default=0.015)
    ap.add_argument("--hide-ids", type=float, default=0.0, help="part des cartes réduites à leurs étiquettes, à chaque collecte")
    ap.add_argument("--random-decks", type=float, default=0.0, help="part de decks entièrement au hasard")
    ap.add_argument("--mutate-decks", type=float, default=0.0, help="part de decks connus avec 1 à 6 cartes changées")
    ap.add_argument("--look", type=int, default=0, help="1 : le modèle voit l'aperçu de chaque coup, 2 : aussi le meilleur tour qui commence par ce coup")
    ap.add_argument("--cubes", action="store_true", help="joue pour les cubes : snap et fuite permis")
    ap.add_argument("--past", type=float, default=0.25, help="part des parties contre d'anciennes versions")
    ap.add_argument("--eval-every", type=float, default=150, help="secondes")
    ap.add_argument("--eval-only", action="store_true")
    a = ap.parse_args()
    decks = STARTER if a.decks == "starter" else TRAIN if a.decks == "train" else {**TRAIN, **META} if a.decks == "train+meta" else V8 if a.decks == "v8" else V9 if a.decks == "v9" else V10 if a.decks == "v10" else v11() if a.decks == "v11" else DUO if a.decks == "duo" else DECKS if a.decks == "all" else {k: DECKS[k] for k in a.decks.split(",")}
    d = Path(a.dir)
    d.mkdir(parents=True, exist_ok=True)
    path, st = d / "latest.pt", dict(it=0, decisions=0, seconds=0.0)
    if path.exists():
        net, ck = load(path)
        st = ck["st"]
    else:
        torch.manual_seed(0)
        net = load(a.start, a.look, a.cubes)[0] if a.start else Net(look=a.look, cubes=a.cubes)
    if a.eval_only:
        for opp in ("random", "greedy", "planner", "finisher"):
            print(opp, evaluate(net, decks, opp, 4000))
        return
    opt = torch.optim.Adam(net.parameters(), lr=a.lr, eps=1e-5)
    if path.exists() and "opt" in ck and len(ck["opt"]["state"]):
        try:
            opt.load_state_dict(ck["opt"])
        except ValueError:
            print("nouvelles cartes : optimiseur remis à zéro")
    for g in opt.param_groups:
        g["lr"] = a.lr
    keys = (*KEYS, "look") if net.look else KEYS
    past = [load(p)[0] for p in sorted(d.glob("past_*.pt"))[-8:]]
    seed = int(time.time()) % 2 ** 31
    env, rng = VecEnv(a.envs, list(decks.values()), seed=seed, opponent=a.bots or "self",
                      random_decks=a.random_decks, mutate_decks=a.mutate_decks, look=net.look, snap=a.cubes), np.random.default_rng(seed)
    n, T = a.envs, a.steps
    n_old = int(n * a.past)                     # ces parties-là : un des deux joueurs est une ancienne version
    old_seat = rng.integers(0, 2, n)
    old_seat[n_old:] = -1
    o = env.observe()
    t0 = last_eval = last_save = time.time()
    first, bots = st["decisions"], bool(a.bots)
    lo, hi = map(float, a.span.split(",")) if a.span else (first, first + a.decisions)
    progress = lambda: (st["decisions"] - lo) / (hi - lo) if hi > lo else (time.time() - t0) / (a.minutes * 60)
    while progress() < 1:
        frac = progress()
        if bots and frac >= a.bots_until:
            env.set_opponent("self")                # les parties en cours contre un bot se terminent normalement
            bots = False
        old = past[rng.integers(len(past))] if past else None
        B = {k: [] for k in keys}
        P, A, LP, V, R, D, OLD = [], [], [], [], [], [], []
        net.hide_ids(a.hide_ids)
        # ---- collecte
        for _ in range(T):
            to = to_torch(o)
            with torch.no_grad():
                lg, v = net(to)
                if old is not None:
                    ix = np.flatnonzero((o["player"] == old_seat) & ~o["bot"])
                    if len(ix):
                        lg[ix] = old({k: x[ix] for k, x in to.items()})[0]
                act = (lg - torch.log(-torch.log(torch.rand_like(lg).clamp(1e-9, 1 - 1e-7)))).argmax(1)
                lp = F.log_softmax(lg, 1).gather(1, act[:, None])[:, 0]
            for k in keys:
                B[k].append(to[k])
            OLD.append((o["player"] == old_seat) & ~o["bot"])
            P.append(o["player"]); A.append(act); LP.append(lp); V.append(v.numpy())
            o = env.step(act.numpy())
            R.append(o["reward"] * (4 if a.cubes else 1)); D.append(o["done"])
        # ---- avantages : une trajectoire par joueur, entrelacées dans la même partie
        with torch.no_grad():
            v = net(to_torch(o))[1].numpy()
        rows = np.arange(n)
        nv, na = np.zeros((n, 2), np.float32), np.zeros((n, 2), np.float32)
        nv[rows, o["player"]], nv[rows, 1 - o["player"]] = v, -v        # jeu à somme nulle
        adv = np.zeros((T, n), np.float32)
        for t in reversed(range(T)):
            nv[D[t]], na[D[t]] = R[t][D[t]], 0
            p = P[t]
            na[rows, p] = nv[rows, p] - V[t] + 0.95 * na[rows, p]
            adv[t], nv[rows, p] = na[rows, p], V[t]
        ret = torch.from_numpy(adv + np.stack(V)).flatten()
        adv = torch.from_numpy(adv).flatten()
        data = {k: torch.cat(x) for k, x in B.items()}
        A, LP, V0 = torch.cat(A), torch.cat(LP), torch.from_numpy(np.stack(V)).flatten()
        keep = torch.ones(T * n, dtype=torch.bool)
        if old is not None:
            keep = torch.from_numpy(~np.stack(OLD).flatten())
        keep &= data["mask"].sum(1) > 1                                 # un seul coup possible : rien à apprendre
        idx = keep.nonzero()[:, 0]
        adv = (adv - adv[idx].mean()) / (adv[idx].std() + 1e-8)
        for g in opt.param_groups:
            g["lr"] = a.lr * max(0.1, 1 - 0.9 * frac)
        # ---- mise à jour
        if a.cubes and st["it"] % 10 == 0:                      # à quoi ressemblent les parties ?
            end = np.abs(np.stack(R)[np.stack(D)][:, 0]) * 2
            act = A.numpy()
            can = data["mask"][:, 22].numpy(), data["mask"][:, 23].numpy()
            print(f"  it {st['it']} : {end.mean():.2f} cubes par partie ; fuites {(act == 23).sum() / max(1, len(end)):.0%} des parties ;"
                  f" snap {(act == 22).sum() / max(1, can[0].sum()):.1%} des tours possibles", flush=True)
        S = []
        for _ in range(a.epochs):
            for b in idx[torch.randperm(len(idx))].split(a.batch):
                if len(b) < a.batch // 2:
                    continue
                lg, v = net({k: x[b] for k, x in data.items()})
                logp = F.log_softmax(lg, 1)
                lp = logp.gather(1, A[b, None])[:, 0]
                ent = -(logp.exp() * logp).sum(1).mean()
                ratio = (lp - LP[b]).exp()
                pg = -torch.min(ratio * adv[b], ratio.clamp(0.8, 1.2) * adv[b]).mean()
                vl = F.mse_loss(v, ret[b])
                loss = pg + 0.5 * vl - a.ent * ent
                opt.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(), 0.5)
                opt.step()
                S.append([vl.item(), ent.item(), (LP[b] - lp).mean().item()])
            if np.mean([s[2] for s in S[-3:]]) > 0.03:
                break
        net.hide_ids(0)
        st["it"] += 1
        st["decisions"] += n * T
        now = time.time()
        if now - last_save > 60:                    # sauvegarde légère, pour ne rien perdre en cas de coupure
            save(net, str(path) + ".tmp", st=dict(st), opt=opt.state_dict())
            os.replace(str(path) + ".tmp", path)
            last_save = now
        if now - last_eval > a.eval_every or st["it"] == 1 or progress() >= 1:
            st["seconds"] += now - last_eval if st["it"] > 1 else 0
            wr, by, use = evaluate(net, decks, "greedy", 2000)
            fi, _, _ = evaluate(net, decks, "finisher", 1500)
            vl, ent, kl = np.mean(S, 0)
            ev = 1 - vl / ret[idx].var().item()
            row = dict(it=st["it"], decisions=st["decisions"], minutes=round(st["seconds"] / 60, 1), greedy=round(wr, 3),
                       finisher=round(fi, 3), par_deck=by if len(by) < 200 else {}, activate=round(use, 3), valeur_expliquee=round(ev, 3),
                       entropie=round(float(ent), 3), kl=round(float(kl), 4))
            print(json.dumps(row, ensure_ascii=False), flush=True)
            with open(d / "log.jsonl", "a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            save(net, d / f"past_{st['it']:06d}.pt", st=dict(st))
            past = (past + [load(d / f"past_{st['it']:06d}.pt")[0]])[-8:]
            save(net, str(path) + ".tmp", st=dict(st), opt=opt.state_dict())
            os.replace(str(path) + ".tmp", path)
            last_eval = time.time()


if __name__ == "__main__":
    main()
