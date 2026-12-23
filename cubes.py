"""Matchs où l'on compte les cubes, snap et fuite permis.

Un joueur = un modèle, plus au choix une règle de mise : `Rule(net, snap, retreat)` snappe au début du tour si la valeur
estimée (-1 à 1) dépasse `snap`, et fuit si elle passe sous `retreat`. Sans règle, le modèle décide lui-même.
"""
import numpy as np
import torch
from snapsim import VecEnv
from snapsim.model import to_torch

SNAP, RETREAT = 22, 23


class Rule:
    def __init__(self, net, snap=9.0, retreat=-9.0):
        self.net, self.snap, self.retreat, self.look = net, snap, retreat, net.look


@torch.no_grad()
def act(who, o, rng):
    net = who.net if isinstance(who, Rule) else who
    lg, v = net(to_torch(o))
    lg, m = lg.numpy().copy(), o["mask"]
    if isinstance(who, Rule):
        v = v.numpy()
        lg[:, 22:24] = -1e9
        a = lg.argmax(1)
        a[m[:, SNAP] & (v > who.snap)] = SNAP
        a[m[:, RETREAT] & (v < who.retreat)] = RETREAT
        return a
    # la mise est tirée au sort selon le modèle (moins prévisible), les cartes suivent son coup préféré
    p = np.exp(lg - lg.max(1, keepdims=True))
    p /= p.sum(1, keepdims=True)
    u = rng.random(len(lg))
    a = np.where(u < p[:, SNAP], SNAP, np.where(u < p[:, SNAP] + p[:, RETREAT], RETREAT, 0))
    lg[:, 22:24] = -1e9
    return np.where(a > 0, a, lg.argmax(1))


def match(x, y, decks, n=6000, seed=4242, **kw):
    """Cubes gagnés en moyenne par partie par x contre y, et marge d'erreur ; puis sa part de victoires, fuites comprises."""
    env, rng = VecEnv(n, list(decks.values()), seed=seed, snap=True, look=max(x.look, y.look), **kw), np.random.default_rng(seed)
    o, r, got, seat = env.observe(), np.zeros(n), np.zeros(n, bool), np.arange(n) % 2
    while not got.all():
        me = o["player"] == seat
        o = env.step(np.where(me, act(x, o, rng), act(y, o, rng)))
        new = o["done"] & ~got
        r[new] = o["reward"][new, seat[new]] * 8
        got |= new
    return round(float(r.mean()), 3), round(float(1.96 * r.std() / n ** 0.5), 3), round(float(((r > 0) + (r == 0) / 2).mean()), 3)


def imitate(net, rule, decks, n=1024, rounds=110, lr=3e-3, seed=7):
    """Donne à `net` la règle de mise comme point de départ. Ne touche qu'à la sortie snap et fuite : le choix des cartes
    ne change pas."""
    env = VecEnv(n, list(decks.values()), seed=seed, snap=True, look=net.look, random_decks=0.3, mutate_decks=0.3)
    opt, o, keep = torch.optim.Adam(net.bet.parameters(), lr=lr), env.observe(), []
    f = torch.nn.functional.binary_cross_entropy
    for i in range(rounds):
        a = act(rule, o, None)
        ok = np.flatnonzero(o["mask"][:, RETREAT])
        if len(ok):
            keep.append(({k: v[ok] for k, v in to_torch(o).items()}, torch.from_numpy(a[ok].copy())))
        o = env.step(a)
    for e in range(5):
        L = []
        for x, a in keep:
            p = torch.log_softmax(net(x)[0], 1)[:, SNAP:RETREAT + 1].exp().clamp(1e-6, 1 - 1e-6)
            y = torch.stack([a == SNAP, a == RETREAT], 1).float()
            w = x["mask"][:, SNAP:RETREAT + 1].float()           # un seul snap par partie
            loss = f(p, y * torch.tensor([0.88, 0.94]) + torch.tensor([0.02, 0.005]), w)    # un peu de doute, pour explorer
            opt.zero_grad(); loss.backward(); opt.step()
            L.append([loss.item(), *((p > 0.5) == (y > 0.5)).float().mean(0).tolist(), *y.mean(0).tolist()])
        print("imitation : erreur, accord snap, accord fuite, part de snaps, part de fuites", np.mean(L, 0).round(3), flush=True)
