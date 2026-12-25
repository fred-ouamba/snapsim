"""Apprendre de sa propre réflexion : l'IA joue contre elle-même en réfléchissant, le réseau apprend à proposer les plans que la
réflexion préfère et à prévoir l'issue de ces parties, puis on recommence avec le réseau amélioré. `run_expert.py` enchaîne les manches."""
import time
import numpy as np
import torch
import torch.nn.functional as F
from snapsim import DECKS, Brain
from snapsim.model import KEYS, export

SMALL = {"card_ids": np.int16, "text_ids": np.int16, "card_feats": np.float16, "loc_ids": np.int16, "loc_feats": np.float16,
         "glob": np.float16, "mask": bool, "look": np.float16, "pi": np.float16, "note": np.float32, "result": np.float32, "game": np.int32}
OBS = (*KEYS, "look")


def gather(net, decks, minutes, seed, chunk=200, games=0, **kw):
    """Des parties avec réflexion des deux côtés, pendant `minutes` (ou `games` parties). Decks : connus, modifiés ou au hasard."""
    B, known, out, t, k = Brain(list(export(net, None))), list(DECKS.values()), [], time.time(), 0
    while (k * chunk < games) if games else (time.time() - t < 60 * minutes):
        d = B.lessons(list(decks.values()), known, chunk, seed=seed + k, **kw)
        d["game"] = d["game"] + k * chunk
        out.append({x: d[x].astype(SMALL[x]) for x in SMALL})
        k += 1
    return {x: np.concatenate([o[x] for o in out]) for x in SMALL}, k * chunk


def join(parts):
    """Réunit plusieurs récoltes, avec des numéros de partie distincts."""
    at, out = 0, []
    for p in parts:
        out.append({**p, "game": p["game"] + at})
        at += int(p["game"].max()) + 1
    return {x: np.concatenate([o[x] for o in out]) for x in SMALL}


def losses(net, data, b, mix):
    """(écart avec les plans de la réflexion, erreur de la valeur). `mix` : part de l'issue réelle dans la valeur à prévoir."""
    o = {x: torch.from_numpy(data[x][b].astype(bool if x == "mask" else np.int64 if x.endswith("ids") else np.float32)) for x in OBS}
    pi = torch.from_numpy(data["pi"][b].astype(np.float32))
    y = torch.from_numpy(mix * data["result"][b] + (1 - mix) * data["note"][b])
    lg, v = net(o)
    kl = (pi * (pi.clamp_min(1e-6).log() - F.log_softmax(lg, 1))).sum(1).mean()
    return kl, F.mse_loss(v, y)


def learn(net, data, epochs=4, lr=5e-4, batch=1024, mix=0.5, hide=0.1, seed=0, log=print):
    """Affine le réseau. Une partie sur vingt sert de contrôle."""
    rng, held = np.random.default_rng(seed), data["game"] % 20 == 0
    tr, va = np.flatnonzero(~held), np.flatnonzero(held)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-3, eps=1e-5)
    steps, k = epochs * max(1, len(tr) // batch), 0

    @torch.no_grad()
    def check():
        L = np.mean([[float(x) for x in losses(net, data, b, 1.0)] for b in np.array_split(va, max(1, len(va) // 4096))], 0)
        return dict(kl=round(L[0], 4), valeur_expliquee=round(1 - L[1] / float(data["result"][va].var()), 4))
    log("  avant", check())
    for e in range(epochs):
        for b in np.array_split(rng.permutation(tr), max(1, len(tr) // batch)):
            for g in opt.param_groups:
                g["lr"] = lr * min(1, (k + 1) / 100) * max(0.03, 1 - k / steps)
            net.hide_ids(hide)
            kl, mse = losses(net, data, b, mix)
            opt.zero_grad(set_to_none=True)
            (kl + mse).backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            k += 1
        net.hide_ids(0)
        log(f"  passage {e + 1}", check())
    return check()
