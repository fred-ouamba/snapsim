"""Lieux. Tous les hooks sont optionnels (l = position 0-2) :
on_open(g, l)            à la révélation          start_turn(g, l)   début de tour, avant la pioche
after_play(g, l, c)      carte jouée ici          end_turn(g, l)     fin de tour, AVANT les cartes
on_arrival(g, l, c)      carte déplacée ici       can_play(g, l, c) -> bool
ongoing(g, l, acc)       effet continu            ongoing_late(g, l, acc)   après tous les autres
cost_mod(g, c) -> int    change le coût de toutes les cartes
ongoing_mult             multiplicateur des Continu ici (0 = désactivés)
rules                    mêmes règles passives que les cartes, pour les deux camps
"""

LOC_HOOKS = ("on_open", "start_turn", "after_play", "clones", "end_turn", "on_arrival", "can_play", "ongoing",
             "ongoing_late", "cost_mod")


class Location:
    def __init__(self, key, name, text, ongoing_mult=1, rules=(), **hooks):
        self.key, self.name, self.text = key, name, text
        self.ongoing_mult, self.rules = ongoing_mult, frozenset(rules)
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
    for c in list(g.hand[p]):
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

def _clones(g, l, c, p):
    """Même si la carte a bougé, est détruite ou est un sort déjà banni. Toutes les copies arrivent, puis se révèlent ; elles n'en créent pas d'autres."""
    new = []
    if g.locs[l].key == "bar_sinister":
        while g.can_add(l, p):
            new.append(g.copy_card(c, p))
            g.place(new[-1], l)
    else:
        ls = [x for x in range(3) if x != l and g.can_add(x, p)]
        if ls:
            new.append(g.copy_card(c, p))
            g.place(new[0], g.rng.choice(ls))
    for y in new:
        g.trigger_reveal(y)

def _gamma(g, l):
    for p in (0, 1):
        n = len(g.revealed(l, p))
        for c in g.revealed(l, p):
            g.remove(c)
        for _ in range(n):
            g.spawn("hulk", p, l)


# ---------- lieux ajoutés fin décembre 2026 (textes de snap.fan) ----------
def _pool(ok=lambda d: True):
    """Cartes jouables qui conviennent, dans l'ordre de la liste."""
    from .carddefs import POOL, CARDS
    return [k for k in POOL if ok(CARDS[k])]

def _people(ok):
    return _pool(lambda d: "skill" not in d.rules and ok(d))

def _best(g, cards, key):
    """Une carte au plus grand critère, égalité au hasard."""
    if cards:
        top = max(key(c) for c in cards)
        return g.rng.choice([c for c in cards if key(c) == top])

def _no_discard(g):
    return any(g.live(k) and g.locs[k].key == "tokyo" for k in range(3))

def _first(fn):
    """« La prochaine carte que tu joues ici » : une fois par joueur."""
    def f(g, l, c):
        if not g.loc_used[l][c.owner]:
            g.loc_used[l][c.owner] = 1
            fn(g, l, c)
    return f

def _marked(fn):
    """« Après ce tour » : à la fin du tour où le lieu est arrivé."""
    def f(g, l):
        if g.loc_mark[l] == g.turn:
            fn(g, l)
    return f

def _open_random(cond):
    return _both(lambda g, l, p: g.create_in_hand(g.rng.choice(_pool(cond)), p))

def _fetch(cost):
    """Chacun pioche une carte de ce coût."""
    def f(g, l, p):
        pool = [c for c in g.deck[p] if c.base == cost]
        if pool and g.can_draw(p):
            c = g.rng.choice(pool)
            g.deck[p].remove(c)
            g.hand[p].append(c)
            g.drawn(c)
            g.dirty = True
    return _both(f)

def _spawn_random(ok):
    return _both(lambda g, l, p: g.can_add(l, p) and g.spawn(g.rng.choice(_people(ok)), p, l))

def _from_hand(g, l, p):
    pool = [c for c in g.hand[p] if not c.skill]
    if pool and g.can_add(l, p):
        c = g.rng.choice(pool)
        g.hand[p].remove(c)
        g.place(c, l)

def _symbiote(g, l, p):
    r = g.revealed(l, p)
    if r and g.can_swap(l, p):
        v = sum(c.perm for c in r)
        for c in r:
            g.remove(c)
        g.spawn("symbiote", p, l, v)

def _astral(g, l, p):
    pool = [c for c in g.hand[p] if not c.skill]
    if pool and g.can_add(l, p):
        c = g.copy_card(g.rng.choice(pool), p)
        g.set_power(c, 0, True)
        g.place(c, l)

def _attilan(g, l, p):
    g.deck[p] += g.hand[p]
    g.hand[p] = []
    g.rng.shuffle(g.deck[p])
    g.dirty = True
    for _ in range(3):
        g.draw(p)

def _burial(g, l, p):
    if g.hand[p] and not _no_discard(g):
        c = g.rng.choice(g.hand[p])
        cost = c.base
        g.discard(p, [c])
        pool = _pool(lambda d: d.cost == cost)
        if pool:
            g.create_in_hand(g.rng.choice(pool), p)

def _circuit(g, l, p):
    if g.loc_power(l, p) >= 12:
        for c in g.hand[p]:
            c.cost_mod -= 1

def _sphinx(g, l, p):
    c = _best(g, g.deck[p], lambda c: c.base)
    if c is not None:
        g.to_hand(g.copy_card(c, p))

def _club(g, l, acc):
    for p in (0, 1):
        if len(g.revealed(l, p)) == 4:
            for x in range(3):
                if x != l:
                    for c in g.revealed(x, p):
                        acc.card(c, 1)

def _fill_rocks(g, l, p):
    while g.can_add(l, p):
        g.spawn("rock", p, l)

def _mine(g, l, p):
    if not g.played_cards(p):
        g.destroy([c for c in g.revealed(l, p) if c.d.key == "rock"])

def _citadel(g, l, c):
    foes = g.allies(1 - c.owner)
    if foes:
        g.steal(c, [g.rng.choice(foes)], 2)

def _crown(g, l, acc):
    d = acc.total(l, 0) - acc.total(l, 1)
    if d:
        for x in range(3):
            if abs(x - l) == 1:
                acc.side[x][d < 0] += 4

def _swap_copies(key):
    """Chacun copie une carte de la main de l'autre, choisie avant que l'une ou l'autre main change."""
    def f(g, l):
        v = [key(g, g.hand[1 - p]) for p in (0, 1)]
        for p in (0, 1):
            if v[p] is not None:
                g.to_hand(g.copy_card(v[p], p))
    return f

def _mansion(g, l, p):
    g.spawn("rock", p, l)
    g.create_in_hand("vibranium", p)

def _district(g, l):
    for p in (0, 1):
        g.deck[p] = []
        for _ in range(10):
            c = g.new_card(g.rng.choice(_pool()), p)
            c.created = c.fog = True
            g.deck[p].append(c)
    g.dirty = True

def _essex(g, l, p):
    r = g.revealed(l, p)
    if r:
        c = g.rng.choice(r)
        v = g.power(c)
        if g.destroy([c]):
            r = g.revealed(l, p)
            if v > 0:
                for i, x in enumerate(r):
                    g.buff(x, v // len(r) + (i < v % len(r)))

def _ark(g, l):
    for x in range(3):
        if x != l and not g.gone(x):
            g.set_location(x, "flooded")

def _winner(fn, lose=False):
    """fn(g, l, p) pour le joueur qui mène ici (ou celui qui perd)."""
    def f(g, l):
        m = g.margin(l, 0)
        if m:
            fn(g, l, int((m < 0) != lose))
    return f

def _feast(g, l, c):
    g.next_energy[0] += 1
    g.next_energy[1] += 1

def _genosha(g, l):
    v = []
    for p in (0, 1):
        r = g.revealed(l, p)
        v += [c for c in r if c.base < max(x.base for x in r)]
    g.destroy(v)

def _web(g, l):
    pool = [c for p in (0, 1) for c in g.allies(p) if c.loc != l]
    if pool:
        g.move(g.rng.choice(pool), l)

def _inferno(g, l, c):
    if g.loc_mark[l] == g.turn and g.deck[1 - c.owner]:
        g.deck[1 - c.owner].pop()
        g.dirty = True

def _krakoa(g, l, c):
    if g.deck[c.owner]:
        g.gain(g.deck[c.owner][-1], g.power(c))

def _lamentis(g, l):
    for p in (0, 1):
        for _ in range(3):
            g.draw(p)
    g.deck = [[], []]
    g.dirty = True

def _lemuria(g, l):
    g.doze = g.turn

def _bases(g, l):
    ls = [x for x in range(3) if not g.gone(x)]
    g.set_location(g.rng.choice(ls), "ruins")

def _madripoor(g, l):
    r = _here(g, l)
    for c in [c for c in r if c.base == max(x.base for x in r)]:
        g.buff(c, 2)

def _boardwalk(g, l):
    r = [(c, g.power(c)) for c in _here(g, l)]
    for c, v in r:
        if v == min(x[1] for x in r):
            g.buff(c, 1)

def _mindscape(g, l):
    if g.turn == 6:
        g.hand = [g.hand[1], g.hand[0]]
        for p in (0, 1):
            for c in g.hand[p]:
                c.owner, c.seen, c.shown = p, True, True
        g.dirty = True

def _mirror(g, l):
    if g.turn == 4:
        ls = [x for x in range(3) if x != l and g.open[x] and not g.gone(x)]
        if ls:
            g.set_location(l, g.locs[g.rng.choice(ls)].key)

def _westview(g, l):
    if g.turn == 4:
        g.random_location(l)

def _forge(g, l):
    ls = [x for x in range(3) if x != l and g.open[x] and not g.gone(x)]
    if ls:
        g.random_location(g.rng.choice(ls))

def _mosh(g, l):
    for c in [c for p in (0, 1) for c in g.board[l][p][:2] if c.revealed]:
        g.buff(c, 1)

def _vortex(g, l, c):
    g.transform(c, g.rng.choice(_people(lambda d: d.cost == 6)))
    g.trigger_reveal(c)

def _otto(g, l, c):
    o = 1 - c.owner
    if g.hand[o] and g.can_add(l, o):
        x = g.rng.choice(g.hand[o])
        g.hand[o].remove(x)
        g.place(x, l)

def _rama(g, l, p):
    if not any(c.d.key == "rock" for c in g.hand[p]):
        c = g.new_card("rock", p)
        c.created = True
        g.set_power(c, 3, True)
        g.to_hand(c)

def _tunnel(g, l, c):
    d = g.deck[c.owner]
    pool = [x for x in d if not x.skill]
    if pool and g.can_swap(l, c.owner):
        x = g.rng.choice(pool)
        d.remove(x)
        g.remove(c)
        c.loc, c.revealed, c.shown = -1, False, False
        d.insert(g.rng.randint(0, len(d)), c)
        g.place(x, l)
        g.trigger_reveal(x)

def _reed(g, l):
    for p in (0, 1):
        g.energy[p] += len(g.board[l][p]) == 4

def _crater(g, l):
    v = [g.loc_power(l, p) >= 10 for p in (0, 1)]
    for p in (0, 1):
        g.energy[p] += v[p]

def _blackstone(g, l):
    m = g.margin(l, 0)
    if m:
        g.energy[m < 0] += 1

def _infinitum(g, l, p):
    if g.hand[p] and not _no_discard(g):
        c = g.rng.choice(g.hand[p])
        g.discard(p, [c])
        g.held[p] = c

def _seventh(g, l):
    for x in [x for x in range(3) if g.open[x] and not g.gone(x)]:
        g.random_location(x)

def _museum(g, l, acc):
    for p in (0, 1):
        r = g.revealed(l, p)
        n = sum(c.is_ongoing for c in r)
        if n:
            for c in r:
                acc.card(c, n)

def _industries(g, l):
    r = _here(g, l)
    g.rng.shuffle(r)
    for i, c in enumerate(r):
        if 8 // len(r) + (i < 8 % len(r)):
            g.buff(c, 8 // len(r) + (i < 8 % len(r)))

def _in_hand(fn, ok=lambda c: True):
    """fn(g, carte) pour une carte au hasard de chaque main."""
    def f(g, l, p):
        pool = [c for c in g.hand[p] if ok(c)]
        if pool:
            fn(g, g.rng.choice(pool))
            g.dirty = True
    return _both(f)

def _cost(v):
    def f(g, c):
        c.cost_mod += v
    return f

def _starlight(g, l):
    if not g.loc_used[l][0]:
        g.loc_used[l][0] = 1                                        # déplacé plus loin, il ne recommence pas
        k = 1 + g.rng.randrange(2)
        for z in (g.locs, g.open, g.loc_mark, g.loc_used):
            z[:] = [z[(x + k) % 3] for x in range(3)]
        g.dirty = True

def _academy(g, l):
    for c in _here(g, l):
        g.move_random(c)

def _camp(g, l):
    m = g.margin(l, 0)
    for p in (0, 1):
        if (m if p == 0 else -m) > 0:
            g.draw(p)
        else:
            g.horde(p, 2, l)

def _tarnax(g, l, c):
    pool = [] if c.skill else _people(lambda d: d.cost == c.base and d.key != c.d.key)
    if pool:
        g.transform(c, g.rng.choice(pool))

def _nexus(g, l, acc):
    v = [acc.total(l, p) for p in (0, 1)]
    for x in range(3):
        if x != l:
            for p in (0, 1):
                acc.side[x][p] += v[p]

def _peak(g, l):
    v = [g.hand[1 - p][0] if g.hand[1 - p] else None for p in (0, 1)]
    for p in (0, 1):
        if v[p] is not None:
            g.hand[1 - p].remove(v[p])
    for p in (0, 1):
        if v[p] is not None:
            v[p].owner, v[p].created = p, True
            g.to_hand(v[p])

def _doom_throne(g, l, acc):
    r = _here(g, l)
    for c in r:
        if c.base == max(x.base for x in r):
            acc.card(c, 5)

def _throne_room(g, l, acc):
    r = _here(g, l)
    if r:
        top = max(acc.power(c) for c in r)
        if top > 0:
            for c in [c for c in r if acc.power(c) == top]:
                acc.card(c, top)

def _triskelion(g, l, p):
    while len(g.hand[p]) < 7:
        g.create_in_hand(g.rng.choice(_pool()), p)

def _echo(g, l):
    g.redraw = [True, True]

def _valhalla(g, l):
    for c in _here(g, l):
        if g.on_board(c):
            g.trigger_reveal(c)

def _valley(g, l, p):
    while g.can_add(l, p):
        pool = [c for c in g.grave[p] if not c.skill]
        if not pool:
            break
        c = g.rng.choice(pool)
        g.grave[p].remove(c)
        g.place(c, l)

def _weapon_x(g, l, p):
    if g.hand[p] and not _no_discard(g):
        g.discard(p, [g.rng.choice(g.hand[p])])
        g.draw(p)

def _weird(g, l, p):
    for _ in range(2):
        if g.deck[1 - p] and g.can_draw(p):
            c = g.deck[1 - p].pop()
            c.owner, c.created = p, True
            g.drawn(c)
            g.to_hand(c)

def _xruins(g, l, p):
    r = g.revealed(l, p)
    if r:
        c = g.rng.choice(r)
        cost = c.base
        if g.destroy([c]):
            pool = _people(lambda d: d.cost > cost)
            if pool and g.can_add(l, p):
                g.spawn(g.rng.choice(pool), p, l)

def _ygg(g, l):
    ls = [x for x in range(3) if x != l and not g.gone(x)]
    if ls:
        _buff_all(1)(g, g.rng.choice(ls))

def _zenn(g, l, p):
    pool = [c for c in g.deck[p] if c.base == 3 and not c.skill]
    if pool and g.can_add(l, p):
        c = g.rng.choice(pool)
        g.deck[p].remove(c)
        g.place(c, l)

def _power5(g, l):
    for c in _here(g, l):
        if c.perm < 5 or not c.has("no_reduce"):
            g.set_power(c, 5)

def _portal(d):
    return d.power >= 10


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
    L("flooding", "Flooding", "Dernier tour où jouer ici", end_turn=_flooding),
    L("flooded", "Flooded", "On ne peut pas jouer ici", can_play=lambda g, l, c: False),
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
    L("bar_sinister", "Bar Sinister", "Carte jouée ici : remplit ton côté de copies", clones=_clones),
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
    L("destroyed", "Lieu détruit", "Galactus l'a détruit", can_play=lambda g, l, c: False),
    # --- ajoutés le 24 déc. 2026 (textes de snap.fan)
    L("asgard_besieged", "Asgard Besieged", "Fin du tour 3 : The Destroyer arrive chez le joueur en tête ici", end_turn=_at(3, _winner(lambda g, l, p: g.spawn("destroyer", p, l)))),
    L("asteroid_m", "Asteroid M", "Une carte à 3 ou 4 jouée ailleurs vient ici"),
    L("astral_plane", "Astral Plane", "Fin de ce tour : une copie à 0 de puissance d'une carte de ta main arrive ici", end_turn=_marked(_both(_astral))),
    L("attilan", "Attilan", "Fin du tour 3 : mélange ta main dans ton deck, puis pioche 3 cartes", end_turn=_at(3, _both(_attilan))),
    L("aunt_mays", "Aunt May's", "Ta prochaine carte jouée ici : +3, puis elle se déplace", after_play=_first(lambda g, l, c: (g.buff(c, 3), g.move_random(c)))),
    L("avengers_compound", "Avengers Compound", "Tour 5 : toutes les cartes doivent être jouées ici"),
    L("black_vortex", "Black Vortex", "Ta prochaine carte jouée ici devient une carte à 6 au hasard",
      after_play=_first(_vortex)),
    L("boardwalk", "Boardwalk", "Chaque tour, +1 aux cartes les plus faibles ici", end_turn=_boardwalk),
    L("brooklyn_bridge", "Brooklyn Bridge", "On ne peut pas jouer ici 2 tours de suite", can_play=lambda g, l, c: not g.loc_used[l][c.owner] or g.loc_used[l][c.owner] != g.turn - 1),
    L("camelot", "Camelot", "Fin du tour 5 : toutes les cartes ici passent à 5 de puissance", end_turn=_at(5, _power5)),
    L("cancun", "Cancun", "La puissance ici ne compte pas pour gagner"),
    L("castle_blackstone", "Castle Blackstone", "Le joueur en tête ici a +1 énergie à chaque tour", start_turn=_blackstone),
    L("castle_zemo", "Castle Zemo", "Ta prochaine carte jouée ici change de camp", after_play=_first(lambda g, l, c: g.switch_side(c))),
    L("cave_dragon", "Cave of The Dragon", "Fin du tour 4 : une carte à 5 ou plus au hasard de chaque côté", end_turn=_at(4, _spawn_random(lambda d: d.cost >= 5))),
    L("burial_ground", "Celestial Burial Ground", "Chacun défausse une carte et en reçoit une du même coût", on_open=_both(_burial)),
    L("celestial_circuit", "Celestial Circuit", "Fin du tour 4 : avec 12 de puissance ou plus ici, ta main coûte 1 de moins", end_turn=_at(4, _both(_circuit))),
    L("sphinx", "Chronosphere Sphinx", "Copie dans ta main la carte la plus chère de ton deck", on_open=_both(_sphinx)),
    L("clubhouse", "Clubhouse", "Côté plein ici : +1 à tes cartes sur les autres lieux", ongoing=_club),
    L("collapsed_mine", "Collapsed Mine", "Rempli de Rocks. Ne rien jouer pendant un tour détruit les tiens", on_open=_both(_fill_rocks), end_turn=_both(_mine)),
    L("crimson_citadel", "Crimson Citadel", "Ta prochaine carte jouée ici vole 2 de puissance à une carte adverse au hasard", after_play=_first(_citadel)),
    L("crown_city", "Crown City", "Mener ici donne +4 aux lieux voisins", ongoing_late=_crown),
    L("daily_bugle", "Daily Bugle", "Chacun copie une carte de la main adverse", on_open=_swap_copies(lambda g, h: g.rng.choice(h) if h else None)),
    L("dark_dimension", "Dark Dimension", "Les cartes jouées ici se révèlent à la fin de la partie"),
    L("deep_space", "Deep Space", "Les capacités des cartes sont coupées tant qu'elles sont ici"),
    L("destroyed_mansion", "Destroyed Mansion", "Un Rock ici, et un Vibranium dans ta main", on_open=_both(_mansion)),
    L("district_x", "District X", "Les deux decks sont remplacés par 10 cartes au hasard", on_open=_district),
    L("ebonshire", "Ebonshire", "Chacun pioche la carte du dessous de son deck", on_open=_both(lambda g, l, p: g.deck[p] and g.draw_at(p, 0))),
    L("ego", "Ego", "Ego joue tes cartes à ta place"),
    L("empire_state", "Empire State University", "Tour 6 : +2 énergie", start_turn=lambda g, l: g.turn == 6 and _energy(2)(g, l)),
    L("essex_lab", "Essex's Lab", "Fin du tour 4 : une de tes cartes ici est détruite, les autres se partagent sa puissance", end_turn=_at(4, _both(_essex))),
    L("eternals_ark", "Eternals' Ark", "Fin du tour 5 : les autres lieux sont inondés", end_turn=_at(5, _ark)),
    L("eternity_range", "Eternity Range", "Fin du tour 3 : un Rock du côté du perdant ici", end_turn=_at(3, _winner(lambda g, l, p: g.spawn("rock", p, l), True))),
    L("feast", "F.E.A.S.T.", "Carte jouée ici : tout le monde a +1 énergie au tour suivant", after_play=_feast),
    L("fractured_frontier", "Fractured Frontier", "Ce tour, la carte la plus à droite de ta main coûte 2 de moins"),
    L("fractured_outpost", "Fractured Outpost", "Chacun pioche une carte à 3", on_open=_fetch(3)),
    L("genosha", "Genosha", "Fin du tour 5 : seule ta carte la plus chère ici survit", end_turn=_at(5, _genosha)),
    L("grand_central", "Grand Central", "Fin du tour 5 : une carte de chaque main arrive ici", end_turn=_at(5, _both(_from_hand))),
    L("great_portal", "Great Portal", "Chacun reçoit une carte à 10 de puissance ou plus", on_open=_open_random(_portal)),
    L("great_web", "Great Web", "Chaque tour, une carte au hasard d'un autre lieu se déplace ici", end_turn=_web),
    L("hospice", "Hospice", "Tous les bonus et malus de puissance des cartes ici comptent double"),
    L("hotel_inferno", "Hotel Inferno", "Ce tour, jouer ici bannit la carte du dessus du deck adverse", after_play=_inferno),
    L("island_prison", "Island Prison", "Les cartes ici ne peuvent pas se déplacer"),
    L("jean_grey_school", "Jean Grey School", "Tour 5 : les cartes ici peuvent se déplacer"),
    L("josies", "Josie's", "Jouer 2 cartes ici le même tour leur donne +2"),
    L("klyntar", "Klyntar", "Fin du tour 4 : tes cartes ici fusionnent en un Symbiote", end_turn=_at(4, _both(_symbiote))),
    L("krakoa", "Krakoa", "Ta prochaine carte jouée ici ajoute sa puissance à la carte du dessus de ton deck", after_play=_first(_krakoa)),
    L("kvch", "Kvch", "Une carte à Activation au hasard de chaque côté", on_open=_spawn_random(lambda d: d.on_activate is not None)),
    L("lamentis", "Lamentis-1", "Chacun pioche 3 cartes, puis les decks sont bannis", on_open=_lamentis),
    L("lechuguilla", "Lechuguilla", "Carte jouée ici : 3 rochers dans ton deck", after_play=lambda g, l, c: g.shuffle_in("rock", c.owner, 3)),
    L("lemuria", "Lemuria", "Les cartes jouées ce tour se révèlent au tour suivant", on_open=_lemuria),
    L("los_diablos", "Los Diablos Base", "Fin du tour 3 : un lieu au hasard devient Ruins", end_turn=_at(3, _bases)),
    L("machineworld", "Machineworld", "Carte jouée ici : copie dans la main adverse", after_play=lambda g, l, c: g.to_hand(g.fresh_copy(c, 1 - c.owner))),
    L("madripoor", "Madripoor", "Chaque tour, +2 aux cartes les plus chères ici", end_turn=_madripoor),
    L("milano", "Milano", "Chacun reçoit un des Gardiens de la Galaxie",
      on_open=_both(lambda g, l, p: g.create_in_hand(g.rng.choice(["starlord", "gamora", "drax", "groot", "rocket", "mantis", "nebula"]), p))),
    L("mindscape", "Mindscape", "Début du tour 6 : les mains sont échangées", start_turn=_mindscape),
    L("miniaturized_lab", "Miniaturized Lab", "Tours 3, 4 et 5 : aucune carte ne peut être ajoutée ici", can_play=lambda g, l, c: not 3 <= g.turn <= 5),
    L("mirror_dimension", "Mirror Dimension", "Tour 4 : devient une copie d'un des autres lieux", start_turn=_mirror),
    L("morag", "Morag", "Ta première carte de chaque tour ne peut pas être jouée ici", can_play=lambda g, l, c: bool(g.played_cards(c.owner))),
    L("mosh_pit", "Mosh Pit", "Chaque tour, +1 aux cartes au premier rang ici", end_turn=_mosh),
    L("mount_vesuvius", "Mount Vesuvius", "On ne peut plus fuir après le tour 5"),
    L("niamhs_lake", "Niamh's Lake", "Chacun pioche une carte à 4", on_open=_fetch(4)),
    L("noor_dimension", "Noor Dimension", "Carte jouée ici : un Djinn dans ta main", after_play=lambda g, l, c: g.create_in_hand("djinn", c.owner)),
    L("orchis_forge", "Orchis Forge", "Carte jouée ici : un Sentinel dans ta main", after_play=lambda g, l, c: g.create_in_hand("sentinel", c.owner)),
    L("ottos_lab", "Otto's Lab", "Ta prochaine carte jouée ici attire une carte de la main adverse de son côté", after_play=_first(_otto)),
    L("lady_of_saints", "Our Lady of Saints", "Quand ton côté est plein, tes cartes ici fusionnent en un Symbiote"),
    L("panoptichron", "Panoptichron", "+2 aux cartes créées ici", ongoing=_flat(2, lambda g, l, c: c.created)),
    L("parker_industries", "Parker Industries", "+2 énergie ce tour, mais une seule carte à jouer", on_open=_energy(2)),
    L("pet_mansion", "Pet Mansion", "Ce tour, toutes les cartes doivent être jouées ici"),
    L("pit_of_exile", "Pit of Exile", "Pas de carte à 10 de puissance ou plus ici", can_play=lambda g, l, c: g.power(c) < 10),
    L("pizza_place", "Pizza Place", "2 Pizza Slices dans ta main", on_open=_both(lambda g, l, p: [g.create_in_hand("pizzaslice", p) for _ in range(2)])),
    L("proscenium", "Proscenium", "Les cartes se révèlent ici avec +2"),
    L("rama_tut", "Pyramid of Rama-Tut", "Chaque tour, un Rock à 3 de puissance dans ta main si tu n'en as pas", end_turn=_both(_rama)),
    L("quantum_tunnel", "Quantum Tunnel", "Carte jouée ici : échangée contre une carte de ton deck", after_play=_tunnel),
    L("reeds_lab", "Reed's Lab", "+1 énergie par tour si ton côté est plein ici", start_turn=_reed),
    L("rocket_pad", "Rocket Pad", "Fin du tour 4 : +1 aux cartes du joueur en tête ici", end_turn=_at(4, _winner(lambda g, l, p: [g.buff(c, 1) for c in g.revealed(l, p)]))),
    L("round_table", "Round Table", "Les cartes à 4 ou plus coûtent 1 de moins", cost_mod=lambda g, c: -(c.base >= 4)),
    L("sacred_timeline", "Sacred Timeline", "Le premier à remplir son côté reçoit une copie de sa main de départ"),
    L("sakaar", "Sakaar", "Fin de ce tour : une carte de chaque main arrive ici", end_turn=_marked(_both(_from_hand))),
    L("sakaar_grand_prix", "Sakaar Grand Prix", "Fin du tour 4 : le joueur en tête ici a +1 énergie à chaque tour",
      end_turn=_at(4, _winner(lambda g, l, p: g.max_energy.__setitem__(p, g.max_energy[p] + 1)))),
    L("sanctuary", "Sanctuary II", "Chacun reçoit une Infinity Stone au hasard",
      on_open=_both(lambda g, l, p: g.create_in_hand(g.rng.choice(["spacestone", "mindstone", "realitystone", "powerstone", "timestone", "soulstone"]), p))),
    L("sanctum_infinitum", "Sanctum Infinitum", "Chacun défausse une carte. Remplir son côté la rend, avec +5", on_open=_both(_infinitum)),
    L("sandcastle", "Sandcastle", "La partie finit au tour 5"),
    L("savage_land", "Savage Land", "Deux Raptors de chaque côté", on_open=_spawn("raptor", 2)),
    L("sinister_london", "Sinister London", "Carte jouée ici : copie sur un autre lieu", clones=_clones),
    L("smithsonian", "Smithsonian Museum", "+1 à tes cartes ici par carte Continu parmi elles", ongoing=_museum),
    L("spider_island", "Spider Island", "Carte jouée ici : elle se déplace", after_play=lambda g, l, c: g.move_random(c)),
    L("star_brand", "Star Brand Crater", "Avec 10 de puissance ou plus ici : +1 énergie par tour", start_turn=_crater),
    L("stark_industries", "Stark Industries", "Fin du tour 4 : +8 à partager entre toutes les cartes ici", end_turn=_at(4, _industries)),
    L("stark_island", "Stark Island", "Chaque tour, une carte de chaque main coûte 1 de moins", end_turn=_in_hand(_cost(-1))),
    L("starlight_citadel", "Starlight Citadel", "Fin du tour 4 : les lieux changent de place", end_turn=_at(4, _starlight)),
    L("strange_academy", "Strange Academy", "Fin du tour 5 : les cartes ici partent sur les autres lieux", end_turn=_at(5, _academy)),
    L("survivors_camp", "Survivors' Camp", "Fin du tour 4 : pioche si tu mènes ici, sinon Horde +2", end_turn=_at(4, _camp)),
    L("ta_lo", "Ta Lo", "Chaque tour, +1 à un personnage de chaque main", end_turn=_in_hand(lambda g, c: g.gain(c, 1), lambda c: not c.skill)),
    L("taco_truck", "Taco Truck", "Un Chimichanga dans ta main", on_open=_both(lambda g, l, p: g.create_in_hand("chimichanga", p))),
    L("tarnax", "Tarnax IV", "Personnage joué ici : devient un autre du même coût", after_play=_tarnax),
    L("abbey", "The Abbey", "Le premier à avoir exactement 2 cartes ici pioche une carte"),
    L("deadlands", "The Deadlands", "Chaque tour, Horde +1", end_turn=_both(lambda g, l, p: g.horde(p, 1, l))),
    L("ice_box", "The Ice Box", "Une carte de chaque main coûte 1 de plus", on_open=_in_hand(_cost(1))),
    L("nexus", "The Nexus", "Ta puissance ici compte aussi sur les autres lieux", ongoing_late=_nexus),
    L("peak", "The Peak", "Chacun vole la carte la plus à gauche de la main adverse", on_open=_peak),
    L("raft", "The Raft", "Le premier à remplir son côté reçoit une carte à 6 gratuite"),
    L("seventh_cosmos", "The Seventh Cosmos", "Tous les lieux sont remplacés", on_open=_seventh),
    L("space_throne", "The Space Throne", "Une seule carte par joueur ici"),
    L("triskelion", "The Triskelion", "Remplit chaque main de cartes au hasard", on_open=_both(_triskelion)),
    L("throne_of_doom", "Throne of Doom", "+5 aux cartes les plus chères ici", ongoing=_doom_throne),
    L("throne_room", "Throne Room", "Puissance doublée pour les cartes les plus puissantes ici", ongoing_late=_throne_room),
    L("thunderbolts_tower", "Thunderbolts Tower", "Fin du tour 5 : -2 aux cartes ici", end_turn=_at(5, _buff_all(-2))),
    L("time_theater", "Time Theater", "Au lieu de ta prochaine pioche, copie la dernière carte piochée", on_open=_echo),
    L("tokyo", "Tokyo 2099", "Les cartes ne peuvent pas être défaussées"),
    L("undead_metropolis", "Undead Metropolis", "Carte jouée ici : Horde +1", after_play=lambda g, l, c: g.horde(c.owner, 1, l)),
    L("utopia", "Utopia", "Les cartes à 3 et 4 coûtent 1 de moins", cost_mod=lambda g, c: -(c.base in (3, 4))),
    L("valhalla", "Valhalla", "Fin du tour 4 : les cartes ici refont leur Révélation", end_turn=_at(4, _valhalla)),
    L("valley_of_the_hand", "Valley Of The Hand", "Fin du tour 5 : tes cartes détruites reviennent ici", end_turn=_at(5, _both(_valley))),
    L("vibranium_mines", "Vibranium Mines", "Carte jouée ici : 3 Vibranium dans ton deck", after_play=lambda g, l, c: g.shuffle_in("vibranium", c.owner, 3)),
    L("vormir", "Vormir", "Ta prochaine carte jouée ici est détruite", after_play=_first(lambda g, l, c: g.destroy([c]))),
    L("weapon_x", "Weapon X Facility", "Chacun défausse une carte puis en pioche une", on_open=_both(_weapon_x)),
    L("weirdworld", "Weirdworld", "Chacun pioche 2 cartes dans le deck adverse", on_open=_both(_weird)),
    L("westview", "Westview", "Tour 4 : devient un autre lieu", start_turn=_westview),
    L("white_hot_room", "White Hot Room", "Le premier à remplir son côté a +3 énergie à chaque tour"),
    L("white_palace", "White Palace", "Chacun copie la carte la plus chère de la main adverse", on_open=_swap_copies(lambda g, h: _best(g, h, g.cost))),
    L("world_forge", "World Forge", "Chaque tour, un des autres lieux est remplacé", start_turn=_forge),
    L("worldship", "Worldship", "Détruit les autres lieux", on_open=lambda g, l: g.destroy_locations([x for x in range(3) if x != l])),
    L("x_mansion", "X-Mansion", "Fin du tour 3 : une carte au hasard de chaque côté", end_turn=_at(3, _spawn_random(lambda d: True))),
    L("x_mansion_ruins", "X-Mansion Ruins", "Fin du tour 4 : une de tes cartes ici est détruite et remplacée par une plus chère", end_turn=_at(4, _both(_xruins))),
    L("yggdrasil", "Yggdrasil", "Chaque tour, +1 aux cartes d'un autre lieu", end_turn=_ygg),
    L("zenn_la", "Zenn-La", "Une carte à 3 de chaque deck arrive ici", on_open=_both(_zenn)),
]
# Rareté de chaque lieu (snap.fan, 24 déc. 2026). Un lieu absent d'ici n'est jamais tiré : Plunder Castle est retiré du jeu, Black Vortex, Lamentis-1 et District X ne se voient plus (selon un joueur).
RARITY = {
    "commun": """
        ruins xandar nidavellir central_park elysium dream citadel big_house kamar_taj wakanda atlantis necrosha sewer lake_hellas
        washington monster_metropolis mojoworld baxter muir_island stark_tower murderworld asgard hala bifrost crimson_cosmos
        hellfire vault kyln new_york kun_lun fisk_tower danger_room cloning_vats monster_island shadowland hub embassy tinkerer
        titan asteroid_m aunt_mays avengers_compound castle_blackstone daily_bugle dark_dimension eternity_range genosha lemuria
        miniaturized_lab mirror_dimension mosh_pit pet_mansion pit_of_exile proscenium rocket_pad sakaar sinister_london
        star_brand stark_industries stark_island strange_academy raft vibranium_mines westview white_hot_room white_palace
        x_mansion""",
    "peu commun": """
        negative_zone deaths_domain nova_roma pegasus knowhere isle_of_silence jotunheim oscorp gamma_lab limbo sanctum sandbar
        shuri_lab quantum_realm bar_sinister sokovia hells_kitchen camp_lehigh superflow attilan boardwalk camelot sphinx
        destroyed_mansion ebonshire empire_state feast fractured_frontier grand_central great_portal hospice hotel_inferno
        jean_grey_school josies klyntar krakoa lechuguilla los_diablos machineworld madripoor mindscape orchis_forge panoptichron
        parker_industries pizza_place rama_tut reeds_lab sakaar_grand_prix savage_land starlight_citadel survivors_camp ta_lo
        taco_truck abbey deadlands ice_box nexus throne_of_doom throne_room thunderbolts_tower time_theater vormir x_mansion_ruins
        zenn_la""",
    "rare": """
        altar olympia bar_no_name warrior_falls rickety_bridge lukes_bar subterranea asgard_besieged astral_plane
        brooklyn_bridge castle_zemo cave_dragon burial_ground celestial_circuit clubhouse collapsed_mine crimson_citadel
        crown_city deep_space essex_lab eternals_ark fractured_outpost great_web island_prison kvch milano morag
        mount_vesuvius niamhs_lake noor_dimension ottos_lab lady_of_saints quantum_tunnel round_table sacred_timeline sanctuary
        sanctum_infinitum sandcastle smithsonian spider_island tarnax peak seventh_cosmos space_throne triskelion tokyo
        undead_metropolis utopia valhalla valley_of_the_hand weapon_x weirdworld yggdrasil""",
    "ultra rare": """
        tva cancun ego world_forge worldship""",
}
# Fréquence d'un lieu de chaque rareté, mesurée sur 3 millions de lieux (marvelsnapzone.com, Snapalytics) : 1,15 %, 0,72 %, 0,43 %, 0,09 %.
ODDS = {"commun": 115, "peu commun": 72, "rare": 43, "ultra rare": 9}
WEIGHT = {k: ODDS[r] for r, ks in RARITY.items() for k in ks.split()}
LOCATIONS = {x.key: x for x in _LIST}
assert len(LOCATIONS) == len(_LIST)
assert set(WEIGHT) <= set(LOCATIONS)
DRAFT = [x.key for x in _LIST if x.key in WEIGHT]
for _i, _x in enumerate(_LIST):
    _x.idx = _i + 1                     # 0 = lieu pas encore révélé
N_LOC_IDS = len(_LIST) + 1
