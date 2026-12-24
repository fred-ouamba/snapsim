"""Petit réseau politique + valeur. Chaque carte et chaque lieu a son vecteur appris ; les actions sont notées à partir
des vecteurs de la carte et du lieu concernés, donc le modèle s'étend à de nouvelles cartes sans changer de forme.

Le vecteur d'une carte = ce qui lui est propre + la somme de ses étiquettes d'effet (cards.json). Une carte ajoutée après
l'entraînement part donc de ses étiquettes, au lieu de zéro."""
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from . import N_LOOK, N_CARD_IDS, N_LOC_IDS, N_FEATS, N_LOC_FEATS, N_GLOB, CARD_KEYS, LOC_KEYS, TAGS, TAG_MATRIX

KEYS = ("card_ids", "text_ids", "card_feats", "loc_ids", "loc_feats", "glob", "mask")


def mlp(*d):
    out = []
    for a, b in zip(d, d[1:]):
        out += [nn.Linear(a, b), nn.ReLU()]
    return nn.Sequential(*out[:-1])


class Net(nn.Module):
    def __init__(self, d=64, h=256, look=0, cubes=False):
        super().__init__()
        self.cfg = dict(d=d, h=h, look=look, cubes=cubes)
        self.cubes = cubes                                      # valeur en demi-cubes au lieu de victoires (±1 = 2 cubes)
        self.look = look                                        # 0 : rien, 1 : aperçu de chaque coup, 2 : aperçu et plan
        self.card = nn.Embedding(N_CARD_IDS, d, padding_idx=0)
        self.text = nn.Embedding(N_CARD_IDS, d, padding_idx=0)
        self.loc = nn.Embedding(N_LOC_IDS, d)
        self.tag_card = nn.Parameter(torch.zeros(len(TAGS), d))
        self.tag_text = nn.Parameter(torch.zeros(len(TAGS), d))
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
        if look:                                                # derniers poids à zéro : ne change rien au départ
            k = N_LOOK // 2 * look
            self.look_h = mlp(2 * k, 64, h)                     # ce que donnent la fin de tour et le meilleur coup
            self.look_a, self.q_look = mlp(2 * k + d, d, 1), nn.Linear(h, d)
            for m in (self.look_h, self.look_a):
                nn.init.zeros_(m[-1].weight)
                nn.init.zeros_(m[-1].bias)
        if cubes:                                               # snap, fuite : à partir de la situation et de la valeur estimée
            self.bet = mlp(h + 1, 64, 2)
            with torch.no_grad():
                self.bet[-1].weight.zero_()
                self.bet[-1].bias.copy_(torch.tensor([-3.0, -5.0]))
        self.register_buffer("pos", torch.eye(3))
        self.register_buffer("tags", torch.from_numpy(TAG_MATRIX), persistent=False)
        self.register_buffer("known", torch.ones(N_CARD_IDS, 1), persistent=False)

    def hide_ids(self, p=0.0):
        """Cache l'identité d'une part des cartes : il ne reste que leurs étiquettes. Oblige à apprendre ce qu'elles valent.
        À fixer pour toute une collecte et sa mise à jour, puis remettre à 0."""
        self.known.copy_((torch.rand_like(self.known) >= p).float())

    def tables(self):
        """Vecteur complet de chaque carte (identité, texte)."""
        return self.card.weight * self.known + self.tags @ self.tag_card, self.text.weight * self.known + self.tags @ self.tag_text

    def forward(self, o):
        n = o["glob"].shape[0]
        ids, txt = o["card_ids"], o["text_ids"]
        card, text = self.tables()
        live = ids[:, :31]
        x = F.embedding(live, card) + F.embedding(txt[:, :31], text) + self.feat(o["card_feats"][:, :31])
        x = x + self.zone.repeat_interleave(torch.tensor([7, 12, 12]), 0)
        x = (x + self.card_mlp(x)) * (live > 0).unsqueeze(-1)
        hand, mine, opp = x[:, :7], x[:, 7:19].view(n, 3, 4, -1), x[:, 19:31].view(n, 3, 4, -1)
        deck = F.embedding(ids[:, 31:51], card).sum(1) * 0.2
        pile = F.embedding(ids[:, 51:], card).sum(1) * 0.2
        l = torch.cat([self.loc(o["loc_ids"]), mine.sum(2) * 0.5, opp.sum(2) * 0.5, o["loc_feats"],
                       self.pos.expand(n, 3, 3)], -1)
        l = self.loc_mlp(l)                                     # (n, 3, d)
        h = self.trunk(torch.cat([l.flatten(1), hand.sum(1) * 0.3, deck, pile, o["glob"]], -1))
        if self.look:
            see = o["look"][:, :, :N_LOOK // 2 * self.look]
            end = see[:, 21]
            top = see[:, :, -1].masked_fill(~o["mask"], -9).argmax(1)       # le coup qui promet le plus
            h = h + self.look_h(torch.cat([end, see[torch.arange(n), top]], -1))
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
        logits = torch.cat(logits, 1)
        if self.look:                                           # seulement les coups légaux
            i, a = o["mask"].nonzero(as_tuple=True)
            s = see[i, a]
            logits = logits.index_put((i, a), self.look_a(torch.cat([s, s - end[i], self.q_look(h)[i]], -1))[:, 0], accumulate=True)
        v = self.value(h).squeeze(-1)
        if self.cubes:                                          # chances de snapper ou de fuir, quelles que soient les notes des cartes
            m = o["mask"].clone()
            m[:, 22:24] = False
            rest = logits.masked_fill(~m, -1e9).logsumexp(1, keepdim=True)
            logits = torch.cat([logits[:, :22], rest + self.bet(torch.cat([h, v.detach()[:, None]], -1)), logits[:, 24:]], 1)
        return logits.masked_fill(~o["mask"], -1e9), v


def to_torch(o):
    return {k: torch.from_numpy(o[k]) for k in (*KEYS, "look") if k in o}


@torch.no_grad()
def choose(net, o, greedy=False):
    """Une action par partie, au hasard selon la politique (ou la meilleure si greedy)."""
    lg, _ = net(to_torch(o))
    if greedy:
        return lg.argmax(1).numpy()
    return (lg - torch.log(-torch.log(torch.rand_like(lg).clamp(1e-9, 1 - 1e-7)))).argmax(1).numpy()


def save(net, path, **extra):
    torch.save(dict(cfg=net.cfg, state=net.state_dict(), cards=CARD_KEYS, locs=LOC_KEYS, tags=TAGS, **extra), path)


def load(path, look=None, cubes=False):
    """`cubes` : ajoute de quoi miser à un modèle entraîné sans snap ni fuite. `look` : ajoute l'aperçu à un modèle qui ne l'a pas. Recharge un modèle, même si des cartes ou des lieux ont été ajoutés depuis (à la fin des listes)."""
    ck = torch.load(path, weights_only=True)
    if CARD_KEYS[:len(ck["cards"])] != ck["cards"] or LOC_KEYS[:len(ck["locs"])] != ck["locs"]:
        raise ValueError("l'ordre des cartes ou des lieux a changé depuis l'entraînement")
    cfg = dict(ck["cfg"])
    if look and look != cfg.get("look", 0):
        assert not cfg.get("look"), "ce modèle a déjà un autre type d'aperçu"
        cfg["look"] = look
    first = cubes and not cfg.get("cubes")
    cfg["cubes"] = cfg.get("cubes", False) or cubes
    net = Net(**cfg)
    new = net.state_dict()
    n = len(ck["cards"])
    old = ck["state"]["feat.weight"].shape[1]
    new["feat.weight"][:, old:] = 0                             # informations ajoutées depuis (Quickdraw)
    new["card.weight"][n:] = new["text.weight"][n:] = 0         # cartes ajoutées depuis : leurs étiquettes seulement
    new["loc.weight"][len(ck["locs"]):] = 0                    # lieux ajoutés depuis
    for k, v in ck["state"].items():
        if k in ("tag_card", "tag_text"):                       # rangées par nom : on peut en ajouter ou en retirer
            for t, row in zip(ck.get("tags", []), v):
                if t in TAGS:
                    new[k][TAGS.index(t)] = row
            continue
        new[k][tuple(slice(0, s) for s in v.shape)] = v
    if first:                                                   # jusqu'ici la mise valait toujours 1, sans snap
        w = new["trunk.0.0.weight"]
        new["trunk.0.0.bias"] += w[:, -4] / 8
        w[:, -4:] = 0
    net.load_state_dict(new)
    return net, ck


@torch.no_grad()
def widen(net, h, seed=0):
    """Un réseau plus large (h neurones au centre au lieu de 256) qui joue d'abord exactement comme `net` : les nouveaux neurones
    lisent déjà la situation, mais leur avis ne compte pas encore. L'entraînement leur donne du poids."""
    torch.manual_seed(seed)
    big = Net(**{**net.cfg, "h": h})
    old, new = net.state_dict(), big.state_dict()
    for k, v in old.items():
        if v.shape == new[k].shape:
            new[k] = v.clone()
        elif v.dim() == 1:                                      # biais
            new[k][:len(v)] = v
        else:
            new[k][:v.shape[0], v.shape[1]:] = 0                # un ancien neurone n'écoute pas les nouveaux
            new[k][:v.shape[0], :v.shape[1]] = v
            if k == "look_h.2.weight":
                new[k][v.shape[0]:] = 0
    big.load_state_dict(new)
    return big


def export(net, path):
    """Poids au format lu par src/nn.rs (demi-précision), pour la page web."""
    s = {k: v.detach().numpy() for k, v in net.state_dict().items()}
    s["card.weight"], s["text.weight"] = (t.detach().numpy() for t in net.tables())    # étiquettes déjà ajoutées
    order = ["card.weight", "text.weight", "loc.weight", "zone"]
    lin = ["feat", "card_mlp.0", "card_mlp.2", "loc_mlp.0", "loc_mlp.2", "trunk.0.0", "trunk.0.2", "q_play", "q_move", "q_act",
           "pair.0", "pair.2", "move.0", "move.2", "act.0", "act.2", "misc", "value.0", "value.2"]
    if net.look:
        lin += ["look_h.0", "look_h.2", "look_a.0", "look_a.2", "q_look"]
    if net.cubes:
        lin += ["bet.0", "bet.2"]
    parts = [s[k] for k in order] + [x for k in lin for x in (s[k + ".weight"].T, s[k + ".bias"])]
    head = np.array([net.cfg["d"] + 65536 * net.look + (net.cubes << 24), net.cfg["h"], N_CARD_IDS, N_LOC_IDS], "<u4")
    data = head.tobytes() + b"".join(np.ascontiguousarray(p).astype("<f2").tobytes() for p in parts)
    if path:
        open(path, "wb").write(data)
    return data


@torch.no_grad()
def spread_tags(net, learned, ridge=3.0):
    """Pour un modèle entraîné avant les étiquettes : déduit la valeur de chaque étiquette à partir des cartes déjà
    apprises (`learned`, des clés, jetons compris), puis donne ce vecteur estimé aux autres. Les cartes apprises ne changent pas."""
    ix = torch.tensor(sorted(CARD_KEYS.index(k) for k in learned))
    rest = torch.ones(N_CARD_IDS, dtype=torch.bool)
    rest[ix] = rest[0] = False
    for emb, tag in ((net.card, net.tag_card), (net.text, net.tag_text)):
        X, Y = net.tags[ix], emb.weight[ix] + net.tags[ix] @ tag
        W = torch.linalg.solve(X.T @ X + ridge * torch.eye(X.shape[1]), X.T @ Y)
        tag.copy_(W)
        emb.weight[ix] = Y - X @ W
        emb.weight[rest] = 0
