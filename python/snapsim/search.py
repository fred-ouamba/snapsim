"""Réfléchir avant de jouer, un tour à la fois.

1. Le modèle propose K plans complets pour le tour.
2. On imagine W mondes compatibles avec ce que le joueur voit (main adverse, pioches, lieux cachés), et le modèle y joue
   le tour de l'adversaire, sans voir notre plan.
3. Le moteur résout chaque plan dans chaque monde. Le réseau de valeur note les positions obtenues (ou bien le modèle
   joue `rollouts` tours de plus avant de noter ; 9 = jusqu'à la fin).
4. On garde le plan à la meilleure moyenne.

Ancien outil (entraînement de v2) : il suppose connue la liste du deck adverse, mais ni sa main ni l'ordre de sa pioche.
La page et les mesures récentes utilisent src/search.rs, où la liste adverse est devinée.
"""
import numpy as np
import torch
from .model import to_torch

END = 21


@torch.no_grad()
def _logits(net, o):
    return net(to_torch(o))[0]


def _sample(lg):
    return (lg - torch.log(-torch.log(torch.rand_like(lg).clamp(1e-9, 1 - 1e-7)))).argmax(1).numpy()


def _play_turn(net, games, idx, me, temp=1.0, best_every=0):
    """Le modèle planifie tout un tour pour un camp. Renvoie les plans, complétés par des -1."""
    plans, idx, pos = [], np.asarray(idx, np.int64), np.arange(len(idx))
    n = len(idx)
    while len(idx):
        lg = _logits(net, games.observe(idx, me, net.look))
        a = _sample(lg / temp)
        if best_every:                                  # la première copie suit le meilleur coup du modèle
            b = pos % best_every == 0
            a[b] = lg.argmax(1).numpy()[b]
        games.act(idx, me, a)
        col = np.full(n, -1, np.int64)
        col[pos] = a
        plans.append(col)
        go = a != END
        idx, pos = idx[go], pos[go]
    return np.stack(plans, 1)


@torch.no_grad()
def _value(net, games, idx, both):
    if not len(idx):
        return np.zeros(0, np.float32)
    v = net(to_torch(games.observe(idx, True, net.look)))[1].numpy()
    if both:                                            # ce que l'adversaire sait compte aussi pour juger la position
        v = (v - net(to_torch(games.observe(idx, False, net.look)))[1].numpy()) / 2
    return v.clip(-1, 1)


def search(net, env, idx, plans=16, worlds=16, temp=1.3, rollouts=0, both=True, tau=0.0, seed=None):
    """Meilleur plan pour chaque partie de `idx` (le joueur env.player doit être au début de son tour).
    tau > 0 : au lieu du meilleur plan, en tire un selon (préférence du modèle) x exp(note / tau), pour l'entraînement.
    Renvoie (plans, détails) : plans[i] finit par la fin de tour, complété par des -1."""
    idx = [int(i) for i in idx]
    m, K, W = len(idx), plans, worlds
    seed = int(np.random.randint(2 ** 62)) if seed is None else seed
    gen = env.worlds(idx, K, seed)
    P = _play_turn(net, gen, np.arange(m * K), True, temp, best_every=K)
    root = np.repeat(np.arange(m), K)
    uniq, first, inv = np.unique(np.concatenate([root[:, None], P], 1), axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    U, uroot = uniq[:, 1:], uniq[:, 0]                  # plans différents, et la partie à laquelle ils appartiennent
    wd = env.worlds(idx, W, seed + 1)
    _play_turn(net, wd, np.arange(m * W), False)
    src = (uroot[:, None] * W + np.arange(W)).reshape(-1)
    leaf = wd.play_plans(src, np.repeat(U, W, 0))
    for _ in range(rollouts):
        live = np.flatnonzero(~leaf.results()[0])
        if not len(live):
            break
        _play_turn(net, leaf, live, True)
        _play_turn(net, leaf, live, False)
    done, res = leaf.results()
    live = np.flatnonzero(~done)
    res = res.copy()
    res[live] = _value(net, leaf, live, both)
    q = res.reshape(len(U), W).mean(1)
    count = np.bincount(inv, minlength=len(U))
    score = q if tau <= 0 else np.log(count) + q / tau + np.random.gumbel(size=len(U))
    best = np.zeros(m, np.int64)
    for u in np.lexsort((score, uroot)):                # le dernier de chaque partie est le meilleur
        best[uroot[u]] = u
    return U[best], dict(q=q, root=uroot, plans=U, count=count, best=best, policy=inv[np.arange(m) * K])


class Searcher:
    """Joue une recherche au début de chaque tour, puis déroule le plan choisi."""
    def __init__(self, net, batch=64, **kw):
        self.net, self.batch, self.kw, self.queue = net, batch, kw, {}
        self.note = {}                                  # note du plan choisi, du point de vue du joueur

    def __call__(self, env, idx):
        need = [i for i in idx if not self.queue.get(i)]
        for s in range(0, len(need), self.batch):
            part = need[s:s + self.batch]
            P, d = search(self.net, env, part, **self.kw)
            for i, p, b in zip(part, P, d["best"]):
                self.queue[i], self.note[i] = [int(a) for a in p if a >= 0], float(d["q"][b])
        return np.array([self.queue[i].pop(0) for i in idx], np.int64)
