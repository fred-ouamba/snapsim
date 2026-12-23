"""Lieux. Hooks (tous optionnels) :
on_open(g, l) | after_reveal(g, l, card) | ongoing(g, l, acc) | can_play(g, l, card) -> bool
cost_mod : (g) -> int, appliqué à toutes les cartes | ongoing_mult : multiplicateur des Continu
"""


class Location:
    def __init__(self, key, name, text, on_open=None, after_reveal=None, ongoing=None,
                 can_play=None, cost_mod=None, ongoing_mult=1):
        self.key, self.name, self.text = key, name, text
        self.on_open, self.after_reveal, self.ongoing = on_open, after_reveal, ongoing
        self.can_play, self.cost_mod, self.ongoing_mult = can_play, cost_mod, ongoing_mult
        self.idx = 0


def _flat(v):
    def f(g, l, acc):
        for p in (0, 1):
            for c in g.revealed(l, p):
                acc.card(c, v)
    return f

def _draw(n):
    def f(g, l):
        for p in (0, 1):
            for _ in range(n):
                g.draw(p)
    return f

def _squirrels(g, l):
    for p in (0, 1):
        for x in range(3):
            g.spawn("squirrel", p, x)

def _pegasus(g, l):
    g.energy[0] += 5
    g.energy[1] += 5

def _death(g, l, c):
    g.destroy([c])

def _altar(g, l, c):
    if g.destroy([c]):
        g.next_energy[c.owner] += 2


_LIST = [
    Location("ruins", "Ruins", "Aucun effet"),
    Location("xandar", "Xandar", "+1 aux cartes ici", ongoing=_flat(1)),
    Location("nidavellir", "Nidavellir", "+5 aux cartes ici", ongoing=_flat(5)),
    Location("negative_zone", "Negative Zone", "-3 aux cartes ici", ongoing=_flat(-3)),
    Location("central_park", "Central Park", "Un écureuil sur chaque lieu", on_open=_squirrels),
    Location("deaths_domain", "Death's Domain", "Les cartes jouées ici sont détruites", after_reveal=_death),
    Location("altar", "Altar of Death", "Carte jouée ici : détruite, +2 énergie au tour suivant", after_reveal=_altar),
    Location("elysium", "Elysium", "Les cartes coûtent 1 de moins", cost_mod=lambda g: -1),
    Location("dream", "Dream Dimension", "Tour 5 : les cartes coûtent 1 de plus", cost_mod=lambda g: int(g.turn == 5)),
    Location("citadel", "Onslaught's Citadel", "Effets Continu ici doublés", ongoing_mult=2),
    Location("big_house", "The Big House", "Pas de carte à 4 ou plus ici",
             can_play=lambda g, l, c: g.cost(c) < 4),
    Location("nova_roma", "Nova Roma", "Chacun pioche 1 carte", on_open=_draw(1)),
    Location("olympia", "Olympia", "Chacun pioche 2 cartes", on_open=_draw(2)),
    Location("pegasus", "Project Pegasus", "+5 énergie ce tour", on_open=_pegasus),
]
LOCATIONS = {x.key: x for x in _LIST}
for _i, _x in enumerate(_LIST):
    _x.idx = _i + 1                     # 0 = lieu pas encore révélé
N_LOC_IDS = len(_LIST) + 1
