"""Moteur de règles. Aucune dépendance."""
import random
from .carddefs import CARDS
from .locations import LOCATIONS

MAX_HAND, SLOTS, LAST_TURN = 7, 4, 6
# Actions : 0..20 = jouer la carte de main i sur le lieu l (i*3+l)
END_TURN, SNAP, RETREAT = 21, 22, 23
N_ACTIONS = 24


class Card:
    __slots__ = ("d", "owner", "uid", "perm", "cost_mod", "loc", "revealed", "silenced")

    def __init__(self, d, owner, uid):
        self.d, self.owner, self.uid = d, owner, uid
        self.perm, self.cost_mod = d.power, 0
        self.loc, self.revealed, self.silenced = -1, False, False

    @property
    def cost(self):
        return max(0, self.d.cost + self.cost_mod)

    @property
    def is_ongoing(self):
        return self.d.is_ongoing and not self.silenced

    def copy(self):
        c = Card.__new__(Card)
        for s in Card.__slots__:
            setattr(c, s, getattr(self, s))
        return c

    def __repr__(self):
        return f"{self.d.name}({self.cost}/{self.perm})"


class Acc:
    """Accumulateur des effets continus."""
    __slots__ = ("add", "side", "mult")

    def __init__(self):
        self.add = {}
        self.side = [[0, 0], [0, 0], [0, 0]]
        self.mult = [[1, 1], [1, 1], [1, 1]]

    def card(self, c, v):
        if v < 0 and "no_reduce" in c.d.rules and not c.silenced:
            return
        self.add[c.uid] = self.add.get(c.uid, 0) + v


class Game:
    def __init__(self, deck0, deck1, seed=None, locations=None):
        self.rng = random.Random(seed)
        self._uid = 0
        self.deck = [[self.new_card(k, p) for k in d] for p, d in enumerate((deck0, deck1))]
        for d in self.deck:
            keys = [c.d.key for c in d]
            if len(keys) != 12 or len(set(keys)) != 12 or any(c.d.token for c in d):
                raise ValueError("un deck = 12 cartes différentes, sans jeton")
            self.rng.shuffle(d)
        self.hand = [[], []]
        self.board = [[[], []] for _ in range(3)]       # board[lieu][joueur]
        self.locs = [LOCATIONS[k] for k in (locations or self.rng.sample(list(LOCATIONS), 3))]
        self.open = [False] * 3
        self.turn = 0
        self.energy, self.next_energy = [0, 0], [0, 0]
        self.passed = [False, False]
        self.staged = [[], []]
        self.played_here = [[0, 0] for _ in range(3)]
        self.destroyed_count = self.destroyed_power = 0
        self.priority = self.rng.randrange(2)
        self.cubes, self.pending, self.snapped = 1, 0, [False, False]
        self.done, self.winner, self.retreated = False, None, None
        self.dirty, self._cache = True, None
        for p in (0, 1):
            for _ in range(3):
                self.draw(p)
        self.start_turn()

    # ---------- création / zones ----------
    def new_card(self, key, owner):
        self._uid += 1
        return Card(CARDS[key], owner, self._uid)

    def draw(self, p):
        if self.deck[p] and len(self.hand[p]) < MAX_HAND:
            self.hand[p].append(self.deck[p].pop())

    def to_hand(self, c):
        c.loc, c.revealed, c.silenced = -1, False, False
        if len(self.hand[c.owner]) < MAX_HAND:
            self.hand[c.owner].append(c)
            return True
        return False

    def space(self, l, p):
        return len(self.board[l][p]) < SLOTS

    def _place(self, c, l):
        if not self.space(l, c.owner):
            return False
        c.loc, c.revealed = l, True
        self.board[l][c.owner].append(c)
        self.dirty = True
        return True

    def place_random(self, c):
        locs = [l for l in range(3) if self.space(l, c.owner)]
        return bool(locs) and self._place(c, self.rng.choice(locs))

    def spawn(self, key, owner, l, perm=None):
        """Ajoute une carte déjà révélée (sans déclencher sa Révélation)."""
        if self.space(l, owner):
            c = self.new_card(key, owner)
            if perm is not None:
                c.perm = perm
            self._place(c, l)

    # ---------- requêtes ----------
    def revealed(self, l, p):
        return [c for c in self.board[l][p] if c.revealed]

    def allies(self, p):
        return [c for l in range(3) for c in self.board[l][p] if c.revealed]

    def others_here(self, c):
        return [x for x in self.board[c.loc][c.owner] if x.revealed and x is not c]

    def has_rule(self, l, rule, sides=(0, 1)):
        return any(rule in c.d.rules and c.revealed and not c.silenced
                   for p in sides for c in self.board[l][p])

    def ongoing_times(self, c):
        """Combien de fois s'applique le Continu de c (Onslaught, Citadelle)."""
        n = 1 + sum("extra_ongoing_here" in o.d.rules and not o.silenced for o in self.others_here(c))
        return n * (self.locs[c.loc].ongoing_mult if self.open[c.loc] else 1)

    def cost(self, c):
        v = c.cost + (c.d.cost_fn(self, c) if c.d.cost_fn else 0)
        for l in range(3):
            if self.open[l] and self.locs[l].cost_mod:
                v += self.locs[l].cost_mod(self)
        return max(0, v)

    def _acc(self):
        if self.dirty:
            acc = Acc()
            for l in range(3):
                if self.open[l] and self.locs[l].ongoing:
                    self.locs[l].ongoing(self, l, acc)
                for p in (0, 1):
                    for c in self.board[l][p]:
                        if c.d.ongoing and c.revealed and not c.silenced:
                            for _ in range(self.ongoing_times(c)):
                                c.d.ongoing(self, c, acc)
            self._cache, self.dirty = acc, False
        return self._cache

    def power(self, c):
        return c.perm + (self._acc().add.get(c.uid, 0) if c.loc >= 0 else 0)

    def loc_power(self, l, p):
        acc = self._acc()
        s = sum(c.perm + acc.add.get(c.uid, 0) for c in self.board[l][p] if c.revealed)
        return (s + acc.side[l][p]) * acc.mult[l][p]

    def leader(self):
        """(vainqueur actuel ou None). 2 lieux sur 3, puis puissance totale."""
        w, tot = 0, 0
        for l in range(3):
            d = self.loc_power(l, 0) - self.loc_power(l, 1)
            w += (d > 0) - (d < 0)
            tot += d
        v = w or tot
        return None if v == 0 else (0 if v > 0 else 1)

    # ---------- effets ----------
    def buff(self, c, v):
        if v < 0 and "no_reduce" in c.d.rules and not c.silenced:
            return
        c.perm += v
        self.dirty = True

    def destroy(self, targets):
        """Destruction simultanée, puis déclencheurs. Renvoie les cartes détruites."""
        hit = []
        for c in targets:
            if c not in self.board[c.loc][c.owner]:
                continue
            if self.has_rule(c.loc, "protect_here"):
                continue
            if "indestructible" in c.d.rules and not c.silenced:
                continue
            hit.append((c, self.power(c)))
        for c, pw in hit:
            self.board[c.loc][c.owner].remove(c)
            self.destroyed_count += 1
            self.destroyed_power += pw
        if hit:
            self.dirty = True
        for c, _ in hit:
            if c.d.on_destroy:
                c.d.on_destroy(self, c)
        return [c for c, _ in hit]

    def trigger_reveal(self, c):
        if not c.d.on_reveal:
            return
        wongs = [w for w in self.others_here(c) + [c]
                 if "repeat_reveal_here" in w.d.rules and not w.silenced]
        for _ in range(1 + sum(self.ongoing_times(w) for w in wongs)):
            if c not in self.board[c.loc][c.owner] or self.has_rule(c.loc, "no_reveal_here"):
                return
            c.d.on_reveal(self, c)

    # ---------- déroulement ----------
    def start_turn(self):
        self.turn += 1
        if self.pending:
            self.cubes, self.pending = self.cubes * 2 ** self.pending, 0
        for p in (0, 1):
            self.energy[p] = self.turn + self.next_energy[p]
        self.next_energy = [0, 0]
        self.passed = [False, False]
        self.staged = [[], []]
        self.played_here = [[0, 0] for _ in range(3)]
        self.dirty = True
        if self.turn <= 3:
            l = self.turn - 1
            self.open[l] = True
            if self.locs[l].on_open:
                self.locs[l].on_open(self, l)
        for p in (0, 1):
            self.draw(p)
        ld = self.leader()
        self.priority = self.rng.randrange(2) if ld is None else ld

    def legal_actions(self, p, snap=True):
        if self.done or self.passed[p]:
            return []
        out = []
        for i, c in enumerate(self.hand[p]):
            if self.cost(c) <= self.energy[p]:
                for l in range(3):
                    if self.space(l, p) and not (self.open[l] and self.locs[l].can_play
                                                 and not self.locs[l].can_play(self, l, c)):
                        out.append(i * 3 + l)
        out.append(END_TURN)
        if snap:
            if not self.snapped[p]:
                out.append(SNAP)
            out.append(RETREAT)
        return out

    def act(self, p, a):
        """Les deux joueurs planifient indépendamment ; tout se résout quand les deux ont fini."""
        if a not in self.legal_actions(p):
            raise ValueError(f"action illégale {a} pour le joueur {p}")
        if a == END_TURN:
            self.passed[p] = True
            if all(self.passed):
                self.resolve()
                self.advance()
        elif a == SNAP:
            self.snapped[p] = True
            self.pending += 1
        elif a == RETREAT:
            self.done, self.winner, self.retreated = True, 1 - p, p
        else:
            i, l = divmod(a, 3)
            c = self.hand[p][i]
            self.energy[p] -= self.cost(c)
            self.hand[p].pop(i)
            c.loc = l
            self.board[l][p].append(c)
            self.staged[p].append(c)

    def resolve(self):
        """Révélations puis effets de fin de tour."""
        for p in (0, 1):
            for c in self.staged[p]:
                self.played_here[c.loc][p] += 1
        for p in (self.priority, 1 - self.priority):
            for c in self.staged[p]:
                c.revealed = True
                self.dirty = True
                self.trigger_reveal(c)
                loc = self.locs[c.loc]
                if self.open[c.loc] and loc.after_reveal and c in self.board[c.loc][p]:
                    loc.after_reveal(self, c.loc, c)
        for p in (self.priority, 1 - self.priority):
            for c in self.allies(p):
                if c.d.end_turn and c in self.board[c.loc][p]:
                    c.d.end_turn(self, c)
        self.staged = [[], []]

    def advance(self):
        if self.turn < LAST_TURN:
            self.start_turn()
        else:
            self.cubes *= 2 ** (self.pending + 1)       # la mise double au dernier tour
            self.pending = 0
            self.done, self.winner = True, self.leader()

    # ---------- recherche ----------
    def clone(self, seed=None):
        g = Game.__new__(Game)
        g.__dict__.update(self.__dict__)
        m = {}
        def cp(cs):
            out = []
            for c in cs:
                if c.uid not in m:
                    m[c.uid] = c.copy()
                out.append(m[c.uid])
            return out
        g.deck, g.hand = [cp(x) for x in self.deck], [cp(x) for x in self.hand]
        g.board = [[cp(s) for s in loc] for loc in self.board]
        g.staged = [cp(x) for x in self.staged]
        g.played_here = [x[:] for x in self.played_here]
        for k in ("locs", "open", "energy", "next_energy", "passed", "snapped"):
            setattr(g, k, getattr(self, k)[:])
        g.rng = random.Random(seed)
        if seed is None:
            g.rng.setstate(self.rng.getstate())
        g.dirty = True
        return g

    def determinize(self, p, seed):
        """Copie où tout ce que p ne voit pas est retiré ou rebattu : pas de triche en recherche.
        Suppose que p connaît la liste du deck adverse, pas sa main."""
        g = self.clone(seed)
        o = 1 - p
        for c in g.staged[o]:
            g.board[c.loc][o].remove(c)
            c.loc = -1
        pool = g.hand[o] + g.staged[o] + g.deck[o]
        n = len(g.hand[o]) + len(g.staged[o])
        g.rng.shuffle(pool)
        g.hand[o], g.deck[o], g.staged[o] = pool[:n], pool[n:], []
        g.energy[o], g.passed[o] = g.turn, False
        g.rng.shuffle(g.deck[p])
        seen = {g.locs[l].key for l in range(3) if g.open[l]}
        rest = g.rng.sample([x for k, x in LOCATIONS.items() if k not in seen], 3)
        for l in range(3):
            if not g.open[l]:
                g.locs[l] = rest[l]
        return g
