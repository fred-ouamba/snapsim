"""Cartes : stats dans cards.json, effets ici.

Hooks : on_reveal(g, c) | on_destroy(g, c) | end_turn(g, c) | cost(g, c) -> int
        ongoing(g, c, acc)  (appelé une fois de plus par Onslaught)
Règles passives (RULES), lues par le moteur au bon moment.
"""
import json
from pathlib import Path


class CardDef:
    def __init__(self, idx, key, name, cost, power, text, token, **_):
        self.idx, self.key, self.name = idx, key, name
        self.cost, self.power, self.text, self.token = cost, power, text, token
        self.is_ongoing = text.startswith("Continu")
        self.on_reveal = self.on_destroy = self.end_turn = self.cost_fn = self.ongoing = None
        self.rules = frozenset()


# L'index 0 est réservé (« vide / inconnu »). Ajoute les cartes À LA FIN du JSON
# pour ne pas décaler les index d'un modèle déjà entraîné.
_raw = json.loads((Path(__file__).parent / "cards.json").read_text(encoding="utf-8"))
CARDS = {r["key"]: CardDef(i + 1, **r) for i, r in enumerate(_raw)}
N_CARD_IDS = len(CARDS) + 1


def hook(kind, key):
    def deco(fn):
        assert getattr(CARDS[key], kind) is None, f"{key}.{kind} déjà défini"
        setattr(CARDS[key], kind, fn)
        return fn
    return deco


RULES = {
    "armor": {"protect_here"},          # personne n'est détruit ici
    "cosmo": {"no_reveal_here"},        # pas de Révélation ici
    "wong": {"repeat_reveal_here"},     # tes Révélations ici se répètent
    "onslaught": {"extra_ongoing_here"},
    "colossus": {"indestructible", "no_reduce"},
}
for _k, _r in RULES.items():
    CARDS[_k].rules = frozenset(_r)


# ---------- Destroy ----------
@hook("on_destroy", "deadpool")
def _(g, c):
    c.perm *= 2
    g.to_hand(c)

@hook("on_destroy", "nova")
def _(g, c):
    for a in g.allies(c.owner):
        g.buff(a, 1)

@hook("on_destroy", "x23")
def _(g, c):
    if g.place_random(c):
        g.next_energy[c.owner] += 1

@hook("on_destroy", "wolverine")
def _(g, c):
    c.perm += 2
    g.place_random(c)

@hook("on_destroy", "bucky")
def _(g, c):
    g.spawn("wintersoldier", c.owner, c.loc)

@hook("on_destroy", "sabretooth")
def _(g, c):
    c.cost_mod = -c.d.cost
    g.to_hand(c)

@hook("on_reveal", "carnage")
def _(g, c):
    g.buff(c, 2 * len(g.destroy(g.others_here(c))))

@hook("on_reveal", "venom")
def _(g, c):
    targets = g.others_here(c)
    pw = {t.uid: g.power(t) for t in targets}
    g.buff(c, sum(pw[t.uid] for t in g.destroy(targets)))

@hook("on_reveal", "deathlok")
def _(g, c):
    g.destroy(g.others_here(c))

@hook("on_reveal", "killmonger")
def _(g, c):
    g.destroy([t for p in (0, 1) for t in g.allies(p) if t.cost == 1])

@hook("on_reveal", "zola")
def _(g, c):
    pool = g.others_here(c)
    if pool:
        t = g.rng.choice(pool)
        perm = t.perm
        if g.destroy([t]):
            for l in range(3):
                if l != c.loc:
                    g.spawn(t.d.key, c.owner, l, perm)

@hook("ongoing", "knull")
def _(g, c, acc):
    acc.card(c, g.destroyed_power)

@hook("cost_fn", "death")
def _(g, c):
    return -g.destroyed_count

@hook("end_turn", "attuma")
def _(g, c):
    pool = [t for t in g.others_here(c) if g.power(t) < g.power(c)]
    if pool:
        g.destroy([g.rng.choice(pool)])


# ---------- Ongoing ----------
@hook("ongoing", "antman")
def _(g, c, acc):
    if len(g.revealed(c.loc, c.owner)) == 4:
        acc.card(c, 4)

@hook("ongoing", "lizard")
def _(g, c, acc):
    if len(g.revealed(c.loc, 1 - c.owner)) == 4:
        acc.card(c, -4)

@hook("ongoing", "mrfantastic")
def _(g, c, acc):
    for l in (c.loc - 1, c.loc + 1):
        if 0 <= l < 3:
            acc.side[l][c.owner] += 3

@hook("ongoing", "captain")
def _(g, c, acc):
    for a in g.others_here(c):
        if a.is_ongoing:
            acc.card(a, 2)

@hook("ongoing", "warpath")
def _(g, c, acc):
    if any(not g.revealed(l, c.owner) for l in range(3)):
        acc.card(c, 5)

@hook("ongoing", "ironman")
def _(g, c, acc):
    acc.mult[c.loc][c.owner] *= 2

@hook("ongoing", "klaw")
def _(g, c, acc):
    if c.loc < 2:
        acc.side[c.loc + 1][c.owner] += 6

@hook("ongoing", "punisher")
def _(g, c, acc):
    acc.card(c, len(g.revealed(c.loc, 1 - c.owner)))

@hook("ongoing", "kazar")
def _(g, c, acc):
    for a in g.allies(c.owner):
        if a.cost == 1:
            acc.card(a, 1)

@hook("ongoing", "namor")
def _(g, c, acc):
    if len(g.revealed(c.loc, c.owner)) == 1:
        acc.card(c, 6)

@hook("ongoing", "bluemarvel")
def _(g, c, acc):
    for a in g.allies(c.owner):
        if a is not c:
            acc.card(a, 1)

@hook("on_reveal", "spectrum")
def _(g, c):
    for a in g.allies(c.owner):
        if a.is_ongoing:
            g.buff(a, 2)


# ---------- On Reveal ----------
@hook("on_reveal", "yondu")
def _(g, c):
    deck = g.deck[1 - c.owner]
    if deck:
        low = min(x.cost for x in deck)
        deck.remove(g.rng.choice([x for x in deck if x.cost == low]))

@hook("on_reveal", "elektra")
def _(g, c):
    pool = [t for t in g.revealed(c.loc, 1 - c.owner) if t.cost == 1]
    if pool:
        g.destroy([g.rng.choice(pool)])

@hook("on_reveal", "medusa")
def _(g, c):
    if c.loc == 1:
        g.buff(c, 3)

@hook("on_reveal", "starlord")
@hook("on_reveal", "gamora")
def _(g, c):
    if g.played_here[c.loc][1 - c.owner]:
        g.buff(c, 4)

@hook("on_reveal", "sentinel")
def _(g, c):
    g.to_hand(g.new_card("sentinel", c.owner))

@hook("on_reveal", "ironheart")
def _(g, c):
    pool = [a for a in g.allies(c.owner) if a is not c]
    for a in g.rng.sample(pool, min(2, len(pool))):
        g.buff(a, 3)

@hook("on_reveal", "enchantress")
def _(g, c):
    for p in (0, 1):
        for t in g.revealed(c.loc, p):
            if t.is_ongoing:
                t.silenced = True
    g.dirty = True

@hook("on_reveal", "whitetiger")
def _(g, c):
    locs = [l for l in range(3) if l != c.loc and g.space(l, c.owner)]
    if locs:
        g.spawn("tiger", c.owner, g.rng.choice(locs))

@hook("on_reveal", "odin")
def _(g, c):
    for a in g.others_here(c):
        if a.d.key != "odin":           # évite une boucle Odin <-> Odin
            g.trigger_reveal(a)

@hook("on_reveal", "squirrelgirl")
def _(g, c):
    for l in range(3):
        if l != c.loc:
            g.spawn("squirrel", c.owner, l)

@hook("on_reveal", "shangchi")
def _(g, c):
    pool = [t for t in g.revealed(c.loc, 1 - c.owner) if g.power(t) >= 10]
    if pool:
        g.destroy([g.rng.choice(pool)])
