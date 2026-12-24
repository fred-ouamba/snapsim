"""Mieux prévoir le gagnant. La réflexion compare des plans d'après cette prévision : c'est elle qui limite l'IA.
Des millions de situations toujours nouvelles, jouées sans réflexion ; le réseau apprend l'issue réelle des parties, et garde sa
façon de jouer (écart avec le modèle de départ)."""
import copy, time
import numpy as np
import torch
import torch.nn.functional as F
from snapsim import DECKS, VecEnv
from snapsim.model import KEYS, to_torch
from expert import SMALL

OBS = {k: SMALL[k] for k in (*KEYS, "look")}


@torch.no_grad()
def collect(net, decks, steps, seed, n=1024, keep=0.7):
    """Situations, issue de la partie (+1, 0, -1) et politique du modèle. `keep` : part des situations gardées."""
    env, rng = VecEnv(n, list(decks.values()), seed=seed, look=net.look, random_decks=0.3, mutate_decks=0.3), np.random.default_rng(seed)
    o, R, LP, at = env.observe(), {k: [] for k in OBS}, [], []
    cur, new, result = np.arange(n), n, {}
    for _ in range(steps):
        lg = net(to_torch(o))[0]
        ix = np.flatnonzero(rng.random(n) < keep)
        for k, t in OBS.items():
            R[k].append(o[k][ix].astype(t))
        LP.append(F.log_softmax(lg, 1).numpy()[ix].clip(-60, 0).astype(np.float16))
        at.append(np.column_stack([cur[ix], o["player"][ix]]))
        act = (lg - torch.log(-torch.log(torch.rand_like(lg).clamp(1e-9, 1 - 1e-7)))).argmax(1).numpy()
        o = env.step(act)
        for i in np.flatnonzero(o["done"]):
            result[int(cur[i])] = o["reward"][i, 0]
            cur[i], new = new, new + 1
    at = np.concatenate(at)
    ok = np.array([int(g) in result for g in at[:, 0]])
    data = {k: np.concatenate(R.pop(k))[ok] for k in OBS}
    data["lp"] = np.concatenate(LP)[ok]
    data["y"] = np.array([result[int(g)] for g in at[ok, 0]], np.float32) * np.where(at[ok, 1] == 0, 1, -1).astype(np.float32)
    return data


def batch(data, b):
    return {k: torch.from_numpy(data[k][b].astype(bool if k == "mask" else np.int64 if k.endswith("ids") else np.float32)) for k in OBS}


@torch.no_grad()
def check(net, data):
    """Part de l'issue que le modèle prévoit (0 : rien, 1 : tout), et écart avec la politique de départ."""
    v, kl = [], []
    for b in np.array_split(np.arange(len(data["y"])), len(data["y"]) // 4096 + 1):
        lg, x = net(batch(data, b))
        lp = torch.from_numpy(data["lp"][b].astype(np.float32))
        v.append(x.numpy()); kl.append((lp.exp() * (lp - F.log_softmax(lg, 1))).sum(1).numpy())
    v, y = np.concatenate(v), data["y"]
    return dict(prevoit=round(float(1 - ((v - y) ** 2).mean() / y.var()), 4), ecart=round(float(np.concatenate(kl).mean()), 4))


def improve(net, decks, rows, seed=1, lr=5e-4, size=2048, hide=0.1, steps=250, done=0, each=None, log=print):
    """`rows` situations nouvelles. `each(situations vues)` est appelé après chaque récolte."""
    teacher = copy.deepcopy(net)
    control = collect(teacher, decks, 90, 999)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-3)
    log(f"contrôle : {len(control['y'])} situations", check(net, control))
    seen, k, t = done, 0, time.time()
    while seen < rows:
        data = collect(teacher, decks, steps, seed + seen)
        seen += len(data["y"])
        for g in opt.param_groups:
            g["lr"] = lr * max(0.04, 1 - seen / rows)
        for b in np.array_split(np.random.default_rng(seen).permutation(len(data["y"])), len(data["y"]) // size):
            lg, v = net(batch(data, b))
            lp = torch.from_numpy(data["lp"][b].astype(np.float32))
            loss = F.mse_loss(v, torch.from_numpy(data["y"][b])) + (lp.exp() * (lp - F.log_softmax(lg, 1))).sum(1).mean()
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
        k += 1
        if k % 8 == 0 or seen >= rows:
            log(f"  {seen / 1e6:.1f} M, {(time.time() - t) / 60:.0f} min", check(net, control))
        if each:
            each(seen)
    return net

