"""Cartes : stats dans cards.json, effets ici.

Hooks (g = partie, c = la carte qui porte l'effet) :
  on_reveal(g, c)            on_destroy(g, c)          on_discard(g, c)
  end_turn(g, c)             game_end(g, c)            after_play(g, c, x, p, l)  x jouée par p sur le lieu l
  on_move(g, c, origine)     on_arrival(g, c, autre)   une autre carte se déplace sur ce lieu
  on_activate(g, c)          capacité Activate, une fois par partie
  on_hand_add(g, c)          une carte entre dans ta main sans venir de ton deck
  ongoing(g, c, acc)         ongoing_late(g, c, acc)   après les autres Continu (dépend des puissances)
  cost_fn(g, c) -> int       cost_aura(g, c, carte, cout) -> cout   Continu qui change le coût de ta main
  can_play(g, c, lieu) -> bool
  objective(g, c) -> bool    vérifié après les fins de tour ; vrai = accompli, plus jamais revérifié
Règles passives : RULES, lues par le moteur au bon moment.
Effets sur « ta prochaine carte » : NEXT_FX.
"""
import json
from pathlib import Path

CAP = 10 ** 9            # plafond de puissance (les combos Wong + Black Panther explosent)
HOOKS = ("on_reveal", "on_destroy", "on_discard", "end_turn", "game_end", "after_play", "before_reveal", "on_move", "on_arrival",
         "on_hand_add", "on_activate", "start_turn", "on_any_move", "on_any_discard", "ongoing", "ongoing_late", "cost_fn", "cost_aura", "can_play", "objective")


class CardDef:
    def __init__(self, idx, key, name, cost, power, text, token, **_):
        self.idx, self.key, self.name = idx, key, name
        self.cost, self.power, self.text, self.token = cost, power, text, token
        self.is_ongoing = text.startswith("Continu") or ". Continu :" in text
        self.is_end_turn = text.startswith("Fin de tour") or key == "galactusfs"
        self.has_ability = text not in ("", "jeton")
        self.rules = frozenset()
        for h in HOOKS:
            setattr(self, h, None)


# L'index 0 est réservé (« vide / inconnu »). Ajoute les cartes À LA FIN du JSON
# pour ne pas décaler les index d'un modèle déjà entraîné.
_raw = json.loads((Path(__file__).parents[2] / "python/snapsim/cards.json").read_text(encoding="utf-8"))
CARDS = {r["key"]: CardDef(i + 1, **r) for i, r in enumerate(_raw)}
N_CARD_IDS = len(CARDS) + 1


def hook(kind, *keys):
    def deco(fn):
        for key in keys:
            assert kind in HOOKS and getattr(CARDS[key], kind) is None, f"{key}.{kind}"
            setattr(CARDS[key], kind, fn)
        return fn
    return deco


RULES = {
    "armor": {"protect_here"},
    "cosmo": {"no_reveal_here"},
    "wong": {"repeat_reveal_here"},
    "onslaught": {"extra_ongoing_here"},
    "colossus": {"indestructible", "no_reduce", "immovable"},
    "professorx": {"lock_here"},            # ni ajout ni destruction ; le déplacement reste possible
    "goose": {"no_big_here"},
    "ebonymaw": {"no_own_play_here"},
    "nightcrawler": {"move_once"},
    "jeff": {"move_once", "free_entry"},
    "vision": {"move_always"},
    "quicksilver": {"opening_hand"},
    "domino": {"draw_turn_2"},
    "psylockeff": {"quickdraw"}, "janefosterff": {"quickdraw"}, "redwolfff": {"quickdraw"},
    "moonstone": {"borrow_ongoing"}, "sebastianshaw": {"empowered"}, "widowsbite": {"no_draw"},
    **{k: {"skill"} for k in ("omniversal", "onceandfuture", "polymorph", "flightharness", "remotemines", "vibroshock",
                              "fastball", "adamantium", "wingbeat", "flamesfaltine", "knightsvow", "incursion", "vampspear", "thehunger", "virus", "deafening", "granddesign", "sandstorm", "ritual1", "ritual2", "ritual3", "temporal", "winds", "bolts", "images", "astral", "spidersense", "inversion", "websling", "taomandala")},
    "invisiblewoman": {"hide_here"}, "warmachine": {"play_anywhere"}, "iwnamor": {"limit_two"}, "superiorironman": {"double_up"},
    "nocturne": {"move_once"}, "spiderman2099": {"move_once"}, "ebonyblade": {"indestructible"}, "vibranium": {"indestructible"}, "uatu": {"see_locs"}, "dolphin": {"move_once"}, "dormammu": {"ritual"}, "agamotto": {"arcana"}, "weaponx": {"counts_destroyed"},
    "jubileess": {"empowers_draws"}, "caiera": {"guard_ends"}, "mercury": {"move_once", "pin_foes"}, "rocketgroot": {"move_once"}, "spiderpunk": {"move_once"},
    "umind": {"repeat_reveal_here"}, "namorita": {"cheapens_draws"}, "redhulkff": {"quickdraw"}, "kang": {"four_kangs"}, "jonah": {"rude"}, "submariner": {"empowered_adds"},
    "thanos": {"stones"}, "spacestone": {"thanos_free"}, "soulstone": {"guard_thanos"}, "copycat": {"copy_on_draw"}, "angel": {"replaces"}, "redonslaught": {"three_ongoings"},
    "joaquin": {"repeat_ones_here"}, "gorgon": {"tax_created"}, "madameweb": {"web"}, "electro": {"one_card"}, "jeangrey": {"first_here"}, "mobius": {"fixed_costs"},
    "firehair": {"echo_destroyed"}, "clea": {"flames"},
    "highevo": {"unlocker"}, "thanosff": {"loader"}, "tribunal": {"split_power"}, "stardust": {"no_add"}, "howard": {"see_top"}, "venus": {"extra_power"},
    "spidermanbnd": {"move_twice"}, "capsshield": {"indestructible"}, "zombiegalacti": {"chooser"}, "lukecage": {"shield_front"},           # les 2 premières places de chaque lieu
}
for _k, _r in RULES.items():
    CARDS[_k].rules = frozenset(_r)


# ---------- Destroy ----------
@hook("on_destroy", "deadpool")
def _(g, c):
    c.perm, c.times = min(CAP, c.perm * 2), min(CAP, c.times * 2)
    g.to_hand(c)

@hook("on_destroy", "nova")
def _(g, c):
    for a in g.allies(c.owner):
        g.buff(a, 1)

@hook("on_discard", "x23")
@hook("on_destroy", "x23")
def _(g, c):
    if g.place_random(c):
        g.next_energy[c.owner] += 1

@hook("on_discard", "wolverine")
@hook("on_destroy", "wolverine")
def _(g, c):
    c.perm += 2
    g.place_random(c)

@hook("on_destroy", "bucky")
def _(g, c):
    g.spawn("wintersoldier", c.owner, c.loc)

@hook("on_destroy", "sabretooth")
def _(g, c):
    c.cost_mod = -c.base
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
    g.destroy([t for t in g.in_play() if t.base == 1])   # coût de base, dans l'ordre de révélation

@hook("on_reveal", "zola")
def _(g, c):
    pool = g.others_here(c)
    if pool:
        t = g.rng.choice(pool)
        was, text = (t.perm, t.root, t.times), (t.t, t.trio)
        mute = t.silenced and not t.numbed      # une capacité retirée l'est aussi sur les copies ; coupée par Deep Space, non
        if g.destroy([t]):
            for l in range(3):
                if l != c.loc:
                    y = g.spawn(t.d.key, c.owner, l, was[0])
                    if y:
                        y.root, y.times = was[1:]
                        if mute:
                            y.silenced, y.numbed, g.dirty = True, False, True
                        (y.t, y.trio), g.dirty = text, True      # un texte copié reste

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
    acc.mult[c.loc][c.owner] = min(1 << 16, acc.mult[c.loc][c.owner] * 2)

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
        if a.base == 1:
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
    pool = [t for t in g.revealed(c.loc, 1 - c.owner) if t.base == 1]
    if pool:
        g.destroy([g.rng.choice(pool)])

@hook("on_reveal", "medusa")
def _(g, c):
    if c.loc == 1:
        g.buff(c, 3)

@hook("on_reveal", "starlord", "gamora", "groot", "rocket", "drax")
def _(g, c):
    if g.played_here[c.loc][1 - c.owner]:
        g.buff(c, 4)

@hook("on_reveal", "sentinel")
def _(g, c):
    g.create_in_hand("sentinel", c.owner)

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
    locs = [l for l in range(3) if l != c.loc and g.can_add(l, c.owner)]
    if locs:
        g.spawn("tiger", c.owner, g.rng.choice(locs))

@hook("on_reveal", "odin")
def _(g, c):
    for a in g.others_here(c):
        if a.t.key != "odin":           # Odin ne se relance pas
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


# ---------- Défausse ----------
def _pick(g, cards, key, top=False):
    """Carte au plus petit (ou plus grand) critère, égalité au hasard."""
    if not cards:
        return []
    v = (max if top else min)(key(x) for x in cards)
    return [g.rng.choice([x for x in cards if key(x) == v])]

@hook("on_reveal", "blade")
def _(g, c):
    g.discard(c.owner, g.hand[c.owner][-1:])

@hook("on_reveal", "colleenwing")
def _(g, c):
    g.discard(c.owner, _pick(g, g.hand[c.owner], g.cost))

@hook("on_reveal", "ladysif")
def _(g, c):
    g.discard(c.owner, _pick(g, g.hand[c.owner], g.cost, True))

@hook("on_reveal", "swordmaster")
def _(g, c):
    g.discard(c.owner, _pick(g, [x for x in g.hand[c.owner] if not x.skill], lambda x: x.perm, True))

@hook("on_reveal", "blackbolt")
def _(g, c):
    g.discard(1 - c.owner, _pick(g, g.hand[1 - c.owner], g.cost))

@hook("on_reveal", "modok")
def _(g, c):
    g.discard(c.owner, g.hand[c.owner][:])

@hook("on_reveal", "moonknight")
def _(g, c):
    for p in (c.owner, 1 - c.owner):
        pool = [x for x in g.hand[p] if g.cost(x) % 2 == 0]
        if pool:
            g.discard(p, [g.rng.choice(pool)])

@hook("on_reveal", "gambit")
def _(g, c):
    if g.hand[c.owner]:
        g.discard(c.owner, [g.rng.choice(g.hand[c.owner])])
        foes = g.allies(1 - c.owner)
        if foes:
            g.destroy([g.rng.choice(foes)])

@hook("on_discard", "apocalypse")
def _(g, c):
    c.perm += 4
    g.to_hand(c)

@hook("on_discard", "swarm")
def _(g, c):
    for _ in range(2):
        x = g.copy_card(c, c.owner)
        x.cost_mod = -x.base
        g.to_hand(x)

@hook("ongoing", "morbius")
def _(g, c, acc):
    acc.card(c, 2 * g.discard_count[c.owner])

@hook("on_reveal", "ghostrider")
def _(g, c):
    pile = g.discarded[c.owner]
    if pile:
        g.place(g.rng.choice(pile), c.loc)

@hook("on_reveal", "hela")
def _(g, c):
    for _ in {a.base for a in g.allies(c.owner) if a is not c}:
        if g.discarded[c.owner]:
            g.place_random(g.rng.choice(g.discarded[c.owner]))

@hook("game_end", "dracula")
def _(g, c):
    if g.hand[c.owner]:
        x = g.rng.choice(g.hand[c.owner])
        g.discard(c.owner, [x])
        g.buff(c, x.perm)                   # lue après la défausse : le +4 d'Apocalypse compte


# ---------- Déplacement ----------
@hook("on_move", "humantorch")
def _(g, c, src):
    g.double(c)

@hook("on_move", "vulture")
def _(g, c, src):
    g.buff(c, 4)

@hook("on_move", "dagger")
def _(g, c, src):
    g.buff(c, 2 * len(g.revealed(c.loc, 1 - c.owner)))

@hook("on_move", "multipleman")
def _(g, c, src):
    g.place(g.copy_card(c, c.owner), src)

@hook("on_arrival", "kraven")
def _(g, c, other):
    g.buff(c, 2)

@hook("on_reveal", "cloak")
def _(g, c):
    g.flags["cloak"] = (g.turn + 1, c.loc)

@hook("on_reveal", "ghostspider")
def _(g, c):
    x = g.last_played[c.owner]
    if x is not None and g.on_board(x):
        g.move(x, c.loc)

@hook("on_reveal", "drstrange")
def _(g, c):
    pool = [a for a in g.in_play() if a.owner == c.owner and a.loc != c.loc]
    if pool:
        top = max(g.power(a) for a in pool)
        for a in [a for a in pool if g.power(a) == top]:
            g.move(a, c.loc)

@hook("on_reveal", "heimdall")
def _(g, c):
    for l in (1, 2):
        for a in g.revealed(l, c.owner):
            if a is not c:
                g.move(a, l - 1)

@hook("on_reveal", "aero")
def _(g, c):
    x = g.last_played[1 - c.owner]
    if x is not None and g.on_board(x):
        g.move(x, c.loc)

@hook("on_reveal", "magneto")
def _(g, c):
    pool = [t for t in g.allies(1 - c.owner) if t.base in (3, 4) and t.loc != c.loc]
    g.rng.shuffle(pool)
    for t in pool:
        g.move(t, c.loc)

@hook("on_reveal", "polaris")
def _(g, c):
    pool = [t for t in g.allies(1 - c.owner) if t.base in (1, 2) and t.loc != c.loc]
    if pool:
        g.move(g.rng.choice(pool), c.loc)

@hook("on_reveal", "juggernaut")
def _(g, c):
    for t in g.played_cards(1 - c.owner):
        if t.loc == c.loc and g.on_board(t):
            t.displaced = not t.revealed    # ne compte plus comme « jouée ici »
            g.move_random(t)

@hook("cost_fn", "miles")
def _(g, c):
    return 1 - c.base if g.moved_turn == g.turn - 1 else 0

@hook("after_play", "silk")
def _(g, c, x, p, l):
    if l == c.loc:
        g.move_random(c)

@hook("game_end", "captainmarvel")
def _(g, c):
    home = c.loc
    if g.leader() == c.owner:
        return
    for l in range(3):
        if l != home and g.move(c, l, quiet=True):
            if g.leader() == c.owner:
                return
            g.move(c, home, quiet=True)


# ---------- Effets différés ----------
def _count(g, c):
    c.n = c.n + 1 if c.mark == g.turn else 1
    c.mark = g.turn

hook("on_reveal", "hawkeye", "jessicajones", "rescue", "arrow")(_count)

@hook("after_play", "hawkeye", "arrow")
def _(g, c, x, p, l):
    if p == c.owner and l == c.loc and c.mark == g.turn - 1 and c.n:
        g.buff(c, 4 * c.n)
        c.n = 0

@hook("end_turn", "jessicajones")
def _(g, c):
    if c.mark == g.turn - 1 and not g.played_here[c.loc][c.owner]:
        g.buff(c, 5 * c.n)

def _shuri(g, c, v):
    if c.loc == v:
        g.double(c)

def _zero(g, c, v):
    c.silenced = True

def _arana(g, c, v):
    g.buff(c, 1)
    if c.loc < 2:
        g.move(c, c.loc + 1)

def _lockjaw(g, c, v):
    g.swap_deck(c)                      # un personnage contre un autre, jamais un sort

def _nico(g, c, v):
    spell, nico = v
    if spell == 1:
        g.transform(c, "demon")
    elif spell == 2:
        p = c.owner
        g.destroy([c])
        g.draw(p)
        g.draw(p)
    elif spell == 3 and c.loc < 2:
        g.move(c, c.loc + 1)
    elif spell == 4:
        g.buff(c, 2)
    elif spell == 5:
        g.random_location(c.loc)
    elif spell == 6:
        g.to_hand(g.fresh_copy(c, c.owner))
    elif spell == 7:
        for a in g.allies(c.owner):
            if a.uid == nico:
                g.double(a)

def _kidomega(g, c, v):
    k = next((a for a in g.allies(c.owner) if a.uid == v), None)
    pw = g.power(c)
    if k is not None and k is not c and g.destroy([c]):
        g.buff(k, pw)

NEXT_FX = {     # clé : (moment, effet(g, carte jouée, valeur mémorisée))
    "forge": ("avant", lambda g, c, v: g.buff(c, 2)),
    "shuri": ("avant", _shuri),
    "zero": ("avant", _zero),
    "ironfist": ("après", lambda g, c, v: c.loc > 0 and g.move(c, c.loc - 1)),
    "maverick": ("avant", lambda g, c, v: g.buff(c, v)),
    "arana": ("après", _arana),
    "lockjaw": ("après", _lockjaw),
    "stick": ("avant", lambda g, c, v: g.buff(c, v)),
    "grapplearrow": ("après", lambda g, c, v: g.move(c, v)),
    "nicominoru": ("après", _nico),
    "kidomega": ("après", _kidomega),
}

def _next(key):
    def f(g, c):
        g.next_fx[c.owner].append((key, c.loc))
    return f

for _k in ("grapplearrow", "forge", "shuri", "zero", "ironfist"):
    hook("on_reveal", _k)(_next(_k))

@hook("on_reveal", "psylocke")
def _(g, c):
    g.next_energy[c.owner] += 1

@hook("on_reveal", "sandman")
def _(g, c):
    g.flags["sandman"] = g.turn + 1

@hook("on_reveal", "wave")
def _(g, c):
    g.flags["wave"] = g.turn + 1

@hook("on_reveal", "storm")
def _(g, c):
    g.set_location(c.loc, "flooding")

@hook("on_reveal", "magik")
def _(g, c):
    if g.turn <= 5:
        g.set_location(c.loc, "limbo")

@hook("on_reveal", "scarletwitch")
def _(g, c):
    g.random_location(c.loc)


# ---------- Quand on joue une carte ----------
@hook("after_play", "bishop")
def _(g, c, x, p, l):
    if p == c.owner:
        g.buff(c, 1)

@hook("after_play", "angela")
def _(g, c, x, p, l):
    if p == c.owner and l == c.loc:
        g.buff(c, 1)

@hook("after_play", "hopesummers")
def _(g, c, x, p, l):
    if p == c.owner and l == c.loc:
        g.next_energy[c.owner] += 1

@hook("after_play", "titania")
def _(g, c, x, p, l):
    if l == c.loc:
        g.switch_side(c)

@hook("end_turn", "sunspot")
def _(g, c):
    g.buff(c, g.energy[c.owner])

@hook("end_turn", "adamwarlock")
def _(g, c):
    if g.margin(c.loc, c.owner) > 0:
        g.draw(c.owner)
    else:
        g.buff(c, 1)


# ---------- Main et deck ----------
@hook("on_reveal", "agent13")
def _(g, c):
    g.create_in_hand(g.rng.choice(POOL), c.owner)

@hook("on_reveal", "americachavez")
def _(g, c):
    if g.deck[c.owner]:
        g.gain(g.deck[c.owner][-1], 3)

@hook("on_reveal", "mordo")
def _(g, c):
    if g.deck[1 - c.owner]:
        g.deck[1 - c.owner][-1].mordo = True

@hook("on_reveal", "cable")
def _(g, c):
    if g.deck[1 - c.owner] and g.can_draw(c.owner):
        x = g.deck[1 - c.owner].pop()
        x.owner, x.created = c.owner, True
        g.drawn(x)
        g.to_hand(x)

@hook("on_reveal", "mantis")
def _(g, c):
    pool = [x for x in g.played_cards(1 - c.owner) if x.loc == c.loc]
    if pool:
        g.to_hand(g.fresh_copy(g.rng.choice(pool), c.owner))

@hook("on_reveal", "whitequeen")
def _(g, c):
    for x in _pick(g, g.hand[1 - c.owner], g.cost, True):
        g.to_hand(g.copy_card(x, c.owner))

@hook("on_reveal", "moongirl")
def _(g, c):
    for x in g.hand[c.owner][:]:
        g.to_hand(g.copy_card(x, c.owner))

@hook("on_reveal", "nakia")
def _(g, c):
    for x in list(g.hand[c.owner]):
        g.gain(x, 1)

@hook("on_reveal", "okoye")
def _(g, c):
    for x in g.deck[c.owner]:
        g.gain(x, 1)

@hook("on_reveal", "bast")
def _(g, c):
    for x in list(g.hand[c.owner]):
        if not x.skill:
            g.set_power(x, 3)

@hook("on_reveal", "scorpion")
def _(g, c):
    for x in list(g.hand[1 - c.owner]):
        g.buff(x, -1)

@hook("on_reveal", "iceman")
def _(g, c):
    pool = [x for x in g.hand[1 - c.owner] if x.cost < 6]
    if pool:
        x = g.rng.choice(pool)
        x.cost_mod += 1
        x.seen = x.shown = True                                     # dévoilée à l'autre joueur

@hook("on_reveal", "leech")
def _(g, c):
    for x in list(g.hand[1 - c.owner]):
        if x.cost >= 6:
            x.silenced = True

@hook("on_reveal", "sauron")
def _(g, c):
    for x in g.deck[c.owner]:
        if x.is_ongoing:
            x.silenced = True

@hook("on_reveal", "zabu")
def _(g, c):
    for x in g.deck[c.owner]:
        if x.base == 4:
            x.cost_mod -= 1

@hook("on_reveal", "mrnegative")
def _(g, c):
    for x in g.deck[c.owner]:
        cost = x.cost
        x.base, x.cost_mod = max(0, x.perm), 0
        g.set_power(x, cost, True)

@hook("on_reveal", "crystal")
def _(g, c):
    g.draw(c.owner)
    g.draw(1 - c.owner)

@hook("on_reveal", "korg")
def _(g, c):
    g.shuffle_in("rock", 1 - c.owner, 1)

@hook("on_reveal", "rockslide")
def _(g, c):
    g.shuffle_in("rock", 1 - c.owner, 2)

@hook("on_hand_add", "collector")
def _(g, c):
    g.buff(c, 1)

@hook("cost_aura", "sera")
def _(g, c, x, cost):
    return max(1, cost - 1) if cost > 1 else cost

@hook("cost_aura", "quinjet")
def _(g, c, x, cost):
    return cost - 1 if x.created and cost > 1 else cost

@hook("can_play", "infinaut")
def _(g, c, l):
    return not g.played_last_turn[c.owner]

@hook("can_play", "ebonymaw")
def _(g, c, l):
    return g.turn <= 3


# ---------- Plateau ----------
@hook("on_reveal", "brood")
def _(g, c):
    for _ in range(2):
        g.spawn("broodling", c.owner, c.loc, c.perm)

@hook("on_reveal", "mrsinister")
def _(g, c):
    g.spawn("sinisterclone", c.owner, c.loc, c.perm)

@hook("on_reveal", "doctordoom")
def _(g, c):
    for l in range(3):
        if l != c.loc:
            g.spawn("doombot", c.owner, l)

@hook("on_reveal", "ultron")
def _(g, c):
    for l in range(3):
        if l != c.loc:
            for _ in range(4):
                g.spawn("drone", c.owner, l)

@hook("on_reveal", "debrii")
def _(g, c):
    for l in range(3):
        if l != c.loc:
            for p in (c.owner,):
                g.spawn("rock", p, l)

@hook("on_reveal", "jubilee")
def _(g, c):
    if g.deck[c.owner] and g.can_add(c.loc, c.owner):
        x = g.deck[c.owner].pop()
        g.place(x, c.loc)
        g.trigger_reveal(x)                 # révélée, mais pas « jouée »

@hook("on_reveal", "greengoblin", "hobgoblin")
def _(g, c):
    g.switch_side(c)

@hook("on_reveal", "viper")
def _(g, c):
    for x in _pick(g, g.others_here(c), g.power):
        g.switch_side(x)

@hook("on_reveal", "hulkbuster")
def _(g, c):
    pool = g.others_here(c)
    if pool:
        x = g.rng.choice(pool)
        g.buff(x, c.perm)
        g.remove(c)                         # fusion : pas une destruction
        g.merged(x, c)

@hook("on_reveal", "hazmat")
def _(g, c):
    for x in g.in_play():
        if x is not c:
            g.buff(x, -1)

@hook("on_reveal", "spiderwoman")
def _(g, c):
    for x in g.revealed(c.loc, 1 - c.owner):
        g.buff(x, -1)

@hook("on_reveal", "silversurfer")
def _(g, c):
    for a in g.allies(c.owner):
        if a is not c and a.base == 3:
            g.buff(a, 2)

@hook("on_reveal", "wolfsbane")
def _(g, c):
    g.buff(c, 2 * len(g.others_here(c)))

@hook("on_reveal", "blackpanther")
def _(g, c):
    g.double(c)

@hook("on_reveal", "deathstrike")
def _(g, c):
    g.destroy([x for p in (0, 1) for x in g.revealed(c.loc, p) if x is not c and g.power(x) <= 3])

@hook("on_reveal", "taskmaster")
def _(g, c):
    x = g.last_played[c.owner]
    if x is not None and g.on_board(x):
        g.set_power(c, g.power(x))
        g.dirty = True


# ---------- Copie de texte ----------
@hook("on_reveal", "mystique")
def _(g, c):
    x = g.last_played[c.owner]
    if x is not None and x.is_ongoing and g.on_board(x):
        c.t = x.t
        g.draw_trio(c)
        g.dirty = True

@hook("on_reveal", "absorbingman")
def _(g, c):
    x = g.last_played[c.owner]
    if x is not None and g.on_board(x) and not x.silenced and x.t.on_reveal and x.t is not c.t:
        g.run_text(c, x)

@hook("on_reveal", "rogue")
def _(g, c):
    pool = [x for x in g.revealed(c.loc, 1 - c.owner) if x.is_ongoing]
    if pool:
        x = g.rng.choice(pool)
        c.t, x.silenced = x.t, True
        g.draw_trio(c)
        g.dirty = True


# ---------- Continu ----------
@hook("ongoing_late", "cerebro")
def _(g, c, acc):
    al = g.allies(c.owner)
    top = max(acc.power(a) for a in al)
    for a in [a for a in al if acc.power(a) == top]:
        acc.card(a, 3)

@hook("ongoing", "patriot")
def _(g, c, acc):
    for a in g.allies(c.owner):
        if a.silenced or not a.t.has_ability:
            acc.card(a, 2)

@hook("ongoing", "devildino")
def _(g, c, acc):
    acc.card(c, 2 * g.hand_size(c.owner))

@hook("ongoing", "strongguy")
def _(g, c, acc):
    if g.hand_size(c.owner) <= 1:
        acc.card(c, 6)

@hook("ongoing", "redskull")
def _(g, c, acc):
    for x in g.revealed(c.loc, 1 - c.owner):
        acc.card(x, 2)

@hook("ongoing", "typhoidmary")
def _(g, c, acc):
    for x in g.others_here(c):
        acc.card(x, -2)


# ---------- Activate ----------
@hook("on_activate", "arana", "lockjaw", "maverick")
def _(g, c):
    g.next_fx[c.owner].append((c.t.key, g.power(c)))

@hook("on_activate", "hellcow")
def _(g, c):
    if g.hand[c.owner]:
        g.discard(c.owner, [g.rng.choice(g.hand[c.owner])])

@hook("on_activate", "scarletspider")
def _(g, c):
    locs = [l for l in range(3) if l != c.loc and g.can_add(l, c.owner)]
    if locs:
        g.spawn("scarletclone", c.owner, g.rng.choice(locs), c.perm)

@hook("on_activate", "symbiotespiderman")
def _(g, c):
    for x in _pick(g, g.others_here(c), lambda x: x.base):
        g.remove(x)                         # fusion : pas une destruction
        g.buff(c, x.perm)
        g.merged(c, x)
        if not x.silenced:
            c.t = x.t
            g.draw_trio(c)
            g.trigger_reveal(c)


# ---------- v4 : cartes des decks classiques
@hook("on_reveal", "nicominoru")
def _(g, c):
    g.next_spell(c, True)
    g.next_fx[c.owner].append(("nicominoru", (c.spell, c.uid)))

@hook("on_reveal", "cassandranova")
def _(g, c):
    n = 0
    for x in g.deck[1 - c.owner]:
        if not x.has("no_reduce") and not x.skill:
            g.gain(x, -1)
            n += 1
    if n:
        g.thief(c)
    g.buff(c, n)

@hook("on_reveal", "janefoster")
def _(g, c):
    for x in [x for x in g.deck[c.owner] if g.cost(x) == 0]:
        if g.can_draw(c.owner):
            g.deck[c.owner].remove(x)
            g.hand[c.owner].append(x)
            g.drawn(x)
    g.dirty = True

@hook("ongoing", "gorr")
def _(g, c, acc):
    acc.card(c, 2 * sum(1 for x in g.in_play() if x.t.on_reveal and not x.silenced))

@hook("cost_aura", "ravonna")
def _(g, c, x, cost):
    return cost - 1 if x.perm <= 1 and cost > 1 and not x.skill else cost

@hook("cost_fn", "shehulk")
def _(g, c):
    return -g.unspent[c.owner]


# ---------- v5 : cartes du moment
DOOMS = {"doctordoom", "doctordoom2099", "doctordoomdoomsday", "doombot", "doombot2099"}

@hook("on_reveal", "doctordoomdoomsday")
def _(g, c):
    me = c.t
    before = g.allies(c.owner)                          # il ne peut pas copier une carte ajoutée par cette Révélation
    others = [a for a in before if a is not c and not a.silenced and a.t is not me]
    for x in _pick(g, [a for a in others if a.t.on_reveal], lambda a: a.base, True):
        g.run_text(c, x)
    others = [a for a in g.allies(c.owner) if a is not c and a.is_ongoing and a in before]
    if g.on_board(c):
        for x in _pick(g, others, lambda a: a.base, True):
            c.t = x.t
            g.draw_trio(c)
            g.dirty = True

@hook("on_reveal", "ironlad")
def _(g, c):
    if g.deck[c.owner]:
        x = g.deck[c.owner][-1]
        if not x.silenced and x.t is not c.t:
            g.run_text(c, x)

@hook("on_reveal", "surge")
def _(g, c):
    g.surge(c.owner)

@hook("on_reveal", "arthurpendragon")
def _(g, c):
    g.spawn("excalibur", c.owner, c.loc)

@hook("ongoing", "excalibur")
def _(g, c, acc):
    for a in g.allies(c.owner):
        if a.base >= 4:
            acc.card(a, 2)

def _from_hand(g, p, l, ok):
    """Pose une carte de la main, au hasard parmi celles qui conviennent : révélée, mais pas « jouée » (comme Jubilee)."""
    pool = [x for x in g.hand[p] if ok(x)]
    if pool and g.can_add(l, p):
        x = g.rng.choice(pool)
        g.hand[p].remove(x)
        g.place(x, l)
        g.trigger_reveal(x)

@hook("on_reveal", "antipolarmagneto")
def _(g, c):
    p, here = c.owner, c.loc
    for l in range(3):
        if l != here:
            _from_hand(g, p, l, lambda x: x.base in (3, 4))

@hook("on_reveal", "dragonlord")
def _(g, c):
    _from_hand(g, c.owner, c.loc, lambda x: True)

@hook("after_play", "captainbritain")
def _(g, c, x, p, l):
    if p == c.owner and x.base >= 4:
        g.buff(x, 1)
        if g.hand[p]:
            g.rng.choice(g.hand[p]).cost_mod -= 1

@hook("end_turn", "doctordoom2099")
def _(g, c):
    if len(g.played_cards(c.owner)) == 1:
        locs = [l for l in range(3) if g.can_add(l, c.owner)]
        if locs:
            g.spawn("doombot2099", c.owner, g.rng.choice(locs))

@hook("ongoing", "doombot2099")
def _(g, c, acc):
    for a in g.allies(c.owner):
        if a is not c and a.d.key in DOOMS:
            acc.card(a, 1)

@hook("on_reveal", "shadowking")
def _(g, c):
    for p in (0, 1):
        for x in g.revealed(c.loc, p):
            g.set_power(x, x.d.power, True)
    g.dirty = True

@hook("ongoing", "mordred")
def _(g, c, acc):
    acc.card(c, 2 * sum(x.base > c.base for p in (0, 1) for x in g.revealed(c.loc, p)))

@hook("cost_fn", "sirpercy")
def _(g, c):
    return -sum(x is not c and x.base >= 4 for x in g.hand[c.owner])

@hook("cost_fn", "monstro")
def _(g, c):
    return -g.deck[c.owner][-1].cost if g.deck[c.owner] else 0

@hook("on_reveal", "grandmaster")
def _(g, c):
    pool = [a for a in g.others_here(c) if a.t.on_reveal and not a.silenced and a.t.key != "grandmaster"]
    if pool:
        x = g.rng.choice(pool)
        if x.loc == 1 or g.move(x, 1):
            g.trigger_reveal(x)

@hook("on_reveal", "psylockeff")
def _(g, c):
    for x in list(g.hand[c.owner]):
        if c.quick == g.turn or g.cost(x) >= 5:
            x.cost_mod -= 1

@hook("on_reveal", "cosmicghostrider")
def _(g, c):
    for x in g.board[c.loc][1 - c.owner][:2]:
        if x.revealed:
            x.silenced = True
    g.dirty = True

@hook("end_turn", "galactusfs")
def _(g, c):
    for x in g.in_play():
        if x.uid == c.n and g.margin(x.loc, c.owner) > 0:
            g.buff(c, 2)

@hook("on_reveal", "finfangfoom")
def _(g, c):
    pool = [x for x in g.board[c.loc][1 - c.owner][:2] if x.revealed]
    if pool:
        g.buff(c, g.power(g.rng.choice(pool)))

@hook("on_reveal", "janefosterff")
def _(g, c):
    pool = [x for x in g.in_play() if x is not c]
    judged = g.rng.sample(pool, min(4, len(pool)))
    for x in judged:
        g.buff(x, 1 if x.owner == c.owner else -1)
    if c.quick == g.turn:
        for x in judged:
            if x.owner == c.owner:
                g.buff(x, 1)

@hook("on_reveal", "redwolfff")
def _(g, c):
    g.buff(c, len(g.hand[c.owner]))
    if c.quick == g.turn:
        for x in list(g.hand[c.owner]):
            g.gain(x, 1)


@hook("on_reveal", "sage")
def _(g, c):
    g.buff(c, 2 * len({g.power(x) for p in (0, 1) for x in g.revealed(c.loc, p) if x is not c}))

@hook("on_reveal", "gwenpool")
def _(g, c):
    for _ in range(3):
        if g.hand[c.owner]:
            g.gain(g.rng.choice(g.hand[c.owner]), 2)

@hook("before_reveal", "galacta")
def _(g, c, x):
    if x.loc != c.loc and c.mark != g.turn:
        c.mark = g.turn
        g.buff(x, 2)

@hook("on_reveal", "galactus")
def _(g, c):
    if len(g.board[c.loc][c.owner]) == 1 and g.margin(c.loc, c.owner) > 0:
        g.destroy_locations([l for l in range(3) if l != c.loc])


@hook("on_reveal", "spiderman")
def _(g, c):
    src = c.loc
    if g.move_random(c):
        pool = g.revealed(src, 1 - c.owner)
        if pool:
            g.move(g.rng.choice(pool), c.loc)

@hook("on_reveal", "redguardian")
def _(g, c):
    for x in _pick(g, g.revealed(c.loc, 1 - c.owner), g.power):
        g.buff(x, -2)
        x.silenced = True
        g.dirty = True

@hook("on_reveal", "baronzemo")
def _(g, c):
    if g.can_add(c.loc, c.owner):
        for x in _pick(g, g.deck[1 - c.owner], lambda x: x.cost):
            g.deck[1 - c.owner].remove(x)
            x.owner = c.owner
            g.place(x, c.loc)
            g.trigger_reveal(x)

@hook("end_turn", "redhulk")
def _(g, c):
    if g.energy[1 - c.owner] > 0:
        g.buff(c, 3)

def _prints_reveal(x):
    """Carte Révélation au départ, ou par High Evolutionary."""
    return bool(x.d.on_reveal or (x.t.on_reveal and (x.d.key == "kang" or x.t.key == EVOLVED.get(x.d.key))))

@hook("after_play", "werewolf")
def _(g, c, x, p, l):
    if p == c.owner and _prints_reveal(x) and g.move(c, l):
        g.buff(c, 2)

@hook("cost_fn", "sasquatch")
def _(g, c):
    return -g.played_last_turn[c.owner]

@hook("ongoing", "ozymandias")
def _(g, c, acc):
    for a in g.allies(c.owner):
        if a.d.key == "rock":
            acc.card(a, 3)


# ---------- v7 : sorts, déplacements, défausse
INCANTATIONS = ["omniversal", "onceandfuture", "polymorph"]
TOOLS = ["flightharness", "remotemines", "vibroshock"]

@hook("start_turn", "merlin")
def _(g, c):
    g.create_in_hand(g.rng.choice(INCANTATIONS), c.owner)

@hook("on_reveal", "omniversal")
def _(g, c):
    g.random_location(c.loc)
    for a in g.allies(c.owner):
        if a.d.key == "merlin":
            g.buff(a, 1)

def _ally(g, c, top):
    return _pick(g, [a for a in g.others_here(c) if not a.skill], g.power, top)

@hook("on_reveal", "onceandfuture")
def _(g, c):
    for x in _ally(g, c, False):
        g.remove(x)
        x.loc, x.revealed, x.moved, x.displaced, x.used, x.shown = -1, False, False, False, False, False
        g.deck[c.owner].insert(g.rng.randint(0, len(g.deck[c.owner])), x)
        g.next_energy[c.owner] += 2

@hook("on_reveal", "polymorph")
def _(g, c):
    for x in _ally(g, c, False):
        pool = [k for k in POOL if CARDS[k].cost == x.base + 1 and "skill" not in CARDS[k].rules]
        if pool:
            g.transform(x, g.rng.choice(pool))

@hook("on_reveal", "flightharness")
def _(g, c):
    for x in _ally(g, c, True):
        g.buff(x, 1)
        if x.loc < 2:
            g.move(x, x.loc + 1)

@hook("on_reveal", "remotemines")
def _(g, c):
    foes = [x for x in g.revealed(c.loc, 1 - c.owner) if not x.skill]
    a = _pick(g, foes, g.power, True)
    b = _pick(g, [x for x in foes if x not in a], g.power, True)
    for x in a + b:
        g.buff(x, -2)

@hook("on_reveal", "vibroshock")
def _(g, c):
    for x in _ally(g, c, True):
        g.buff(x, 2)
    g.next_energy[c.owner] += 1

@hook("on_reveal", "prowler")
def _(g, c):
    for k in g.rng.sample(TOOLS, 2):
        x = g.new_card(k, c.owner)
        x.created = True
        if g.moved_turn == g.turn - 1:
            x.cost_mod = -x.base
        g.to_hand(x)

@hook("on_discard", "scorn")
def _(g, c):
    g.to_hand(c)
    g.gain(c, 2)
    pool = g.allies(c.owner)
    if pool:
        g.buff(g.rng.choice(pool), 2)

@hook("on_discard", "proximamidnight")
def _(g, c):
    for l in _pick(g, [l for l in range(3) if g.can_add(l, c.owner)], lambda l: g.loc_power(l, c.owner)):
        g.place(c, l)

@hook("on_any_move", "scream")
def _(g, c, x):
    if x.owner != c.owner and c.mark != g.turn:
        c.mark = g.turn
        g.steal(c, [x], 2)

@hook("on_any_move", "batroc")
def _(g, c, x):
    if c.mark != g.turn and x.loc != c.loc:
        old, c.mark = c.mark, g.turn
        if g.move(c, x.loc):
            g.buff(c, 2)
        else:
            c.mark = old

@hook("on_reveal", "terrax")
def _(g, c):
    for l in range(3):
        m = g.margin(l, 0)
        if m:
            g.shuffle_in("rock", int(m > 0), 1)

@hook("on_activate", "blackwidow")
def _(g, c):
    g.create_in_hand("widowsbite", 1 - c.owner)

@hook("ongoing", "hydrastomper")
def _(g, c, acc):
    acc.card(c, g.moved_count[c.owner])


# ---------- v8 : cartes des decks de décembre 2026
@hook("on_destroy", "nimrod")
def _(g, c):
    for l in range(3):
        if l != c.loc:
            g.place(g.copy_card(c, c.owner), l)

@hook("on_reveal", "fastball")
def _(g, c):
    for x in _ally(g, c, True):
        v = max(0, g.power(x))
        if g.destroy([x]):
            foes = [y for y in g.revealed(c.loc, 1 - c.owner) if not y.skill]
            if foes:
                g.buff(g.rng.choice(foes), -v)

@hook("on_reveal", "adamantium")
def _(g, c):
    pile = [x for x in g.grave[c.owner] if not x.skill]
    if c.skill:
        g.remove(c)                                     # banni d'abord : libère sa place, et Wong ne le répète pas
    for x in _pick(g, pile, lambda x: x.perm, True):
        if g.can_add(c.loc, c.owner):
            g.grave[c.owner].remove(x)
            x.perm, x.times = min(CAP, x.perm * 2), min(CAP, x.times * 2)
            g.place(x, c.loc)

@hook("on_reveal", "wingbeat")
def _(g, c):
    if g.hand[c.owner]:
        x = g.hand[c.owner][0]
        if g.cost(x) >= 5:
            x.cost_mod -= 1
        g.gain(x, 2)

@hook("after_play", "echo")
def _(g, c, x, p, l):
    if p != c.owner and l == c.loc and g.on_board(x) and x.is_ongoing:
        x.silenced = True
        g.dirty = True

@hook("end_turn", "mffs")
def _(g, c):
    if g.hand[c.owner]:
        x = g.rng.choice(g.hand[c.owner])
        if g.rng.randrange(2):
            g.gain(x, 3)
        else:
            x.cost_mod -= 1

@hook("on_reveal", "zombiegalacti")
def _(g, c):
    p = c.owner
    for x in g.roster[p]:
        if x.chosen and x is not c and x.owner == p and (x in g.hand[p] or x in g.deck[p] or g.on_board(x)):
            x.d = x.t = c.d
            x.perm, x.base, x.cost_mod, x.silenced, x.cut, x.root, x.times = c.perm, c.base, c.cost_mod, False, 0, c.root, c.times
    g.dirty = True

@hook("on_reveal", "corvusglaive")
def _(g, c):
    cards = g.rng.sample(g.hand[c.owner], min(2, len(g.hand[c.owner])))
    g.discard(c.owner, cards)
    if len(cards) == 2:
        g.max_energy[c.owner] += 1

def _khonshu(power, after):
    def reveal(g, c):
        pool = [x for x in g.discarded[c.owner] if not x.skill]
        locs = [l for l in range(3) if l != c.loc and g.can_add(l, c.owner)]
        if pool and locs:
            x = g.rng.choice(pool)
            if g.place(x, g.rng.choice(locs)):
                g.set_power(x, power)
    def discard(g, c):
        g.transform(c, after)
        g.to_hand(c)
    return reveal, discard

for _k, _p, _next in (("khonshu", 5, "khonshuwaxing"), ("khonshuwaxing", 8, "khonshufull"), ("khonshufull", 12, None)):
    _r, _d = _khonshu(_p, _next)
    hook("on_reveal", _k)(_r)
    if _next:
        hook("on_discard", _k)(_d)

@hook("on_reveal", "phastos")
def _(g, c):
    for x in g.deck[c.owner]:
        if g.rng.randrange(2):
            g.gain(x, 2)
        else:
            x.cost_mod -= 1

@hook("on_reveal", "mastermold")
def _(g, c):
    for _ in range(2):
        g.create_in_hand("sentinel", 1 - c.owner)

@hook("ongoing", "darkhawk")
def _(g, c, acc):
    acc.card(c, 2 * len(g.deck[1 - c.owner]))

@hook("ongoing", "ronan")
def _(g, c, acc):                                       # pendant la planification, les cartes posées face cachée comptent encore
    acc.card(c, 2 * (len(g.hand[1 - c.owner]) + (0 if g.resolving else len(g.played_cards(1 - c.owner)))))

@hook("end_turn", "nebula")
def _(g, c):
    if not g.played_here[c.loc][1 - c.owner] and c not in g.played_cards(c.owner):
        g.buff(c, 2)

@hook("on_reveal", "samwilson")
def _(g, c):
    locs = [l for l in range(3) if l != c.loc and g.can_add(l, c.owner)]
    if locs:
        g.spawn("capsshield", c.owner, g.rng.choice(locs))

@hook("on_move", "capsshield")
def _(g, c, src):
    for x in g.others_here(c):
        if x.d.key == "samwilson":
            g.buff(x, 2)

@hook("on_reveal", "stegron")
def _(g, c):
    pool = g.revealed(c.loc, 1 - c.owner)
    if pool and c.loc < 2:
        g.move(g.rng.choice(pool), c.loc + 1)

@hook("on_move", "spidermanbnd")
def _(g, c, src):
    pool = [x for x in g.board[c.loc][c.owner] if x is not c and not x.skill]
    if pool:
        g.buff(g.rng.choice(pool), 1)

@hook("start_turn", "superior")
def _(g, c):
    if any(g.power(x) > x.d.power for x in g.allies(c.owner)):
        g.energy[c.owner] += 1

@hook("on_reveal", "fncarnage")
def _(g, c):
    if c.loc < 2:
        for x in g.others_here(c):
            if g.move(x, c.loc + 1):
                g.buff(c, 2)

@hook("after_play", "nicholasscratch")
def _(g, c, x, p, l):
    if p == c.owner and x.skill:
        g.buff(c, 1)


# ---------- v9 : Bullseye, Scorpion Brand New Day
@hook("on_activate", "bullseye")
def _(g, c):
    cards = [x for x in g.hand[c.owner] if g.cost(x) <= 1]
    g.discard(c.owner, cards)
    foes = [x for x in g.allies(1 - c.owner) if not x.skill]
    for x in g.rng.sample(foes, min(len(cards), len(foes))):
        g.buff(x, -2)

@hook("on_any_discard", "miek")
def _(g, c, x):
    c.mark = g.turn
    g.buff(c, 1)

@hook("on_reveal", "prodigy")
def _(g, c):
    side = g.board[c.loc][c.owner]
    k = side.index(c)
    if k >= 2 and side[k - 2].revealed and not side[k - 2].silenced and side[k - 2].t is not c.t:
        g.run_text(c, side[k - 2])

@hook("on_activate", "jocasta")
def _(g, c):
    for x in g.others_here(c):
        if x.t.on_activate and not x.silenced and x.t.key != "jocasta" and g.on_board(x):
            x.t.on_activate(g, x)

@hook("on_reveal", "ladybullseye")
def _(g, c):
    foes = [x for x in g.allies(1 - c.owner) if not x.skill]
    for x in g.rng.sample(foes, min(1 + max(0, g.energy[c.owner]), len(foes))):
        g.buff(x, -2)

@hook("end_turn", "hellcowff")
def _(g, c):
    for p in (0, 1):
        for x in g.revealed(c.loc, p):
            if x is not c:
                g.buff(x, -1)
    g.destroy([x for x in g.others_here(c) if g.power(x) <= 0])

@hook("on_reveal", "lunasnow")
def _(g, c):
    for p in (0, 1):
        g.spawn("icecube", p, c.loc)

@hook("start_turn", "icecube")
def _(g, c):
    g.energy[c.owner] += 1
    if len(g.board[c.loc][c.owner]) == 4:
        g.destroy([c])

@hook("ongoing_late", "scorpionbnd")
def _(g, c, acc):                                       # total des pertes x acc.times
    for x in g.allies(1 - c.owner):
        v = x.cut + acc.neg.get(x.uid, 0)
        if v > 0:
            acc.card(x, -v * (acc.times - 1))


# ---------- v10 : High Evolutionary, First Steps et leurs decks
EVOLVED = {"wasp": "evowasp", "mistyknight": "evomisty", "shocker": "evoshocker", "cyclops": "evocyclops", "thing": "evothing",
           "abomination": "evoabomination", "hulk": "evohulk"}

def _afflict(g, foes, n, v):
    for x in g.rng.sample(foes, min(n, len(foes))):
        g.buff(x, v)

@hook("on_reveal", "evowasp")
def _(g, c):
    _afflict(g, g.revealed(c.loc, 1 - c.owner), 1, -1)

@hook("on_reveal", "evothing")
def _(g, c):
    _afflict(g, g.revealed(c.loc, 1 - c.owner), 3, -1)

@hook("end_turn", "evocyclops")
def _(g, c):
    if g.energy[c.owner] > 0:
        _afflict(g, g.revealed(c.loc, 1 - c.owner), 2, -1)

@hook("end_turn", "evomisty")
def _(g, c):
    pool = [x for x in g.allies(c.owner) if x is not c]
    if g.energy[c.owner] > 0 and pool:
        g.buff(g.rng.choice(pool), 1)

@hook("end_turn", "evohulk")
def _(g, c):
    if g.energy[c.owner] > 0:
        g.buff(c, 2)

@hook("on_reveal", "evoshocker")
def _(g, c):
    if g.hand[c.owner]:
        g.hand[c.owner][0].cost_mod -= 1

@hook("cost_fn", "evoabomination")
def _(g, c):
    neg = g._acc().neg
    return -sum(x.cut > 0 or neg.get(x.uid, 0) > 0 for x in g.allies(1 - c.owner))

@hook("ongoing", "dazzler")
def _(g, c, acc):
    acc.card(c, 2 * sum(len(g.revealed(l, c.owner)) == 4 for l in range(3)))

@hook("on_reveal", "legion")
def _(g, c):
    key = g.locs[c.loc].key
    for l in range(3):
        if l != c.loc and not g.gone(l):
            g.set_location(l, key)

@hook("ongoing_late", "lancelot")
def _(g, c, acc):
    for x in g.allies(c.owner):
        if acc.power(x) > x.d.power:
            acc.card(x, 1)

@hook("ongoing", "tribunal", "superskrull", "howard", "stardust")
def _(g, c, acc):
    pass                                                # voir loc_power, rules_of, determinize et can_add

@hook("after_play", "elsa")
def _(g, c, x, p, l):
    if p == c.owner and len(g.board[l][p]) > 3 and g.board[l][p][3] is x:
        g.buff(x, 2)

@hook("on_reveal", "thanosff")
def _(g, c):
    p, shots = c.owner, g.shots[c.owner]
    g.shots[p] = []
    for s in shots:                                     # espace, esprit, réalité, pouvoir, temps, âme
        if s == 0:
            g.buff(c, 1)
            c.mark = g.turn
        elif s == 1:
            g.draw(p)
        elif s == 2:
            for x in _pick(g, g.others_here(c), lambda x: x.cost):
                if g.can_add(c.loc, p):
                    g.place(g.copy_card(x, p), c.loc)
        elif s == 3:
            g.buff(c, 3)
        elif s == 4:
            for x in list(g.hand[p]):
                x.cost_mod -= 1
        else:
            g.destroy(_pick(g, g.revealed(c.loc, 1 - p), g.power))

@hook("end_turn", "marvelboy")
def _(g, c):
    _afflict(g, [x for x in g.allies(c.owner) if x.base == 1], 3, 1)

@hook("on_activate", "spiderham")
def _(g, c):
    pool = [x for x in g.hand[1 - c.owner] if not x.skill]
    if pool:
        x = g.rng.choice(pool)
        x.silenced = True
        g.dirty = True

@hook("on_reveal", "gambitshang")
def _(g, c):
    side = g.board[c.loc][c.owner]
    k = side.index(c)
    if k >= 2:
        if side[k - 2].revealed:
            g.buff(c, max(0, g.power(side[k - 2]) - g.power(c)))
        return
    for _ in range(6):
        pool = [x for x in g.deck[c.owner] if x.cost > 0]
        if pool:
            g.rng.choice(pool).cost_mod -= 1

@hook("end_turn", "htfs")
def _(g, c):
    if not c.n and len(g.board[c.loc][c.owner]) == 4:
        c.n = 1
        g.double(c)
    else:
        g.buff(c, 1)

@hook("end_turn", "thingfs")
def _(g, c):
    g.buff(c, 2)
    foes = [x for x in g.revealed(c.loc, 1 - c.owner) if g.power(x) < g.power(c)]
    if not c.n and foes and len(g.board[c.loc][c.owner]) == 4:
        c.n = 1
        g.destroy([g.rng.choice(foes)])

@hook("on_activate", "iwfs")
def _(g, c):
    g.again[c.owner] += 1

@hook("end_turn", "ssfs")
def _(g, c):
    pool = [x for x in g.others_here(c) if x.t.on_reveal and not x.silenced]
    if pool and g.margin(c.loc, c.owner) > 0:
        g.run_text(c, g.rng.choice(pool))


# ---------- v11 : Thanos et les Infinity Stones, fins de tour, Blob, Clea...
STONES = ("spacestone", "mindstone", "realitystone", "powerstone", "timestone", "soulstone")

@hook("on_reveal", "spacestone")
def _(g, c):
    d = g.deck[c.owner]
    i = next((i for i in reversed(range(len(d))) if d[i].d.key == "thanos"), None)
    if i is not None:
        g.draw_at(c.owner, i)

@hook("on_reveal", "mindstone")
def _(g, c):
    for _ in range(2):
        d = g.deck[c.owner]
        i = next((i for i in reversed(range(len(d))) if d[i].d.key in STONES), None)
        if i is not None:
            g.draw_at(c.owner, i)

@hook("on_reveal", "realitystone")
def _(g, c):
    g.random_location(c.loc)

@hook("on_reveal", "timestone")
def _(g, c):
    g.draw(c.owner)
    for x in g.roster[c.owner]:
        if x.d.key == "thanos":
            x.cost_mod -= 1
            g.dirty = True

@hook("on_reveal", "soulstone")
def _(g, c):
    g.draw(c.owner)

@hook("ongoing", "powerstone")
def _(g, c, acc):
    if g.stones[c.owner] == 63:
        for x in g.allies(c.owner):
            if x.d.key == "thanos":
                acc.card(x, 10)

@hook("on_reveal", "flamesfaltine")
def _(g, c):
    _afflict(g, g.revealed(c.loc, 1 - c.owner), 1, -3)

@hook("on_reveal", "blob")
def _(g, c):
    d, v = g.deck[c.owner], 0
    while d and v < 13:                                 # depuis le dessus du deck
        v += d.pop().perm
    g.buff(c, v)

@hook("start_turn", "askanison")
def _(g, c):
    if g.margin(c.loc, c.owner) > 0:
        c.n += 1

@hook("on_activate", "askanison")
def _(g, c):
    ls = [l for l in range(3) if l != c.loc and g.can_add(l, c.owner)]
    if ls:
        l = g.rng.choice(ls)
        cost = min(6, 1 + c.n)
        g.spawn(g.rng.choice([k for k in POOL if CARDS[k].cost == cost and "skill" not in CARDS[k].rules]), c.owner, l)

@hook("on_reveal", "kahhori")
def _(g, c):
    pool = [x for x in g.allies(c.owner) if x is not c]
    if pool:
        for _ in range(len(g.hand[c.owner])):
            g.buff(g.rng.choice(pool), 1)

@hook("on_arrival", "kingpin")
def _(g, c, other):
    if other.owner != c.owner:
        g.buff(other, -2)

@hook("end_turn", "havok")
def _(g, c):
    g.max_energy[c.owner] -= 1
    g.buff(c, 3)

@hook("end_turn", "thena")
def _(g, c):
    if len(g.played_cards(c.owner)) == 2:
        g.buff(c, 3)

@hook("end_turn", "yelena")
def _(g, c):
    cards = g.played_cards(c.owner)
    if len(cards) == 2:
        for x in cards:
            if g.on_board(x) and x.revealed:
                g.buff(x, 1)

@hook("end_turn", "isca")
def _(g, c):
    if g.margin(c.loc, c.owner) < 0:
        g.double(c)

@hook("end_turn", "hydrabob")
def _(g, c):
    if g.pending:
        g.move_random(c)

@hook("on_activate", "fantasticar")
def _(g, c):
    for x in g.allies(c.owner):
        if x is not c and x.t.is_end_turn and not x.silenced:
            g.buff(x, 2)



# ---------- v12 : objectifs, vol de puissance, fusions, cartes créées
def _people(cards):
    return [x for x in cards if not x.skill]

@hook("objective", "caliban")
def _(g, c):
    if sum(a is not c and a.base >= 4 for a in g.allies(c.owner)) < 3:
        return False
    for x in _pick(g, g.allies(1 - c.owner), lambda x: x.base, True):       # sans cible, l'Objectif est perdu
        g.buff(x, -6)
    return True

@hook("objective", "ensabahnur")
def _(g, c):
    if any(g.gone(l) or len(g.revealed(l, c.owner)) < 2 for l in range(3)):
        return False
    g.transform(c, "celestial")
    g.trigger_reveal(c)
    return True

@hook("on_reveal", "celestial")
def _(g, c):
    row = [x for l in range(3) for x in g.board[l][c.owner][:2] if x.revealed and x is not c and not x.skill]
    for x in _pick(g, row, g.power):
        g.swap_deck(x)

@hook("objective", "gambithod")
def _(g, c):
    if g.made_cost[c.owner] < 6:
        return False
    foes = g.allies(1 - c.owner)
    g.rng.shuffle(foes)
    left, hit = 3, []
    for x in foes:
        if x.base <= left:
            left -= x.base
            hit.append(x)
    g.destroy(hit)
    return True

@hook("objective", "polarishop")
def _(g, c):
    neg = g._acc().neg
    if sum(x.cut + neg.get(x.uid, 0) for x in g.in_play()) < 5:
        return False
    _from_hand(g, c.owner, c.loc, lambda x: True)
    return True

@hook("objective", "deaconfrost")
def _(g, c):
    if g.thieves[c.owner] < 3:
        return False
    g.transform(c, "behemoth")
    g.trigger_reveal(c)
    return True

@hook("on_reveal", "behemoth")
def _(g, c):
    pool = [x for x in g.board[c.loc][1 - c.owner][:2] if x.revealed]
    if pool:
        x = g.rng.choice(pool)
        g.steal(c, [x], max(0, g.power(x)))

@hook("objective", "selenehof")
def _(g, c):
    if sum(a.silenced or not a.t.has_ability for a in g.allies(c.owner)) < 3:
        return False
    foes = g.revealed(c.loc, 1 - c.owner)
    if foes:
        g.steal(c, [g.rng.choice(foes)], 5)
    return True

@hook("on_reveal", "silversable")
def _(g, c):
    g.steal(c, _people(g.deck[1 - c.owner])[-1:], 2)

@hook("on_reveal", "laufey")
def _(g, c):
    g.steal(c, [x for p in (0, 1) for x in g.revealed(c.loc, p) if x is not c], 1)

@hook("on_reveal", "dragonmoon")
def _(g, c):
    g.steal(c, [x for p in (0, 1) for x in _people(g.hand[p]) if g.cost(x) % 2 == 0], 1)

@hook("on_reveal", "vampenchantress")
def _(g, c):
    foes = g.revealed(c.loc, 1 - c.owner)
    if foes:
        g.steal(c, [g.rng.choice(foes) for _ in {a.base for a in g.allies(c.owner) if a is not c}], 1)

@hook("end_turn", "vampkillmonger")
def _(g, c):
    if g.energy[c.owner] == 0:
        g.create_in_hand("vampspear", c.owner)

@hook("on_reveal", "vampspear")
def _(g, c):
    pool = _people(g.hand[1 - c.owner])
    for a in g.allies(c.owner):
        if a.d.key == "vampkillmonger" and pool:
            return g.steal(a, [g.rng.choice(pool)], 2)

@hook("end_turn", "zombieblade")
def _(g, c):
    p = c.owner
    if any(_prints_reveal(x) for x in g.played_cards(p)):
        horde, pool = g.horde(p, 0, c.loc), _people(g.hand[1 - p])
        if horde is not None and pool:
            g.steal(horde, [g.rng.choice(pool)], 1)

@hook("end_turn", "strangesupreme")
def _(g, c):
    pool = [a for a in _people(g.allies(c.owner)) if a is not c and a.created]
    if pool:
        x = g.rng.choice(pool)
        g.remove(x)                         # fusion : pas une destruction
        g.buff(c, x.perm)
        g.merged(c, x)

@hook("on_reveal", "manspider")
def _(g, c):
    x = g.last_played[c.owner]
    if x is not None and x is not c and g.on_board(x) and x.owner == c.owner:
        g.remove(x)
        g.buff(c, x.perm)
        g.merged(c, x)

@hook("after_play", "agony")
def _(g, c, x, p, l):
    if p == c.owner and l == c.loc and g.on_board(x) and x.loc == l:
        g.remove(c)
        g.buff(x, c.perm)
        g.merged(x, c)

@hook("on_reveal", "peniparker")
def _(g, c):
    g.create_in_hand("spdr", c.owner)

@hook("on_reveal", "djinn")
def _(g, c):
    g.next_energy[c.owner] += 2

@hook("on_reveal", "pizzaslice", "chimichanga")
def _(g, c):
    pool = g.others_here(c)
    if pool:
        x = g.rng.choice(pool)
        g.remove(c)
        g.buff(x, c.perm)
        g.merged(x, c)

@hook("on_reveal", "spdr")
def _(g, c):
    pool = g.others_here(c)
    if pool:
        x = g.rng.choice(pool)
        g.remove(c)
        g.buff(x, c.perm)
        if x.roam >= 0:
            x.roam = g.turn + 1
        g.merged(x, c)

@hook("on_reveal", "phoenixforce")
def _(g, c):
    pile, l = _people(g.grave[c.owner]), c.loc
    if pile and g.can_swap(l, c.owner):
        x = g.rng.choice(pile)
        g.remove(c)                         # libère sa place, et Wong ne la répète pas
        g.grave[c.owner].remove(x)
        g.place(x, l)
        x.roam = -1
        g.buff(x, c.perm)
        g.merged(x, c)

@hook("on_activate", "kingeitri")
def _(g, c):
    d = g.deck[c.owner]
    i = next((i for i in reversed(range(len(d))) if d[i].created), None)
    if i is not None:
        g.draw_at(c.owner, i)

@hook("cost_fn", "mockingbird")
def _(g, c):
    return -sum(a.created for a in g.allies(c.owner))

# Tous les sorts codés, donc à jour tout seul ; sauf ceux qui ne font rien sans une carte précise
SKILLS = [k for k, d in CARDS.items() if "skill" in d.rules and k not in ("vampspear", "ritual1", "ritual2", "ritual3", "temporal")]

@hook("start_turn", "scarletqueen")
def _(g, c):
    x = g.new_card(g.rng.choice(SKILLS), c.owner)
    x.created, x.cheap = True, g.turn
    g.to_hand(x)

@hook("on_reveal", "thor")
def _(g, c):
    g.shuffle_in("mjolnir", c.owner, 1)

@hook("on_reveal", "betaray")
def _(g, c):
    g.shuffle_in("stormbreaker", c.owner, 1)

@hook("on_reveal", "mjolnir")
def _(g, c):
    for a in g.allies(c.owner):
        if a.d.key == "thor":
            g.buff(a, 7)

@hook("on_reveal", "stormbreaker")
def _(g, c):
    for a in g.allies(c.owner):
        if a.d.key == "betaray":
            g.double(a)

@hook("cost_fn", "elderdragon")
def _(g, c):
    return -sum(g.power(a) > a.d.power for a in g.allies(c.owner))

@hook("cost_fn", "skaar")
def _(g, c):
    return -2 * sum(g.power(a) >= 10 for a in g.allies(c.owner))

@hook("on_activate", "chamber")
def _(g, c):
    g.buff(c, 2 * sum(x.base >= 5 for x in g.others_here(c) + g.hand[c.owner]))

@hook("on_reveal", "karenpage")
def _(g, c):
    for k in (1, 2, 3):
        pool = [a for a in g.allies(c.owner) if a is not c and a.base == k]
        if pool:
            g.buff(g.rng.choice(pool), 2)

@hook("ongoing", "speed")
def _(g, c, acc):
    acc.card(c, g.full_turns[c.owner])

@hook("on_reveal", "roguescion")
def _(g, c):
    for x in _pick(g, _people(g.hand[1 - c.owner]), g.cost, True):
        if not x.silenced:
            x.silenced = True
            g.run_text(c, x)

@hook("on_activate", "omegasentinel")
def _(g, c):
    for x in _pick(g, g.allies(1 - c.owner), g.power, True):
        g.buff(x, -7)

@hook("can_play", "ikari")
def _(g, c, l):
    neg = g._acc().neg
    return any(x.cut > 0 or neg.get(x.uid, 0) > 0 for x in g.revealed(l, 1 - c.owner))

@hook("on_reveal", "knightsvow")
def _(g, c):
    hand = _people(g.hand[c.owner])
    big, small = [x for x in hand if g.cost(x) >= 4], [x for x in hand if g.cost(x) <= 3]
    if big:
        g.rng.choice(big).cost_mod -= 1
        g.dirty = True
    if small:
        g.gain(g.rng.choice(small), 3)

@hook("game_end", "martyr")
def _(g, c):
    home, foe = c.loc, 1 - c.owner
    if g.leader() == foe:
        return
    for l in range(3):
        if l != home and g.move(c, l, quiet=True):
            if g.leader() == foe:
                return
            g.move(c, home, quiet=True)

@hook("on_reveal", "incursion")
def _(g, c):
    l = c.loc
    g.random_location(l)
    g.flags["loose"] = (g.turn + 1, l)

@hook("on_reveal", "electro")
def _(g, c):
    g.max_energy[c.owner] += 1

@hook("on_reveal", "destroyer")
def _(g, c):
    g.destroy([a for a in g.allies(c.owner) if a.loc != c.loc])

@hook("on_reveal", "selene")
def _(g, c):
    for p in (c.owner, 1 - c.owner):
        for x in _pick(g, _people(g.hand[p]), lambda x: x.perm):
            g.buff(x, -3)

@hook("after_play", "negasonic")
def _(g, c, x, p, l):
    if p != c.owner and l == c.loc and not c.used and g.on_board(x) and x.loc == l and g.destroy([x]):
        c.used = True

@hook("on_reveal", "valkyrie")
def _(g, c):
    for p in (0, 1):
        for x in g.revealed(c.loc, p):
            if x.perm < 3 or not x.has("no_reduce"):
                g.set_power(x, 3)
    g.dirty = True

@hook("ongoing", "msmarvel")
def _(g, c, acc):
    for l in (c.loc - 1, c.loc + 1):
        if 0 <= l < 3:
            costs = [x.base for x in g.revealed(l, c.owner)]
            if len(costs) >= 2 and len(set(costs)) == len(costs):
                acc.side[l][c.owner] += 6

@hook("ongoing_late", "omegared")
def _(g, c, acc):
    if acc.total(c.loc, c.owner) > acc.total(c.loc, 1 - c.owner):
        for l in range(3):
            if l != c.loc:
                acc.side[l][c.owner] += 3

@hook("after_play", "rescue")
def _(g, c, x, p, l):
    if p == c.owner and l == c.loc and c.mark == g.turn - 1 and c.n:
        g.buff(c, 5 * c.n)
        c.n = 0

@hook("can_play", "crossbones")
def _(g, c, l):
    return g.margin(l, c.owner) > 0

@hook("on_reveal", "beast")
def _(g, c):
    for a in g.others_here(c):
        if g.bounce(a):
            a.less = g.turn + 1

@hook("on_reveal", "falcon")
def _(g, c):
    for a in g.allies(c.owner):
        if a is not c and a.base == 1:
            g.bounce(a)

@hook("start_turn", "kittypryde")
def _(g, c):
    g.bounce(c)

@hook("on_reveal", "hitmonkey")
def _(g, c):
    g.buff(c, 2 * sum(x is not c for x in g.played_cards(c.owner)))

@hook("on_reveal", "hood")
def _(g, c):
    g.create_in_hand("demon", c.owner)

@hook("on_reveal", "annihilus")
def _(g, c):
    g.destroy([a for a in g.allies(c.owner) if a is not c and g.power(a) < 0 and not g.switch_side(a)])

@hook("can_play", "sentry")
def _(g, c, l):
    return l != 2

@hook("on_reveal", "sentry")
def _(g, c):
    g.spawn("void", c.owner, 2)

@hook("on_reveal", "gladiator")
def _(g, c):
    pool = _people(g.deck[1 - c.owner])
    if pool and g.can_add(c.loc, 1 - c.owner):
        x = g.rng.choice(pool)
        g.deck[1 - c.owner].remove(x)
        g.place(x, c.loc)
        if g.power(x) < g.power(c):
            g.destroy([x])

@hook("on_reveal", "misery")
def _(g, c):
    done, p = [], c.owner
    for a in g.others_here(c):
        if a.t.key != "misery" and g.on_board(a) and a.t.on_reveal and not a.silenced:      # seules celles dont elle rejoue l'effet sont détruites
            done.append(a)
            g.trigger_reveal(a)
    g.destroy([a for a in done if g.on_board(a) and a.owner == p])

@hook("on_reveal", "maximus")
def _(g, c):
    for _ in range(2):
        g.draw(1 - c.owner)

@hook("on_reveal", "alioth")
def _(g, c):
    for x in g.board[c.loc][1 - c.owner]:
        if not x.revealed and not x.skill:
            x.silenced = True



# ---------- v13 : cartes endormies, Horde, défausse et destruction
@hook("on_reveal", "supergiant")
def _(g, c):
    g.flags["veil"] = g.turn + 1

@hook("on_reveal", "ironpatriot")
def _(g, c):
    x = g.new_card(g.rng.choice([k for k in POOL if CARDS[k].cost >= 4]), c.owner)
    x.created, x.due, x.spot = True, g.turn + 1, c.loc
    g.to_hand(x)

@hook("on_reveal", "mariahill")
def _(g, c):
    g.create_in_hand(g.rng.choice([k for k in POOL if CARDS[k].cost == 2]), c.owner)

@hook("cost_fn", "wilsonfisk")
def _(g, c):
    best = [max((g.power(a) for a in g.allies(p)), default=None) for p in (c.owner, 1 - c.owner)]
    return 3 - c.base if best[0] is not None and (best[1] is None or best[0] >= best[1]) else 0

@hook("on_reveal", "malekith")
def _(g, c):
    p = c.owner
    pool = [x for x in g.deck[p] if x.base <= 3]
    if pool and g.can_add(c.loc, p):
        x = g.rng.choice(pool)
        g.deck[p].remove(x)
        x.loc = c.loc
        g.board[c.loc][p].append(x)
        g.asleep.append((x, False))
        g.dirty = True

@hook("on_reveal", "thehunger")
def _(g, c):
    g.horde(c.owner, 3, c.loc)

@hook("on_reveal", "zombiegiant")
def _(g, c):
    x = g.horde(c.owner, 2, c.loc)
    if x is not None:
        g.buff(c, max(0, g.power(x)))

@hook("on_reveal", "zombiereed")
def _(g, c):
    g.horde(c.owner, 2, c.loc)

@hook("on_activate", "zombiereed")
def _(g, c):
    _afflict(g, [a for a in g.allies(c.owner) if a.created and a is not c], 4, 1)

@hook("after_play", "zombiewanda")
def _(g, c, x, p, l):
    if p == c.owner and l == c.loc:
        g.horde(p, 2, c.loc)

@hook("on_activate", "fantomex")
def _(g, c):
    if g.discard_count[c.owner] and g.own_lost[c.owner]:
        for l in range(3):
            for x in g.board[l][1 - c.owner][:2]:
                if x.revealed:
                    g.buff(x, -2)

@hook("on_discard", "marrow")
@hook("on_destroy", "marrow")
def _(g, c):
    foes = g.allies(1 - c.owner)
    if foes:
        for _ in range(7):
            g.buff(g.rng.choice(foes), -1)

@hook("ongoing", "wildchild")
def _(g, c, acc):
    acc.card(c, 4 * (g.discard_count[c.owner] > 0) + 4 * (g.own_lost[c.owner] > 0))

@hook("on_activate", "zombiecarol")
def _(g, c):
    g.buff(c, 3 * len(g.destroy(g.others_here(c))))
    locs = [l for l in range(3) if l != c.loc and g.margin(l, c.owner) < 0 and not g.gone(l) and len(g.board[l][c.owner]) < 4]
    if locs:
        g.move(c, g.rng.choice(locs))

@hook("on_reveal", "blink")
def _(g, c):
    x = g.last_played[c.owner]
    if x is not None and g.on_board(x) and x.owner == c.owner:       # relancée, elle peut s'échanger elle-même
        g.swap_deck(x, x.base)

@hook("on_reveal", "daken")
def _(g, c):
    g.create_in_hand("shard", c.owner)

@hook("on_discard", "shard")
@hook("on_destroy", "shard")
def _(g, c):
    for a in g.allies(c.owner):
        if a.d.key == "daken":
            g.double(a)

@hook("on_reveal", "toxin")
def _(g, c):
    g.buff(c, 2 * sum([g.bounce(a) for a in g.others_here(c)]))

@hook("on_reveal", "frigga")
def _(g, c):
    x = g.last_played[c.owner]
    if x is not None and g.on_board(x):                 # relancée (Misery, Odin), elle est elle-même la dernière carte jouée
        g.to_hand(g.copy_card(x, c.owner))

@hook("on_activate", "sparky")
def _(g, c):
    if g.last_moved[c.owner]:
        x, l = g.last_moved[c.owner]
        if g.on_board(x) and x.owner == c.owner and x.revealed:
            g.buff(x, 2)
            g.move(x, l)

@hook("on_reveal", "linlie")
def _(g, c):
    locs = [l for l in range(3) if l != c.loc and g.can_add(l, c.owner)]
    if locs:
        g.spawn("fuxi", c.owner, g.rng.choice(locs))

@hook("ongoing", "fuxi")
def _(g, c, acc):
    for a in g.others_here(c):
        if a.d.key == "linlie":
            acc.card(a, 8)

@hook("on_reveal", "shanna")
def _(g, c):
    pool = [k for k in POOL if CARDS[k].cost == 1 and "skill" not in CARDS[k].rules]
    new = [g.spawn(g.rng.choice(pool), c.owner, l) for l in range(3)]
    for x in new:                                       # puis leurs Révélations, de gauche à droite
        if x is not None:
            g.trigger_reveal(x)

@hook("on_reveal", "gilgamesh")
def _(g, c):
    g.buff(c, sum(a is not c and g.power(a) > a.d.power for a in g.allies(c.owner)))

@hook("on_reveal", "virus")
def _(g, c):
    for a in g.others_here(c):
        a.t, a.silenced = CARDS["infection"], False
    g.dirty = True
    g.to_hand(g.fresh_copy(c, c.owner))

@hook("ongoing", "infection")
def _(g, c, acc):
    acc.card(c, g.viruses[c.owner])

@hook("on_reveal", "shadowdd")
def _(g, c):
    g.shuffle_in("demon", c.owner, 3)

@hook("on_reveal", "deafening")
def _(g, c):
    pool = [x for x in g.revealed(c.loc, 1 - c.owner) if x.base <= 3]
    if pool:
        g.rng.choice(pool).silenced = True
        g.dirty = True


# ---------- v14 : classiques, flèches, lieux, cartes créées
def _pool(cost):
    return [k for k in POOL if CARDS[k].cost == cost]

@hook("can_play", "giganto")
def _(g, c, l):
    return l == 0

@hook("end_turn", "blackcat")
def _(g, c):
    if c in g.hand[c.owner]:
        g.discard(c.owner, [c])

@hook("end_turn", "makkari")
def _(g, c):
    if c in g.hand[c.owner] and any(g.can_add(l, c.owner) for l in range(3)):
        g.hand[c.owner].remove(c)           # elle court toute seule : posée, pas jouée (étiquette pose_depuis_main)
        g.place_random(c)

@hook("on_reveal", "leader")
def _(g, c):
    pool = [x for x in g.played_cards(1 - c.owner) if g.on_board(x) and not x.skill]
    top = max((g.power(x) for x in pool), default=0)
    for x in [x for x in pool if g.power(x) == top]:
        y = g.copy_card(x, c.owner)
        if g.on_board(x) and g.place(y, x.loc):
            g.trigger_reveal(y)

@hook("ongoing", "mojo")
def _(g, c, acc):
    if all(len(g.revealed(c.loc, p)) == 4 for p in (0, 1)):
        acc.card(c, 6)

@hook("on_reveal", "morph")
def _(g, c):
    pool = _people(g.hand[1 - c.owner])
    if pool:
        x = g.rng.choice(pool)
        _become(g, c, x)
        if c.t.on_reveal and not c.silenced and g.nest < 6:         # puis fait la Révélation de la carte copiée
            g.nest += 1
            c.t.on_reveal(g, c)
            g.nest -= 1

@hook("on_reveal", "mysterio")
def _(g, c):
    locs = [l for l in range(3) if l != c.loc and g.can_add(l, c.owner)]
    if locs:
        g.spawn("illusion", c.owner, g.rng.choice(locs))

@hook("on_activate", "mysterio")
def _(g, c):
    x = next((a for a in g.allies(c.owner) if a.d.key == "illusion"), None)
    if x is not None:
        for a in ("perm", "root", "times", "cut"):
            u, v = getattr(c, a), getattr(x, a)
            setattr(c, a, v)
            setattr(x, a, u)
        g.dirty = True

@hook("on_reveal", "nickfury")
def _(g, c):
    for _ in range(3):
        g.create_in_hand(g.rng.choice(_pool(6)), c.owner)

@hook("ongoing", "orka")
def _(g, c, acc):
    if len(g.revealed(c.loc, c.owner)) == 1:
        acc.card(c, 7)

@hook("on_reveal", "quake")
def _(g, c):
    a, b = [l for l in range(3) if l != c.loc]
    if not g.gone(a) and not g.gone(b):     # seuls les lieux bougent, pas les cartes
        for z in (g.locs, g.open, g.loc_mark, g.loc_used):
            z[a], z[b] = z[b], z[a]
        g.dirty = True

@hook("on_reveal", "rhino")
def _(g, c):
    g.spawn("rock", c.owner, c.loc)

@hook("on_reveal", "silversamurai")
def _(g, c):
    for p in (c.owner, 1 - c.owner):
        g.discard(p, _pick(g, _people(g.hand[p]), lambda x: x.perm))

@hook("cost_fn", "stature")
def _(g, c):
    return 1 - c.base if g.discard_count[1 - c.owner] else 0

@hook("on_reveal", "yellowjacket")
def _(g, c):
    for a in g.others_here(c):
        g.buff(a, -1)

@hook("on_reveal", "ares")
def _(g, c):
    mine, theirs = (sum(x.perm for x in g.deck[p][-3:]) for p in (c.owner, 1 - c.owner))
    if mine > theirs:
        g.buff(c, 6)

@hook("on_any_discard", "blackknight")
def _(g, c, x):
    if not c.used:
        c.used = True
        y = g.new_card("ebonyblade", c.owner)
        y.created = True
        g.set_power(y, x.perm, True)
        g.to_hand(y)

@hook("end_turn", "brucebanner")
def _(g, c):
    if g.energy[c.owner] > 0 and g.rng.randrange(3) == 0:
        c.d = c.t = CARDS["hulk"]           # il garde ses bonus et ses malus
        c.base, c.cost_mod = c.d.cost, 0
        g.set_root(c, c.d.power)

@hook("can_play", "cullobsidian")
def _(g, c, l):
    return any(x.base == 1 for x in g.board[l][c.owner])

@hook("on_reveal", "namora")
def _(g, c):
    for l in range(3):
        r = g.board[l][c.owner]
        if l != c.loc and len(r) == 1 and r[0].revealed:
            g.buff(r[0], 5)

@hook("after_play", "surtur")
def _(g, c, x, p, l):
    if p == c.owner and g.power(x) >= 10:
        g.buff(c, 2)

@hook("on_reveal", "wiccan")
def _(g, c):
    if g.full_turns[c.owner] >= g.turn - 1:
        g.max_energy[c.owner] += 2

@hook("on_reveal", "coulson")
def _(g, c):
    for cost in (4, 5):
        g.create_in_hand(g.rng.choice(_pool(cost)), c.owner)

@hook("on_reveal", "katebishop")
def _(g, c):
    for k in g.rng.sample(["arrow", "acidarrow", "grapplearrow", "pymarrow"], 2):
        g.create_in_hand(k, c.owner)

@hook("on_reveal", "acidarrow")
def _(g, c):
    g.switch_side(c)

@hook("ongoing", "pymarrow")
def _(g, c, acc):
    if len(g.revealed(c.loc, c.owner)) == 4:
        acc.card(c, 3)

@hook("on_reveal", "loki")
def _(g, c):
    p, new = c.owner, []
    for x in g.roster[1 - p]:
        y = g.new_card(x.d.key, p)
        y.created, y.cost_mod = True, -1
        new.append(y)
    g.rng.shuffle(new)
    g.deck[p] = new
    g.dirty = True

@hook("on_reveal", "mirage")
def _(g, c):
    for x in _pick(g, _people(g.hand[1 - c.owner]), g.cost):
        y = g.copy_card(x, c.owner)
        if g.to_hand(y):
            g.gain(y, 2)

@hook("on_reveal", "pixie")
def _(g, c):
    cards = [x for x in g.deck[c.owner] if not x.created]
    costs = [x.base for x in cards]
    g.rng.shuffle(costs)
    for x, v in zip(cards, costs):
        x.base = v
    g.dirty = True

@hook("on_reveal", "sersi")
def _(g, c):
    for a in g.others_here(c):
        pool = [k for k in _pool(a.base + 1) if "skill" not in CARDS[k].rules]
        if pool:
            g.transform(a, g.rng.choice(pool))

@hook("on_reveal", "valentina")
def _(g, c):
    x = g.new_card(g.rng.choice(_pool(6)), c.owner)
    x.created, x.cost_mod = True, -2
    if g.to_hand(x):
        g.buff(x, -2)

@hook("ongoing", "victoriahand")
def _(g, c, acc):
    for a in g.allies(c.owner):
        if a.gift:
            acc.card(a, 2)

@hook("ongoing_late", "ajax")
def _(g, c, acc):
    acc.card(c, sum(x.cut + acc.neg.get(x.uid, 0) > 0 for x in g.in_play()))

@hook("on_reveal", "antivenom")
def _(g, c):
    if g.deck[c.owner]:
        x = g.deck[c.owner][-1]
        x.cost_mod = -x.base
        g.set_power(x, 0, True)

@hook("on_reveal", "cannonball")
def _(g, c):
    l, o = c.loc, 1 - c.owner
    for x in _pick(g, g.revealed(l, o), g.power, True):
        if not g.move_random(x) and g.destroy([x]):
            g.spawn("rock", o, l)

@hook("ongoing", "manthing")
def _(g, c, acc):
    for p in (0, 1):
        for x in g.revealed(c.loc, p):
            if x.base <= 3:
                acc.card(x, -2)

@hook("ongoing", "usagent")
def _(g, c, acc):
    for p in (0, 1):
        for x in g.revealed(c.loc, p):
            if x.base >= 4:
                acc.card(x, -3)

@hook("on_move", "nocturne")
def _(g, c, src):
    g.random_location(c.loc)

@hook("on_move", "spiderman2099")
def _(g, c, src):
    pool = g.revealed(c.loc, 1 - c.owner)
    if pool:
        g.buff(g.rng.choice(pool), -3)

@hook("on_reveal", "snowguard")
def _(g, c):
    g.create_in_hand("snowhawk", c.owner)
    g.create_in_hand("snowbear", c.owner)

@hook("on_reveal", "snowhawk")
def _(g, c):
    g.flags["mute"] = g.turn + 1
    g.dirty = True

@hook("on_reveal", "snowbear")
def _(g, c):
    l = c.loc
    if g.live(l) and g.locs[l].on_open:     # seulement l'effet d'arrivée du lieu
        g.locs[l].on_open(g, l)

@hook("on_reveal", "whitewidow")
def _(g, c):
    g.spawn("widowskiss", 1 - c.owner, c.loc)

@hook("on_any_move", "hercules")
def _(g, c, x):
    if x.owner == c.owner and x.loc == c.loc and c.mark != g.turn:
        c.mark = g.turn
        g.move_random(x)

@hook("on_reveal", "merlinavalon")
def _(g, c):
    g.create_in_hand("granddesign", c.owner)

@hook("cost_fn", "granddesign")
def _(g, c):
    return -g.made_n[c.owner]

@hook("on_reveal", "granddesign")
def _(g, c):
    for l in range(3):
        pool = _people(g.revealed(l, c.owner))
        if l != c.loc and pool:
            g.buff(g.rng.choice(pool), 5)

@hook("on_reveal", "reedbeast")
def _(g, c):
    if c in g.board[c.loc][c.owner][:2]:
        x = g.new_card(g.rng.choice([k for k in POOL if "skill" not in CARDS[k].rules]), c.owner)
        x.created = True
        if g.to_hand(x):
            g.gain(x, 3)

@hook("ongoing", "reedbeast")
def _(g, c, acc):
    if c not in g.board[c.loc][c.owner][:2]:
        acc.card(c, sum(a.created for a in g.allies(c.owner)))

@hook("start_turn", "profxdoomsday")
def _(g, c):
    v = g.power(c)
    for x in _people(g.hand[c.owner]):
        if x.perm < v:
            g.gain(x, 1)

@hook("on_reveal", "vampchavez")
def _(g, c):
    n = sum(g.margin(l, c.owner) > 0 for l in range(3))
    if n:
        g.steal(c, _people(g.deck[1 - c.owner])[-1:], n)

@hook("on_destroy", "zombienova")
@hook("on_reveal", "zombienova")
def _(g, c):
    g.horde(c.owner, 3, c.loc)

@hook("on_reveal", "zombievenom")
def _(g, c):
    g.destroy(g.others_here(c)[:1])

@hook("ongoing", "iwnamor")
def _(g, c, acc):
    if c not in g.board[c.loc][c.owner][:2]:
        for l in range(3):
            best = [max((x.base for x in g.revealed(l, p)), default=-1) for p in (c.owner, 1 - c.owner)]
            if best[0] >= max(0, best[1]):          # égalité comprise
                acc.card(c, 2)

@hook("on_reveal", "kluh")
def _(g, c):
    for p in (c.owner, 1 - c.owner):
        for _ in {x.base for x in g.allies(p)}:
            if g.hand[p]:
                g.rng.choice(g.hand[p]).cost_mod -= 1
        g.dirty = True


# ---------- v15 : Dormammu, Agamotto, renforts de la main, objectifs
def _become(g, c, x):
    """c devient une copie de x, avec sa puissance et son coût, sans faire sa Révélation."""
    for a in ("d", "t", "perm", "base", "cost_mod", "silenced", "cut", "root", "times", "spell", "past", "trio"):
        setattr(c, a, getattr(x, a))
    g.dirty = True

def _own(g, p, key):
    return next((x for x in g.roster[p] if x.d.key == key and x.owner == p), None)

@hook("on_reveal", "tombstone")
def _(g, c):
    g.destroy([x for l in range(3) if l != c.loc for x in _pick(g, g.revealed(l, c.owner), g.power)])

@hook("on_destroy", "uncleben")
def _(g, c):
    y = g.spawn("spiderman", c.owner, c.loc)
    if y is not None:
        g.trigger_reveal(y)                                          # Spider-Man arrive, et son effet se déclenche

@hook("on_reveal", "ritual1")
def _(g, c):
    p, d = c.owner, _own(g, c.owner, "dormammu")
    for x in _pick(g, _people(g.grave[p]), lambda x: x.perm, True):
        if d is not None and d is not x:
            g.grave[p].remove(x)
            g.buff(d, x.perm)
            g.merged(d, x)
            g.create_in_hand("ritual2", p)

@hook("on_reveal", "ritual2")
def _(g, c):
    d = _own(g, c.owner, "dormammu")
    if d is not None:
        g.steal(d, [x for p in (0, 1) for x in g.revealed(c.loc, p) if x is not c and x is not d], 1)
        g.create_in_hand("ritual3", c.owner)

@hook("on_reveal", "ritual3")
def _(g, c):
    p, l, d = c.owner, c.loc, _own(g, c.owner, "dormammu")
    pool = _people(g.others_here(c))
    if d is not None and len(pool) >= 2 and (d in g.hand[p] or d in g.deck[p]):
        g.destroy(g.rng.sample(pool, 2))
        if g.can_add(l, p):
            (g.hand[p] if d in g.hand[p] else g.deck[p]).remove(d)
            g.place(d, l)

@hook("on_reveal", "morganlefay")
def _(g, c):
    p = c.owner
    for x in _people(g.discarded[p]) + _people(g.grave[p]):
        if len(g.hand[p]) < 7:
            if x in g.grave[p]:
                g.grave[p].remove(x)
            g.to_hand(x)
            g.gain(x, 3)

@hook("on_reveal", "deathff")
def _(g, c):
    p = c.owner
    for x in _people(g.grave[p]):
        if g.place_random(x):
            g.grave[p].remove(x)

@hook("objective", "archangel")
def _(g, c):
    p = c.owner
    if g.own_lost[p] < 4:
        return False
    pile = _people(g.grave[p])
    if pile and g.can_add(c.loc, p):
        x = g.rng.choice(pile)
        g.grave[p].remove(x)
        g.place(x, c.loc)
        g.buff(x, 5)
    return True

@hook("objective", "juggernauthow")
def _(g, c):
    if len({g.power(a) for a in g.allies(c.owner) if a is not c}) < 6:
        return False
    g.buff(c, 6)
    return True

@hook("objective", "wolverinehow")
def _(g, c):
    if g.power(c) < 6:
        return False
    for l in range(3):
        pool = _people(g.revealed(l, c.owner))
        if pool:
            g.buff(g.rng.choice(pool), 4)
    return True

@hook("objective", "stormhof")
def _(g, c):
    if g.idle[c.owner] < 2:
        return False
    for x in g.others_here(c) + _people(g.hand[c.owner]):
        g.buff(x, 2)
    return True

@hook("objective", "stryfe")
def _(g, c):
    if g.reveals[c.owner] < 3:
        return False
    for x in _pick(g, [x for x in _people(g.hand[c.owner]) if x.t.on_reveal and not x.silenced], lambda x: x.base, True):
        g.run_text(c, x)
    return True

@hook("on_reveal", "stick")
def _(g, c):
    g.next_fx[c.owner].append(("stick", g.power(c)))

@hook("ongoing_late", "captaincarter")
def _(g, c, acc):
    v = acc.power(c)
    for x in g.board[c.loc][c.owner][2:]:
        if x.revealed and x is not c:
            acc.card(x, v)

@hook("before_reveal", "dolphin")
def _(g, c, x):
    if x.loc == c.loc:
        g.buff(x, 1)

@hook("ongoing_late", "jackflag")
def _(g, c, acc):
    for x in g.revealed(c.loc, c.owner):
        if acc.power(x) > x.d.power:
            acc.card(x, 2)

@hook("ongoing_late", "diamondback")
def _(g, c, acc):
    for x in g.revealed(c.loc, 1 - c.owner):
        if x.cut + acc.neg.get(x.uid, 0) > 0:
            acc.card(x, -2)

@hook("on_discard", "helicarrier")
def _(g, c):
    while len(g.hand[c.owner]) < 7:
        x = g.new_card(g.rng.choice(POOL), c.owner)
        x.created, x.cost_mod = True, -1
        g.to_hand(x)

@hook("on_reveal", "bastion")
def _(g, c):
    for a in g.others_here(c):
        x = g.copy_card(a, c.owner)
        x.cost_mod = 2 - x.base
        g.set_power(x, 3)
        g.to_hand(x)

@hook("on_reveal", "motheraskani")
def _(g, c):
    if g.hand[c.owner]:
        x = g.copy_card(g.hand[c.owner][0], c.owner)
        x.cost_mod -= 1
        if g.to_hand(x):
            g.gain(x, 2)

@hook("on_reveal", "majorvictory")
def _(g, c):
    for k in g.rng.sample(["starlord", "gamora", "drax", "groot", "rocket", "mantis"], 2):
        g.create_in_hand(k, c.owner)

@hook("on_reveal", "shoulao")
def _(g, c):
    p, x = c.owner, g.last_played[c.owner]
    n = g.multi[p] + (len(g.played_cards(p)) >= 2)
    if n and x is not None and x is not c and g.on_board(x) and x.owner == p:
        g.buff(x, 2 * n)

@hook("on_reveal", "firstghostrider")
def _(g, c):
    for x in _pick(g, _people(g.hand[c.owner]), lambda x: x.perm):
        g.discard(c.owner, [x])
        g.buff(c, -x.perm)

@hook("ongoing", "doomwitch")
def _(g, c, acc):
    for l in range(3):
        if l != c.loc:
            acc.side[l][1 - c.owner] -= 4

@hook("end_turn", "tarantula")
def _(g, c):
    top = [max((g.power(x) for x in g.allies(p)), default=-CAP) for p in (c.owner, 1 - c.owner)]
    if top[0] >= top[1]:
        g.buff(c, 1)
        _afflict(g, _people(g.hand[c.owner]), 2, 1)

@hook("on_activate", "lasher")
def _(g, c):
    foes = g.revealed(c.loc, 1 - c.owner)
    if foes and g.power(c) > 0:
        g.buff(g.rng.choice(foes), -g.power(c))

@hook("after_play", "xorn")
def _(g, c, x, p, l):
    if l == c.loc and g.on_board(x) and x.loc == l and x.base in (3, 4):
        g.move_random(x)

@hook("on_reveal", "moleman")
def _(g, c):
    if g.deck[c.owner]:
        v = g.deck[c.owner].pop().cost              # bannie
        for _ in range(2):
            x = g.new_card("rock", c.owner)
            x.created = True
            g.set_power(x, v, True)
            g.to_hand(x)

@hook("start_turn", "vivvision")
def _(g, c):
    if g.margin(c.loc, c.owner) > 0:
        for x in _people(g.hand[c.owner]):
            g.gain(x, 1)
    else:
        g.move_random(c)

@hook("on_reveal", "sandstorm")
def _(g, c):
    n = sum(x.revealed and not x.skill for l in range(3) for x in g.board[l][c.owner][:2])
    for _ in range(2):
        x = g.new_card("rock", c.owner)
        x.created = True
        if g.to_hand(x) and n:
            g.gain(x, n)

@hook("on_reveal", "toxiedoxie")
def _(g, c):
    pool = _people(g.hand[c.owner])
    for x in g.rng.sample(pool, min(2, len(pool))):
        g.gain(x, 2)
        x.ban = g.turn + 1

@hook("on_activate", "jenniferkale")
def _(g, c):
    g.next_energy[c.owner] += 1

@hook("on_destroy", "airwalker")
def _(g, c):
    p = c.owner
    pool = [x for x in _people(g.hand[p] + g.deck[p]) if x.base == 4]
    if pool and g.can_add(c.loc, p):
        x = g.rng.choice(pool)
        (g.hand[p] if x in g.hand[p] else g.deck[p]).remove(x)
        g.place(x, c.loc)                           # posée, pas jouée (étiquette pose_depuis_main)
        g.trigger_reveal(x)

@hook("end_turn", "ross")
def _(g, c):
    d = g.deck[c.owner]
    i = next((i for i in reversed(range(len(d))) if d[i].perm >= 10), None)
    if g.energy[1 - c.owner] > 0 and i is not None:
        g.draw_at(c.owner, i)                       # pioche : g.draw(

@hook("end_turn", "eson")
def _(g, c):
    pool = [x for x in _people(g.hand[c.owner]) if x.created]
    if pool and g.can_add(c.loc, c.owner):
        x = g.rng.choice(pool)
        g.hand[c.owner].remove(x)
        g.place(x, c.loc)

@hook("on_reveal", "temporal")
def _(g, c):
    p, a = c.owner, _own(g, c.owner, "agamotto")
    if a is not None:
        g.buff(a, 3)
        if a in g.deck[p] and len(g.hand[p]) < 7:
            g.deck[p].remove(a)
            g.to_hand(a)

@hook("on_reveal", "winds")
def _(g, c):
    foes = g.revealed(c.loc, 1 - c.owner)
    if foes:
        x = g.rng.choice(foes)
        g.buff(x, -5)
        if c.loc < 2:
            g.move(x, c.loc + 1)

@hook("on_reveal", "bolts")
def _(g, c):
    g.next_energy[c.owner] += 4

@hook("on_reveal", "images")
def _(g, c):
    pool = _people(g.others_here(c))
    for x in _pick(g, pool, g.power, True):
        for a in pool:
            if a is not x:
                _become(g, a, x)


# ---------- v16 : toutes les cartes qui manquaient
def _some_text(g, c, x):
    c.t = x.t
    c.spell = c.past = 0
    c.trio = ()
    g.dirty = True

def _herbie(g, c):
    if c.used:
        return
    now = int(c.t.key[6:] or 0)
    left = [i for i in range(1, 5) if not c.past >> i & 1]
    if not left:
        c.past = 1 << now
        left = [i for i in range(1, 5) if i != now]
    i = g.rng.choice(left)
    c.past |= 1 << i
    c.t = CARDS[f"herbie{i}"]
    g.dirty = True

for _k in ("herbie", "herbie1", "herbie2", "herbie3", "herbie4"):
    hook("start_turn", _k)(_herbie)

@hook("on_activate", "herbie1")
def _(g, c):
    g.next_energy[c.owner] += 2

@hook("on_activate", "herbie2")
def _(g, c):
    for l in range(3):
        if l != c.loc:
            _afflict(g, _people(g.revealed(l, c.owner)), 2, 1)

@hook("on_activate", "herbie3")
def _(g, c):
    g.spawn("rock", c.owner, c.loc, 4)

@hook("on_activate", "herbie4")
def _(g, c):
    g.double(c)

@hook("on_reveal", "ramatut")
def _(g, c):
    for k in g.rng.sample(REVEALS, 3):
        g.borrow(c, CARDS[k])

@hook("on_activate", "magus")
def _(g, c):
    pool = [x for x in _people(g.deck[c.owner]) if x.is_ongoing and x.cost == g.energy[c.owner]]
    if pool:
        x = g.rng.choice(pool)
        _some_text(g, c, x)                         # c.t = x.t
        g.draw_trio(c)


@hook("on_reveal", "doomguard")
def _(g, c):
    g.create_in_hand("doctordoom", c.owner)

@hook("on_activate", "fanfei")
def _(g, c):
    for x in g.others_here(c):
        g.buff(x, 1)
        if c.loc < 2 and x.loc == c.loc:
            g.move(x, c.loc + 1)

@hook("on_reveal", "agentvenom")
def _(g, c):
    for x in _people(g.deck[c.owner]):
        g.set_power(x, 3)

@hook("on_reveal", "astral")
def _(g, c):
    pool = [x for x in g.hand[c.owner] if x.t.on_reveal and not x.silenced and x.t.key != "astral"]
    if pool:
        g.run_text(c, g.rng.choice(pool))

@hook("end_turn", "auntmay")
def _(g, c):
    pool = [x for x in _people(g.hand[c.owner]) if g.mobile(x)]
    if g.glided[c.owner] == g.turn and pool:
        x = g.rng.choice(pool)
        x.cost_mod -= 1
        g.gain(x, 2)

@hook("on_reveal", "aurora")
def _(g, c):
    for kind in (lambda t: t.on_reveal, lambda t: t.is_ongoing, lambda t: t.on_activate, lambda t: t.is_end_turn):
        for l in range(3):
            pool = [x for x in g.revealed(l, c.owner) if x is not c and not x.silenced and kind(x.t)]
            if pool:
                g.buff(g.rng.choice(pool), 2)

@hook("on_activate", "awesomeandy")
def _(g, c):
    for l in range(3):
        pool = g.revealed(l, c.owner)
        if l != c.loc and pool:
            g.buff(g.rng.choice(pool), 2)

@hook("on_activate", "blackswan")
def _(g, c):
    g.swan[c.owner] = g.turn + 1

@hook("on_activate", "boomerang")
def _(g, c):
    g.bounce(c)

@hook("on_reveal", "chameleon")
def _(g, c):
    now = g.played_cards(c.owner)
    pool = [x for x in g.others_here(c) if x in now and not x.silenced and x.t.key != "chameleon"]
    if pool:
        g.run_text(c, g.rng.choice(pool))

@hook("on_activate", "cobra")
def _(g, c):
    pool = [x for x in g.revealed(c.loc, 1 - c.owner) if x.created]
    if pool:
        g.destroy([g.rng.choice(pool)])

@hook("ongoing", "colonelamerica")
def _(g, c, acc):
    for a in g.others_here(c):
        acc.card(a, g.disc_turns[c.owner])

@hook("on_activate", "danger")
def _(g, c):
    pool = [x for x in g.revealed(c.loc, 1 - c.owner) if g.power(x) < g.power(c)]
    if pool:
        g.destroy([g.rng.choice(pool)])

@hook("on_reveal", "docock")
def _(g, c):
    o = 1 - c.owner
    if g.can_add(c.loc, o):
        for x in _pick(g, _people(g.hand[o]), lambda x: x.perm):
            g.hand[o].remove(x)
            g.place(x, c.loc)
            g.trigger_reveal(x)

@hook("on_reveal", "docockff")
def _(g, c):
    p = c.owner
    if g.hand[p]:
        x = g.hand[p].pop(0)
        g.deck[p].append(x)
        x.shown = False
        g.gain(x, 3)
        y = g.new_card(g.rng.choice([k for k in POOL if "skill" not in CARDS[k].rules]), p)
        y.created = True
        g.to_hand(y)
        g.gain(y, 3)

@hook("end_turn", "draxavatar")
def _(g, c):
    foes = [x for x in g.played_cards(1 - c.owner) if x.revealed and g.on_board(x) and x.owner != c.owner and g.power(x) > g.power(c)]
    if foes:
        g.buff(c, 3)
        x = _pick(g, foes, g.power, True)[0]
        if x.loc != c.loc and g.margin(x.loc, c.owner) + g.power(c) > 0:
            g.move(c, x.loc)

@hook("on_reveal", "elixir")
def _(g, c):
    p = c.owner
    pool = [x for x in _people(g.grave[p]) if x.died == g.turn - 1]
    if pool and g.can_add(c.loc, p):
        x = g.rng.choice(pool)
        g.grave[p].remove(x)
        g.place(x, c.loc)
        g.trigger_reveal(x)

@hook("start_turn", "entropichavok")
def _(g, c):
    if g.bonus(1 - c.owner) > 0:
        g.energy[1 - c.owner] -= 1
        g.energy[c.owner] += 1

@hook("start_turn", "quicksand")
def _(g, c):
    v = g.bonus(1 - c.owner)
    if v > 0 and not c.used:
        g.energy[1 - c.owner] -= v
        c.used = True

@hook("start_turn", "jimhammond")
def _(g, c):
    v = g.bonus(c.owner)
    if v > 0:
        g.buff(c, v)

@hook("on_reveal", "esme")
def _(g, c):
    pool = _people(g.deck[c.owner])
    if pool:
        x = g.copy_card(g.rng.choice(pool), c.owner)
        x.cost_mod = 3 - x.base
        g.set_power(x, 4)
        g.to_hand(x)

@hook("after_play", "ezekiel")
def _(g, c, x, p, l):
    if p == c.owner and l == c.loc and g.on_board(x) and g.power(x) > g.power(c):
        g.buff(c, 2)
        g.move_random(c)

@hook("on_activate", "fenris")
def _(g, c):
    p, o = c.owner, 1 - c.owner
    if g.can_add(c.loc, p):
        for x in _pick(g, _people(g.discarded[o] + g.grave[o]), lambda x: x.perm, True):
            (g.discarded[o] if x in g.discarded[o] else g.grave[o]).remove(x)
            x.owner = p
            g.place(x, c.loc)
            g.trigger_reveal(x)

@hook("on_reveal", "firelord")
def _(g, c):
    p = c.owner
    pool = [x for x in _people(g.discarded[p] + g.grave[p]) if x.base == 3]
    if pool and g.can_add(c.loc, p):
        x = g.rng.choice(pool)
        (g.discarded[p] if x in g.discarded[p] else g.grave[p]).remove(x)
        g.place(x, c.loc)
        g.trigger_reveal(x)

@hook("on_reveal", "ghost")
def _(g, c):
    for p in (0, 1):
        for x in g.revealed(c.loc, p):
            if x.t.is_end_turn:
                x.silenced = True
    g.dirty = True

@hook("ongoing", "goliath")
def _(g, c, acc):
    acc.card(c, sum(a is not c and a.is_ongoing for a in g.allies(c.owner)))

@hook("on_destroy", "headpool")
def _(g, c):
    g.to_hand(c)
    for x in _people(g.hand[c.owner]):
        g.gain(x, 1)

@hook("on_reveal", "hellion")
def _(g, c):
    g.pull[c.owner] = (g.turn + 1, c.loc)

@hook("on_reveal", "hydroman")
def _(g, c):
    for d in g.deck:
        if d:
            d[-1].cost_mod = 1 - d[-1].base

@hook("on_reveal", "infinityultron")
def _(g, c):
    for k in g.rng.sample(["umind", "upower", "ureality", "usoul", "uspace", "utime"], 2):
        g.create_in_hand(k, c.owner)

def _iu(g, p):
    return next((a for a in g.allies(p) if a.d.key == "infinityultron"), None)

@hook("on_reveal", "upower")
def _(g, c):
    u = _iu(g, c.owner)
    if u is not None:
        g.double(u)

@hook("on_reveal", "ureality")
def _(g, c):
    u = _iu(g, c.owner)
    if u is not None:
        g.spawn("drone", c.owner, c.loc, g.power(u))

@hook("on_reveal", "usoul")
def _(g, c):
    for l in range(3):
        r = g.revealed(l, c.owner)
        if len(r) >= 4:
            g.buff(g.rng.choice(r), 3)

@hook("on_reveal", "uspace")
def _(g, c):
    u = _iu(g, c.owner)
    for x in _pick(g, g.revealed(c.loc, 1 - c.owner), g.power):
        if u is not None:
            g.move(x, u.loc)

@hook("on_reveal", "utime")
def _(g, c):
    pool = _people(g.hand[c.owner])
    if pool and g.can_add(c.loc, c.owner):
        x = g.rng.choice(pool)
        g.hand[c.owner].remove(x)
        g.place(x, c.loc)
        g.trigger_reveal(x)

@hook("on_activate", "kidomega")
def _(g, c):
    g.next_fx[c.owner].append(("kidomega", c.uid))

@hook("on_reveal", "kraglin")
def _(g, c):
    if g.deck[c.owner]:
        if g.deck[c.owner].pop().cost >= 4:         # bannie
            g.next_energy[c.owner] += 2
        else:
            g.buff(c, 4)
        g.dirty = True

@hook("end_turn", "lockheed")
def _(g, c):
    if any(x.base == 1 for x in g.played_cards(c.owner)):
        _afflict(g, g.revealed(c.loc, 1 - c.owner), 1, -2)

@hook("start_turn", "madthinker")
def _(g, c):
    if len(g.hand[c.owner]) >= 7:
        g.buff(c, 2)

@hook("end_turn", "maryjane")
def _(g, c):
    for x in g.allies(c.owner):
        if x is not c and x.went == g.turn:
            g.buff(x, 1)

@hook("on_destroy", "moirax")
def _(g, c):
    for x in g.opening[c.owner]:
        g.to_hand(g.fresh_copy(x, c.owner))

@hook("end_turn", "moondragon")
def _(g, c):
    if len(g.played_cards(c.owner)) == 1 and g.energy[c.owner] == 0:
        g.buff(c, 2)

@hook("ongoing", "muse")
def _(g, c, acc):
    acc.card(c, 3 * bin(g.lost_at[c.owner]).count("1"))

@hook("on_reveal", "nightmare")
def _(g, c):
    for x in _people(g.hand[c.owner]):
        pool = [k for k in TEXTS if CARDS[k].cost == x.base]
        if pool:
            x.t = CARDS[g.rng.choice(pool)]
            x.spell = x.past = 0
            x.trio = ()
            g.next_spell(x, True)
    g.dirty = True

@hook("after_play", "novafrankie")
def _(g, c, x, p, l):
    if p == c.owner and x.base == 6 and not c.used:
        c.used = True
        g.double(c)

@hook("objective", "punisherwm")
def _(g, c):
    if not c.n or g.margin(c.n - 1, c.owner) <= 0:
        return False
    g.max_energy[c.owner] += 1
    return True

@hook("on_reveal", "redhulkff")
def _(g, c):
    n = len(g.revealed(c.loc, 1 - c.owner))
    if n:
        g.buff(c, n if c.quick == g.turn else -n)

@hook("on_move", "redwing")
def _(g, c, src):
    pool = _people(g.hand[c.owner])
    if not c.used and pool and g.can_add(src, c.owner):
        c.used = True
        x = g.rng.choice(pool)
        g.hand[c.owner].remove(x)
        g.place(x, src)
        g.trigger_reveal(x)

@hook("after_play", "rocketgroot")
def _(g, c, x, p, l):
    if p != c.owner and l == c.loc and g.on_board(x) and x.owner != c.owner:
        g.steal(c, [x], 1)

@hook("on_reveal", "shangchirings")
def _(g, c):
    p = c.owner
    for x in g.hand[p] + g.deck[p] + g.allies(p):
        if x.d.key == "tenrings":
            x.t = CARDS["tenringsfree"]
    g.dirty = True

@hook("on_reveal", "tenrings")
def _(g, c):
    pool = g.others_here(c)
    if pool:
        g.buff(g.rng.choice(pool), 1)

@hook("end_turn", "tenringsfree")
def _(g, c):
    for x in g.others_here(c):
        g.buff(x, 1)

@hook("on_reveal", "spidersense")
def _(g, c):
    for x in g.others_here(c):
        g.buff(x, 3)

@hook("cost_fn", "spidersense")
def _(g, c):
    return -g.glides[c.owner]

@hook("on_reveal", "spidernoir")
def _(g, c):
    p = c.owner
    for x in _people(g.deck[p])[-1:]:
        g.set_power(x, 8)
        if sum(a.base for a in g.allies(p) if a is not c) == 8 and g.can_add(c.loc, p):
            g.deck[p].remove(x)
            g.place(x, c.loc)
            g.trigger_reveal(x)

@hook("on_move", "spiderpunk")
def _(g, c, src):
    g.steal(c, _pick(g, g.revealed(c.loc, 1 - c.owner), g.power, True), 2)

@hook("on_reveal", "starlordsun")
def _(g, c):
    g.next_energy[c.owner] += max(0, g.turn - 1 - g.full_turns[c.owner])

@hook("ongoing", "starbrand")
def _(g, c, acc):
    for l in range(3):
        if l != c.loc:
            acc.side[l][1 - c.owner] += 3

@hook("on_reveal", "starhawk")
def _(g, c):
    for x in g.revealed(0 if g.turn % 2 else 2, c.owner):
        if x is not c:
            g.buff(x, 1)

@hook("on_reveal", "superadaptoid")
def _(g, c):
    pool = [x for x in g.revealed(c.loc, 1 - c.owner) if x.t.on_activate and not x.silenced]
    if pool:
        x = g.rng.choice(pool)
        c.t, x.silenced = x.t, True
        g.dirty = True

@hook("on_reveal", "ancientone")
def _(g, c):
    g.create_in_hand("taomandala", c.owner)

@hook("on_reveal", "taomandala")
def _(g, c):
    here = _people(g.others_here(c))
    pool = [x for x in here if x.is_ongoing]
    if pool:
        x = g.rng.choice(pool)
        for a in here:
            if a is not x:
                _some_text(g, a, x)
                g.draw_trio(a)

@hook("on_reveal", "fallenone")
def _(g, c):
    g.max_energy[c.owner] = g.power(c) - g.turn

@hook("on_reveal", "inversion")
def _(g, c):
    pool = [x for p in (0, 1) for x in _people(g.revealed(c.loc, p))]
    pw = [g.power(x) for x in pool]
    for x, v in zip(pool, pw):
        if v == min(pw):
            g.set_power(x, -x.perm)

@hook("after_play", "topaz")
def _(g, c, x, p, l):
    if p == c.owner and l == c.loc and l != 1 and g.on_board(x) and x.loc == l:
        g.move(x, 1)

@hook("on_reveal", "triton")
def _(g, c):
    for p in (0, 1):
        x = g.prev_last[p]
        if x is not None and x.revealed and g.on_board(x):
            g.buff(x, 3)

@hook("on_destroy", "wadewilson")
def _(g, c):
    p = c.owner
    pool = [x for x in _people(g.hand[p] + g.deck[p]) if x.base == 1]
    if pool and g.can_add(c.loc, p):
        x = g.rng.choice(pool)
        (g.hand[p] if x in g.hand[p] else g.deck[p]).remove(x)
        g.place(x, c.loc)
        g.buff(x, 2)
        g.trigger_reveal(x)

@hook("on_activate", "warlock")
def _(g, c):
    for _ in range(g.energy[c.owner]):
        if g.hand[c.owner]:
            g.rng.choice(g.hand[c.owner]).cost_mod -= 1
    g.dirty = True

@hook("on_discard", "weaponh")
def _(g, c):
    c.cost_mod -= 2
    g.to_hand(c)

@hook("on_reveal", "websling")
def _(g, c):
    g.sling[c.owner] = (g.turn + 1, c.loc)

@hook("on_discard", "zombieblackcat")
def _(g, c):
    p = c.owner
    pool = [x for x in g.hand[p] if x.t.on_discard and not x.silenced]
    if pool:
        g.discard(p, [g.rng.choice(pool)])
    ls = [l for l in range(3) if g.can_add(l, p)]
    if ls:
        low = min(len(g.board[l][p]) for l in ls)
        g.place(c, g.rng.choice([l for l in ls if len(g.board[l][p]) == low]))

@hook("end_turn", "zombiepowerman")
def _(g, c):
    if g.margin(c.loc, c.owner) > 0:
        g.discard(c.owner, g.hand[c.owner][:1])

@hook("on_reveal", "zombiesentry")
def _(g, c):
    n = sum(x is not c for x in g.revealed(2, c.owner))
    if n:
        g.horde(c.owner, n, c.loc)


POOL = [k for k, d in CARDS.items() if not d.token]
SIXES = [k for k in POOL if CARDS[k].cost == 6 and k not in ("hulkling", "sinistersix")]          # textes possibles d'Emperor Hulkling
# Textes possibles de Red Onslaught : les Continu de toutes les cartes jouables, sauf ceux qui en copient d'autres
ONGOINGS = [k for k in POOL if CARDS[k].is_ongoing and k not in ("redonslaught", "moonstone", "superskrull", "jonah")
            and (CARDS[k].ongoing or CARDS[k].ongoing_late or CARDS[k].cost_aura or CARDS[k].rules - {"skill"} or k == "ironman")]

# Textes qu'une autre carte peut porter (Nightmare, Kang) : ni sorts, ni capacités de début de partie. KANGS : à 3 ou plus.
TEXTS = [k for k in POOL if CARDS[k].has_ability and "skill" not in CARDS[k].rules and not CARDS[k].text.startswith("Début de partie")]
KANGS = [k for k in TEXTS if CARDS[k].cost >= 3]
# Révélations possibles de Rama-Tut
REVEALS = [k for k in TEXTS if CARDS[k].on_reveal and k != "ramatut"]
