"""Moteur de règles. Aucune dépendance. L'ordre de résolution est décrit dans RULES.md."""
from .carddefs import CAP, CARDS, NEXT_FX
from .locations import LOCATIONS, DRAFT, WEIGHT
from .rng import Rng

MAX_HAND, SLOTS = 7, 4
# 0..20  : jouer la carte de main i sur le lieu l  (i*3 + l)
# 24..59 : déplacer ma carte k du lieu s vers le lieu l  (24 + (s*4 + k)*3 + l)
# 60..71 : activer ma carte k du lieu s  (60 + s*4 + k)
END_TURN, SNAP, RETREAT, MOVE0, ACTIVATE0 = 21, 22, 23, 24, 60
N_ACTIONS = ACTIVATE0 + 12
ACTIVATE = 3            # dans staged : (carte, None) = jouée, (carte, 0-2) = déplacée, (carte, 3) = activée
MAX_REVEALS = 300       # garde-fou contre les boucles de Révélations dans un même tour


class Card:
    """d = carte d'origine, t = texte actif (diffère après Mystique, Rogue, Absorbing Man)."""
    __slots__ = ("d", "t", "owner", "uid", "perm", "base", "cost_mod", "loc", "seq", "revealed", "silenced",
                 "created", "moved", "used", "displaced", "mordo", "mark", "n", "quick", "surged", "chosen", "cut",
                 "roam", "cheap", "less", "evil", "stole", "due", "spot", "root", "times",
                 "spell", "past", "gift", "trio", "ban", "numbed", "died", "went", "fog", "seen", "shown")

    def __init__(self, d, owner, uid):
        self.d = self.t = d
        self.owner, self.uid, self.perm, self.base, self.cost_mod = owner, uid, d.power, d.cost, 0
        self.numbed = False                                         # capacité coupée par Deep Space, tant qu'elle y reste
        self.died = self.went = 0                                   # tour où elle a été détruite (Elixir), où elle s'est déplacée (Mary Jane)
        self.ban = 0                                                # tour où elle ne peut pas être jouée (Toxie Doxie)
        self.gift, self.trio = False, ()                            # créée dans une main (Victoria Hand) ; textes de Red Onslaught
        self.spell = self.past = 0                                  # Nico Minoru : sort du moment (1 à 7, 0 = pas encore tiré), sorts déjà passés
        self.root, self.times = d.power, 1                          # puissance de base, et combien de fois elle compte dans perm
        self.loc, self.seq, self.mark, self.n = -1, 0, -9, 0
        self.quick, self.surged, self.chosen, self.cut = -9, False, False, 0         # quick : tour où son Quickdraw est actif
        # roam : tour où elle peut se déplacer (-1 = toujours) ; cheap, less : tour où elle est gratuite, où elle coûte 1 de moins
        self.roam = self.cheap = self.less = self.evil = 0          # evil : 1 = piochée pour Sinister Six, 2 = jouée aussi
        self.due, self.spot = 0, 0                                  # Iron Patriot : tour et lieu à gagner pour la réduction
        self.fog = False                                            # tirée au hasard dans un deck (Arishem, District X), jamais piochée : personne ne sait ce que c'est
        self.shown = False                                          # dévoilée dans sa main (Iceman, Galactus First Steps, Red Hulk)
        self.seen = False                                           # déjà vue par les deux joueurs (jouée, défaussée, dévoilée)
        self.stole = False                                          # a déjà volé de la puissance
        self.revealed = self.silenced = self.created = self.moved = self.displaced = self.mordo = self.used = False

    @property
    def cost(self):
        return max(0, self.base + self.cost_mod)

    @property
    def skill(self):
        """Sort : pas de puissance, banni juste après son effet."""
        return "skill" in self.d.rules

    @property
    def is_ongoing(self):
        return self.t.is_ongoing and not self.silenced

    def has(self, rule):
        return not self.silenced and (rule in self.t.rules or any(rule in t.rules for t in self.trio if self.t.key == "redonslaught"))

    def copy(self):
        c = Card.__new__(Card)
        for s in Card.__slots__:
            setattr(c, s, getattr(self, s))
        return c

    def __repr__(self):
        return f"{self.d.name}({self.cost}/{self.perm})"


class Acc:
    """Accumulateur des effets continus."""
    __slots__ = ("g", "add", "neg", "times", "side", "mult", "auras", "front", "tax", "twice")

    def __init__(self, g):
        self.g, self.add, self.neg, self.auras = g, {}, {}, ([], [])
        self.side = [[0, 0], [0, 0], [0, 0]]
        self.tax = [0, 0]                                           # Gorgon : surcoût des cartes créées
        self.mult = [[1, 1], [1, 1], [1, 1]]
        self.front = {c.uid for l in range(3) for p in (0, 1) if g.shield(p) for c in g.board[l][p][:2]}
        # Hospice : tout ce que la puissance de ces cartes a gagné ou perdu compte double tant qu'elles y sont
        self.twice = {c.uid for l in range(3) if g.at(l, "hospice") for p in (0, 1) for c in g.board[l][p] if c.revealed}
        for l in range(3):
            for p in (0, 1):
                for c in g.board[l][p]:
                    safe = c.uid in self.front
                    v = c.perm - c.root + (c.cut if safe else 0)
                    if safe and c.revealed and not c.skill and c.cut:       # Luke Cage : les pertes, passées ou à venir, sont en pause
                        self.add[c.uid], self.neg[c.uid] = c.cut, -c.cut
                    if c.uid in self.twice and not c.skill and v and not (v < 0 and (c.has("no_reduce") or safe)):
                        self.add[c.uid] = self.add.get(c.uid, 0) + v
                        if c.cut and not safe:
                            self.neg[c.uid] = c.cut

    def card(self, c, v):
        if v < 0 and (c.has("no_reduce") or c.uid in self.front):
            return
        if v > 0 and c.has("double_up"):                            # Superior Iron Man
            v *= 2
        if c.uid in self.twice:
            v *= 2
        if v < 0:
            self.neg[c.uid] = self.neg.get(c.uid, 0) - v
        self.add[c.uid] = self.add.get(c.uid, 0) + v

    def power(self, c):
        return c.perm + self.add.get(c.uid, 0)

    def total(self, l, p):
        s = sum(self.power(c) for c in self.g.board[l][p] if c.revealed)
        return (s + self.side[l][p]) * self.mult[l][p]


class Game:
    def __init__(self, deck0, deck1, seed=None, locations=None):
        self.rng = Rng(seed)
        self._uid = self._seq = 0
        self.dirty, self._cache = True, None
        self.turn, self.nest, self.resolving = 0, 0, False
        self.deck = [[self.new_card(k, p) for k in d] for p, d in enumerate((deck0, deck1))]
        self.roster = [z[:] for z in self.deck]                     # les 12 cartes de départ, dans l'ordre de la liste
        self.shots, self.again, self.loader = [[], []], [0, 0], [False, False]     # Thanos Fractured Frontier, Invisible Woman First Steps
        self.stones = [0, 0]                                        # Infinity Stones jouées, un bit par pierre
        self.grave = [[], []]                                       # cartes détruites et pas revenues
        self.evil = [0, 0]                                          # personnages encore à marquer pour Sinister Six
        self.asleep = []                                            # (carte, jouée ?) face cachée jusqu'à la fin : Supergiant, Malekith
        self.own_lost, self.viruses, self.last_moved = [0, 0], [0, 0], [None, None]
        self.made_cost, self.full_turns, self.thieves = [0, 0], [0, 0], [0, 0]      # Gambit, Speed, Deacon Frost
        self.idle, self.multi, self.reveals = [0, 0], [0, 0], [0, 0]        # tours de suite avec de l'énergie en trop, tours à 2 cartes ou plus, Révélations jouées
        self.swan, self.glided, self.glides = [0, 0], [0, 0], [0, 0]        # Black Swan : dernier tour gratuit ; Aunt May : tour d'un déplacement choisi ; cartes déplaçables jouées
        self.disc_turns, self.disc_mark, self.lost_at = [0, 0], [0, 0], [0, 0]      # tours avec défausse, le dernier ; lieux où l'on a perdu une carte, un bit chacun
        self.pull, self.sling = [(0, 0), (0, 0)], [(0, 0), (0, 0)]          # (tour, lieu) : Hellion attire, Web Sling fait partir
        self.prev_last = [None, None]                               # dernier personnage joué au tour précédent (Triton)
        self.made_n = [0, 0]                                        # cartes créées jouées (The Grand Design)
        self.judge = [False, False]                                 # Arishem était dans le deck
        self.max_energy = [0, 0]                                    # énergie en plus à chaque tour
        for d in self.deck:
            keys = [c.d.key for c in d]
            if len(keys) != 12 or len(set(keys)) != 12 or any(c.d.token for c in d):
                raise ValueError("un deck = 12 cartes différentes, sans jeton")
            if "thanos" in keys:
                from .carddefs import STONES
                for k in STONES:
                    d.append(self.new_card(k, d[0].owner))
                    d[-1].created = True
            if "agamotto" in keys:
                for k in ("temporal", "winds", "bolts", "images"):
                    d.append(self.new_card(k, d[0].owner))
                    d[-1].created = True
            if "arishem" in keys:                           # 12 cartes différentes entre elles, parfois identiques à une carte du deck
                from .carddefs import POOL
                o = d[0].owner
                self.judge[o] = True
                for k in self.rng.sample(POOL, 12):
                    d.append(self.new_card(k, o))
                    d[-1].created = d[-1].fog = True
            if "kang" in keys:                              # il sort du jeu, ses 4 versions le remplacent
                from .carddefs import KANGS
                o = d[0].owner
                d.remove(next(c for c in d if c.d.key == "kang"))
                for k in self.rng.sample(KANGS, 4):
                    d.append(self.new_card("kang", o))
                    d[-1].created, d[-1].t = True, CARDS[k]
            self.rng.shuffle(d)
            d.sort(key=lambda c: "opening_hand" in c.d.rules)       # le dessus du deck est à la fin
        for p in (0, 1):
            self.choose(p)
            self.unlock(p)
        self.hand, self.discarded, self.staged = [[], []], [[], []], [[], []]
        self.board = [[[], []] for _ in range(3)]                   # board[lieu][joueur]
        self.locs = [LOCATIONS[k] for k in (locations or self.sample_locs(DRAFT))]
        self.open, self.loc_mark = [False] * 3, [0] * 3
        self.loc_used = [[0, 0] for _ in range(3)]                  # effets uniques des lieux déjà utilisés (ou tour où l'on y a joué)
        self.held, self.bargain, self.bargain_turn = [None, None], [None, None], -9         # Sanctum Infinitum, Fractured Frontier
        self.drawn_last, self.redraw, self.opening = [None, None], [False, False], [[], []]   # Time Theater, Sacred Timeline
        self.doze = -9                                              # Lemuria : tour où rien ne se révèle
        self.turn = 0
        self.energy, self.next_energy = [0, 0], [0, 0]
        self.passed, self.resolving = [False, False], False
        self.played_here = [[0, 0] for _ in range(3)]
        self.played_last_turn = [0, 0]
        self.unspent = [0, 0]
        self.last_played = [None, None]
        self.next_fx = [[], []]
        self.flags = {}
        self.moved_turn = -9
        self.discard_count, self.moved_count = [0, 0], [0, 0]
        self.destroyed_count = self.destroyed_power = 0
        self.fuel = MAX_REVEALS
        self.priority = self.rng.randrange(2)
        self.cubes, self.pending, self.snapped = 1, 0, [False, False]
        self.done, self.winner, self.retreated = False, None, None
        for p in (0, 1):
            for _ in range(3):
                self.draw(p)
            self.opening[p] = self.hand[p][:]
        for p in (0, 1):
            if any(c.d.key == "dormammu" for c in self.roster[p]):
                self.create_in_hand("ritual1", p)
            if any(c.d.key == "shangchirings" for c in self.roster[p]):
                self.create_in_hand("tenrings", p)
        self.start_turn()

    # ================= cartes et zones =================
    def new_card(self, key, owner):
        self._uid += 1
        return Card(CARDS[key], owner, self._uid)

    def copy_card(self, c, owner):
        """Copie avec sa puissance et son coût actuels."""
        self._uid += 1
        x = c.copy()
        if x.numbed:
            x.silenced = x.numbed = False
        x.uid, x.owner, x.created = self._uid, owner, True
        x.loc, x.revealed, x.displaced, x.quick, x.surged, x.evil, x.gift = -1, False, False, -9, False, 0, False
        x.fog = x.shown = False
        x.seq = 0                                       # la copie, elle, n'a pas encore été jouée
        return x

    def fresh_copy(self, c, owner):
        x = self.new_card(c.d.key, owner)
        x.created = True
        if c.d.key == "kang":
            x.t = c.t
        return x

    def pick_loc(self, pool):
        """Un lieu au hasard, selon sa rareté."""
        x = self.rng.randrange(sum(WEIGHT[k] for k in pool))
        for k in pool:
            x -= WEIGHT[k]
            if x < 0:
                return k

    def sample_locs(self, pool):
        """3 lieux différents."""
        out = []
        for _ in range(3):
            out.append(self.pick_loc([k for k in pool if k not in out]))
        return out

    def at(self, l, key):
        return self.live(l) and self.locs[l].key == key

    def anywhere_at(self, key):
        return any(self.at(l, key) for l in range(3))

    def cap(self, l):
        """Places par joueur."""
        return 1 if self.at(l, "space_throne") else SLOTS

    def numb(self, l, c):
        """Deep Space : la capacité est coupée tant que la carte est là."""
        if self.at(l, "deep_space") and not c.silenced:
            c.silenced = c.numbed = self.dirty = True

    def wake_text(self, c):
        if c.numbed:
            c.silenced, c.numbed, self.dirty = False, False, True

    def numb_all(self):
        """Après un changement de lieu ou de texte."""
        for l in range(3):
            for p in (0, 1):
                for c in self.revealed(l, p):
                    if self.at(l, "deep_space"):
                        self.numb(l, c)
                    else:
                        self.wake_text(c)

    def choose(self, p):
        """Zombie Galacti choisit 6 autres cartes de son deck au début de la partie."""
        r = self.roster[p]
        if any("chooser" in c.d.rules for c in r):
            pool = [c for c in r if "chooser" not in c.d.rules and not c.skill]
            for c in r:
                c.chosen = False
            for c in self.rng.sample(pool, min(6, len(pool))):
                c.chosen = True

    def unlock(self, p):
        """Avant la partie : High Evolutionary donne un texte aux cartes qui n'en ont pas, Thanos Fractured Frontier prépare ses tirs."""
        r = self.roster[p]
        self.loader[p] = any("loader" in c.d.rules for c in r)
        if any("unlocker" in c.d.rules for c in r):
            from .carddefs import EVOLVED
            for c in r:
                if c.d.key in EVOLVED:
                    c.t = CARDS[EVOLVED[c.d.key]]
        for c in r:
            if c.d.key == "hulkling":
                self.crown(c)
            if c.d.key == "sinistersix":
                self.evil[p] = 6

    def crown(self, c):
        """Emperor Hulkling prend le texte d'une carte à 6 au hasard."""
        from .carddefs import SIXES
        c.t = CARDS[self.rng.choice(SIXES)]

    def can_draw(self, p):
        return len(self.hand[p]) < MAX_HAND and not any(c.has("no_draw") for c in self.hand[p])

    def draw(self, p):
        d = self.deck[p]
        if self.redraw[p] and self.drawn_last[p] is not None and self.can_draw(p):       # Time Theater
            self.redraw[p] = False
            self.to_hand(self.copy_card(self.drawn_last[p], p))
            return
        if not d or not self.can_draw(p):
            return
        i = len(d) - 1
        if self.turn < 2:
            while i > 0 and "draw_turn_2" in d[i].d.rules:
                i -= 1
        self.draw_at(p, i)

    def draw_at(self, p, i):
        """Pioche la carte n° i du deck."""
        if self.can_draw(p):
            self.hand[p].append(self.deck[p].pop(i))
            self.drawn(self.hand[p][-1])
            self.dirty = True

    def drawn(self, c):
        """Quickdraw : actif le tour où la carte est piochée, ou le suivant si les cartes sont en train de se révéler."""
        c.fog = False
        c.quick = self.turn + (self.resolving or self.turn == 0)
        self.drawn_last[c.owner] = c
        if self.evil[c.owner] and not c.created and not c.skill and c.d.key != "sinistersix":
            c.evil = 1
            self.evil[c.owner] -= 1
        if self.turn and not c.skill and c.perm >= 6:
            for a in self.allies(c.owner):
                if a.t.key == "shadowdd" and not a.silenced:
                    self.buff(a, 2)
        o = self.deck[1 - c.owner]
        if c.t.key == "copycat" and o:
            c.t = o[0].t                                # la dernière carte du deck adverse
        if self.turn and not c.skill:
            for a in self.allies(c.owner):
                if a.t.key == "jubileess" and not a.silenced:
                    self.gain(c, self.power(a))
        if self.turn:
            for a in self.allies(c.owner):
                if a.t.key == "namorita" and not a.silenced and len(self.board[a.loc][a.owner]) == 1:
                    c.cost_mod -= 1
        if c.t.key == "punisherwm":                     # marque un de tes lieux vides : n = lieu + 1
            ls = [l for l in range(3) if not self.board[l][c.owner]] if self.turn else [0, 1, 2]
            c.n = self.rng.choice(ls) + 1 if ls else 0
        self.next_spell(c, True)

    def next_spell(self, c, fresh=False):
        """Nico Minoru change de sort au hasard ; aucun ne revient avant que les 7 soient passés. fresh : seulement si elle n'en a pas."""
        if c.t.key == "nicominoru" and not c.silenced and not (fresh and c.spell):
            left = [s for s in range(1, 8) if not c.past >> s & 1]
            if not left:
                c.past = 1 << c.spell
                left = [s for s in range(1, 8) if s != c.spell]
            c.spell = self.rng.choice(left)
            c.past |= 1 << c.spell

    def surge(self, p):
        if self.deck[p]:
            x = self.deck[p][-1]
            x.cost_mod, x.surged = x.cost_mod - 1, True
            self.gain(x, 1)

    def run_text(self, c, x):
        """Prend le texte de la carte x et joue sa Révélation. Profondeur limitée : des copies peuvent se copier entre elles."""
        t = c.t = x.t
        c.spell, c.past = x.spell, x.past
        self.draw_trio(c)
        self.dirty = True
        if t.on_reveal and self.nest < 6:
            self.nest += 1
            t.on_reveal(self, c)
            self.nest -= 1

    def draw_trio(self, c):
        """Red Onslaught tire ses 3 textes quand il arrive en jeu."""
        if c.t.key == "redonslaught" and not c.trio:
            from .carddefs import ONGOINGS
            c.trio = tuple(CARDS[k] for k in self.rng.sample(ONGOINGS, 3))
            self.dirty = True

    def to_hand(self, c):
        """Ajoute une carte qui ne vient pas de ton deck. Perdue si la main est pleine."""
        h = self.hand[c.owner]
        if c in self.discarded[c.owner]:
            self.discarded[c.owner].remove(c)
        if len(h) >= MAX_HAND:
            return False
        c.fog = False
        c.gift = c.gift or (c.created and not c.seq)
        c.loc, c.revealed, c.moved, c.displaced, c.used, c.roam = -1, False, False, False, False, 0
        h.append(c)
        self.next_spell(c, True)
        self.dirty = True
        for a in self.allies(c.owner):
            if a.t.on_hand_add and not a.silenced:
                a.t.on_hand_add(self, a)
        return True

    def bounce(self, c):
        """Reprend en main une carte en jeu. Elle reste là si la main est pleine."""
        if len(self.hand[c.owner]) >= MAX_HAND:
            return False
        self.remove(c)
        self.to_hand(c)
        if c.t.key == "kittypryde" and not c.silenced:
            self.gain(c, 1)
        if c.t.key == "boomerang" and not c.silenced:
            for _ in range(4):
                pool = [x for x in self.hand[1 - c.owner] if not x.skill]
                if pool:
                    self.steal(c, [self.rng.choice(pool)], 1)
        return True

    def create_in_hand(self, key, p):
        c = self.new_card(key, p)
        c.created = True
        return self.to_hand(c)

    def shuffle_in(self, key, p, n):
        for _ in range(n):
            c = self.new_card(key, p)
            c.created = True
            self.deck[p].insert(self.rng.randint(0, len(self.deck[p])), c)
        self.dirty = True                               # Darkhawk compte les cartes du deck

    def free(self, l, p):
        """Places libres : un déplacement prévu en libère une au départ et en réserve une à l'arrivée."""
        return 0 if self.gone(l) else self.cap(l) - len(self.board[l][p]) + len(self.leaving(l, p)) - sum(1 for _, to in self.staged[p] if to == l)

    def leaving(self, l, p):
        """Rang, sur le lieu, des cartes dont le départ est prévu ce tour."""
        go = [c for c, to in self.staged[p] if isinstance(to, int) and 0 <= to < 3]
        return [k for k, c in enumerate(self.board[l][p]) if c in go] if go else []

    def can_add(self, l, p):
        return len(self.board[l][p]) < self.cap(l) and self.can_swap(l, p)

    def can_swap(self, l, p):
        """Une carte de p sur ce lieu peut laisser sa place à une autre."""
        return (len(self.board[l][p]) <= self.cap(l) and not (self.at(l, "miniaturized_lab") and 3 <= self.turn <= 5) and not self.gone(l) and not self.has_rule(l, "lock_here")
                and not self.no_add())

    def no_add(self):
        """Stardust : on ne pose une carte qu'en la jouant ou en la déplaçant."""
        return any(self.has_rule(k, "no_add") for k in range(3))

    def gone(self, l):
        """Lieu détruit par Galactus : plus de cartes, plus de puissance."""
        return self.open[l] and self.locs[l].key == "destroyed"

    def place(self, c, l):
        """Ajoute une carte déjà révélée, sans la « jouer » ni déclencher sa Révélation."""
        if not self.can_add(l, c.owner):
            return False
        if c in self.discarded[c.owner]:
            self.discarded[c.owner].remove(c)
        c.loc, c.revealed, c.seen = l, True, True
        self._seq += 1
        c.seq = self._seq
        self.board[l][c.owner].append(c)
        self.dirty = True
        self.draw_trio(c)
        self.numb(l, c)
        return True

    def place_random(self, c):
        locs = [l for l in range(3) if self.can_add(l, c.owner)]
        return bool(locs) and self.place(c, self.rng.choice(locs))

    def spawn(self, key, owner, l, perm=None):
        if self.can_add(l, owner):
            c = self.new_card(key, owner)
            c.created = True
            if perm is not None:
                self.set_power(c, perm, True)
            self.place(c, l)
            return c

    def remove(self, c):
        self.board[c.loc][c.owner].remove(c)
        self.wake_text(c)
        self.dirty = True

    # ================= requêtes =================
    def on_board(self, c):
        return c.loc >= 0 and c in self.board[c.loc][c.owner]

    def revealed(self, l, p):
        return [c for c in self.board[l][p] if c.revealed]

    def allies(self, p):
        return [c for l in range(3) for c in self.board[l][p] if c.revealed]

    def in_play(self):
        """Toutes les cartes révélées, dans l'ordre de révélation."""
        return sorted(self.allies(0) + self.allies(1), key=lambda c: c.seq)

    def others_here(self, c):
        return [x for x in self.board[c.loc][c.owner] if x.revealed and x is not c]

    def played_cards(self, p):
        """Cartes jouées ce tour, révélées ou non."""
        return [c for c, to in self.staged[p] if to is None]

    def hand_size(self, p):
        """Pendant la planification, les cartes posées comptent encore : l'adversaire ne doit rien deviner."""
        return len(self.hand[p]) + (0 if self.resolving else len(self.played_cards(p)))

    def live(self, l):
        """Lieu révélé, et pas mis en sommeil par Snowguard Hawk."""
        return self.open[l] and self.flags.get("mute", -9) < self.turn

    def has_rule(self, l, rule, sides=(0, 1)):
        if self.live(l) and rule in self.locs[l].rules:
            return True
        for p in sides:
            for c in self.board[l][p]:
                if rule in self.rules_of(c) and c.revealed and not c.silenced and (
                        not c.t.is_ongoing or self.loc_mult(l)):
                    return True
        return False

    def rules_of(self, c):
        """Super-Skrull a aussi les règles continues d'en face, sauf les protections personnelles de Colossus."""
        if c.t.key == "redonslaught":
            return {r for t in c.trio for r in t.rules}
        if c.t.key != "superskrull":
            return c.t.rules
        return {r for x in self.allies(1 - c.owner) if x.is_ongoing and x.t.key not in ("superskrull", "moonstone")
                for r in self.rules_of(x)} - {"indestructible", "no_reduce", "immovable"}

    def shield(self, p):
        return any(self.has_rule(l, "shield_front", (p,)) for l in range(3))

    def loc_mult(self, l):
        return self.locs[l].ongoing_mult if self.live(l) else 1

    def ongoing_times(self, c):
        """Citadelle, puis les autres Onslaught d'ici : 1 -> 2 fois, 2 -> 6 (2 + 4, le premier double la copie mais pas
        l'inverse), 3 -> 18."""
        k = sum(o is not c and o.revealed and not o.silenced and "extra_ongoing_here" in self.rules_of(o)
                for o in self.board[c.loc][c.owner])
        return self.loc_mult(c.loc) * (2 * 3 ** (k - 1) if k else 1)

    def cost(self, c):
        v = c.base + c.cost_mod
        if c.t.cost_fn and not c.silenced:
            v += c.t.cost_fn(self, c)
        for l in range(3):
            if self.live(l) and self.locs[l].cost_mod:
                v += self.locs[l].cost_mod(self, c)
        if self.bargain_turn == self.turn and self.bargain[c.owner] is c:       # Fractured Frontier
            v -= 2
        v = max(0, v - (c.less == self.turn))
        if self.flags.get("sandman") == self.turn and v < 6:
            v += 1
        if c.created and v < 6:
            v = min(6, v + self._acc().tax[c.owner])
        for src, t, n in self._acc().auras[c.owner]:
            for _ in range(n):
                v = t.cost_aura(self, src, c, v)
        if c.has("double_up") and v < c.base:           # Superior Iron Man
            v = max(0, 2 * v - c.base)
        if c.mordo and self.turn < 6:
            v = 6
        if self.flags.get("wave", -9) >= self.turn:
            v = min(v, 4)
        if c.cheap == self.turn or (c.base == 1 and self.swan[c.owner] >= self.turn):
            v = 0
        for p in (0, 1):                                # Mobius M. Mobius a le dernier mot
            if any(self.has_rule(l, "fixed_costs", (p,)) for l in range(3)):
                v = min(v, c.base) if p == c.owner else max(v, c.base)
        return v

    def _acc(self):
        if self.dirty:
            acc = Acc(self)
            worst = [0, 0]
            late, auras = {}, ({}, {})                   # par joueur et par texte : le même effet s'additionne
            for l in range(3):
                if self.live(l) and self.locs[l].ongoing:
                    self.locs[l].ongoing(self, l, acc)
                for p in (0, 1):
                    for c in self.board[l][p]:
                        if c.revealed and not c.silenced and c.t.is_ongoing:
                            n = self.ongoing_times(c)
                            texts = [c.t] if c.t.key != "moonstone" else [
                                a.t for a in self.board[l][p] if a is not c and a.revealed and a.is_ongoing and a.base <= 3
                                and a.t.key != "moonstone"]
                            if c.t.key == "superskrull":
                                texts = [t for a in self.allies(1 - p) if a.is_ongoing and a.t.key not in ("superskrull", "moonstone")
                                         for t in (a.trio if a.t.key == "redonslaught" else [a.t])]
                            if c.t.key == "redonslaught":
                                texts = c.trio
                            for t in texts:
                                if t.key == "ironman" and n:             # un effet « double » répété n fois : x 2n
                                    acc.mult[l][p] = min(1 << 16, acc.mult[l][p] * 2 * n)
                                elif t.ongoing:
                                    for _ in range(n):
                                        t.ongoing(self, c, acc)
                                if t.key == "gorgon":
                                    acc.tax[1 - p] += n
                                if t.ongoing_late:
                                    k = (p, t.key, c.uid if t.key in ("omegared", "ajax", "captaincarter", "jackflag", "diamondback") else 0)     # Omega Red dépend de son lieu
                                    late[k] = (c, t, late.get(k, (c, t, 0))[2] + n)
                                    if t.key == "scorpionbnd":
                                        worst[p] = max(worst[p], n)
                                if t.cost_aura and n:
                                    auras[p][t.key] = (c, t, auras[p].get(t.key, (c, t, 0))[2] + n)
            acc.auras = tuple(list(a.values()) for a in auras)
            for c, t, n in late.values():
                if t.key == "scorpionbnd":
                    # les Scorpion s'additionnent : x2 seul, x3 à deux, le tout fois n avec Onslaught (x4, x6)
                    acc.times = n + worst[c.owner]
                    n = int(n > 0)
                for _ in range(n):
                    t.ongoing_late(self, c, acc)
            for l in range(3):
                if self.live(l) and self.locs[l].ongoing_late:
                    self.locs[l].ongoing_late(self, l, acc)
            self._cache, self.dirty = acc, False
        return self._cache

    def power(self, c):
        return self._acc().power(c) if c.loc >= 0 else c.perm

    def loc_power(self, l, p):
        if self.gone(l):
            return 0
        if any(self.has_rule(k, "split_power", (p,)) for k in range(3)):      # The Living Tribunal
            ls = [k for k in range(3) if not self.gone(k)]
            return sum(self._acc().total(k, p) for k in ls) // len(ls)
        return self._acc().total(l, p)

    def margin(self, l, p):
        """Avance de p sur le lieu (> 0 = il le gagne)."""
        d = self.loc_power(l, p) - self.loc_power(l, 1 - p)
        return -d if self.has_rule(l, "inverted") else d

    def leader(self):
        """2 lieux sur 3, puis puissance totale, sinon None."""
        w = tot = 0
        for l in range(3):
            if self.at(l, "cancun"):
                continue
            m = self.margin(l, 0)
            w += (m > 0) - (m < 0)
            tot += self.loc_power(l, 0) - self.loc_power(l, 1)
        v = w or tot
        return None if v == 0 else (0 if v > 0 else 1)

    # ================= effets =================
    def buff(self, c, v):
        if v < 0 and c.has("no_reduce"):
            return
        self.gain(c, v)

    def sheltered(self, c):
        """Au premier rang, sous la protection de Luke Cage."""
        return c.loc >= 0 and c in self.board[c.loc][c.owner][:2] and self.shield(c.owner)

    def gain(self, c, v):
        """Change la puissance de base, où que soit la carte. Les sorts n'en ont pas."""
        if not c.skill:
            more = 0
            if v > 0:
                more = 2 * c.has("empowered")
                if c.revealed and self.on_board(c):
                    more += sum(x.t.key == "venus" and not x.silenced for x in self.allies(c.owner))
                if c.has("double_up") and c.revealed and self.on_board(c):         # Superior Iron Man
                    more += v + more
            c.perm = max(-CAP, min(CAP, c.perm + v + more))
            c.cut += max(0, -v)                         # pertes cumulées, pour Scorpion Brand New Day
            self.dirty = True
            if v > 0 and c.t.key == "clea" and not c.silenced and (self.on_board(c) or c in self.hand[c.owner]):
                self.create_in_hand("flamesfaltine", c.owner)
            if v > 0 and c.t.key == "submariner" and not c.silenced and (self.on_board(c) or c in self.hand[c.owner]):
                from .carddefs import POOL
                x = self.new_card(self.rng.choice([k for k in POOL if CARDS[k].cost == 1 and k != "submariner" and "skill" not in CARDS[k].rules]), c.owner)   # jamais lui-même, pour éviter les boucles
                x.created = True
                if self.to_hand(x):
                    self.gain(x, v + more)

    def double(self, c):
        """Double la puissance de c, base et bonus déjà reçus."""
        if not c.skill:
            c.times = min(CAP, c.times * 2)
        self.buff(c, c.perm)

    def set_power(self, c, v, root=False):
        """Fixe la puissance de c. root : v devient aussi sa puissance de base ; sinon changer la base ensuite n'y fait plus rien."""
        c.perm, c.cut = v, 0
        c.root, c.times = v, int(root)                  # perm - root : tout ce qu'elle a gagné ou perdu depuis
        self.dirty = True

    def set_root(self, c, v):
        """Change la puissance de base : les bonus, les pertes et les doublements déjà reçus s'appliquent de nouveau."""
        c.perm = max(-CAP, min(CAP, c.perm + c.times * (v - c.root)))
        if c.times:
            c.root = v
        self.dirty = True

    def steal(self, c, targets, v):
        """c vole v à chaque cible : il gagne ce qu'elles ont vraiment perdu."""
        got = 0
        for x in targets:
            if self.sheltered(x):
                continue
            old = x.perm
            self.buff(x, -v)
            got += old - x.perm
        if got > 0:
            self.thief(c)
            self.buff(c, got)

    def thief(self, c):
        if not c.stole:
            c.stole = True
            self.thieves[c.owner] += 1

    def merged(self, c, x):
        """x vient de fusionner dans c, qui a déjà gagné sa puissance."""
        for y in (c, x):
            if y.t.key == "peniparker" and not y.silenced:
                self.next_energy[y.owner] += 1
        if c.t.key == "strangesupreme" and not c.silenced:
            self.buff(c, 2)
        if c.t.key == "manspider" and not c.silenced:
            self.double(c)

    def swap_deck(self, c, least=-99):
        """Échange une carte en jeu contre un personnage au hasard du deck, de coût `least` ou plus, qui fait sa Révélation
        (Lockjaw, Apocalypse, Blink)."""
        d, l = self.deck[c.owner], c.loc
        pool = [x for x in d if not x.skill and x.base >= least]
        if pool and self.can_swap(l, c.owner):          # Professor X et Stardust : rien n'entre
            x = self.rng.choice(pool)
            d.remove(x)
            self.remove(c)
            c.loc, c.revealed, c.shown = -1, False, False
            d.insert(self.rng.randint(0, len(d)), c)
            self.place(x, l)
            self.trigger_reveal(x)

    def muster(self, p, l):
        """Sinister Six : les 6 personnages EVIL sont joués, elle les absorbe et arrive sur le lieu du dernier."""
        six = next((x for x in self.roster[p] if x.d.key == "sinistersix"), None)
        if six is None or six.silenced or six.owner != p or not (six in self.hand[p] or six in self.deck[p] or self.on_board(six)):
            return
        band = [x for x in self.allies(p) if x.evil == 2 and x is not six]           # Morph peut être devenu Sinister Six
        if sum(x not in band and x is not six for x in self.board[l][p]) >= SLOTS or self.gone(l) or self.has_rule(l, "lock_here") or self.no_add():
            return
        for z in (self.hand[p], self.deck[p]):
            if six in z:
                z.remove(six)
        for x in band + [six] * self.on_board(six):
            self.remove(x)
        six.loc = -1
        self.place(six, l)
        self.buff(six, sum(x.perm for x in band))
        for x in band:
            self.merged(six, x)

    def transform(self, c, key):
        c.d = c.t = CARDS[key]
        self.set_power(c, c.d.power, True)
        c.base, c.cost_mod, c.silenced, c.numbed = c.d.cost, 0, False, False
        if c.revealed and self.on_board(c):
            self.numb(c.loc, c)
        self.dirty = True

    def destroy(self, targets):
        """Destruction simultanée, puis déclencheurs dans l'ordre. Renvoie les cartes détruites."""
        hit, was, dull = [], [], set()                  # dull : sans capacité au moment d'être détruites
        for c in targets:
            if (self.on_board(c) and not c.has("indestructible") and not self.guarded(c)
                    and not (c.base in (1, 6) and any(self.has_rule(l, "guard_ends", (c.owner,)) for l in range(3)))
                    and not self.has_rule(c.loc, "protect_here") and not self.has_rule(c.loc, "lock_here")):
                hit.append((c, self.power(c)))
        for c, pw in hit:
            was.append((c, c.loc, c.owner))
            if c.silenced:
                dull.add(c.uid)
            self.remove(c)
            c.died = self.turn
            self.lost_at[c.owner] |= 1 << c.loc
            self.own_lost[c.owner] += 1
            self.destroyed_count += 1
            self.destroyed_power = max(-CAP, min(CAP, self.destroyed_power + pw))
        for c, _ in hit:
            if c.t.on_destroy and c.revealed and not c.silenced and c.uid not in dull:
                c.t.on_destroy(self, c)
            if c.t.on_reveal and c.revealed and not c.silenced and c.uid not in dull:
                for o in self.allies(c.owner):
                    if o is not c and o.t.key == "firehair" and not o.silenced:
                        self.echo(o, c)
        for c, _ in hit:
            if not self.on_board(c) and c not in self.hand[c.owner]:
                self.grave[c.owner].append(c)
        for c, l, p in was:
            for a in self.allies(p):
                if a.t.key == "zombievenom" and a is not c and not a.silenced:
                    self.horde(p, 3, a.loc)
                elif a.t.key == "weaponx" and a is not c and not a.silenced:
                    a.n += 1
                    self.buff(a, 1 + (a.n - 1) // 3)
            a = next((x for x in self.hand[p] + self.deck[p] if x.t.key == "angel" and not x.silenced), None)
            if a is not None and self.can_add(l, p):    # Angel la remplace, sans être jouée
                (self.hand[p] if a in self.hand[p] else self.deck[p]).remove(a)
                self.place(a, l)
        return [c for c, _ in hit]

    def guarded(self, c):
        """Soul Stone : Thanos ne peut être ni défaussé ni détruit."""
        return c.d.key == "thanos" and any(self.has_rule(l, "guard_thanos", (c.owner,)) for l in range(3))

    def echo(self, c, x):
        """Firehair utilise la Révélation de x, puis retrouve son texte. Cosmo bloque, Wong répète."""
        if self.nest < 6 and self.on_board(c) and not self.has_rule(c.loc, "no_reveal_here"):
            n, t = self.repeats(c), x.t
            old, c.t = c.t, t
            c.spell, c.past = x.spell, x.past
            self.nest, self.dirty = self.nest + 1, True
            for _ in range(n):
                if self.fuel <= 0 or not self.on_board(c) or c.t is not t:
                    break
                self.fuel -= 1
                t.on_reveal(self, c)
            self.nest -= 1
            if c.t is t:
                c.t = old
            self.dirty = True

    def discard(self, p, cards):
        """Défausse simultanée, puis déclencheurs."""
        cards = [] if self.anywhere_at("tokyo") else [c for c in cards if not self.guarded(c)]
        for c in cards:
            self.hand[p].remove(c)
            self.discarded[p].append(c)
            self.discard_count[p] += 1
            c.seen = True
        if cards and self.disc_mark[p] != self.turn:    # Colonel America
            self.disc_mark[p] = self.turn
            self.disc_turns[p] += 1
        self.dirty = True
        for c in cards:
            if c.t.on_discard and not c.silenced:
                c.t.on_discard(self, c)
            for o in self.allies(p):
                if o is not c and o.t.on_any_discard and not o.silenced:
                    o.t.on_any_discard(self, o, c)

    def move(self, c, l, quiet=False):
        if not self.on_board(c) or l == c.loc or self.gone(l) or len(self.board[l][c.owner]) >= self.cap(l) or c.has("immovable") or self.at(c.loc, "island_prison") or self.pinned(c):
            return False
        src = c.loc
        self.remove(c)
        c.loc = l
        self.board[l][c.owner].append(c)
        self.dirty = True
        if quiet:
            return True
        self.moved_turn = c.went = self.turn
        self.moved_count[c.owner] += 1
        self.last_moved[c.owner] = (c, src)
        if self.resolving and self.sling[c.owner] == (self.turn, src):       # Web Sling : la première qui part d'ici
            self.sling[c.owner] = (0, 0)
            self.buff(c, 1)
        if c.revealed:
            self.numb(l, c)
            if c.t.on_move and not c.silenced:
                c.t.on_move(self, c, src)
            for p in (0, 1):
                for o in self.revealed(l, p):
                    if o is not c and o.t.on_arrival and not o.silenced:
                        o.t.on_arrival(self, o, c)
            for o in self.in_play():
                if o is not c and o.t.on_any_move and not o.silenced and self.on_board(o) and self.on_board(c):
                    o.t.on_any_move(self, o, c)
        if c.loc == l and self.live(l) and self.locs[l].on_arrival and self.on_board(c):
            self.locs[l].on_arrival(self, l, c)
        return True

    def pinned(self, c):
        """Mercury d'en face retient les cartes de son lieu."""
        return self.has_rule(c.loc, "pin_foes", (1 - c.owner,))

    def mobile(self, c):
        """Carte « déplaçable »."""
        return c.has("move_once") or c.has("move_always") or c.has("move_twice")

    def bonus(self, p):
        """Énergie bonus de p, en début de tour : tout ce qui dépasse le numéro du tour."""
        return max(0, self.energy[p] - self.turn)

    def borrow(self, c, t):
        """Rama-Tut utilise la Révélation du texte t, puis retrouve le sien."""
        if self.fuel > 0 and self.on_board(c) and self.nest < 6:
            old, c.t = c.t, t
            self.fuel -= 1
            self.nest, self.dirty = self.nest + 1, True
            t.on_reveal(self, c)
            self.nest -= 1
            if c.t is t:
                c.t = old
            self.dirty = True

    def move_random(self, c):
        locs = [l for l in range(3) if l != c.loc and not self.gone(l) and len(self.board[l][c.owner]) < self.cap(l)]
        return bool(locs) and self.move(c, self.rng.choice(locs))

    def switch_side(self, c):
        o = 1 - c.owner
        if len(self.board[c.loc][o]) >= self.cap(c.loc):
            return False
        self.remove(c)
        c.owner = o
        self.board[c.loc][o].append(c)
        if c.revealed:
            self.numb(c.loc, c)
        return True

    def destroy_locations(self, ls):
        """Les cartes y sont détruites, avec leurs effets ; celles qui sont indestructibles disparaissent sans effet."""
        ls = [l for l in ls if not self.gone(l)]
        for l in ls:
            self.set_location(l, "destroyed")
        self.destroy([c for l in ls for p in (0, 1) for c in self.board[l][p]])
        for l in ls:
            for p in (0, 1):
                for c in self.board[l][p][:]:
                    self.remove(c)

    def set_location(self, l, key):
        self.locs[l], self.open[l], self.loc_mark[l], self.loc_used[l] = LOCATIONS[key], True, self.turn, [0, 0]
        self.dirty = True
        self.numb_all()
        if self.locs[l].on_open and self.live(l):
            self.locs[l].on_open(self, l)

    def random_location(self, l):
        used = {x.key for x in self.locs}
        self.set_location(l, self.pick_loc([k for k in DRAFT if k not in used]))

    def trigger_reveal(self, c):
        self._trigger(c)
        if c.skill and self.on_board(c):                # un sort est banni après son effet, avant ce qui réagit aux cartes jouées
            self.remove(c)

    def repeats(self, c):
        """Wong, ses copies et Kamar-Taj s'additionnent : 1 -> 2 fois, 2 -> 4, 3 -> 6."""
        k = int(self.live(c.loc) and "repeat_reveal_here" in self.locs[c.loc].rules)
        if c.base == 1:                                 # Joaquin Torres
            k += sum(self.ongoing_times(w) for w in self.others_here(c) if not w.silenced and "repeat_ones_here" in self.rules_of(w))
        k += sum(self.ongoing_times(w) for w in self.others_here(c) + [c] if not w.silenced and "repeat_reveal_here" in self.rules_of(w))
        return 2 * k or 1

    def _trigger(self, c):
        if not c.t.on_reveal or c.silenced or not self.on_board(c) or self.has_rule(c.loc, "no_reveal_here"):
            return
        # Le nombre est fixé ici : si Wong est détruit par la première répétition, la suite a quand même lieu.
        for _ in range(self.repeats(c)):
            if self.fuel <= 0 or not self.on_board(c) or not c.t.on_reveal:
                return
            self.fuel -= 1
            c.t.on_reveal(self, c)

    # ================= déroulement =================
    @property
    def last_turn(self):
        keys = [self.locs[l].key for l in range(3) if self.open[l]]
        return 4 if "tva" in keys and self.turn <= 4 else 5 if "sandcastle" in keys and self.turn <= 5 else 7 if "limbo" in keys else 6

    def start_turn(self):
        self.turn += 1
        if self.pending:
            self.cubes, self.pending = self.cubes * 2 ** self.pending, 0
        if self.turn == 3:
            self.max_energy = [e + j for e, j in zip(self.max_energy, self.judge)]
        self.energy = [max(0, self.turn + self.max_energy[p] + self.next_energy[p]) for p in (0, 1)]
        self.next_energy = [0, 0]
        self.passed = [False, False]
        self.played_here = [[0, 0] for _ in range(3)]
        self.fuel = MAX_REVEALS
        self.dirty = True
        # La priorité est fixée avant la révélation du lieu et la pioche, et ne bouge plus du tour.
        ld = self.leader()
        self.priority = self.rng.randrange(2) if ld is None else ld
        self.numb_all()
        for l in range(3):
            if self.live(l) and self.locs[l].start_turn:
                self.locs[l].start_turn(self, l)
        l = self.turn - 1
        if l < 3 and self.open[l] and sum(self.open) < self.turn:       # Quake a échangé un lieu révélé et un lieu caché
            l = self.open.index(False)
        if l < 3 and not self.open[l]:
            self.set_location(l, self.locs[l].key)
        for p in (0, 1):
            for c in self.hand[p] + self.deck[p]:
                self.next_spell(c)
        for p in (0, 1):
            if self.turn == 2:
                self.deck[p].sort(key=lambda c: "draw_turn_2" in c.d.rules)
            self.draw(p)
        if any(self.at(l, "fractured_frontier") and self.loc_mark[l] == self.turn for l in range(3)):
            self.bargain_turn, self.bargain = self.turn, [h[-1] if h else None for h in self.hand]
        for c in self.in_play():
            if c.t.start_turn and not c.silenced:
                c.t.start_turn(self, c)
        self.dirty = True

    def _move_targets(self, c):
        """Où la carte peut aller d'elle-même, ou avec l'aide d'une Madame Web du lieu (une carte par tour chacune)."""
        own = self._own_targets(c)
        if self.at(c.loc, "island_prison") or self.pinned(c):
            return []
        if c.revealed and not c.has("immovable") and len(own) < 2:
            row = self.board[c.loc][c.owner]
            webs = sum(x is not c and x.revealed and not x.silenced and "web" in self.rules_of(x) for x in row) + (self.sling[c.owner] == (self.turn, c.loc))
            if webs > sum(1 for x, to in self.staged[c.owner] if to in (0, 1, 2) and x in row and to not in self._own_targets(x)):
                return [l for l in range(3) if l != c.loc]
        return own

    def _own_targets(self, c):
        if c.has("immovable") or not c.revealed:
            return []
        if (c.has("move_always") or (c.has("move_once") and not c.moved) or (c.has("move_twice") and c.n < 2) or c.roam in (-1, self.turn)
                or self.flags.get("loose") == (self.turn, c.loc)
                or (self.turn == 5 and self.at(c.loc, "jean_grey_school"))
                or (c.t.key in ("miek", "thanosff") and not c.silenced and c.mark == self.turn - 1)
                or (c.d.key == "capsshield" and any(a.t.key == "samwilson" and not a.silenced for a in self.allies(c.owner)))):
            t = {0, 1, 2}
        else:
            t = {l for l in range(3) if self.live(l) and self.locs[l].key == "new_york" and self.turn == 6}
            if self.flags.get("cloak", (0, 0))[0] == self.turn:
                t.add(self.flags["cloak"][1])
            if self.pull[c.owner][0] == self.turn:
                t.add(self.pull[c.owner][1])
        return sorted(t - {c.loc})

    def anywhere(self, p):
        """War Machine : aucun interdit de lieu."""
        return any(self.has_rule(l, "play_anywhere", (p,)) for l in range(3))

    def limited(self, p):
        """Invisible Woman & Namor Doomsday au premier rang : l'adversaire ne joue que 2 cartes par tour."""
        return any(c.revealed and not c.silenced and self.loc_mult(l) and "limit_two" in self.rules_of(c)
                   for l in range(3) for c in self.board[l][1 - p][:2])

    def sweep(self):
        """Widow's Kiss se détruit dès que son côté est plein."""
        for l in range(3):
            for p in (0, 1):
                r = self.revealed(l, p)
                if len(r) >= SLOTS:
                    k = [c for c in r if c.t.key == "widowskiss" and not c.silenced]
                    if k:
                        self.destroy(k)
        self.numb_all()
        self.fill()

    def fill(self):
        """Lieux qui récompensent un côté plein, ou exactement 2 cartes."""
        for l in range(3):
            if not self.live(l):
                continue
            key = self.locs[l].key
            if key in ("raft", "white_hot_room", "sacred_timeline", "abbey"):
                if self.loc_used[l][0]:
                    continue
                for p in (self.priority, 1 - self.priority):
                    n = len(self.revealed(l, p))
                    if n == 2 if key == "abbey" else n >= SLOTS:
                        self.loc_used[l][0] = 1
                        if key == "abbey":
                            self.draw(p)
                        elif key == "raft":
                            from .carddefs import POOL
                            c = self.new_card(self.rng.choice([k for k in POOL if CARDS[k].cost == 6]), p)
                            c.created, c.cost_mod = True, -6
                            self.to_hand(c)
                        elif key == "white_hot_room":
                            self.max_energy[p] += 3
                        else:
                            for c in self.opening[p]:
                                self.to_hand(self.fresh_copy(c, p))
                        break
            elif key == "sanctum_infinitum":
                for p in (0, 1):
                    c = self.held[p]
                    if c is not None and len(self.revealed(l, p)) >= SLOTS:
                        self.held[p] = None
                        if c in self.discarded[p] and self.to_hand(c):
                            self.gain(c, 5)
            elif key == "lady_of_saints":
                for p in (0, 1):
                    if len(self.revealed(l, p)) >= SLOTS:
                        from .locations import _symbiote
                        _symbiote(self, l, p)

    def can_play(self, p, c, l):
        if self.free(l, p) <= 0:
            return False
        if self.anywhere(p):
            return True
        if (c.t.can_play and not c.silenced and not c.t.can_play(self, c, l)):
            return False
        if c.has("free_entry") or (c.d.key == "thanos" and any(self.has_rule(k, "thanos_free", (p,)) for k in range(3))):
            return True
        for s in range(3):                              # tout doit être joué sur ce lieu
            if s != l and ((self.at(s, "avengers_compound") and self.turn == 5) or (self.at(s, "pet_mansion") and self.loc_mark[s] == self.turn)):
                return False
        loc = self.locs[l]
        if self.live(l) and loc.can_play and not loc.can_play(self, l, c):
            return False
        return not (self.has_rule(l, "lock_here") or self.has_rule(l, "no_own_play_here", (p,))
                    or (self.has_rule(l, "no_big_here") and self.cost(c) >= 4))

    def legal_actions(self, p, snap=True):
        if not (self.done or self.passed[p]) and self.anywhere_at("ego"):       # Ego joue à la place des joueurs
            return [END_TURN] + ([SNAP] * (not self.snapped[p]) + [RETREAT] * self.may_flee()) * snap
        return self.options(p, snap)

    def may_flee(self):
        return not (self.turn > 5 and self.anywhere_at("mount_vesuvius"))

    def ego(self, p):
        """Ego pose des cartes au hasard tant qu'il en reste une jouable."""
        while self.anywhere_at("ego"):
            plays = [a for a in self.options(p, False) if a < END_TURN]
            if not plays:
                break
            self.play(p, self.rng.choice(plays))

    def options(self, p, snap):
        if self.done or self.passed[p]:
            return []
        out = []
        first = not self.played_cards(p)
        single = not first and not self.anywhere(p) and any(self.has_rule(l, "one_card", (p,)) for l in range(3))           # Electro
        single = single or (not first and not self.anywhere(p) and any(self.at(l, "parker_industries") and self.loc_mark[l] == self.turn for l in range(3)))
        single = single or (len(self.played_cards(p)) >= 2 and self.limited(p) and not self.anywhere(p))
        here = [l for l in range(3) if first and self.has_rule(l, "first_here") and not self.anywhere(p)]                    # Jean Grey
        for i, c in enumerate(self.hand[p]):
            if not single and c.ban != self.turn and self.cost(c) <= self.energy[p]:
                ls = [l for l in range(3) if self.can_play(p, c, l)]
                out += [i * 3 + l for l in [l for l in ls if l in here] or ls]
        out.append(END_TURN)
        if snap:
            if not self.snapped[p]:
                out.append(SNAP)
            if self.may_flee():
                out.append(RETREAT)
        moving = {c.uid for c, to in self.staged[p] if to in (0, 1, 2)}
        used = {c.uid for c, to in self.staged[p] if to == ACTIVATE}
        for s in range(3):
            for k, c in enumerate(self.board[s][p]):
                if c.uid not in moving:
                    out += [MOVE0 + (s * 4 + k) * 3 + l for l in self._move_targets(c) if self.free(l, p) > 0]
        for s in range(3):
            for k, c in enumerate(self.board[s][p]):
                if c.t.on_activate and c.revealed and not c.silenced and not c.used and c.uid not in used:
                    out.append(ACTIVATE0 + s * 4 + k)
        return out

    def act(self, p, a):
        """Chacun planifie de son côté ; tout se résout quand les deux ont fini."""
        if a not in self.legal_actions(p):
            raise ValueError(f"action illégale {a} pour le joueur {p}")
        if a == END_TURN:
            self.ego(p)
            self.passed[p] = True
            if all(self.passed):
                self.resolve()
                self.advance()
        elif a == SNAP:
            self.snapped[p] = True
            self.pending += 1
        elif a == RETREAT:
            self.done, self.winner, self.retreated = True, 1 - p, p
        elif a >= ACTIVATE0:
            s, k = divmod(a - ACTIVATE0, 4)
            self.staged[p].append((self.board[s][p][k], ACTIVATE))
        elif a >= MOVE0:
            slot, l = divmod(a - MOVE0, 3)
            self.staged[p].append((self.board[slot // 4][p][slot % 4], l))
        else:
            self.play(p, a)

    def play(self, p, a):
        i, l = divmod(a, 3)
        c = self.hand[p][i]
        self.energy[p] -= self.cost(c)
        self.hand[p].pop(i)
        c.loc, c.displaced = l, False
        self.board[l][p].append(c)
        self.staged[p].append((c, None))

    def sleeping(self, l, p):
        """Cartes face cachée jusqu'à la fin de la partie, de ce côté du lieu."""
        return [c for c, _ in self.asleep if not c.revealed and c in self.board[l][p]]

    def _hide(self, p, c):
        """Supergiant : la carte jouée ne se révèle pas ce tour-ci."""
        if len(self.board[c.loc][p]) > SLOTS:
            self.remove(c)
            self.to_hand(c)
        else:
            self.asleep.append((c, True))

    def wake(self, final=True):
        """Fin de partie : les cartes endormies se révèlent, celles du joueur prioritaire d'abord, dans l'ordre où elles ont été posées."""
        while self.asleep:
            z, self.asleep = self.asleep, []
            if not final:                               # après Lemuria : celles de Dark Dimension et de Malekith dorment encore
                keep = lambda x: not x[1] or self.at(x[0].loc, "dark_dimension")
                self.asleep, z = [x for x in z if keep(x)], [x for x in z if not keep(x)]
            z = sorted(z, key=lambda x: x[0].owner != self.priority)
            for c, played in z:
                if c.revealed or not self.on_board(c):
                    continue
                if played:
                    self._reveal(c.owner, c)
                else:                                   # Malekith : posée, pas « jouée »
                    self._seq += 1
                    c.revealed, c.seq, c.seen = True, self._seq, True
                    self.dirty = True
                    self.draw_trio(c)
                    self.numb(c.loc, c)
                    self.trigger_reveal(c)
            if not final:
                break

    def horde(self, p, v, at):
        """Horde +v : la Zombie Horde de p, posée à 0 sur un autre lieu que `at` la première fois."""
        find = lambda: next((a for a in self.allies(p) if a.d.key == "zombiehorde"), None)
        if find() is None:
            locs = [l for l in range(3) if l != at and self.can_add(l, p)]
            if locs:
                self.spawn("zombiehorde", p, self.rng.choice(locs))
        x = find()
        if x is not None and v:
            self.buff(x, v)
        return x

    def _reveal(self, p, c):
        where = c.loc
        if len(self.board[where][p]) > SLOTS:           # la carte qui devait lui laisser sa place n'est pas partie
            self.remove(c)
            self.to_hand(c)
            return
        fx, self.next_fx[p] = self.next_fx[p], []
        if c.skill:                                     # Lockjaw attend le prochain personnage
            self.next_fx[p] = [x for x in fx if x[0] == "lockjaw"]
            fx = [x for x in fx if x[0] != "lockjaw"]
        for key, v in fx:
            if NEXT_FX[key][0] == "avant":
                NEXT_FX[key][1](self, c, v)
        self._seq += 1
        c.revealed, c.seq, c.seen = True, self._seq, True
        self.dirty = True
        self.draw_trio(c)
        for o in self.allies(p):
            if o is not c and o.t.before_reveal and not o.silenced:
                o.t.before_reveal(self, o, c)
        self.numb(where, c)
        if self.at(where, "proscenium") or (self.at(where, "josies") and self.played_here[where][p] >= 2):
            self.buff(c, 2)
        from .carddefs import STONES
        if c.d.key in STONES:
            self.stones[p] |= 1 << STONES.index(c.d.key)
        if self.loader[p] and c.quick == self.turn and not c.created:      # Quickdraw : Thanos charge un tir
            left = [s for s in range(6) if s not in self.shots[p]]                  # toujours un tir différent
            if left:
                self.shots[p].append(self.rng.choice(left))
        self.reveals[p] += c.d.on_reveal is not None or (c.d.key == "kang" and c.t.on_reveal is not None)
        self.glides[p] += self.mobile(c)
        if c.d.key == "virus":
            self.viruses[p] += 1
            self.dirty = True
        self.trigger_reveal(c)
        for key, v in fx:
            if NEXT_FX[key][0] == "après" and self.on_board(c):
                NEXT_FX[key][1](self, c, v)
        if not c.displaced:
            for o in self.in_play():
                if o is not c and o.t.after_play and not o.silenced and self.on_board(o):
                    o.t.after_play(self, o, c, p, where)
            if self.live(where) and self.locs[where].clones:
                self.locs[where].clones(self, where, c, p)
            elif self.on_board(c) and c.loc == where and self.live(where) and self.locs[where].after_play:
                self.locs[where].after_play(self, where, c)
            for l in range(3):                          # Asteroid M attire les cartes à 3 et 4
                if self.at(l, "asteroid_m") and c.base in (3, 4) and self.on_board(c) and c.loc != l:
                    self.move(c, l)
        if c.surged:
            c.surged = False
            self.surge(p)
        for o in self.hand[p] + self.allies(p):
            if o.t.key == "galactusfs" and not o.silenced and o is not c and not o.n and not c.skill:
                o.n = c.uid                             # son héraut : un personnage, et les deux joueurs le voient
                if o in self.hand[p]:
                    o.seen = o.shown = True
        self.last_played[p] = c
        if c.created:
            self.made_cost[p] += c.cost
            self.made_n[p] += 1
        if c.evil == 1:
            c.evil = 2
            if sum(x.evil == 2 for x in self.roster[p]) == 6:
                self.muster(p, c.loc if self.on_board(c) and c.owner == p else where)

    def resolve(self):
        self.resolving = self.dirty = True
        for p in (0, 1):
            for c in self.played_cards(p):
                self.played_here[c.loc][p] += 1
                if self.at(c.loc, "brooklyn_bridge"):
                    self.loc_used[c.loc][p] = self.turn
        if self.doze == self.turn - 1:                  # Lemuria : les cartes du tour précédent d'abord
            self.wake(False)
        for p in (self.priority, 1 - self.priority):
            for c, to in self.staged[p]:
                if to is None:
                    if self.on_board(c):                # sauf si son lieu vient d'être détruit
                        self._hide(p, c) if self.turn in (self.flags.get("veil"), self.doze) or self.at(c.loc, "dark_dimension") or self.has_rule(c.loc, "hide_here", (p,)) else self._reveal(p, c)
                elif not self.on_board(c) or c.owner != p:
                    pass
                elif to == ACTIVATE:                # ni Cosmo ni Wong n'agissent sur Activate
                    if c.t.on_activate and not c.silenced:
                        c.used = True
                        c.t.on_activate(self, c)
                elif self.move(c, to):
                    c.moved = True
                    self.glided[p] = self.turn
                    c.n += c.has("move_twice")
                self.sweep()
        for c in self.in_play():                        # un sort posé sans être révélé (ressuscité, par exemple)
            if c.skill:
                self.remove(c)
        for p in (0, 1):
            self.full_turns[p] += self.energy[p] == 0
            self.idle[p] = self.idle[p] + 1 if self.energy[p] > 0 else 0
            self.multi[p] += len(self.played_cards(p)) >= 2
        for l in range(3):                              # fin de tour : lieux d'abord...
            if self.live(l) and self.locs[l].end_turn:
                self.locs[l].end_turn(self, l)
        for c in self.in_play():                        # ... puis cartes, dans l'ordre de révélation
            for _ in range(1 + self.again[c.owner]):
                if c.t.end_turn and not c.silenced and self.on_board(c):
                    c.t.end_turn(self, c)
        for p in (self.priority, 1 - self.priority):    # Galactus First Steps et Red Hulk grandissent aussi en main
            for c in self.hand[p][:]:
                if c.t.key in ("galactusfs", "redhulk", "evohulk", "blackcat", "makkari") and not c.silenced:
                    for _ in range(1 + self.again[p]):
                        if c in self.hand[p]:
                            old = c.perm
                            c.t.end_turn(self, c)
                            if c.perm != old and c.t.key in ("galactusfs", "redhulk"):   # l'autre joueur le voit grandir
                                c.seen = c.shown = True
        for c in self.in_play():                        # les Objectifs se vérifient après les fins de tour, une fois par carte
            if c.t.objective and not c.silenced and not c.used and self.on_board(c) and c.t.objective(self, c):
                c.used = True
        for p in (0, 1):                                # Iron Patriot
            for c in list(self.hand[p]):
                if c.due == self.turn and self.margin(c.spot, p) > 0:
                    c.cost_mod -= 3
        self.sweep()
        self.played_last_turn = [len(self.played_cards(p)) for p in (0, 1)]
        self.unspent, self.again = self.energy[:], [0, 0]
        for p in (0, 1):
            self.next_fx[p] = [x for x in self.next_fx[p] if x[0] != "kidomega"]        # « ce tour-ci »
            self.prev_last[p] = next((c for c in reversed(self.played_cards(p)) if not c.skill), None)
        self.staged = [[], []]
        self.resolving, self.dirty = False, True

    def advance(self):
        if self.turn < self.last_turn:
            self.start_turn()
            return
        self.resolving = True
        self.flags["mute"], self.dirty = -9, True
        self.numb_all()                                 # les lieux reprennent leur effet pour le résultat final
        self.wake()
        for p in (self.priority, 1 - self.priority):
            for c in [x for x in self.deck[p] if x.t.key == "mbaku" and not x.silenced]:
                ls = [l for l in range(3) if self.can_add(l, p)]
                if ls:
                    low = min(self.loc_power(l, p) for l in ls)
                    l = self.rng.choice([l for l in ls if self.loc_power(l, p) == low])
                    self.deck[p].remove(c)
                    self.place(c, l)
        for c in sorted(self.in_play(), key=lambda c: c.owner != self.priority):
            if c.t.game_end and not c.silenced and self.on_board(c):
                c.t.game_end(self, c)
        self.cubes *= 2 ** (self.pending + 1)           # la mise double au dernier tour
        self.pending = 0
        self.done, self.winner = True, self.leader()

    # ================= recherche =================
    def clone(self, seed=None):
        g = Game.__new__(Game)
        g.__dict__.update(self.__dict__)
        m = {}

        def one(c):
            if c is None:
                return None
            if c.uid not in m:
                m[c.uid] = c.copy()
            return m[c.uid]

        for k in ("deck", "hand", "discarded", "roster", "grave", "opening"):
            setattr(g, k, [[one(c) for c in z] for z in getattr(self, k)])
        g.board = [[[one(c) for c in s] for s in loc] for loc in self.board]
        g.staged = [[(one(c), to) for c, to in z] for z in self.staged]
        for k in ("last_played", "held", "bargain", "drawn_last", "prev_last"):
            setattr(g, k, [one(c) for c in getattr(self, k)])
        g.loc_used = [x[:] for x in self.loc_used]
        g.redraw = self.redraw[:]
        g.asleep = [(one(c), x) for c, x in self.asleep]
        g.last_moved = [x and (one(x[0]), x[1]) for x in self.last_moved]
        g.next_fx = [x[:] for x in self.next_fx]
        g.played_here = [x[:] for x in self.played_here]
        g.flags = dict(self.flags)
        g.shots = [x[:] for x in self.shots]
        for k in ("locs", "open", "loc_mark", "energy", "next_energy", "passed", "snapped", "played_last_turn", "unspent",
                  "discard_count", "moved_count", "max_energy", "again", "loader", "stones", "evil", "made_cost", "made_n", "swan", "glided", "glides", "disc_turns", "disc_mark", "lost_at", "pull", "sling", "idle", "multi", "reveals", "full_turns", "thieves", "own_lost", "viruses"):
            setattr(g, k, getattr(self, k)[:])
        g.rng = Rng(seed)
        if seed is None:
            g.rng.s = self.rng.s
        g.dirty, g._cache = True, None
        return g

    def determinize(self, p, seed):
        """Copie où tout ce que p ne voit pas est retiré ou rebattu : pas de triche en recherche.
        Suppose que p connaît la liste du deck adverse, pas sa main."""
        g = self.clone(seed)
        o = 1 - p
        played = g.played_cards(o)
        for c in played:
            g.board[c.loc][o].remove(c)
            c.loc = -1
        known = [c for c in g.hand[o] + played if c.shown or c.d.key == "widowsbite" or (c.d.key == "sentinel" and c.created)]   # p sait qu'elles sont là
        z = [(i, c) for i, (c, _) in enumerate(g.asleep) if c.owner == o and not c.revealed and g.on_board(c)]
        at = [(c.loc, g.board[c.loc][o].index(c)) for _, c in z]    # p voit leur place, pas ce que c'est
        pool = [c for c in g.hand[o] + played + g.deck[o] if c not in known] + [c for _, c in z]
        n, k = len(g.hand[o]) + len(played) - len(known), len(z)
        g.rng.shuffle(pool)
        g.hand[o], g.deck[o], g.staged[o] = known + pool[:n], pool[n + k:], []
        for _, c in z:
            c.loc = -1
        for c, (i, _), (l, j) in zip(pool[n:n + k], z, at):
            c.loc = l
            g.board[l][o][j], g.asleep[i] = c, (c, g.asleep[i][1])
        self.hide_evil(g, o, pool)
        for c in pool + known + g.deck[p]:                          # p ne sait pas quel sort Nico Minoru a dans une main ou un deck cachés
            c.spell = c.past = 0
        rng, g.rng = g.rng, Rng(seed ^ 0x5DEECE66D)                 # un tirage à part : la suite ne dépend pas du nombre de ces cartes
        from .carddefs import POOL
        for c in pool:                                              # une carte créée dans une main ou un deck cachés : p sait qu'elle existe, pas laquelle
            if c.created and not c.seen and not c.d.token and c.d.key not in ("sentinel", "kang"):
                self.redo(c, g.rng.choice(POOL))
        g.rng = rng
        if any("chooser" in c.d.rules for c in pool):               # p ne sait pas quelles cartes sont choisies
            g.choose(o)
        g.energy[o], g.passed[o] = max(0, g.turn + g.max_energy[o]), False
        top = g.deck[p][-1].cost if g.deck[p] and any(c.t.key == "monstro" for c in g.hand[p]) else None
        known_top = g.deck[p][-1] if g.deck[p] and any(c.has("see_top") for c in g.allies(p)) else None
        g.rng.shuffle(g.deck[p])
        if known_top is not None:                       # Howard the Duck la montre
            i, top = g.deck[p].index(known_top), None
            g.deck[p][i], g.deck[p][-1] = g.deck[p][-1], g.deck[p][i]
        if top is not None:                             # le coût de Monstro révèle celui de la carte du dessus
            i = g.rng.choice([i for i, c in enumerate(g.deck[p]) if c.cost == top])
            g.deck[p][i], g.deck[p][-1] = g.deck[p][-1], g.deck[p][i]
        for i, c in enumerate(g.deck[p]):                           # ses propres cartes tirées au hasard, pas encore piochées ; Monstro donne le coût de celle du dessus
            if c.fog and c is not known_top:
                last = top is not None and i + 1 == len(g.deck[p])
                self.redo(c, g.rng.choice([k for k in POOL if CARDS[k].cost == c.d.cost] if last else POOL))
        for c in pool:                                  # p ne sait pas quel texte Copycat a pris
            if c.d.key == "copycat" and c.t is not c.d and g.deck[p]:
                c.t = g.deck[p][0].t
            if c.d.key == "hulkling":
                g.crown(c)
            if c.d.key == "kang":                       # ni les textes des Kang adverses, ni le lieu marqué par Punisher War Machine
                from .carddefs import KANGS
                c.t = CARDS[g.rng.choice(KANGS)]
            if c.t.key == "punisherwm":
                c.n = 1 + g.rng.randrange(3)
        seen = {g.locs[l].key for l in range(3) if g.open[l]}
        rest = g.sample_locs([k for k in DRAFT if k not in seen])
        for l in range(3):
            if not g.open[l] and not any(c.d.key == "uatu" for c in self.roster[p]):        # Uatu les montre
                g.locs[l] = LOCATIONS[rest[l]]
        g.dirty = True
        return g

    @staticmethod
    def redo(c, key):
        """La carte cachée devient une autre carte ; ce qui lui est arrivé (bonus, coût, capacité retirée) reste."""
        gain, y = c.perm - c.root if c.times == 1 else 0, Card(CARDS[key], c.owner, c.uid)
        y.created, y.fog, y.gift, y.loc, y.cost_mod, y.silenced = True, c.fog, c.gift, c.loc, c.cost_mod, c.silenced
        y.perm += gain
        for s in Card.__slots__:
            setattr(c, s, getattr(y, s))

    @staticmethod
    def hide_evil(g, o, pool):
        """p sait combien de cartes EVIL restent dans la main adverse, pas lesquelles."""
        n = sum(c.evil == 1 for c in pool)
        for c in pool:
            c.evil = 0
        for c in [c for c in g.hand[o] if c in pool and not c.created and not c.skill and c.d.key != "sinistersix"][:n]:
            c.evil = 1

    def state(self):
        """État complet en entiers, pour comparer avec le moteur Rust."""
        def cs(z):
            return [[c.d.idx, c.t.idx, c.owner, c.loc, c.perm, c.base, c.cost_mod, self.power(c), self.cost(c),
                     int(c.revealed) | c.silenced << 1 | c.created << 2 | c.moved << 3 | c.displaced << 4
                     | c.mordo << 5 | c.used << 6, c.root, c.times, c.spell, c.past] for c in z]
        w = -1 if self.winner is None else self.winner
        return [[self.turn, self.last_turn, *self.energy, *self.next_energy, self.priority, self.cubes, self.pending,
                 self.destroyed_count, self.destroyed_power, *self.discard_count, self.fuel, self.done, w,
                 *(x.idx for x in self.locs), *self.open, *(self.loc_power(l, p) for l in range(3) for p in (0, 1)),
                 *(self.margin(l, 0) for l in range(3)), *(len(x) for x in self.next_fx), self.rng.s >> 1]] \
            + [cs(z) for z in self.hand + self.deck + self.discarded + [s for l in self.board for s in l]]
