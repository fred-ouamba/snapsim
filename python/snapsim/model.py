"""Petit réseau politique + valeur. Chaque carte et chaque lieu a son vecteur appris ; les actions sont notées à partir
des vecteurs de la carte et du lieu concernés, donc le modèle s'étend à de nouvelles cartes sans changer de forme."""
import torch
import torch.nn as nn
from . import N_CARD_IDS, N_LOC_IDS, N_FEATS, N_LOC_FEATS, N_GLOB, CARD_KEYS, LOC_KEYS

KEYS = ("card_ids", "text_ids", "card_feats", "loc_ids", "loc_feats", "glob", "mask")


def mlp(*d):
    out = []
    for a, b in zip(d, d[1:]):
        out += [nn.Linear(a, b), nn.ReLU()]
    return nn.Sequential(*out[:-1])


class Net(nn.Module):
    def __init__(self, d=64, h=256):
        super().__init__()
        self.cfg = dict(d=d, h=h)
        self.card = nn.Embedding(N_CARD_IDS, d, padding_idx=0)
        self.text = nn.Embedding(N_CARD_IDS, d, padding_idx=0)
        self.loc = nn.Embedding(N_LOC_IDS, d)
        self.feat = nn.Linear(N_FEATS, d)
        self.zone = nn.Parameter(torch.zeros(3, d))             # main, mon plateau, plateau adverse
        self.card_mlp = mlp(d, d, d)
        self.loc_mlp = mlp(3 * d + N_LOC_FEATS + 3, 2 * d, d)
        self.trunk = nn.Sequential(mlp(3 * d + d + 2 * d + N_GLOB, h, h), nn.ReLU())
        self.q_play, self.q_move, self.q_act = nn.Linear(h, d), nn.Linear(h, d), nn.Linear(h, d)
        self.pair = mlp(3 * d, d, 1)                            # carte de main x lieu
        self.move = mlp(3 * d, d, 1)
        self.act = mlp(2 * d, d, 1)
        self.misc = nn.Linear(h, 3)                             # fin de tour, snap, fuite
        self.value = mlp(h, h // 2, 1)
        for m in (self.card, self.text, self.loc):
            nn.init.normal_(m.weight, std=0.3)
        with torch.no_grad():
            self.card.weight[0] = self.text.weight[0] = 0
            for m in (self.pair, self.move, self.act):
                m[-1].weight.mul_(0.01)
            self.misc.weight.mul_(0.01)
        self.register_buffer("pos", torch.eye(3))

    def forward(self, o):
        n = o["glob"].shape[0]
        ids, txt = o["card_ids"], o["text_ids"]
        live = ids[:, :31]
        x = self.card(live) + self.text(txt[:, :31]) + self.feat(o["card_feats"][:, :31])
        x = x + self.zone.repeat_interleave(torch.tensor([7, 12, 12]), 0)
        x = (x + self.card_mlp(x)) * (live > 0).unsqueeze(-1)
        hand, mine, opp = x[:, :7], x[:, 7:19].view(n, 3, 4, -1), x[:, 19:31].view(n, 3, 4, -1)
        deck = self.card(ids[:, 31:51]).sum(1) * 0.2
        pile = self.card(ids[:, 51:]).sum(1) * 0.2
        l = torch.cat([self.loc(o["loc_ids"]), mine.sum(2) * 0.5, opp.sum(2) * 0.5, o["loc_feats"],
                       self.pos.expand(n, 3, 3)], -1)
        l = self.loc_mlp(l)                                     # (n, 3, d)
        h = self.trunk(torch.cat([l.flatten(1), hand.sum(1) * 0.3, deck, pile, o["glob"]], -1))
        d = l.shape[-1]
        q = self.q_play(h)[:, None, None].expand(n, 7, 3, d)
        play = self.pair(torch.cat([hand[:, :, None].expand(n, 7, 3, d), l[:, None].expand(n, 7, 3, d), q], -1)).flatten(1)
        logits = [play, self.misc(h)]
        m = mine.flatten(1, 2)
        if o["mask"][:, 24:60].any():                           # rare : on évite le calcul sinon
            q = self.q_move(h)[:, None, None].expand(n, 12, 3, d)
            logits.append(self.move(torch.cat([m[:, :, None].expand(n, 12, 3, d), l[:, None].expand(n, 12, 3, d), q], -1)).flatten(1))
        else:
            logits.append(h.new_zeros(n, 36))
        q = self.q_act(h)[:, None].expand(n, 12, d)
        logits.append(self.act(torch.cat([m, q], -1)).flatten(1))
        return torch.cat(logits, 1).masked_fill(~o["mask"], -1e9), self.value(h).squeeze(-1)


def to_torch(o):
    return {k: torch.from_numpy(o[k]) for k in KEYS}


@torch.no_grad()
def choose(net, o, greedy=False):
    """Une action par partie, au hasard selon la politique (ou la meilleure si greedy)."""
    lg, _ = net(to_torch(o))
    if greedy:
        return lg.argmax(1).numpy()
    return (lg - torch.log(-torch.log(torch.rand_like(lg).clamp(1e-9, 1 - 1e-7)))).argmax(1).numpy()


def save(net, path, **extra):
    torch.save(dict(cfg=net.cfg, state=net.state_dict(), cards=CARD_KEYS, locs=LOC_KEYS, **extra), path)


def load(path):
    """Recharge un modèle, même si des cartes ou des lieux ont été ajoutés depuis (à la fin des listes)."""
    ck = torch.load(path, weights_only=True)
    if CARD_KEYS[:len(ck["cards"])] != ck["cards"] or LOC_KEYS[:len(ck["locs"])] != ck["locs"]:
        raise ValueError("l'ordre des cartes ou des lieux a changé depuis l'entraînement")
    net = Net(**ck["cfg"])
    new = net.state_dict()
    for k, v in ck["state"].items():
        new[k][tuple(slice(0, s) for s in v.shape)] = v
    net.load_state_dict(new)
    return net, ck


def export(net, path):
    """Poids au format lu par src/nn.rs (demi-précision), pour la page web."""
    import numpy as np
    s = {k: v.detach().numpy() for k, v in net.state_dict().items()}
    order = ["card.weight", "text.weight", "loc.weight", "zone"]
    lin = ["feat", "card_mlp.0", "card_mlp.2", "loc_mlp.0", "loc_mlp.2", "trunk.0.0", "trunk.0.2", "q_play", "q_move", "q_act",
           "pair.0", "pair.2", "move.0", "move.2", "act.0", "act.2", "misc", "value.0", "value.2"]
    parts = [s[k] for k in order] + [x for k in lin for x in (s[k + ".weight"].T, s[k + ".bias"])]
    head = np.array([net.cfg["d"], net.cfg["h"], N_CARD_IDS, N_LOC_IDS], "<u4")
    data = head.tobytes() + b"".join(np.ascontiguousarray(p).astype("<f2").tobytes() for p in parts)
    if path:
        open(path, "wb").write(data)
    return data
