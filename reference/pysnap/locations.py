"""Lieux. Tous les hooks sont optionnels (l = position 0-2) :
on_open(g, l)            à la révélation          start_turn(g, l)   début de tour, avant la pioche
after_play(g, l, c)      carte jouée ici          end_turn(g, l)     fin de tour, AVANT les cartes
on_arrival(g, l, c)      carte déplacée ici       can_play(g, l, c) -> bool
ongoing(g, l, acc)       effet continu            ongoing_late(g, l, acc)   après tous les autres
cost_mod(g, c) -> int    change le coût de toutes les cartes
ongoing_mult             multiplicateur des Continu ici (0 = désactivés)
rules                    mêmes règles passives que les cartes, pour les deux camps
"""

LOC_HOOKS = ("on_open", "start_turn", "after_play", "end_turn", "on_arrival", "can_play", "ongoing",
             "ongoing_late", "cost_mod")


class Location:
    def __init__(self, key, name, text, ongoing_mult=1, rules=(), draftable=True, **hooks):
        self.key, self.name, self.text = key, name, text
        self.ongoing_mult, self.rules, self.draftable = ongoing_mult, frozenset(rules), draftable
        self.idx = 0
        assert set(hooks) <= set(LOC_HOOKS), hooks
        for h in LOC_HOOKS:
            setattr(self, h, hooks.get(h))


# ---------- petites fabriques ----------
def _both(fn):
    def f(g, l, *a):
        for p in (0, 1):
            fn(g, l, p)
    return f

def _flat(v, cond=lambda g, l, c: True):
    def f(g, l, acc):
        for p in (0, 1):
            for c in g.revealed(l, p):
                if cond(g, l, c):
                    acc.card(c, v)
    return f

def _draw(n):
    return _both(lambda g, l, p: [g.draw(p) for _ in range(n)])

def _at(turn, fn):
    """fn(g, l) seulement à la fin du tour donné."""
    def f(g, l):
        if g.turn == turn:
            fn(g, l)
    f.force = fn                            # Snowguard Bear : l'effet, quel que soit le tour
    return f

def _here(g, l):
    return [c for p in (0, 1) for c in g.revealed(l, p)]

def _buff_all(v):
    def f(g, l):
        for c in _here(g, l):
            g.buff(c, v)
    return f

def _spawn(key, n=1):
    return _both(lambda g, l, p: [g.spawn(key, p, l) for _ in range(n)])

def _energy(n):
    def f(g, l):
        g.energy[0] += n
        g.energy[1] += n
    return f

def _cost_in(lo, hi):
    return lambda g, l, c: lo <= g.cost(c) <= hi


# ---------- effets ----------
def _park(g, l):
    for p in (0, 1):
        for x in range(3):
            g.spawn("squirrel", p, x)

def _altar(g, l, c):
    if g.destroy([c]):
        g.next_energy[c.owner] += 2

def _danger(g, l, c):
    if g.rng.random() < 0.25:
        g.destroy([c])

def _solo(g, l, acc):
    for p in (0, 1):
        r = g.revealed(l, p)
        if len(r) == 1:
            acc.card(r[0], 5)

def _strongest(g, l, acc):
    r = _here(g, l)
    if r:
        top = max(acc.power(c) for c in r)
        for c in [c for c in r if acc.power(c) == top]:
            acc.card(c, 3)

def _mojo(g, l, acc):
    d = len(g.revealed(l, 0)) - len(g.revealed(l, 1))
    if d:
        acc.side[l][d < 0] += 100

def _baxter(g, l, acc):
    d = acc.total(l, 0) - acc.total(l, 1)
    if d:
        for x in range(3):
            if x != l:
                acc.side[x][d < 0] += 4

def _warrior(g, l):
    r = _here(g, l)
    if r:
        low = min(g.power(c) for c in r)
        if low == max(g.power(c) for c in r):       # toutes à égalité : personne ne perd
            return
        g.destroy([c for c in r if g.power(c) == low])

def _rickety(g, l):
    r = _here(g, l)
    if len(r) > 1:
        g.destroy(r)

def _hala(g, l):
    m = g.margin(l, 0)
    if m:
        g.destroy(g.revealed(l, 1 if m > 0 else 0))

def _asgard(g, l):
    m = g.margin(l, 0)
    if m:
        for _ in range(2):
            g.draw(0 if m > 0 else 1)

def _oscorp(g, l):
    a, b = g.board[l]
    g.board[l] = [b, a]
    for c in a + b:
        c.owner = 1 - c.owner
    g.dirty = True

def _bifrost(g, l):
    for x in (1, 0):
        for c in _here(g, x):
            g.move(c, x + 1)

def _sokovia(g, l, p):
    if g.hand[p]:
        g.discard(p, [g.rng.choice(g.hand[p])])

def _kitchen(g, l, p):
    pool = [c for c in g.deck[p] if c.base == 1]
    if pool and g.can_draw(p):
        c = g.rng.choice(pool)
        g.deck[p].remove(c)
        g.hand[p].append(c)
        g.drawn(c)
        g.dirty = True

def _random_hand(cost=None):
    def f(g, l, p):
        from .carddefs import POOL, CARDS
        g.create_in_hand(g.rng.choice([k for k in POOL if cost is None or CARDS[k].cost == cost]), p)
    return _both(f)

def _embassy(g, l, p):
    for c in g.hand[p]:
        g.gain(c, 2)

def _superflow(g, l):
    for p in (0, 1):
        if not g.board[l][p]:
            g.energy[p] += 1

def _lukes(g, l, c):
    g.remove(c)
    g.to_hand(c)

def _vats(g, l, c):
    g.to_hand(g.fresh_copy(c, c.owner))

def _quantum(g, l, c):
    if not c.skill:
        g.set_root(c, 2)
    g.dirty = True

def _flooding(g, l):
    if g.turn > g.loc_mark[l]:
        g.set_location(l, "flooded")

def _sinister(g, l, c):
    while g.can_add(l, c.owner):
        g.place(g.copy_card(c, c.owner), l)

def _gamma(g, l):
    for p in (0, 1):
        n = len(g.revealed(l, p))
        for c in g.revealed(l, p):
            g.remove(c)
        for _ in range(n):
            g.spawn("hulk", p, l)


L = Location
_LIST = [
    L("ruins", "Ruins", "Aucun effet"),
    L("xandar", "Xandar", "+1 aux cartes ici", ongoing=_flat(1)),
    L("nidavellir", "Nidavellir", "+5 aux cartes ici", ongoing=_flat(5)),
    L("negative_zone", "Negative Zone", "-3 aux cartes ici", ongoing=_flat(-3)),
    L("central_park", "Central Park", "Un écureuil sur chaque lieu", on_open=_park),
    L("deaths_domain", "Death's Domain", "Carte jouée ici : détruite", after_play=lambda g, l, c: g.destroy([c])),
    L("altar", "Altar of Death", "Carte jouée ici : détruite, +2 énergie au tour suivant", after_play=_altar),
    L("elysium", "Elysium", "Les cartes coûtent 1 de moins", cost_mod=lambda g, c: -1),
    L("dream", "Dream Dimension", "Tour 5 : les cartes coûtent 1 de plus", cost_mod=lambda g, c: int(g.turn == 5)),
    L("citadel", "Onslaught's Citadel", "Effets Continu ici doublés", ongoing_mult=2),
    L("big_house", "The Big House", "Pas de carte à 4 ou plus ici", can_play=lambda g, l, c: g.cost(c) < 4),
    L("nova_roma", "Nova Roma", "Chacun pioche 1 carte", on_open=_draw(1)),
    L("olympia", "Olympia", "Chacun pioche 2 cartes", on_open=_draw(2)),
    L("pegasus", "Project Pegasus", "+5 énergie ce tour", on_open=_energy(5)),
    # --- ajoutés en v2 (l'ordre donne l'index : ajoute toujours à la fin)
    L("kamar_taj", "Kamar-Taj", "Les Révélations se déclenchent deux fois ici", rules=["repeat_reveal_here"]),
    L("knowhere", "Knowhere", "Pas de Révélation ici", rules=["no_reveal_here"]),
    L("wakanda", "Wakanda", "Les cartes ici sont indestructibles", rules=["protect_here"]),
    L("isle_of_silence", "Isle of Silence", "Effets Continu désactivés ici", ongoing_mult=0),
    L("atlantis", "Atlantis", "+5 à une carte seule de son côté", ongoing=_solo),
    L("necrosha", "Necrosha", "-2 aux cartes ici", ongoing=_flat(-2)),
    L("sewer", "Sewer System", "-1 aux cartes ici", ongoing=_flat(-1)),
    L("lake_hellas", "Lake Hellas", "+2 aux cartes à 1 ici", ongoing=_flat(2, lambda g, l, c: c.base == 1)),
    L("washington", "Washington D.C.", "+3 aux cartes sans capacité ici",
      ongoing=_flat(3, lambda g, l, c: c.silenced or not c.t.has_ability)),
    L("monster_metropolis", "Monster Metropolis", "+3 aux cartes les plus puissantes ici", ongoing_late=_strongest),
    L("mojoworld", "Mojoworld", "+100 au joueur qui a le plus de cartes ici", ongoing=_mojo),
    L("baxter", "Baxter Building", "Mener ici donne +4 aux deux autres lieux", ongoing_late=_baxter),
    L("bar_no_name", "Bar With No Name", "Le moins de puissance gagne ici", rules=["inverted"]),
    L("muir_island", "Muir Island", "Chaque tour, +1 aux cartes ici", end_turn=_buff_all(1)),
    L("jotunheim", "Jotunheim", "Chaque tour, -1 aux cartes ici", end_turn=_buff_all(-1)),
    L("stark_tower", "Stark Tower", "Fin du tour 5 : +2 aux cartes ici", end_turn=_at(5, _buff_all(2))),
    L("murderworld", "Murderworld", "Fin du tour 3 : tout est détruit ici",
      end_turn=_at(3, lambda g, l: g.destroy(_here(g, l)))),
    L("asgard", "Asgard", "Fin du tour 4 : le joueur en tête ici pioche 2", end_turn=_at(4, _asgard)),
    L("hala", "Hala", "Fin du tour 4 : les cartes du perdant ici sont détruites", end_turn=_at(4, _hala)),
    L("warrior_falls", "Warrior Falls", "Chaque tour, les plus faibles ici sont détruites, sauf égalité générale", end_turn=_warrior),
    L("rickety_bridge", "Rickety Bridge", "Chaque tour, détruit tout s'il y a plus d'une carte", end_turn=_rickety),
    L("oscorp", "Oscorp Tower", "Fin du tour 3 : les cartes changent de camp", end_turn=_at(3, _oscorp)),
    L("bifrost", "The Bifrost", "Fin du tour 4 : tout glisse d'un lieu à droite", end_turn=_at(4, _bifrost)),
    L("gamma_lab", "Gamma Lab", "Fin du tour 3 : les cartes ici deviennent des Hulk", end_turn=_at(3, _gamma)),
    L("tva", "TVA", "La partie finit au tour 4"),
    L("limbo", "Limbo", "Il y a un tour 7"),
    L("flooding", "Flooding", "Dernier tour où jouer ici", end_turn=_flooding, draftable=False),
    L("flooded", "Flooded", "On ne peut pas jouer ici", can_play=lambda g, l, c: False, draftable=False),
    L("sanctum", "Sanctum Sanctorum", "On ne peut pas jouer ici", can_play=lambda g, l, c: False),
    L("crimson_cosmos", "Crimson Cosmos", "Pas de carte à 3 ou moins ici", can_play=lambda g, l, c: g.cost(c) > 3),
    L("hellfire", "Hellfire Club", "Pas de carte à 1 ici", can_play=lambda g, l, c: g.cost(c) != 1),
    L("plunder", "Plunder Castle", "Seulement des cartes à 6 ici", can_play=_cost_in(6, 6)),
    L("vault", "The Vault", "Tour 6 : on ne peut pas jouer ici", can_play=lambda g, l, c: g.turn != 6),
    L("kyln", "Kyln", "On ne peut plus jouer ici après le tour 4", can_play=lambda g, l, c: g.turn <= 4),
    L("sandbar", "The Sandbar", "Les cartes créées coûtent 1 de plus (max 6)",
      cost_mod=lambda g, c: int(c.created and c.cost < 6)),
    L("new_york", "New York", "Tour 6 : on peut déplacer des cartes ici"),
    L("kun_lun", "K'un-Lun", "Carte déplacée ici : +2", on_arrival=lambda g, l, c: g.buff(c, 2)),
    L("fisk_tower", "Fisk Tower", "Carte déplacée ici : -4", on_arrival=lambda g, l, c: g.buff(c, -4)),
    L("shuri_lab", "Shuri's Lab", "Carte jouée ici : puissance doublée", after_play=lambda g, l, c: g.double(c)),
    L("danger_room", "Danger Room", "Carte jouée ici : 25 % de chances d'être détruite", after_play=_danger),
    L("lukes_bar", "Luke's Bar", "Carte jouée ici : revient en main", after_play=_lukes),
    L("cloning_vats", "Cloning Vats", "Carte jouée ici : copie en main", after_play=_vats),
    L("quantum_realm", "Quantum Realm", "Carte jouée ici : puissance de base à 2", after_play=_quantum),
    L("bar_sinister", "Bar Sinister", "Carte jouée ici : remplit ton côté de copies", after_play=_sinister),
    L("monster_island", "Monster Island", "Un monstre à 10 de chaque côté", on_open=_spawn("monster")),
    L("shadowland", "Shadowland", "Un ninja à -2 de chaque côté", on_open=_spawn("ninja")),
    L("sokovia", "Sokovia", "Chacun défausse une carte", on_open=_both(_sokovia)),
    L("hells_kitchen", "Hell's Kitchen", "Chacun pioche une carte à 1", on_open=_both(_kitchen)),
    L("camp_lehigh", "Camp Lehigh", "Chacun reçoit une carte à 3", on_open=_random_hand(3)),
    L("hub", "The Hub", "Chacun reçoit une carte au hasard", on_open=_random_hand()),
    L("embassy", "Wakandan Embassy", "+2 aux cartes en main", on_open=_both(_embassy)),
    L("subterranea", "Subterranea", "4 rochers dans chaque deck",
      on_open=_both(lambda g, l, p: g.shuffle_in("rock", p, 4))),
    L("tinkerer", "Tinkerer's Workshop", "+1 énergie ce tour", on_open=_energy(1)),
    L("superflow", "The Superflow", "+1 énergie par tour si tu n'as pas de carte ici", start_turn=_superflow),
    L("titan", "Titan", "Les cartes à 6 coûtent 1 de moins", cost_mod=lambda g, c: -(c.base == 6)),
    L("destroyed", "Lieu détruit", "Galactus l'a détruit", can_play=lambda g, l, c: False, draftable=False),
]
LOCATIONS = {x.key: x for x in _LIST}
assert len(LOCATIONS) == len(_LIST)
DRAFT = [x.key for x in _LIST if x.draftable]
for _i, _x in enumerate(_LIST):
    _x.idx = _i + 1                     # 0 = lieu pas encore révélé
N_LOC_IDS = len(_LIST) + 1
