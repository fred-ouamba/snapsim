
import random

import numpy as np
import pytest
from snapsim.decks import DECKS
from pysnap import *
from pysnap.carddefs import HOOKS, POOL
from pysnap.locations import DRAFT
from pysnap.env import SnapEnv
from pysnap.engine import MOVE0
from pysnap.agents import RandomAgent, GreedyAgent, play_game


# Stats figées : ces tests vérifient les règles, pas l'équilibrage du moment (qui vit dans cards.json).
FROZEN = {"wolverine": (2, 2), "deathlok": (3, 5), "mrfantastic": (3, 2), "enchantress": (4, 5), "odin": (6, 8), "kazar": (4, 4), "bluemarvel": (5, 3), "mistyknight": (1, 2), "shocker": (2, 3), "cyclops": (3, 4), "thing": (4, 6), "hulk": (6, 12), "greengoblin": (3, -3), "groot": (3, 4), "hazmat": (2, 2), "mrsinister": (2, 2), "mystique": (3, 0), "nightcrawler": (1, 2), "patriot": (3, 1), "rockslide": (3, 3), "rogue": (3, 2), "scorpion": (2, 2), "wolfsbane": (3, 1), "absorbingman": (4, 4), "zabu": (4, 2), "blackpanther": (5, 4), "adamwarlock": (5, 5), "captainmarvel": (4, 5), "quinjet": (1, 2), "shuri": (4, 1), "modok": (5, 8), "crystal": (3, 3), "dracula": (4, 1), "colleenwing": (2, 4), "bucky": (2, 1), "lizard": (2, 5), "colossus": (2, 3), "klaw": (5, 4), "spectrum": (6, 6), "yondu": (1, 2), "punisher": (3, 3), "wintersoldier": (2, 6), "agent13": (1, 2), "apocalypse": (6, 8), "bishop": (3, 1), "blackbolt": (5, 7), "cable": (2, 3), "dagger": (2, 0), "debrii": (3, 3), "devildino": (5, 3), "drstrange": (2, 3), "ghostrider": (4, 3), "ghostspider": (1, 2), "heimdall": (6, 9), "hopesummers": (3, 3), "humantorch": (1, 2), "ironfist": (1, 2), "jeff": (2, 3), "juggernaut": (3, 3), "kraven": (2, 2), "ladysif": (3, 5), "leech": (4, 4), "mantis": (1, 2), "moongirl": (4, 4), "multipleman": (2, 3), "nakia": (3, 3), "okoye": (2, 2), "sandman": (5, 6), "storm": (3, 2), "strongguy": (3, 3), "swarm": (2, 3), "swordmaster": (3, 7), "collector": (2, 2), "viper": (3, 5), "vision": (5, 8), "vulture": (3, 3), "whitequeen": (4, 6), "zero": (1, 3), "infinaut": (6, 20), "sauron": (3, 4), "sinisterclone": (2, 2), "janefosterff": (3, 4)}

@pytest.fixture(autouse=True)
def frozen_stats(monkeypatch):
    for k, (cost, power) in FROZEN.items():
        monkeypatch.setattr(CARDS[k], "cost", cost)
        monkeypatch.setattr(CARDS[k], "power", power)

@pytest.fixture
def g():
    x = Game(DECKS["destroy"], DECKS["ongoing"], 0, ["ruins"] * 3)
    x.open = [True] * 3
    x.hand = [[], []]
    return x

def put(g, key, p=0, l=0):
    g.spawn(key, p, l)
    return g.board[l][p][-1]

def play(g, *cards):
    """cards : (clé, joueur, lieu) ; résout le tour sans passer au suivant."""
    out = []
    g.played_here = [[0, 0] for _ in range(3)]
    for key, p, l in cards:
        c = g.new_card(key, p)
        c.loc = l
        g.board[l][p].append(c)
        g.staged[p].append((c, None))
        out.append(c)
    g.fuel = 300
    g.resolve()
    return out[0]

def keys(g, l=0, p=0):
    return [c.d.key for c in g.board[l][p]]


def test_carnage_deadpool_nova(g):
    put(g, "deadpool"); put(g, "nova")
    c = play(g, ("carnage", 0, 0))
    assert g.power(c) == 2 + 4 + 1 and keys(g) == ["carnage"]
    assert g.hand[0][0].perm == 2 and g.destroyed_count == 2

def test_venom(g):
    put(g, "thing"); put(g, "bucky")
    assert g.power(play(g, ("venom", 0, 0))) == 3 + 6 + 1
    assert keys(g) == ["venom", "wintersoldier"]

def test_wolverine_x23_regenerate(g):
    w, _ = put(g, "wolverine"), put(g, "x23")
    play(g, ("deathlok", 0, 0))
    assert w in g.allies(0) and w.perm == 4 and g.next_energy == [1, 0]

def test_killmonger_both_sides(g):
    put(g, "antman", 1, 2); put(g, "nova", 0, 1); put(g, "thing", 1, 2)
    play(g, ("killmonger", 0, 0))
    assert keys(g, 2, 1) == ["thing"] and keys(g, 1, 0) == []

def test_armor_colossus_protect(g):
    put(g, "armor"); put(g, "deadpool")
    assert g.power(play(g, ("carnage", 0, 0))) == 2 and len(keys(g)) == 3
    put(g, "colossus", 0, 1)
    play(g, ("deathlok", 0, 1))
    assert keys(g, 1) == ["colossus", "deathlok"]

def test_zola_copies_power(g):
    put(g, "thing").perm = 9
    play(g, ("zola", 0, 0))
    assert keys(g) == ["zola"] and g.board[1][0][0].perm == g.board[2][0][0].perm == 9

def test_knull_death(g):
    put(g, "thing"); put(g, "hulk")
    play(g, ("deathlok", 0, 0))
    assert g.power(put(g, "knull", 0, 1)) == 18
    assert g.cost(g.new_card("death", 0)) == 6

def test_sabretooth_attuma(g):
    s = put(g, "sabretooth")
    play(g, ("attuma", 0, 0))
    assert g.hand[0] == [s] and g.cost(s) == 0

def test_ongoing_stack(g):
    put(g, "ironman"); put(g, "thing"); put(g, "mrfantastic", 0, 1)
    assert g.loc_power(0, 0) == (6 + 3) * 2
    put(g, "onslaught")
    assert g.loc_power(0, 0) == (6 + 9 + 3) * 4

def test_antman_captain_warpath_klaw(g):
    a = put(g, "antman"); put(g, "captain"); w = put(g, "warpath"); put(g, "klaw")
    assert g.power(a) == 1 + 4 + 2 and g.power(w) == 5 + 5 + 2
    assert g.loc_power(1, 0) == 6 and g.loc_power(2, 0) == 0

def test_lizard_punisher(g):
    li, pu = put(g, "lizard"), put(g, "punisher")
    for _ in range(4):
        put(g, "squirrel", 1)
    assert g.power(li) == 1 and g.power(pu) == 7

def test_kazar_bluemarvel_namor(g):
    s = put(g, "squirrel"); put(g, "kazar", 0, 1); b = put(g, "bluemarvel", 0, 1); n = put(g, "namor", 0, 2)
    assert g.power(s) == 3 and g.power(b) == 3 and g.power(n) == 13

def test_spectrum_enchantress(g):
    a = put(g, "armor"); t = put(g, "thing", 0, 1)
    play(g, ("spectrum", 0, 0))
    assert a.perm == 5 and t.perm == 6
    i = put(g, "ironman", 1, 1); put(g, "hulk", 1, 1)
    play(g, ("enchantress", 0, 1))
    assert i.silenced and g.loc_power(1, 1) == 12

def test_wong_odin(g):
    put(g, "wong", 0, 1)
    m = play(g, ("medusa", 0, 1))
    assert m.perm == 2 + 3 * 2
    play(g, ("odin", 0, 1))
    assert m.perm == 8 + 3 * 4

def test_cosmo_blocks(g):
    put(g, "cosmo", 1, 1)
    assert play(g, ("medusa", 0, 1)).perm == 2

def test_starlord_gamora_see_hidden_plays(g):
    g.priority = 0
    assert play(g, ("starlord", 0, 0), ("thing", 1, 0)).perm == 6
    assert play(g, ("gamora", 0, 0), ("thing", 1, 1)).perm == 8

def test_misc_reveals(g):
    n = len(g.deck[1])
    play(g, ("yondu", 0, 0), ("sentinel", 0, 0), ("squirrelgirl", 0, 0))
    assert len(g.deck[1]) == n - 1 and g.hand[0][0].d.key == "sentinel"
    assert keys(g, 1) == keys(g, 2) == ["squirrel"]
    play(g, ("elektra", 1, 1), ("whitetiger", 1, 0))
    assert keys(g, 1) == [] and "tiger" in keys(g, 1, 1) + keys(g, 2, 1)

def test_shangchi_ironheart(g):
    put(g, "hulk", 1); put(g, "thing", 1)
    play(g, ("shangchi", 0, 0))
    assert keys(g, 0, 1) == ["thing"]
    c = put(g, "thing", 0, 1)
    play(g, ("ironheart", 0, 2))
    assert c.perm == 9

def test_priority_changes_result(g):
    for prio, left in ((0, []), (1, ["cosmo"])):
        h = g.clone()
        h.priority = prio
        put(h, "deadpool", 1)
        play(h, ("elektra", 0, 0), ("cosmo", 1, 0))
        assert ("deadpool" in keys(h, 0, 1)) == (prio == 1)

def test_locations():
    g = Game(DECKS["reveal"], DECKS["zoo"], 1, ["altar", "citadel", "negative_zone"])
    g.open = [True] * 3
    play(g, ("thing", 0, 0))
    assert keys(g) == [] and g.next_energy[0] == 2
    put(g, "ironman", 0, 1); put(g, "thing", 0, 1)
    assert g.loc_power(1, 0) == 24
    assert g.power(put(g, "colossus", 0, 2)) == 3 and g.power(put(g, "thing", 0, 2)) == 3
    g = Game(DECKS["reveal"], DECKS["zoo"], 1, ["big_house", "elysium", "dream"])
    g.open = [True] * 3
    g.energy[0], g.hand[0] = 9, [g.new_card("thing", 0), g.new_card("odin", 0)]
    assert g.cost(g.hand[0][0]) == 3
    assert {0, 1, 2, 4, 5} <= set(g.legal_actions(0)) and 3 not in g.legal_actions(0)

def test_cubes():
    def new(): return Game(DECKS["destroy"], DECKS["zoo"], 3, ["ruins"] * 3)
    g = new(); g.act(0, SNAP); g.act(1, RETREAT)
    assert g.winner == 0 and g.cubes == 1
    g = new(); g.act(0, SNAP); g.act(0, END_TURN); g.act(1, END_TURN); g.act(1, RETREAT)
    assert g.cubes == 2
    for snaps, want in ((0, 2), (1, 4), (2, 8)):
        g = new()
        for p in range(snaps):
            g.act(p, SNAP)
        while not g.done:
            g.act(0, END_TURN); g.act(1, END_TURN)
        assert g.cubes == want and g.winner is None

def test_every_text_has_an_effect():
    for c in CARDS.values():
        if c.text and not c.token and not c.text.startswith("Début de partie") and c.key != "mbaku":       # voir engine.py
            assert c.rules or any(getattr(c, h) for h in HOOKS), c.key
            assert not c.is_ongoing or c.ongoing or c.ongoing_late or c.cost_aura or c.rules, c.key

def test_no_hidden_information_leak():
    env = SnapEnv(DECKS, seed=5)
    for _ in range(600):
        env.reset(env.rng.sample(POOL, 12), env.rng.sample(POOL, 12))
        done = False
        while not done:
            p = env.player
            o = 1 - p
            ref = env.obs(o)
            a = int(env.rng.choice(np.flatnonzero(env.obs(p)["mask"])))
            t = env.g.turn
            _, _, done = env.step(a)
            if not done and env.g.turn == t:
                new = env.obs(o)
                for k in ref:
                    assert np.array_equal(ref[k], new[k]), k

def test_fuzz_all_cards_and_clone():
    pool, rng = POOL, random.Random(0)
    seen_cards, seen_locs = set(), set()
    for s in range(3000):
        g = Game(rng.sample(pool, 12), rng.sample(pool, 12), s)
        while not g.done:
            for p in (0, 1):
                if g.done or g.passed[p]:
                    continue
                a = rng.choice([x for x in g.legal_actions(p) if x != RETREAT])
                h = g.clone()
                g.act(p, a); h.act(p, a)
                assert repr(g.board) == repr(h.board) and repr(g.hand) == repr(h.hand)
            uids = [c.uid for z in g.hand + g.deck + [x for l in g.board for x in l] for c in z]
            assert len(uids) == len(set(uids))
            assert all(len(h) <= 7 for h in g.hand) and all(len(g.board[l][q]) - len(g.leaving(l, q)) <= 4 for l in range(3) for q in (0, 1))
            assert min(g.energy) >= 0
            assert all(c.owner == p and c.loc == l for l in range(3) for p in (0, 1) for c in g.board[l][p])
            seen_cards |= {c.d.key for c in g.allies(0) + g.allies(1)}
            seen_locs |= {x.key for x, o in zip(g.locs, g.open) if o}
    assert {k for k, c in CARDS.items() if "skill" not in c.rules and k not in ("khonshufull", "khonshuwaxing", "behemoth", "celestial", "infection", "herbie1", "herbie2", "herbie3", "herbie4", "tenringsfree", "umind", "upower", "ureality", "usoul", "uspace", "utime") and k[:3] != "evo"} <= seen_cards and set(DRAFT) - {"seventh_cosmos"} <= seen_locs      # il se remplace lui-même

def test_greedy_beats_random():
    wins = sum(play_game(DECKS["ongoing"], DECKS["ongoing"], GreedyAgent(s), RandomAgent(s), s).winner == 0
               for s in range(60))
    assert wins > 40


# ===================== règles d'ordre =====================
def test_wongs_add_up(g):
    """1 Wong = 2 fois, 2 = 4, 3 = 6 ; Kamar-Taj compte pour un Wong."""
    for n, times in ((1, 2), (2, 4), (3, 6)):
        h = g.clone()
        for _ in range(n):
            put(h, "wong", 0, 1)
        assert play(h, ("medusa", 0, 1)).perm == 2 + 3 * times
    g.set_location(1, "kamar_taj")
    put(g, "wong", 0, 1)
    assert play(g, ("medusa", 0, 1)).perm == 2 + 3 * 4

def test_zola_on_wong_still_repeats(g):
    put(g, "wong"); put(g, "thing")
    play(g, ("zola", 0, 0))
    assert keys(g) == ["zola"] and sorted(keys(g, 1)) == sorted(keys(g, 2)) == ["thing", "wong"]

def test_onslaught_multiplies_with_citadel(g):
    g.set_location(0, "citadel")
    put(g, "mrfantastic"); put(g, "onslaught")
    assert g.loc_power(1, 0) == 12

def test_killmonger_uses_base_cost(g):
    s, d = put(g, "sabretooth"), put(g, "deadpool")
    s.cost_mod, d.cost_mod = -2, -1
    play(g, ("killmonger", 1, 1))
    assert keys(g) == ["sabretooth"]

def test_end_of_turn_locations_then_play_order(g):
    g.set_location(0, "warrior_falls")
    put(g, "attuma"); put(g, "thing"); put(g, "shocker")
    play(g, ("wasp", 1, 2))
    assert keys(g) == ["attuma"] and g.destroyed_count == 2   # Shocker par le lieu, puis The Thing par Attuma

def test_priority_fixed_before_location_opens():
    g = Game(DECKS["zoo"], DECKS["zoo"], 2, ["ruins", "monster_island", "ruins"])
    put(g, "thing", 1, 0)
    g.act(0, END_TURN); g.act(1, END_TURN)
    assert g.priority == 1


# ===================== nouvelles mécaniques =====================
def hand(g, p, *ks):
    g.hand[p] = [g.new_card(k, p) for k in ks]
    return g.hand[p]

def test_discard_package(g):
    a, s = hand(g, 0, "apocalypse", "swarm")
    play(g, ("blade", 0, 0))
    assert [c.d.key for c in g.hand[0]] == ["apocalypse", "swarm", "swarm"] and g.cost(g.hand[0][1]) == 0
    play(g, ("modok", 0, 0))
    assert g.power(put(g, "morbius")) == 8 and a.perm == 12
    assert len(g.hand[0]) == 5 and s in g.discarded[0]
    d = put(g, "dracula", 0, 1)
    g.hand[0] = [a]
    g.turn = 6
    g.advance()
    assert d.perm == 1 + 16

def test_ghostrider_hela(g):
    t, h = hand(g, 0, "thing", "hulk")
    g.discard(0, [t])
    play(g, ("ghostrider", 0, 0))
    assert t in g.board[0][0] and not g.discarded[0]
    g.discard(0, [h])
    play(g, ("hela", 0, 1))
    assert h in g.allies(0)

def test_wolverine_discard(g):
    w, = hand(g, 0, "wolverine")
    g.discard(0, [w])
    assert w in g.allies(0) and w.perm == 4 and not g.discarded[0]

def test_move_actions(g):
    v = put(g, "vulture"); put(g, "kraven", 0, 1)
    assert not [a for a in g.legal_actions(0) if a >= 24]
    play(g, ("cloak", 0, 1))
    g.advance()
    a = 24 + 0 * 3 + 1
    assert a in g.legal_actions(0)
    g.act(0, a)
    assert v.loc == 0 and a not in g.legal_actions(0)
    g.resolve()
    assert v.loc == 1 and v.perm == 7 and g.board[1][0][0].perm == 4
    g.moved_turn = g.turn - 1
    assert g.cost(g.new_card("miles", 0)) == 1

def test_nightcrawler_once(g):
    n = put(g, "nightcrawler")
    g.act(0, 24 + 2)
    g.resolve()
    assert n.loc == 2 and n.moved and not [a for a in g.legal_actions(0) if a >= 24]

def test_heimdall_multiple_man_torch(g):
    t, m = put(g, "humantorch", 0, 1), put(g, "multipleman", 0, 2)
    play(g, ("heimdall", 0, 2))
    assert t.loc == 0 and t.perm == 4 and m.loc == 1 and "multipleman" in keys(g, 2)

def test_ironfist_forge_shuri_zero(g):
    play(g, ("forge", 0, 2), ("shuri", 0, 1), ("thing", 0, 1))
    assert g.board[1][0][1].perm == 12 and g.board[1][0][0].perm == 3
    t = play(g, ("ironfist", 0, 2), ("vulture", 0, 2))
    assert keys(g, 1)[-1] == "vulture" and g.board[1][0][-1].perm == 7
    play(g, ("zero", 0, 0), ("typhoidmary", 0, 0))
    assert g.board[0][0][-1].silenced and g.power(g.board[0][0][0]) == 3

def test_side_switch(g):
    play(g, ("hobgoblin", 0, 0), ("titania", 0, 0), ("wasp", 0, 0))
    assert keys(g, 0, 0) == ["wasp"] and keys(g, 0, 1) == ["hobgoblin", "titania"]

def test_mystique_absorbing_rogue_taskmaster(g):
    play(g, ("ironman", 0, 0), ("mystique", 0, 0), ("thing", 0, 0))
    assert g.loc_power(0, 0) == 24
    r = play(g, ("rogue", 1, 0))
    assert g.loc_power(0, 0) == 12 and g.loc_power(0, 1) == 4
    play(g, ("blackpanther", 0, 1), ("absorbingman", 0, 1), ("taskmaster", 0, 1))
    assert [c.perm for c in g.board[1][0]] == [8, 8, 8]

def test_mystique_absorbing_need_the_card_in_play(g):
    for copy, key in (("mystique", "ironman"), ("absorbingman", "blackpanther")):
        for away in (lambda x: g.destroy([x]), g.remove, g.bounce):         # détruite, bannie ou absorbée, revenue en main
            g.board = [[[], []] for _ in range(3)]
            away(play(g, (key, 0, 0)))
            c = play(g, (copy, 0, 0))
            assert c.t.key == copy
        play(g, (key, 0, 1))
        assert play(g, (copy, 0, 1)).t.key == key                          # toujours en jeu

def test_absorbingman_ignores_a_spent_spell(g):
    spell = next(k for k, d in CARDS.items() if k in POOL and g.new_card(k, 0).skill and d.on_reveal)
    play(g, (spell, 0, 0))
    assert g.last_played[0].d.key == spell and play(g, ("absorbingman", 0, 1)).t.key == "absorbingman"

def test_quantum_realm_changes_the_base_only(g):
    g.locs[0] = LOCATIONS["quantum_realm"]
    def at_quantum(key, before=lambda c: None):
        g.board[0] = [[], []]
        c = g.new_card(key, 0); before(c)
        c.loc = 0; g.board[0][0].append(c); g.staged[0].append((c, None)); g.fuel = 300; g.resolve()
        return c
    P = lambda k: CARDS[k].power
    assert at_quantum("hulk").perm == 2
    assert at_quantum("hulk", lambda c: g.gain(c, 3)).perm == 5                               # les bonus restent
    c = at_quantum("hulk", lambda c: g.gain(c, -4)); assert c.perm == -2 and c.cut == 4         # les pertes aussi
    assert at_quantum("hulk", lambda c: (g.gain(c, 3), g.double(c), g.gain(c, 1))).perm == 11   # (2 + 3) x 2 + 1
    assert at_quantum("blackpanther").perm == 4                                                # sa Révélation passe avant le lieu
    d = put(g, "deadpool", 0, 1); g.destroy([d]); assert d.perm == 2 * P("deadpool")
    g.hand[0].remove(d); d.loc = 0; g.board[0] = [[d], []]; g.set_root(d, 2); assert d.perm == 4
    assert at_quantum("hulk", lambda c: g.set_power(c, 7)).perm == 7                            # « passe à 7 » s'applique après la base
    assert at_quantum("hulk", lambda c: g.set_power(c, 7, True)).perm == 2

def test_storm_and_locks(g):
    hand(g, 0, "wasp", "thing", "jeff")
    g.energy = [9, 9]
    put(g, "goose", 1, 0); put(g, "professorx", 1, 2)
    play(g, ("storm", 1, 1))
    g.advance(); g.energy = [9, 9]
    assert {0, 1, 4, 6, 7, 8} == {a for a in g.legal_actions(0) if a < 9}
    g.act(0, END_TURN); g.act(1, END_TURN); g.energy = [9, 9]
    assert g.locs[1].key == "flooded" and {0, 6, 7, 8} == {a for a in g.legal_actions(0) if a < 9}

def test_costs(g):
    t, w = hand(g, 0, "thing", "wasp")
    put(g, "sera")
    assert g.cost(t) == 3 and g.cost(w) == 0
    h = g.new_card("hulk", 0)
    g.flags["wave"] = g.turn
    assert g.cost(h) == 4
    g.flags.clear(); t.mordo = True
    assert g.cost(t) == 6
    g.deck[0] = [g.new_card("hulk", 0)]
    play(g, ("mrnegative", 0, 1))
    assert (g.deck[0][0].cost, g.deck[0][0].perm) == (12, 6)

def test_dino_strongguy_hand(g):
    d = put(g, "devildino"); s = put(g, "strongguy")
    hand(g, 0, "wasp", "wasp"); g.dirty = True
    assert g.power(d) == 7 and g.power(s) == 3
    g.act(0, 0 * 3 + 1)
    assert g.power(d) == 7                      # la main réelle n'est comptée qu'à la résolution
    g.resolve()
    assert g.power(d) == 5 and g.power(s) == 9

def test_cerebro_patriot(g):
    a, b = put(g, "wasp"), put(g, "wasp"); c = put(g, "cerebro", 0, 1)
    assert g.power(a) == g.power(b) == 4 and g.power(c) == 0
    put(g, "patriot", 0, 1)
    assert g.power(a) == 6

def test_hawkeye_jessica(g):
    h = play(g, ("hawkeye", 0, 0), ("jessicajones", 0, 1))
    j = g.board[1][0][0]
    g.turn += 1
    play(g, ("wasp", 0, 0))
    assert h.perm == 5 and j.perm == 10

def test_juggernaut_unrevealed(g):
    g.priority = 0
    put(g, "angela", 1, 0)
    play(g, ("juggernaut", 0, 0), ("thing", 1, 0))
    assert keys(g, 0, 1) == ["angela"] and g.board[0][1][0].perm == 3

def test_captain_marvel(g):
    put(g, "hulk", 1, 0); put(g, "wasp", 1, 1); put(g, "thing", 0, 2); c = put(g, "captainmarvel", 0, 2)
    g.turn = 6; g.advance()
    assert c.loc == 1 and g.winner == 0

def test_opening_hand_and_domino():
    d = "quicksilver domino".split() + DECKS["ongoing"][:10]
    for s in range(60):
        g = Game(d, DECKS["zoo"], s, ["ruins", "ruins", "ruins"])
        ks = [c.d.key for c in g.hand[0]]
        assert "quicksilver" in ks and "domino" not in ks
        g.act(0, END_TURN); g.act(1, END_TURN)
        assert g.hand[0][-1].d.key == "domino"

def test_more_locations(g):
    g.set_location(0, "bar_no_name"); put(g, "thing"); put(g, "wasp", 1)
    assert g.margin(0, 1) > 0
    g.set_location(1, "limbo"); assert g.last_turn == 7
    g.set_location(1, "isle_of_silence"); put(g, "ironman", 0, 1); put(g, "thing", 0, 1)
    assert g.loc_power(1, 0) == 6
    g.set_location(2, "oscorp"); put(g, "thing", 0, 2); g.turn = 3
    g.resolve()
    assert keys(g, 2, 1) == ["thing"]
    g.set_location(2, "bar_sinister")
    play(g, ("wasp", 0, 2))
    assert keys(g, 2) == ["wasp"] * 4


# ===================== Activate =====================
ACT = 60

def test_activate_next_turn_once(g):
    """Pas le tour où elle est jouée, une seule fois, gratuit."""
    hand(g, 0, "hellcow", "wasp", "thing"); g.energy[0] = 3
    g.act(0, 0)
    assert not [a for a in g.legal_actions(0) if a >= ACT]
    g.act(0, END_TURN); g.act(1, END_TURN)
    n, e = len(g.hand[0]), g.energy[0]
    g.act(0, ACT)
    assert g.energy[0] == e and ACT not in g.legal_actions(0) and len(g.hand[0]) == n
    g.act(0, END_TURN); g.act(1, END_TURN)
    assert g.discard_count[0] == 1 and ACT not in g.legal_actions(0)

def test_activate_order_matters(g):
    """Se résout dans la file, avant la carte jouée ensuite."""
    for first in (True, False):
        h = g.clone()
        put(h, "maverick").perm = 5
        w, = hand(h, 0, "wasp")
        for a in ((ACT, 1) if first else (1, ACT)):
            h.act(0, a)
        h.resolve()
        assert w.perm == (6 if first else 1)

def test_activate_ignores_cosmo_and_dies_with_card(g):
    put(g, "cosmo", 1, 0); m = put(g, "maverick")
    g.act(0, ACT); g.resolve()
    assert g.next_fx[0] == [("maverick", 2)]
    g.next_fx[0].clear(); m.used = False
    g.act(0, ACT)
    g.destroy([m]); g.resolve()
    assert not g.next_fx[0]

def test_arana_scarlet_lockjaw(g):
    put(g, "arana"); hand(g, 0, "wasp")
    g.act(0, ACT); g.act(0, 0); g.resolve()
    assert keys(g, 1) == ["wasp"] and g.board[1][0][0].perm == 2
    s = put(g, "scarletspider", 0, 2); s.perm = 9
    g.act(0, ACT + 8); g.resolve()
    c, = [x for x in g.allies(0) if x.d.key == "scarletclone"]
    assert c.perm == 9 and c.loc != 2
    h = Game(DECKS["zoo"], DECKS["zoo"], 1, ["ruins"] * 3)
    put(h, "lockjaw"); h.deck[0] = [h.new_card("medusa", 0)]; w, = hand(h, 0, "wasp")
    h.act(0, ACT); h.act(0, 1); h.resolve()
    assert keys(h, 1) == ["medusa"] and h.board[1][0][0].perm == 5 and h.deck[0] == [w]

def test_lockjaw_blocked_by_professor_x(g):
    put(g, "lockjaw"); hand(g, 0, "wasp"); g.priority = 1; n = len(g.deck[0])
    g.act(0, ACT); g.act(0, 1)
    play(g, ("professorx", 1, 1))
    assert keys(g, 1) == ["wasp"] and len(g.deck[0]) == n

def test_symbiote(g):
    s = put(g, "symbiotespiderman", 0, 1); put(g, "medusa", 0, 1)
    g.act(0, ACT + 4); g.resolve()
    assert keys(g, 1) == ["symbiotespiderman"] and s.perm == 7 + 2 + 3 and g.destroyed_count == 0
    put(g, "arana", 0, 1); s.used = False; s.t = s.d
    g.act(0, ACT + 4); g.resolve()
    assert s.t.key == "arana" and not [a for a in g.legal_actions(0) if a == ACT + 4]

def test_bishop_counts_cards_that_leave(g):
    b = put(g, "bishop", 0, 1)
    play(g, ("hobgoblin", 0, 0))
    assert b.perm == 2

def test_text_prefix_matches_hooks():
    """Le moteur Rust lit la nature de l'effet dans le début du texte."""
    for c in CARDS.values():
        assert c.text.startswith("Révélation") == bool(c.on_reveal), c.key
        assert (c.text.startswith("Activation") or ". Activation :" in c.text) == bool(c.on_activate), c.key


# ===================== decks classiques =====================
def test_nico_spells(g):
    def cast(h, spell):
        n, w = put(h, "nicominoru"), h.new_card("wasp", 0)
        n.spell = spell; n.t.on_reveal(h, n)
        w.loc = 0; h.board[0][0].append(w); h.staged[0].append((w, None)); h.fuel = 300; h.resolve()
        return n, w
    P = lambda k: CARDS[k].power
    h = g.clone(); n, w = cast(h, 1); assert w.d.key == "demon"
    h = g.clone(); k = len(h.hand[0]); n, w = cast(h, 2); assert keys(h) == ["nicominoru"] and len(h.hand[0]) == k + 2
    h = g.clone(); n, w = cast(h, 3); assert w.loc == 1
    h = g.clone(); n, w = cast(h, 4); assert w.perm == P("wasp") + 2
    h = g.clone(); n, w = cast(h, 6); assert h.hand[0][-1].d.key == "wasp"
    h = g.clone(); other = put(h, "nicominoru", 0, 1); n, w = cast(h, 7)
    assert n.perm == 2 * P("nicominoru") and other.perm == P("nicominoru")       # seulement celle qui a lancé le sort

def test_nico_spell_cycle(g):
    n, d = g.new_card("nicominoru", 0), g.new_card("nicominoru", 1)
    g.to_hand(n); g.deck[1].insert(0, d)
    assert n.spell                                                     # un sort dès son arrivée en main
    seen = [n.spell]
    for _ in range(13):
        g.next_spell(n); seen.append(n.spell)
    assert set(seen[:7]) == set(range(1, 8)) and seen[7] != seen[6]     # les 7, puis un nouveau cycle
    assert set(seen[6:13]) == set(range(1, 8))
    g.turn, s = 2, n.spell; g.start_turn(); assert n.spell != s and d.spell       # en main et dans le deck
    s, past = n.spell, n.past
    g.next_spell(n, True); assert (n.spell, n.past) == (s, past)
    w = g.determinize(1, 0)
    assert all(not c.spell for c in w.hand[0] + w.deck[0] + w.deck[1])            # l'adversaire ne connaît pas le sort

def test_absorbingman_takes_nicos_current_spell(g):
    n = play(g, ("nicominoru", 0, 0))
    a = play(g, ("absorbingman", 0, 1)); assert a.spell == n.spell

def test_frigga_needs_the_card_in_play(g):
    x = play(g, ("wasp", 0, 0)); g.destroy([x]); k = len(g.hand[0])
    play(g, ("frigga", 0, 0)); assert len(g.hand[0]) == k
    play(g, ("wasp", 0, 1), ("frigga", 0, 1)); assert g.hand[0][-1].d.key == "wasp"

def test_luke_cage_front_row(g):
    cs = [put(g, "wasp") for _ in range(3)]
    put(g, "lukecage", 0, 1)
    play(g, ("hazmat", 1, 2))
    assert [g.power(c) for c in cs] == [1, 1, 0]
    g.set_location(0, "negative_zone")
    assert [g.power(c) for c in cs] == [1, 1, -3]

def test_cassandra_gorr(g):
    n, before = len(g.deck[1]), [c.perm for c in g.deck[1]]
    c = play(g, ("cassandranova", 0, 0))
    k = sum(not x.has("no_reduce") for x in g.deck[1])
    assert c.perm == k and sum(before) - sum(x.perm for x in g.deck[1]) == k
    put(g, "medusa", 1, 1); put(g, "thing", 1, 1)
    assert g.power(put(g, "gorr", 0, 2)) == 1 + 2 * 2

def test_negative_jane_ravonna_shehulk(g):
    g.deck[0] = [g.new_card(k, 0) for k in ("ironman", "knull", "thing")]
    play(g, ("mrnegative", 0, 0), ("janefoster", 0, 0))
    assert sorted(c.d.key for c in g.hand[0]) == ["ironman", "knull"] and all(g.cost(c) == 0 for c in g.hand[0])
    put(g, "ravonna", 0, 1)
    assert g.cost(g.new_card("ironman", 0)) == 4 and g.cost(g.new_card("thing", 0)) == 4
    g.energy = [3, 0]
    g.resolve()
    assert g.cost(g.new_card("shehulk", 0)) == 3


# ===================== cartes du moment =====================
def test_quickdraw_only_the_turn_it_is_drawn():
    d = ["psylockeff"] + DECKS["ongoing"][:11]
    g = Game(d, DECKS["zoo"], 1, ["ruins"] * 3)
    c = next(x for x in g.hand[0] + g.deck[0] if x.d.key == "psylockeff")
    if c in g.hand[0]:
        g.hand[0].remove(c); g.deck[0].append(c)
    else:
        g.deck[0].remove(c); g.deck[0].append(c)
    g.act(0, END_TURN); g.act(1, END_TURN)
    assert c in g.hand[0] and c.quick == g.turn == 2
    g.act(0, END_TURN); g.act(1, END_TURN)
    assert c.quick != g.turn
    g.resolving = True; g.draw(0)                   # piochée pendant les révélations : active au tour suivant
    assert g.hand[0][-1].quick == g.turn + 1

def test_psylocke_redwolf_jane_ff(g):
    for quick in (False, True):
        h = g.clone(); cheap, big = hand(h, 0, "wasp", "hulk"); cheap.cost_mod = 2
        for key in ("psylockeff",):
            c = h.new_card(key, 0); c.quick = h.turn if quick else -9; c.loc = 0
            h.board[0][0].append(c); h.staged[0].append((c, None)); h.resolve()
        assert (cheap.cost, big.cost) == ((1, 5) if quick else (2, 5))
    a, b = put(g, "wasp"), put(g, "wasp", 1, 1)
    c = g.new_card("janefosterff", 0); c.quick, c.loc = g.turn, 0
    g.board[0][0].append(c); g.staged[0].append((c, None)); g.resolve()
    assert a.perm == 3 and b.perm == 0

def test_doomsday_copies_reveal_then_ongoing(g):
    put(g, "blackpanther"); put(g, "medusa", 0, 1); put(g, "ironman", 0, 2); put(g, "antman", 0, 2)
    c = play(g, ("doctordoomdoomsday", 0, 0))
    assert c.perm == 14 and c.t.key == "ironman" and g.loc_power(0, 0) == (14 + g.board[0][0][0].perm) * 2

def test_ironlad_surge(g):
    g.deck[0] = [g.new_card(k, 0) for k in ("hulk", "medusa")]
    assert play(g, ("ironlad", 0, 1)).perm == 6 + 3
    play(g, ("surge", 0, 0))
    m = g.deck[0].pop()
    assert (m.cost, m.perm, m.surged) == (1, 3, True)
    m.loc = 2; g.board[2][0].append(m); g.staged[0].append((m, None)); g.resolve()
    assert g.deck[0][-1].cost == 5 and not m.surged

def test_arthur_captain_britain_mordred(g):
    hand(g, 0, "hulk"); put(g, "captainbritain", 0, 2)
    c = play(g, ("arthurpendragon", 0, 0))
    assert keys(g) == ["arthurpendragon", "excalibur"] and g.power(c) == 4 + 1 + 2 and g.hand[0][0].cost == 5
    assert g.power(put(g, "mordred")) == 4 + 2

def test_from_hand_triggers_reveal(g):
    m, = hand(g, 0, "medusa")
    play(g, ("dragonlord", 0, 1))
    assert m.perm == 5 and not g.hand[0]
    hand(g, 0, "gamora", "groot", "thing", "wasp")
    play(g, ("antipolarmagneto", 0, 1))
    assert {k for l in (0, 2) for k in keys(g, l)} == {"groot", "thing"} and len(g.hand[0]) == 2

def test_doom2099_bots(g):
    d = play(g, ("doctordoom2099", 0, 0))
    assert sum(c.d.key == "doombot2099" for c in g.allies(0)) == 1 and g.power(d) == 7
    play(g, ("wasp", 0, 1), ("wasp", 0, 1))
    assert sum(c.d.key == "doombot2099" for c in g.allies(0)) == 1

def test_shadowking_cosmic_foom_grandmaster(g):
    a = put(g, "antman", 1); a.perm = 9; t = put(g, "thing", 1); x = put(g, "wasp", 1); x.perm = 5
    f = play(g, ("finfangfoom", 0, 0))
    assert f.perm - 14 in (9, 6)
    play(g, ("cosmicghostrider", 0, 0))
    assert a.silenced and t.silenced and not x.silenced
    play(g, ("shadowking", 0, 0))
    assert (a.perm, x.perm, f.perm) == (1, 1, 14)
    m = put(g, "medusa", 0, 2)
    play(g, ("grandmaster", 0, 2))
    assert m.loc == 1 and m.perm == 5

def test_galactus_herald(g):
    c, = hand(g, 0, "galactusfs")
    play(g, ("thing", 0, 1), ("wasp", 0, 2))
    assert c.n == g.board[1][0][0].uid and c.perm == 13             # le premier joué, +2 en main
    put(g, "hulk", 1, 1)
    g.resolve()
    assert c.perm == 13                                             # lieu du héraut perdu
    g.destroy([g.board[1][1][0]]); g.resolve()
    assert c.perm == 15

def test_monstro_sirpercy_costs_and_worlds(g):
    m, s, h, w = hand(g, 0, "monstro", "sirpercy", "hulk", "wasp")
    assert g.cost(s) == 4
    g.deck[0] = [g.new_card(k, 0) for k in ("wasp", "thing", "namor", "medusa", "hulk", "shangchi")]
    assert g.cost(m) == 8 - 4
    tops = set()
    for i in range(60):
        x = g.determinize(0, i)
        assert x.cost(x.hand[0][0]) == 4
        tops.add(x.deck[0][-1].d.key)
    assert tops == {"thing", "namor", "shangchi"}                   # sait le coût, pas la carte


def test_sage_gwenpool(g):
    put(g, "wasp"); put(g, "antman"); put(g, "thing", 1); put(g, "wasp", 1)     # 1, 1, 7, 1
    assert play(g, ("sage", 0, 0)).perm == 4
    a, = hand(g, 0, "hulk")
    play(g, ("gwenpool", 0, 1))
    assert a.perm == 12 + 6                                          # Hulk figé à 12 dans les tests

def test_galacta_first_card_elsewhere_each_turn(g):
    put(g, "galacta", 0, 1)
    play(g, ("wasp", 0, 1), ("wasp", 0, 0), ("wasp", 0, 2))
    assert [g.board[l][0][-1].perm for l in range(3)] == [3, 1, 1]
    play(g, ("medusa", 1, 0))
    assert g.board[0][1][0].perm == 2                               # pas les cartes adverses
    g.turn += 1
    s = play(g, ("sage", 0, 0))
    assert s.perm == 2 + 2 * 2                                      # le +2 arrive avant la Révélation

def test_galactus_destroys_other_locations(g):
    put(g, "nova", 0, 0); put(g, "wolverine", 0, 2); put(g, "colossus", 1, 0); put(g, "thing", 1, 2)
    x = play(g, ("galactus", 0, 1))
    assert [g.locs[l].key for l in range(3)] == ["destroyed", "ruins", "destroyed"]
    assert keys(g, 1) == ["galactus", "wolverine"] and not any(g.board[l][p] for l in (0, 2) for p in (0, 1))
    assert x.perm == 6 + 1 and not g.can_play(0, g.new_card("wasp", 0), 0) and not g.can_add(2, 1) and not g.move(x, 2)
    assert g.leader() == 0 and g.loc_power(0, 0) == 0

def test_galactus_needs_to_be_alone_and_winning(g):
    put(g, "wasp"); play(g, ("galactus", 0, 0))
    assert g.locs[1].key == "ruins"
    put(g, "hulk", 1, 1); play(g, ("galactus", 0, 1))
    assert g.locs[0].key == "ruins"

def test_galactus_removes_cards_not_yet_revealed(g):
    g.priority = 0
    a, b = g.new_card("galactus", 0), g.new_card("medusa", 1)
    for c, l in ((a, 1), (b, 0)):
        c.loc = l; g.board[l][c.owner].append(c); g.staged[c.owner].append((c, None))
    g.resolve()
    assert not g.board[0][1] and not b.revealed


# ===================== retours de jeu, 23 déc. 2026 =====================
def test_warrior_falls_spares_everyone_on_a_tie(g):
    g.set_location(0, "warrior_falls")
    put(g, "wasp"); put(g, "antman", 1); put(g, "wasp", 1)
    g.resolve()
    assert len(g.board[0][0]) == 1 and len(g.board[0][1]) == 2
    put(g, "thing"); g.resolve()
    assert keys(g) == ["thing"] and not g.board[0][1]

def test_updated_locations(g):
    g.set_location(1, "sandbar")
    a, b = g.new_card("wasp", 0), g.new_card("hulk", 0)
    n = g.new_card("wasp", 0)
    a.created = b.created = True
    assert (g.cost(a), g.cost(b), g.cost(n)) == (a.cost + 1, 6, n.cost)
    g.hand[0] = [g.new_card("medusa", 0)]; g.energy[0] = 6
    assert 1 in g.legal_actions(0)                                  # une carte avec capacité s'y joue
    g.set_location(2, "fisk_tower")
    t = put(g, "thing"); g.move(t, 2)
    assert t.loc == 2 and t.perm == 2
    g.set_location(0, "baxter"); put(g, "wasp")
    assert g.loc_power(1, 0) == 4

def test_play_in_the_slot_of_a_leaving_card(g):
    v = put(g, "vision"); [put(g, k) for k in ("wasp", "antman", "thing")]
    m, = hand(g, 0, "medusa"); g.energy[0] = 6
    assert 0 not in g.legal_actions(0)
    g.act(0, 24 + 1)                                                # Vision (place 0) vers le lieu 1
    assert 0 in g.legal_actions(0)
    g.act(0, 0)
    assert len(g.board[0][0]) == 5 and not any(a % 3 == 0 for a in g.legal_actions(0) if a < 21)
    g.act(1, END_TURN); g.act(0, END_TURN)
    assert v.loc == 1 and keys(g) == ["wasp", "antman", "thing", "medusa"]

def test_leaving_card_blocked_sends_the_new_one_back(g):
    v = put(g, "vision"); [put(g, k) for k in ("wasp", "antman", "thing")]; [put(g, "wasp", 0, 1) for _ in range(3)]
    m, = hand(g, 0, "medusa"); g.energy[0] = 6
    g.act(0, 24 + 1); g.act(0, 0)
    put(g, "rock", 0, 1)                                            # la destination se remplit entre-temps
    g.resolve()
    assert v.loc == 0 and len(g.board[0][0]) == 4 and m in g.hand[0]

def test_spiderman_redguardian_zemo(g):
    a = put(g, "wasp", 1)
    s = play(g, ("spiderman", 0, 0))
    assert s.loc != 0 and a.loc == s.loc
    x, y = put(g, "lizard", 1), put(g, "thing", 1)
    play(g, ("redguardian", 0, 0))
    assert x.silenced and x.perm == x.d.power - 2 and not y.silenced
    low = min(c.cost for c in g.deck[1]); n = len(g.deck[1])
    play(g, ("baronzemo", 0, 0))
    z = g.board[0][0][-1]
    assert z.owner == 0 and z.cost == low and len(g.deck[1]) == n - 1

def test_zemo_recruit_reveals(g):
    g.deck[1] = [g.new_card("medusa", 1), g.new_card("hulk", 1)]
    play(g, ("baronzemo", 0, 1))
    assert keys(g, 1) == ["baronzemo", "medusa"] and g.board[1][0][1].perm == 5

def test_redhulk_in_hand_and_play(g):
    h, = hand(g, 0, "redhulk"); r = put(g, "redhulk")
    g.energy = [5, 0]; g.resolve(); assert (h.perm, r.perm) == (10, 10)
    g.energy = [0, 2]; g.resolve(); assert (h.perm, r.perm) == (13, 13)

def test_moonstone_borrows_cheap_ongoings(g):
    m = put(g, "moonstone"); put(g, "antman"); put(g, "punisher"); put(g, "wasp", 1); put(g, "wasp", 1)
    assert g.power(m) == 6 + 2
    put(g, "klaw")                                                  # à 5 : pas copié ; mais le côté est plein
    assert g.power(m) == 6 + 2 + 4 and g.loc_power(1, 0) == 6
    put(g, "ravonna", 0, 2); put(g, "moonstone", 0, 2)
    a, = hand(g, 0, "odin"); a.perm = 1
    assert g.cost(a) == a.cost - 2

def test_werewolf_sasquatch_ozymandias(g):
    w = put(g, "werewolf")
    play(g, ("medusa", 0, 1)); assert w.loc == 1 and w.perm == 5
    play(g, ("medusa", 0, 1)); assert w.perm == 5                   # déjà sur place
    play(g, ("wasp", 0, 2)); assert w.loc == 1
    s, = hand(g, 0, "sasquatch"); g.played_last_turn[0] = 3
    assert g.cost(s) == 3
    put(g, "ozymandias", 0, 2); r, e = put(g, "rock", 0, 0), put(g, "rock", 1, 0)
    assert g.power(r) == 3 and g.power(e) == 0


# ===================== sorts, déplacements, défausse =====================
def test_debrii_only_on_own_side(g):
    play(g, ("debrii", 0, 1))
    assert keys(g, 0) == keys(g, 2) == ["rock"] and not g.board[0][1] and not g.board[2][1]

def test_merlin_adds_an_incantation_each_turn(g):
    put(g, "merlin"); g.hand = [[], []]; g.deck[0] = []
    g.start_turn(); g.start_turn()
    assert len(g.hand[0]) == 2 and all(c.skill and c.created and c.cost == 1 for c in g.hand[0]) and not any(c.skill for c in g.hand[1])

def test_skills_are_banished_before_reactions(g):
    b, a = put(g, "bishop", 0, 1), put(g, "angela")
    g.set_location(0, "lukes_bar")
    n = g.discard_count[0], g.destroyed_count
    s = play(g, ("vibroshock", 0, 0))
    assert keys(g) == ["angela"] and s not in g.hand[0] and (g.discard_count[0], g.destroyed_count) == n
    assert b.perm == b.d.power + 1 and a.perm == a.d.power + 2 + 1 and g.next_energy[0] == 1

def test_skills_repeat_with_wong_and_have_no_power(g):
    w = put(g, "wong"); k, = hand(g, 0, "remotemines")
    g.buff(k, 5); assert k.perm == 0
    a, b, c = put(g, "thing", 1), put(g, "cyclops", 1), put(g, "wasp", 1)
    play(g, ("remotemines", 0, 0))
    assert (a.perm, b.perm, c.perm) == (a.d.power - 4, b.d.power - 4, 1) and keys(g) == ["wong"]

def test_incantations(g):
    m, w = put(g, "merlin"), put(g, "wasp")
    play(g, ("omniversal", 0, 0))
    assert g.locs[0].key != "ruins" and m.perm >= 2 and "omniversal" not in keys(g)
    g.set_location(0, "ruins"); w.perm = 1; m.perm = 9; n = len(g.deck[0]); g.next_energy[0] = 0
    play(g, ("onceandfuture", 0, 0))
    assert w in g.deck[0] and len(g.deck[0]) == n + 1 and g.next_energy[0] == 2 and w.loc == -1
    play(g, ("polymorph", 0, 0))
    assert len(keys(g)) == 1 and m.d.key != "merlin" and m.base == 3 and m.perm == m.d.power
    g.next_energy[0] = 0; [g.remove(c) for c in g.board[2][0][:]]
    play(g, ("onceandfuture", 0, 2))
    assert g.next_energy[0] == 0                                    # aucune carte à remettre : pas d'énergie

def test_flight_harness_and_prowler(g):
    a, b = put(g, "wasp"), put(g, "thing")
    play(g, ("flightharness", 0, 0))
    assert b.loc == 1 and b.perm == b.d.power + 1 and a.loc == 0
    g.hand[0] = []; g.moved_turn = -9
    play(g, ("prowler", 0, 0)); assert [c.cost for c in g.hand[0]] == [1, 1] and len({c.d.key for c in g.hand[0]}) == 2
    g.hand[0] = []; g.moved_turn = g.turn - 1
    play(g, ("prowler", 0, 0)); assert [c.cost for c in g.hand[0]] == [0, 0]

def test_shaw_everywhere(g):
    s, = hand(g, 0, "sebastianshaw")
    play(g, ("nakia", 0, 0)); assert s.perm == 5 + 1 + 2
    g.hand[0] = []; g.deck[0] = [s]
    play(g, ("okoye", 0, 0)); assert s.perm == 8 + 3
    t = put(g, "sebastianshaw", 0, 1); g.buff(t, -1); assert t.perm == 4
    g.buff(t, 2); assert t.perm == 8

def test_scorn_and_proxima(g):
    s, x = hand(g, 0, "scorn", "proximamidnight"); w = put(g, "wasp", 0, 1); put(g, "thing", 0, 2)
    g.discard(0, [s]); assert s in g.hand[0] and s.perm == 4 and w.perm + g.board[2][0][0].perm == 1 + g.board[2][0][0].d.power + 2
    g.discard(0, [x]); assert x.loc == 0 and x.revealed and x not in g.discarded[0]

def test_scream_and_batroc_once_per_turn(g):
    s, b = put(g, "scream", 0, 2), put(g, "batroc", 0, 2)
    a, c = put(g, "thing", 1, 0), put(g, "cyclops", 1, 0)
    g.move(a, 1); g.move(c, 1)
    assert a.perm == a.d.power - 2 and c.perm == c.d.power and s.perm == 3 and b.loc == 1 and b.perm == 4
    g.turn += 1; g.move(c, 0); assert b.loc == 0 and b.perm == 6 and s.perm == 5
    k = put(g, "colossus", 1, 2); g.turn += 1
    assert not g.move(k, 0) and b.loc == 0

def test_hydra_terrax_widow(g):
    h, w = put(g, "hydrastomper", 0, 1), put(g, "wasp")
    g.move(w, 2); g.move(w, 0); g.move(put(g, "wasp", 1), 1)
    assert g.power(h) == 3 + 2
    put(g, "thing", 1, 2); n = len(g.deck[0]), len(g.deck[1])
    h2 = g.margin(0, 0), g.margin(1, 0), g.margin(2, 0); assert h2[0] > 0 > h2[2] and h2[1] > 0
    play(g, ("terrax", 0, 1))
    assert (len(g.deck[0]), len(g.deck[1])) == (n[0] + 1, n[1] + 2)
    g.hand[1] = []; b = put(g, "blackwidow", 0, 0); b.t.on_activate(g, b)
    assert [c.d.key for c in g.hand[1]] == ["widowsbite"]
    g.draw(1); assert len(g.hand[1]) == 1
    for i in range(20):
        assert any(c.d.key == "widowsbite" for c in g.determinize(0, i).hand[1])
    g.hand[1] = []; g.draw(1); assert len(g.hand[1]) == 1


# ===================== cartes des decks de décembre 2026 =====================
def test_nimrod_copies_and_fastball(g):
    n = put(g, "nimrod", 0, 1); n.perm = 9; e = put(g, "thing", 1, 1)
    play(g, ("fastball", 0, 1))
    assert keys(g, 0) == keys(g, 2) == ["nimrod"] and not keys(g, 1) and g.board[0][0][0].perm == 9 and e.perm == e.d.power - 9

def test_adamantium_revives_strongest(g):
    a, b = put(g, "thing"), put(g, "wasp"); put(g, "wong", 0, 1)
    g.destroy([a, b]); assert len(g.grave[0]) == 2
    play(g, ("adamantium", 0, 1))
    assert a.loc == 1 and a.perm == 2 * a.d.power and g.grave[0] == [b] and len(g.board[1][0]) == 2

def test_wingbeat_mffs_phastos(g):
    a, b = hand(g, 0, "hulk", "wasp"); c = a.cost, a.perm
    play(g, ("wingbeat", 0, 0)); assert (a.cost, a.perm) == (c[0] - 1, c[1] + 2) and b.perm == 1
    g.hand[0] = [b]; play(g, ("mffs", 0, 0)); assert (b.cost_mod, b.perm) in ((-1, 1), (0, 4))
    v = [(x.cost_mod, x.perm) for x in g.deck[0]]; play(g, ("phastos", 0, 1))
    assert all((x.cost_mod, x.perm) in ((m - 1, w), (m, w + 2)) for (m, w), x in zip(v, g.deck[0]))

def test_echo(g):
    put(g, "echo"); a = play(g, ("antman", 1, 0)); b = play(g, ("armor", 1, 1)); m = play(g, ("captain", 0, 0))
    assert a.silenced and not b.silenced and not m.silenced

def test_zombie_galacti_transforms_the_chosen_six():
    d = ["zombiegalacti", "wingbeat"] + DECKS["ongoing"][:10]
    g = Game(d, DECKS["zoo"], 4, ["ruins"] * 3)
    ch = [c for c in g.roster[0] if c.chosen]
    assert len(ch) == 6 and not any(c.skill or c.d.key == "zombiegalacti" for c in ch) and not any(c.chosen for c in g.roster[1])
    z = next(c for c in g.roster[0] if c.d.key == "zombiegalacti")
    for zone in (g.hand[0], g.deck[0]):
        if z in zone: zone.remove(z)
    x = next(c for c in ch if c in g.deck[0]); g.deck[0].remove(x); g.place(x, 1)
    z.perm = 8; z.loc = 0; g.board[0][0].append(z); g.staged[0].append((z, None)); g.resolve()
    assert all(c.d.key == "zombiegalacti" and c.perm == 8 and c.base == 7 for c in ch) and x.loc == 1
    assert sum(c.d.key == "zombiegalacti" for c in g.roster[0]) == 7

def test_opponent_choice_is_not_leaked():
    d = ["zombiegalacti"] + DECKS["ongoing"][:11]
    g = Game(DECKS["zoo"], d, 4, ["ruins"] * 3)
    seen = {tuple(c.chosen for c in g.determinize(0, i).roster[1]) for i in range(30)}
    assert len(seen) > 20 and all(sum(s) == 6 for s in seen)

def test_corvus_khonshu(g):
    a, b = hand(g, 0, "wasp", "thing"); play(g, ("corvusglaive", 0, 0))
    assert len(g.discarded[0]) == 2 and g.max_energy[0] == 1
    t = g.turn; g.start_turn(); assert g.energy[0] == t + 2
    k, = hand(g, 0, "khonshu"); g.discard(0, [k])
    assert k in g.hand[0] and k.d.key == "khonshuwaxing" and k.perm == 8 and k not in g.discarded[0]
    g.discard(0, [k]); assert k.d.key == "khonshufull"
    g.discarded[0] = [a]; play(g, ("khonshu", 0, 0))
    assert a.loc in (1, 2) and a.perm == 5

def test_darkhawk_ronan_mastermold(g):
    d, r = put(g, "darkhawk"), put(g, "ronan"); g.hand[1] = []
    assert g.power(d) == 3 + 2 * len(g.deck[1]) and g.power(r) == 5
    play(g, ("mastermold", 0, 1)); assert [c.d.key for c in g.hand[1]] == ["sentinel"] * 2 and g.power(r) == 9
    g.energy[1] = 6; g.act(1, 0); g.dirty = True
    assert g.power(r) == 9                                          # ne trahit pas la carte posée face cachée
    assert sum(c.d.key == "sentinel" for c in g.determinize(0, 3).hand[1]) == 2

def test_nebula_samwilson_stegron(g):
    n = play(g, ("nebula", 0, 0)); assert n.perm == 1
    g.turn += 1; g.resolve(); assert n.perm == 3
    g.played_here = [[0, 1], [0, 0], [0, 0]]; g.resolve(); assert n.perm == 3
    s = play(g, ("samwilson", 0, 1)); sh = next(c for c in g.allies(0) if c.d.key == "capsshield")
    assert sh.loc != 1 and g._move_targets(sh) and not g.destroy([sh])
    g.move(sh, 1); assert s.perm == 4
    s.silenced = True; assert not g._move_targets(sh)
    e = put(g, "thing", 1, 0); play(g, ("stegron", 0, 0)); assert e.loc == 1

def test_bnd_superior_fncarnage_scratch(g):
    b, w = put(g, "spidermanbnd"), put(g, "wasp", 0, 1)
    g.staged[0] = [(b, 1)]; g.resolve(); assert b.loc == 1 and w.perm == 2 and g._move_targets(b)
    g.staged[0] = [(b, 0)]; g.resolve(); assert not g._move_targets(b)
    put(g, "superior", 0, 2); t = g.turn; g.next_energy = [0, 0]; g.start_turn(); assert g.energy == [t + 2, t + 1]
    c = play(g, ("fncarnage", 0, 0)); assert b.loc == 1 and c.perm == 6
    n = put(g, "nicholasscratch", 0, 2); play(g, ("vibroshock", 0, 1), ("wasp", 0, 1)); assert n.perm == 3

def test_bullseye_miek(g):
    b, m = put(g, "bullseye"), put(g, "miek", 0, 1)
    e = [put(g, "thing", 1, i) for i in (0, 1, 2)]; w = [x.perm for x in e]
    hand(g, 0, "wasp", "antman", "hulk"); g.staged[0] = [(b, 3)]; g.resolve()
    assert [c.d.key for c in g.hand[0]] == ["hulk"] and m.perm == 3
    assert sorted(a - x.perm for a, x in zip(w, e)) == [0, 2, 2]            # deux cartes différentes
    assert not g._move_targets(m); g.turn += 1; assert g._move_targets(m); g.turn += 1; assert not g._move_targets(m)

def test_prodigy(g):
    put(g, "wasp"), put(g, "wasp"); e = put(g, "thing", 1, 0); w = e.perm
    g.board[0][0][0].d = g.board[0][0][0].t = CARDS["ladybullseye"]; g.energy[0] = 0
    p = play(g, ("prodigy", 0, 0)); assert p.t.key == "ladybullseye" and e.perm == w - 2
    assert play(g, ("prodigy", 0, 1)).t.key == "prodigy"                    # premier rang : rien devant

def test_jocasta(g):
    a, j = put(g, "hellcow"), put(g, "jocasta"); hand(g, 0, "wasp", "antman", "hulk")
    g.staged[0] = [(j, 3)]; g.resolve()
    assert len(g.hand[0]) == 2 and j.used and not a.used

def test_ladybullseye_energy(g):
    e = [put(g, "thing", 1, i) for i in (0, 1, 2)]; w = [x.perm for x in e]
    g.energy[0] = 1; play(g, ("ladybullseye", 0, 0))
    assert sorted(a - x.perm for a, x in zip(w, e)) == [0, 2, 2]

def test_hellcowff_lunasnow(g):
    play(g, ("lunasnow", 0, 0)); assert [c.d.key for c in g.board[0][1]] == ["icecube"]
    n = [g.next_energy[p] for p in (0, 1)]; g.start_turn(); assert len(g.board[0][1]) == 1
    h = put(g, "hellcowff"); e = put(g, "wasp", 1, 0); g.resolve()
    assert h in g.board[0][0] and all(c.d.key != "icecube" for c in g.board[0][0]) and e in g.board[0][1] and e.perm == 0

def test_scorpionbnd(g):
    e = put(g, "thing", 1, 0); w = e.perm; g.buff(e, -2); g.buff(e, 3)
    s = put(g, "scorpionbnd", 0, 2); g.dirty = True; assert g.power(e) == w + 1 - 2   # seules les pertes doublent
    put(g, "onslaught", 0, 2); g.dirty = True; assert g.power(e) == w + 1 - 6         # deux fois : pertes x4
    s.silenced = True; g.dirty = True; assert g.power(e) == w + 1

def deck_with(*ks):
    return list(ks) + [k for k in DECKS["destroy"] if k not in ks][:12 - len(ks)]

def test_high_evolutionary():
    g = Game(deck_with("highevo", "wasp", "hulk", "mistyknight"), deck_with("wasp"), 0, ["ruins"] * 3)
    t = {c.d.key: c.t.key for c in g.roster[0]}
    assert t["wasp"] == "evowasp" and t["hulk"] == "evohulk" and t["highevo"] == "highevo"
    assert all(c.t is c.d for c in g.roster[1])

def evo(g, key, ev, p=0, l=0):
    c = put(g, key, p, l); c.t = CARDS[ev]; return c

def test_evolved(g):
    e = [put(g, "colossus" if i == 9 else "thing", 1, 0) for i in range(3)]; w = e[0].perm
    m, h, y = evo(g, "mistyknight", "evomisty"), evo(g, "hulk", "evohulk", 0, 1), evo(g, "cyclops", "evocyclops")
    p = [x.perm for x in (m, h, y)]; g.energy[0] = 0; g.resolve(); assert [x.perm for x in (m, h, y)] == p
    g.energy[0] = 1; k = hand(g, 0, "hulk")[0]; k.t = CARDS["evohulk"]; q = k.perm; g.resolve()
    assert k.perm == q + 2 and h.perm + y.perm == p[1] + p[2] + 3 and sum(w - x.perm for x in e) == 2
    a = g.new_card("abomination", 0); a.t = CARDS["evoabomination"]; assert g.cost(a) == a.base - 2

def test_dazzler_lancelot(g):
    d = put(g, "dazzler"); assert g.power(d) == 2
    for _ in range(3): put(g, "wasp", 0, 0)
    assert g.power(d) == 4
    l = put(g, "lancelot", 0, 1); w = g.board[0][0][1]; assert g.power(d) == 5 and g.power(w) == 1 and g.power(l) == 6
    g.buff(w, 1); assert g.power(w) == 3

def test_legion(g):
    g.set_location(1, "limbo"); play(g, ("legion", 0, 1)); assert [x.key for x in g.locs] == ["limbo"] * 3

def test_tribunal(g):
    put(g, "hulk"), put(g, "ironman", 0, 0); t = put(g, "tribunal", 0, 1)
    tot = 2 * (CARDS["hulk"].power + g.power(g.board[0][0][1])) + 9
    assert [g.loc_power(l, 0) for l in range(3)] == [tot // 3] * 3 and g.loc_power(0, 1) == 0
    t.silenced = g.dirty = True; assert g.loc_power(2, 0) == 0

def test_superskrull(g):
    put(g, "ironman", 1, 0), put(g, "klaw", 1, 2), put(g, "cosmo", 1, 2); s = put(g, "superskrull", 0, 1)
    assert g.loc_power(1, 0) == 2 * s.perm and g.loc_power(2, 0) == 6
    e = put(g, "thing", 1, 1); play(g, ("elektra", 0, 1), ("yondu", 0, 1)); assert g.has_rule(1, "no_reveal_here")

def test_howard(g):
    put(g, "howard"); top = g.deck[0][-1].uid
    assert all(g.determinize(0, s).deck[0][-1].uid == top for s in range(20))
    assert len({g.determinize(1, s).deck[0][-1].uid for s in range(20)}) > 1

def test_elsa(g):
    put(g, "elsa", 0, 1); [put(g, "wasp") for _ in range(2)]
    play(g, ("antman", 0, 0), ("thing", 0, 0)); a, b = g.board[0][0][2:]; assert b.perm == CARDS["thing"].power + 2 and a.perm == CARDS["antman"].power

def test_stardust(g):
    s = put(g, "stardust", 1, 2); g.spawn("wasp", 0, 0); assert len(g.board[0][0]) == 0
    w = play(g, ("wasp", 0, 0)); assert g.on_board(w) and g.move(w, 1)
    s.silenced = g.dirty = True; put(g, "wasp"); assert len(g.board[0][0]) == 1

def test_thanosff():
    g = Game(deck_with("thanosff"), deck_with("wasp"), 0, ["ruins"] * 3)
    c = next(c for c in g.hand[0] + g.deck[0] if c.d.key != "thanosff")
    for z in (g.hand[0], g.deck[0]):
        if c in z: z.remove(c)
    c.quick, c.loc = g.turn, 0; g.board[0][0].append(c); g.staged[0] = [(c, None)]; g.resolve(); assert len(g.shots[0]) == 1
    g.loader[0] = True; g.shots[0] = []
    for _ in range(8):
        x = g.new_card("wasp", 0); x.quick, x.loc = g.turn, 2; g.board[2][0] = [x]; g.staged[0] = [(x, None)]; g.resolve()
    assert sorted(g.shots[0]) == list(range(6))
    g.board[2][0] = []; g.shots[0] = [3, 0, 4, 2]; g.board[1][0] = []; put(g, "wasp", 0, 1); h = hand(g, 0, "hulk")[0]
    t = play(g, ("thanosff", 0, 1)); assert t.perm == 11 and h.cost == 5 and g.shots[0] == []
    assert [x.d.key for x in g.board[1][0]] == ["wasp", "thanosff", "wasp"]
    g.turn += 1; assert g._move_targets(t)

def test_marvelboy_venus(g):
    put(g, "marvelboy", 0, 2); v = put(g, "venus", 0, 2); ones = [put(g, "antman", 0, l) for l in (0, 0, 1, 1)]; p = ones[0].perm
    g.resolve(); assert sorted(x.perm - p for x in ones) == [0, 2, 2, 2]
    g.buff(v, 2); assert v.perm == 5

def test_spiderham(g):
    s = put(g, "spiderham"); x, = hand(g, 1, "hulk"); g.staged[0] = [(s, 3)]; g.resolve(); assert x.silenced

def test_gambitshang(g):
    n = sum(c.cost for c in g.deck[0]); play(g, ("gambitshang", 0, 0)); assert sum(c.cost for c in g.deck[0]) == n - 6
    put(g, "hulk", 0, 1), put(g, "wasp", 0, 1)
    assert play(g, ("gambitshang", 0, 1)).perm == CARDS["hulk"].power and play(g, ("gambitshang", 0, 1)).perm == 3

def test_first_steps(g):
    t = put(g, "htfs"); g.resolve(); assert t.perm == 3
    [put(g, "wasp") for _ in range(3)]; g.resolve(); assert t.perm == 6; g.resolve(); assert t.perm == 7
    i = put(g, "iwfs", 0, 1); g.staged[0] = [(i, 3)]; g.resolve(); assert t.perm == 9; g.resolve(); assert t.perm == 10
    b = put(g, "thingfs", 0, 2); e, f = put(g, "hulk", 1, 2), put(g, "wasp", 1, 2); g.resolve(); assert b.perm == 8 and g.on_board(f)
    [put(g, "wasp", 0, 2) for _ in range(3)]; g.resolve(); assert b.perm == 10 and g.on_board(e) and not g.on_board(f)

def test_silver_surfer_first_steps(g):
    s = put(g, "ssfs"); put(g, "silversurfer"); x = put(g, "thing", 1, 0); y = put(g, "thing", 1, 0); g.resolve(); assert s.t.key == "ssfs"
    g.board[0][1].clear(); g.dirty = True; n = g.board[0][0][1].perm; g.resolve()
    assert s.t.key == "silversurfer" and g.board[0][0][1].perm > n

def test_werewolf_follows_evolved_reveal(g):
    w = put(g, "werewolf", 0, 1); c = g.new_card("wasp", 0); c.t = CARDS["evowasp"]; c.loc = 0
    g.board[0][0].append(c); g.staged[0] = [(c, None)]; g.resolve(); assert w.loc == 0

def test_superskrulls_do_not_loop(g):
    a, b = put(g, "superskrull"), put(g, "superskrull", 1, 0); put(g, "ironman", 1, 0)
    assert g.loc_power(0, 0) == 2 * a.perm

def test_onslaught_copies_do_not_feed_back(g):
    e = put(g, "hulk", 1, 0); w = e.perm; g.buff(e, -2); put(g, "scorpionbnd", 0, 1); assert g.power(e) == w - 4
    put(g, "onslaught", 0, 1); assert g.power(e) == w - 8
    m = put(g, "mystique", 0, 1); m.t = CARDS["onslaught"]; g.dirty = True; assert g.power(e) == w - 24
    i = put(g, "ironman", 0, 2); h = put(g, "hulk", 0, 2); assert g.loc_power(2, 0) == 2 * (i.perm + h.perm)
    put(g, "onslaught", 0, 2); assert g.loc_power(2, 0) == 4 * (i.perm + h.perm + g.board[2][0][2].perm)

def test_two_scorpions_add_up(g):
    e = put(g, "hulk", 1, 0); w = e.perm; g.buff(e, -2); put(g, "scorpionbnd", 0, 1)
    m = put(g, "mystique", 0, 1); m.t = CARDS["scorpionbnd"]; g.dirty = True; assert g.power(e) == w - 6
    o = put(g, "onslaught", 0, 1); assert g.power(e) == w - 12
    g.move(m, 2); assert g.power(e) == w - 10                               # un seul des deux est doublé : 4 + 1

from pysnap.carddefs import STONES

def thanos_game():
    return Game(deck_with("thanos"), deck_with("wasp"), 3, ["ruins"] * 3)

def test_thanos_stones():
    g = thanos_game(); mine = g.hand[0] + g.deck[0]; keys = [c.d.key for c in mine]
    assert len(mine) == 18 and all(s in keys for s in STONES) and len(g.hand[1] + g.deck[1]) == 12
    t = next(c for c in mine if c.d.key == "thanos"); g.hand[0], g.deck[0] = [], [t] + [c for c in mine if c is not t and c.d.key in STONES]
    play(g, ("spacestone", 0, 0)); assert g.hand[0] == [t]
    play(g, ("mindstone", 0, 0)); assert len(g.hand[0]) == 3 and len(g.deck[0]) == 4
    play(g, ("timestone", 0, 1)); assert t.cost == 5 and len(g.hand[0]) == 4
    old = g.locs[1].key; play(g, ("realitystone", 0, 1)); assert g.locs[1].key != old
    play(g, ("soulstone", 0, 0)); play(g, ("powerstone", 0, 0)); assert g.stones[0] == 63
    g.discard(0, [t]); assert t in g.hand[0]
    g.set_location(2, "ruins"); g.hand[0].remove(t); g.place(t, 2); assert g.power(t) == 22
    assert not g.destroy([t]) and g.on_board(t)
    for c in g.board[0][0]: c.silenced = True
    g.dirty = True; assert g.power(t) == 12 and g.destroy([t])

def test_space_stone_opens_every_location():
    g = thanos_game(); t = g.new_card("thanos", 0); put(g, "professorx", 1, 1); assert not g.can_play(0, t, 1)
    put(g, "spacestone"); assert g.can_play(0, t, 1) and not g.can_play(0, g.new_card("hulk", 0), 1)

def test_blob(g):
    g.deck[0] = [g.new_card(k, 0) for k in ("hulk", "wasp", "antman", "hulk")]        # le dessus est à la fin
    b = play(g, ("blob", 0, 0)); assert b.perm == CARDS["hulk"].power + CARDS["antman"].power >= 13
    assert len(g.deck[0]) == 2

def test_clea(g):
    c = put(g, "clea"); g.buff(c, 1); assert [x.d.key for x in g.hand[0]] == ["flamesfaltine"]
    g.buff(c, -1); assert len(g.hand[0]) == 1
    e = put(g, "hulk", 1, 1); f = play(g, ("flamesfaltine", 0, 1)); assert e.perm == CARDS["hulk"].power - 3 and not g.on_board(f)
    x, = hand(g, 0, "clea")[-1:]; g.gain(x, 3); assert [y.d.key for y in g.hand[0]].count("flamesfaltine") == 1

def test_askanison(g):
    a = put(g, "askanison"); g.start_turn(); g.start_turn(); assert a.n == 2
    g.staged[0] = [(a, 3)]; g.resolve(); x, = g.board[1][0] + g.board[2][0]; assert x.d.cost == 3 and x.created

def test_copycat(g):
    c = g.new_card("copycat", 0); g.deck[0].append(c); bottom = g.deck[1][0]; g.draw(0); assert c.t is bottom.t and c.d.key == "copycat"
    assert all(x.t is g.deck[1][0].t or x.d.key != "copycat" for x in g.determinize(1, 5).hand[0])

def test_firehair(g):
    f = put(g, "firehair"); w = put(g, "scorpion"); hand(g, 1, "hulk"); x = g.hand[1][0]; p = x.perm
    g.destroy([w]); assert x.perm == p - 1 and f.t.key == "firehair"
    put(g, "cosmo", 1, 0); w = put(g, "scorpion", 0, 1); g.destroy([w]); assert x.perm == p - 1

def test_kahhori_kingpin(g):
    w = put(g, "wasp"); hand(g, 0, "hulk", "thing"); play(g, ("kahhori", 0, 1)); assert w.perm == CARDS["wasp"].power + 2
    put(g, "kingpin", 0, 2); e = put(g, "hulk", 1, 0); g.move(e, 2); assert e.perm == CARDS["hulk"].power - 2
    m = put(g, "thing"); g.move(m, 2); assert m.perm == CARDS["thing"].power

def test_havok(g):
    h = put(g, "havok"); g.resolve(); assert h.perm == 4 and g.max_energy == [-1, 0]
    t = g.turn; g.start_turn(); assert g.energy == [t, t + 1]

def test_two_cards_a_turn(g):
    t, y = put(g, "thena", 0, 2), put(g, "yelena", 0, 2); play(g, ("wasp", 0, 0)); assert t.perm == 0
    play(g, ("antman", 0, 0), ("thing", 0, 1)); a, b = g.board[0][0][-1], g.board[1][0][-1]
    assert t.perm == 3 and a.perm == CARDS["antman"].power + 1 and b.perm == CARDS["thing"].power + 1

def test_isca_bob_fantasticar(g):
    i = put(g, "isca"); g.resolve(); assert i.perm == 2
    put(g, "hulk", 1, 0); g.resolve(); assert i.perm == 4
    b = put(g, "hydrabob", 0, 1); g.resolve(); assert b.loc == 1
    g.pending = 1; g.resolve(); assert b.loc != 1
    f = put(g, "fantasticar", 0, 2); w = put(g, "wasp", 0, 2); n = i.perm; g.board[0][1] = []; g.pending = 0; g.dirty = True
    g.staged[0] = [(f, 3)]; g.resolve(); assert i.perm == n + 2 and b.perm == CARDS["hydrabob"].power + 2 and w.perm == 1 and f.perm == 5

def test_wong_repeats_firehair(g):
    put(g, "firehair"), put(g, "wong"); w = put(g, "scorpion", 0, 1); x, = hand(g, 1, "hulk"); p = x.perm
    g.destroy([w]); assert x.perm == p - 2

def test_lockjaw_swaps_characters_only(g):
    a = put(g, "lockjaw"); g.deck[0] = [g.new_card(k, 0) for k in ("wingbeat", "hulk")]
    g.staged[0] = [(a, 3)]; g.resolve(); hand(g, 0, "wasp"); play(g, ("wingbeat", 0, 0)); assert [x[0] for x in g.next_fx[0]] == ["lockjaw"]
    play(g, ("medusa", 0, 1)); assert [c.d.key for c in g.board[1][0]] == ["hulk"] and not g.next_fx[0]
    assert sorted(c.d.key for c in g.deck[0]) == ["medusa", "wingbeat"]

def test_doomsday_ignores_what_it_just_added(g):
    a = play(g, ("arthurpendragon", 0, 0)); g.board[0][0] = [a]; g.dirty = True
    d = play(g, ("doctordoomdoomsday", 0, 1)); assert keys(g, 1) == ["doctordoomdoomsday", "excalibur"] and d.t.key == "arthurpendragon"


# ---------- v12
P = lambda k: CARDS[k].power

def test_objectives_wait_for_the_end_of_turn(g):
    c, big, small = put(g, "caliban"), put(g, "hulk", 1, 1), put(g, "wasp", 1, 2)
    put(g, "thing"); put(g, "attuma", 0, 1); g.resolve(); assert big.perm == P("hulk")
    put(g, "hulk", 0, 2); g.resolve(); assert big.perm == P("hulk") - 6 and c.used and small.perm == P("wasp")
    g.resolve(); assert big.perm == P("hulk") - 6                                   # une seule fois

def test_en_sabah_nur(g):
    e = put(g, "ensabahnur"); g.deck[0] = [g.new_card("hulk", 0)]
    put(g, "wasp"); [put(g, k, 0, l) for l in (1, 2) for k in ("cyclops", "thing")]
    g.resolve(); assert e.d.key == "celestial" and g.board[0][0][1].d.key == "hulk" and g.deck[0][0].d.key == "wasp"

def test_gambit_polaris_selene_horsemen(g):
    c = put(g, "gambithod"); a, b = put(g, "wasp", 1, 1), put(g, "hulk", 1, 2); g.made_cost[0] = 5; g.resolve(); assert g.on_board(a)
    g.made_cost[0] = 6; g.resolve(); assert not g.on_board(a) and g.on_board(b)
    p = put(g, "polarishop", 0, 1); hand(g, 0, "hulk"); g.buff(b, -4); g.resolve(); assert len(g.hand[0]) == 1
    g.buff(b, -1); g.resolve(); assert not g.hand[0] and keys(g, 1) == ["polarishop", "hulk"]
    s = put(g, "selenehof", 0, 2); put(g, "wasp", 0, 2); put(g, "thing", 0, 2); v = b.perm
    g.resolve(); assert b.perm == v - 5 and s.perm == P("selenehof") + 5

def test_created_cards_count_for_gambit(g):
    x = g.new_card("hulk", 0); x.created = True; x.loc = 0; g.board[0][0].append(x); g.staged[0] = [(x, None)]; g.resolve()
    play(g, ("thing", 0, 1)); assert g.made_cost == [6, 0]

def test_steal_and_deacon_frost(g):
    d = put(g, "deaconfrost", 0, 2); a, b = put(g, "hulk", 1, 0), put(g, "thing", 1, 0)
    l = play(g, ("laufey", 0, 0)); assert l.perm == P("laufey") + 2 and a.perm == P("hulk") - 1 and g.thieves == [1, 0]
    put(g, "colossus", 1, 0); g.steal(l, [g.board[0][1][-1]], 2); assert l.perm == P("laufey") + 2          # Colossus ne perd rien
    g.deck[1] = [g.new_card(k, 1) for k in ("wasp", "hulk", "wingbeat")]
    s = play(g, ("silversable", 0, 1)); assert s.perm == 2 and g.deck[1][1].perm == P("hulk") - 2
    target = put(g, "hulk", 1, 2); g.thieves[0] = 3; g.resolve(); assert d.d.key == "behemoth" and d.perm == P("behemoth") + P("hulk") and target.perm == 0

def test_vampires(g):
    k = put(g, "vampkillmonger"); g.energy[0] = 1; g.resolve(); assert not g.hand[0]
    g.energy[0] = 0; g.resolve(); assert [c.d.key for c in g.hand[0]] == ["vampspear"]
    h, = hand(g, 1, "hulk"); play(g, ("vampspear", 0, 1)); assert h.perm == P("hulk") - 2 and k.perm == P("vampkillmonger") + 2
    w, = hand(g, 1, "wasp")[-1:]; d = play(g, ("dragonmoon", 0, 2)); assert d.perm == P("dragonmoon") + 1 and w.perm == P("wasp") - 1        # coût 0 : pair
    f = put(g, "thing", 1, 1); e = play(g, ("vampenchantress", 0, 1)); n = len({a.base for a in g.allies(0) if a is not e})
    assert e.perm == P("vampenchantress") + n and f.perm == P("thing") - n

def test_zombie_blade(g):
    put(g, "zombieblade"); x, = hand(g, 1, "hulk"); play(g, ("wasp", 0, 1)); assert x.perm == P("hulk")
    play(g, ("medusa", 0, 1)); h = [c for c in g.allies(0) if c.d.key == "zombiehorde"]; assert len(h) == 1 and h[0].perm == 1 and x.perm == P("hulk") - 1
    play(g, ("medusa", 0, 2)); assert h[0].perm == 2 and sum(c.d.key == "zombiehorde" for c in g.allies(0)) == 1

def test_merges(g):
    a = put(g, "agony"); p = play(g, ("peniparker", 0, 0)); assert keys(g) == ["peniparker"] and p.perm == P("peniparker") + P("agony") and g.next_energy[0] == 1
    assert [c.d.key for c in g.hand[0]] == ["spdr"]
    t = g.turn; play(g, ("spdr", 0, 0)); assert p.perm == P("peniparker") + P("agony") + P("spdr") and p.roam == t + 1 and g.next_energy[0] == 2
    assert not g._move_targets(p); g.turn += 1; assert g._move_targets(p) == [1, 2]
    m = play(g, ("manspider", 0, 1)); assert m.perm == P("manspider")                                       # SP//dr n'est plus là
    w = play(g, ("hulk", 0, 2)); m = play(g, ("manspider", 0, 1)); assert not g.on_board(w) and m.perm == 2 * (P("manspider") + P("hulk"))
    s = put(g, "strangesupreme", 0, 2); g.board[0][0] = []; g.board[1][0] = []; g.dirty = True; s.created = False
    g.spawn("tiger", 0, 0); v = g.board[0][0][0].perm; g.resolve(); assert s.perm == P("strangesupreme") + v + 2 and keys(g) == []

def test_phoenix_force(g):
    x = put(g, "hulk"); g.destroy([x]); play(g, ("phoenixforce", 0, 1)); assert keys(g, 1) == ["hulk"] and x.perm == P("hulk") + P("phoenixforce")
    for _ in range(2):
        g.turn += 1; assert g._move_targets(x) == [0, 2]

def test_created_cards_support(g):
    g.deck[0] = [g.new_card(k, 0) for k in ("rock", "hulk", "wasp")]; g.deck[0][0].created = True
    e = put(g, "kingeitri"); g.staged[0] = [(e, 3)]; g.resolve(); assert [c.d.key for c in g.hand[0]] == ["rock"]
    m, = hand(g, 0, "mockingbird")[-1:]; g.board[0][0] = []; g.dirty = True; put(g, "tiger"); put(g, "squirrel"); w = put(g, "wasp"); w.created = False
    assert g.cost(m) == CARDS["mockingbird"].cost - 2

def test_scarlet_queen_free_skill(g):
    put(g, "scarletqueen"); g.deck = [[], []]; g.start_turn(); s, = g.hand[0]; assert s.skill and s.created and g.cost(s) == 0
    g.turn += 1; assert g.cost(s) == s.cost

def test_mobius(g):
    put(g, "mobius"); a, = hand(g, 0, "wasp"); b, c = hand(g, 1, "hulk", "death"); a.cost_mod = 1; b.cost_mod = -2; g.destroyed_count = 3
    assert g.cost(a) == a.base and g.cost(b) == b.base and g.cost(c) == c.base
    a.cost_mod = -1; b.cost_mod = 1; assert g.cost(a) == 0 and g.cost(b) == b.base + 1

def test_thor_and_bill(g):
    t = play(g, ("thor", 0, 0)); b = play(g, ("betaray", 0, 0)); assert {"mjolnir", "stormbreaker"} <= {c.d.key for c in g.deck[0]}
    play(g, ("mjolnir", 0, 1)); play(g, ("stormbreaker", 0, 1)); assert t.perm == P("thor") + 7 and b.perm == 2 * P("betaray")

def test_big_card_discounts(g):
    d, s = hand(g, 0, "elderdragon", "skaar"); w, h = put(g, "wasp"), put(g, "hulk"); g.buff(w, 1)
    assert g.cost(d) == d.base - 1 and g.cost(s) == s.base - 2 and P("hulk") >= 10
    put(g, "bluemarvel", 0, 1); assert g.cost(d) == d.base - 2                         # les bonus Continu comptent
    c = put(g, "chamber", 0, 2); put(g, "gamora", 0, 2); g.staged[0] = [(c, 3)]; g.resolve(); assert c.perm == P("chamber") + 6

def test_hulkling_hides_its_text():
    from pysnap.carddefs import SIXES
    seen = set()
    for s in range(60):
        g = Game(["hulkling"] + DECKS["destroy"][:11], DECKS["ongoing"], s); h = g.roster[0][0]; seen.add(h.t.key); assert h.t.key in SIXES
    assert len(seen) > 10
    seen = {next(c for z in (w.hand[0], w.deck[0]) for c in z if c.d.key == "hulkling").t.key for w in (g.determinize(1, s) for s in range(40))}
    assert len(seen) > 5 and {c.t for w in [g.determinize(0, 1)] for c in w.hand[0] + w.deck[0] if c.d.key == "hulkling"} == {h.t}

def test_karen_speed_rogue(g):
    a, b, c = put(g, "mistyknight"), put(g, "medusa"), put(g, "cyclops"); play(g, ("karenpage", 0, 1))
    assert (a.perm, b.perm, c.perm) == (P("mistyknight") + 2, P("medusa") + 2, P("cyclops") + 2)
    s = put(g, "speed", 0, 2); g.full_turns = [0, 0]; g.energy[0] = 0; g.resolve(); assert g.power(s) == P("speed") + 1
    g.energy[0] = 2; g.resolve(); assert g.power(s) == P("speed") + 1
    x, y = hand(g, 1, "ultron", "wasp"); r = play(g, ("roguescion", 0, 1)); assert r.t.key == "ultron" and x.silenced and "drone" in keys(g, 2)

def test_omega_sentinel_and_ikari(g):
    i, = hand(g, 0, "ikari"); i.cost_mod = -i.base; a, b = put(g, "hulk", 1, 0), put(g, "wasp", 1, 1); assert g.legal_actions(0, False) == [21]
    o = put(g, "omegasentinel", 0, 2); g.staged[0] = [(o, 3)]; g.resolve(); assert a.perm == P("hulk") - 7
    assert [x for x in g.legal_actions(0, False) if x < 21] == [0]

def test_knights_vow(g):
    a, b = hand(g, 0, "hulk", "wasp"); play(g, ("knightsvow", 0, 0)); assert g.cost(a) == a.base - 1 and b.perm == P("wasp") + 3 and a.perm == P("hulk")

def test_martyr_loses_on_purpose(g):
    m = put(g, "martyr"); put(g, "wasp", 1, 0); g.priority = 0; g.turn = 6
    put(g, "cyclops", 1, 1); put(g, "wasp", 0, 2); put(g, "cyclops", 1, 2); w = put(g, "iceman", 0, 1); w.perm = 4; g.dirty = True
    assert g.leader() == 0; g.advance(); assert m.loc != 0 and g.winner == 1

def test_sinister_six():
    evil = ["wasp", "antman", "medusa", "cyclops", "thing", "hulk"]; g = Game(evil + ["sinistersix", "wingbeat", "mistyknight", "shocker", "gamora", "abomination"], DECKS["ongoing"], 1, ["ruins"] * 3)
    r = {c.d.key: c for c in g.roster[0]}; assert sum(c.evil == 1 for c in g.hand[0]) == sum(not c.skill and c.d.key != "sinistersix" for c in g.hand[0])
    g.open = [True] * 3; g.hand[0] = []; g.deck[0] = [r["sinistersix"]]; g.evil[0] = 0
    for c in g.roster[0]:
        c.evil = int(c.d.key in evil)
    for n, k in enumerate(evil):
        c = r[k]; c.loc = n % 3; g.board[c.loc][0].append(c); g.staged[0] = [(c, None)]; g.resolve()
    s, = g.allies(0); assert s.d.key == "sinistersix" and s.loc == 2 and s.perm == P("sinistersix") + sum(r[k].perm for k in evil) and not g.deck[0]

def test_incursion_and_madame_web(g):
    a = put(g, "wasp"); play(g, ("incursion", 0, 0)); assert g.locs[0].key != "ruins" and not g._move_targets(a)
    g.turn += 1; assert g._move_targets(a) == [1, 2]
    put(g, "madameweb", 0, 1); x, y = put(g, "hulk", 0, 1), put(g, "thing", 0, 1); assert g._move_targets(x) == g._move_targets(y) == [0, 2]
    g.act(0, MOVE0 + (4 + 1) * 3 + 2); assert not g._move_targets(y)

def test_electro_and_destroyer(g):
    play(g, ("electro", 0, 0)); assert g.max_energy == [1, 0]; hand(g, 0, "wasp", "antman"); g.energy[0] = 9
    g.act(0, 1); assert [a for a in g.legal_actions(0, False) if a < 21] == []
    g.staged = [[], []]; put(g, "hulk", 0, 2); d = play(g, ("destroyer", 0, 0)); assert [c.loc for c in g.allies(0)] == [0, 0] and g.on_board(d)

def test_selene_negasonic_valkyrie(g):
    a, b = hand(g, 0, "wasp", "hulk"); x, y = hand(g, 1, "thing", "hulk"); play(g, ("selene", 0, 0)); assert a.perm == P("wasp") - 3 and x.perm == P("thing") - 3 and b.perm == y.perm == P("hulk")
    n = put(g, "negasonic", 0, 1); play(g, ("hulk", 1, 1)); assert keys(g, 1, 1) == [] and n.used
    play(g, ("hulk", 1, 1)); assert keys(g, 1, 1) == ["hulk"]
    v = play(g, ("valkyrie", 0, 1)); assert {c.perm for p in (0, 1) for c in g.board[1][p]} == {3}

def test_mbaku_jumps_from_the_deck(g):
    m = g.new_card("mbaku", 0); g.deck[0] = [m]; g.turn = 6; put(g, "hulk", 0, 0); put(g, "hulk", 0, 2); g.advance(); assert m.loc == 1 and g.on_board(m)

def test_ms_marvel_omega_red(g):
    put(g, "msmarvel", 0, 1); put(g, "mistyknight"); put(g, "antman"); put(g, "wasp", 0, 2); put(g, "medusa", 0, 2)
    assert g.loc_power(0, 0) == P("mistyknight") + P("antman") and g.loc_power(2, 0) == P("wasp") + P("medusa") + 6
    o = put(g, "omegared", 0, 1); assert g.loc_power(0, 0) == P("mistyknight") + P("antman") + 3
    h = put(g, "hulk", 1, 1); h.perm = 90; g.dirty = True; assert g.loc_power(0, 0) == P("mistyknight") + P("antman")

def test_rescue_crossbones_hitmonkey(g):
    r = play(g, ("rescue", 0, 0)); g.turn += 1; play(g, ("wasp", 0, 0)); assert r.perm == P("rescue") + 5
    c, = hand(g, 0, "crossbones"); g.energy[0] = 9; assert [a for a in g.legal_actions(0, False) if a < 21] == [0]
    h = play(g, ("hitmonkey", 0, 1), ("wasp", 0, 1), ("wasp", 0, 2)); assert h.perm == P("hitmonkey") + 4

def test_bounce(g):
    a, k = put(g, "hulk"), put(g, "kittypryde"); g.buff(a, 2); play(g, ("beast", 0, 0)); assert [c.d.key for c in g.hand[0]] == ["hulk", "kittypryde"]
    assert k.perm == P("kittypryde") + 1 and g.cost(a) == a.base; g.turn += 1; assert g.cost(a) == a.base - 1 and g.cost(k) == 0 and a.perm == P("hulk") + 2
    g.hand[0] = []; g.board[0][0] = []; g.dirty = True; w, t = put(g, "mistyknight"), put(g, "thing", 0, 1); play(g, ("falcon", 0, 2)); assert g.hand[0] == [w] and g.on_board(t)
    k = put(g, "kittypryde", 0, 1); v = k.perm; g.deck = [[], []]; g.start_turn(); assert k in g.hand[0] and k.perm == v + 1
    hand(g, 0, *["wasp"] * 7); k = put(g, "kittypryde", 0, 1); g.hand[0] = g.hand[0][:7]; g.start_turn(); assert g.on_board(k)

def test_hood_annihilus_sentry(g):
    h = play(g, ("hood", 0, 0)); assert [c.d.key for c in g.hand[0]] == ["demon"]
    s, = hand(g, 0, "sentry")[-1:]; g.energy[0] = 9; assert [a % 3 for a in g.legal_actions(0, False) if a < 3] == [0, 1]
    play(g, ("sentry", 0, 1)); assert keys(g, 2) == ["void"]
    [put(g, "wasp", 1, 0) for _ in range(4)]; play(g, ("annihilus", 0, 1)); assert keys(g, 2) == [] and keys(g, 2, 1) == ["void"] and not g.on_board(h)

def test_gladiator_misery_maximus(g):
    g.deck[1] = [g.new_card("wasp", 1)]; play(g, ("gladiator", 0, 0)); assert keys(g, 0, 1) == [] and not g.deck[1] and g.destroyed_count == 1
    g.deck[1] = [g.new_card("hulk", 1)]; play(g, ("gladiator", 0, 0)); assert keys(g, 0, 1) == ["hulk"]
    put(g, "squirrelgirl", 0, 1); play(g, ("misery", 0, 1)); assert keys(g, 1) == ["misery"] and keys(g, 2) == ["squirrel"]
    g.deck[1] = [g.new_card("wasp", 1) for _ in range(3)]; g.hand[1] = []; play(g, ("maximus", 0, 2)); assert len(g.hand[1]) == 2

def test_jean_grey_and_alioth(g):
    put(g, "jeangrey", 0, 1); hand(g, 1, "wasp", "wasp"); g.energy = [9, 9]; assert [a for a in g.legal_actions(1, False) if a < 21] == [1, 4]
    g.act(1, 1); assert [a for a in g.legal_actions(1, False) if a < 21] == [0, 1, 2]
    g.staged = [[], []]; g.board[1][1] = []; g.priority = 0; w = play(g, ("alioth", 0, 0), ("ironheart", 1, 0), ("thing", 0, 2)); x = g.board[0][1][0]; assert x.silenced

def test_objective_without_target_is_lost(g):
    c = put(g, "caliban"); [put(g, "hulk", 0, l) for l in range(3)]; g.resolve(); assert c.used
    e = put(g, "hulk", 1, 1); g.resolve(); assert e.perm == P("hulk")
    s = put(g, "selenehof", 0, 1); g.board[1][1] = []; g.dirty = True; g.resolve(); assert s.used and s.perm == P("selenehof")

def test_every_skill_is_in_scarlet_witch_list():
    from pysnap.carddefs import SKILLS
    assert set(SKILLS) == {k for k, c in CARDS.items() if "skill" in c.rules} - {"vampspear", "ritual1", "ritual2", "ritual3", "temporal"}


# ---------- v13
def test_supergiant_puts_cards_to_sleep(g):
    play(g, ("supergiant", 0, 0)); g.turn += 1; w = play(g, ("ironheart", 0, 1)); e = play(g, ("hulk", 1, 1))
    assert not w.revealed and not e.revealed and g.loc_power(1, 1) == 0 and len(g.asleep) == 2 and g.board[0][0][0].perm == P("supergiant")
    assert not g._move_targets(w) and [c.d.key for c in g.sleeping(1, 0)] == ["ironheart"]
    g.turn += 1; play(g, ("wasp", 0, 2)); assert g.board[2][0][0].revealed                       # un seul tour concerné
    seen = {g.determinize(0, s).board[1][1][0].d.key for s in range(30)}; assert len(seen) > 5      # le joueur 0 ne sait pas ce que c'est
    assert all(g.determinize(1, s).board[1][1][0] .d.key == "hulk" for s in range(5))
    g.turn = 6; g.priority = 0; g.advance(); assert w.revealed and e.revealed and g.board[0][0][0].perm + g.board[2][0][0].perm > P("supergiant") + P("wasp")

def test_malekith(g):
    g.deck[0] = [g.new_card(k, 0) for k in ("hulk", "squirrelgirl")]; play(g, ("malekith", 0, 0)); x = g.board[0][0][1]
    assert x.d.key == "squirrelgirl" and not x.revealed and keys(g, 1) == []; g.turn = 6; g.advance(); assert x.revealed and keys(g, 1) == ["squirrel"]

def test_iron_patriot(g):
    put(g, "hulk", 0, 0); play(g, ("ironpatriot", 0, 0)); x, = g.hand[0]; assert x.base >= 4 and x.cost_mod == 0
    g.turn += 1; g.resolve(); assert x.cost_mod == -3; g.turn += 1; g.resolve(); assert x.cost_mod == -3
    play(g, ("ironpatriot", 0, 1)); y = g.hand[0][-1]; put(g, "hulk", 1, 1); g.turn += 1; g.resolve(); assert y.cost_mod == 0

def test_maria_wilson_gorgon(g):
    play(g, ("mariahill", 0, 0)); assert g.hand[0][0].base == 2
    w, = hand(g, 0, "wilsonfisk"); assert g.cost(w) == 3; put(g, "hulk", 1, 0); assert g.cost(w) == 5; put(g, "hulk"); assert g.cost(w) == 3
    put(g, "gorgon"); a, b = hand(g, 1, "wasp", "hulk"); a.created = b.created = True; assert g.cost(a) == 1 and g.cost(b) == 6

def test_joaquin_repeats_ones(g):
    put(g, "joaquin"); play(g, ("squirrelgirl", 0, 0)); assert keys(g, 1) == ["squirrel"] * 2
    b = put(g, "hulk", 0, 2); play(g, ("medusa", 0, 1)); assert g.board[1][0][-1].perm == P("medusa") + 3

def test_horde(g):
    play(g, ("thehunger", 0, 0)); h, = [c for c in g.allies(0) if c.d.key == "zombiehorde"]; assert h.perm == 3
    z = play(g, ("zombiegiant", 0, (h.loc + 1) % 3)); assert h.perm == 5 and z.perm == P("zombiegiant") + 5
    l = (h.loc + 2) % 3; put(g, "zombiewanda", 0, l); play(g, ("wasp", 0, l)); assert h.perm == 7
    r = play(g, ("zombiereed", 0, l)); assert h.perm == 11; v = r.perm; [setattr(c, "created", c is h) for c in g.allies(0)]
    g.staged[0] = [(r, 3)]; g.resolve(); assert h.perm == 12 and r.perm == v

def test_fantomex_marrow_wild_child(g):
    f, w = put(g, "fantomex"), put(g, "wildchild", 0, 1); a, b, c = [put(g, "hulk", 1, 2) for _ in range(3)]
    assert g.power(w) == P("wildchild"); m, = hand(g, 0, "marrow"); g.discard(0, [m]); assert g.power(w) == P("wildchild") + 4
    assert a.perm + b.perm + c.perm == 3 * P("hulk") - 7; g.staged[0] = [(f, 3)]; g.resolve(); assert a.perm + b.perm + c.perm == 3 * P("hulk") - 7
    f.used = False; g.destroy([put(g, "wasp", 0, 2)]); v = c.perm; g.staged[0] = [(f, 3)]; g.resolve()
    assert g.power(w) == P("wildchild") + 8 and a.perm + b.perm == 3 * P("hulk") - 11 - v and c.perm == v

def test_zombie_captain_marvel(g):
    z = put(g, "zombiecarol"); put(g, "wasp"); put(g, "wasp"); put(g, "hulk", 1, 2); g.staged[0] = [(z, 3)]; g.resolve(); assert z.perm == P("zombiecarol") + 6 and z.loc == 2

def test_blink_daken(g):
    g.deck[0] = [g.new_card(k, 0) for k in ("antman", "squirrelgirl")]; g.deck[0][0].base = 9; x = play(g, ("cyclops", 0, 0)); play(g, ("blink", 0, 1))
    assert keys(g) == ["antman"] and x in g.deck[0]
    d = play(g, ("daken", 0, 2)); s = g.hand[0][-1]; assert s.d.key == "shard"; g.discard(0, [s]); assert d.perm == 2 * P("daken")

def test_toxin_frigga(g):
    a, b = put(g, "wasp"), put(g, "hulk"); t = play(g, ("toxin", 0, 0)); assert g.hand[0] == [a, b] and t.perm == P("toxin") + 4
    f = play(g, ("frigga", 0, 1)); assert g.hand[0][-1].d.key == "toxin" and g.hand[0][-1].perm == t.perm and g.hand[0][-1].created

def test_sparky_and_lin_lie(g):
    s, a = put(g, "sparky"), put(g, "hulk", 0, 1); g.move(a, 2); g.staged[0] = [(s, 3)]; g.resolve(); assert a.loc == 1 and a.perm == P("hulk") + 2
    l = play(g, ("linlie", 0, 0)); w = next(c for c in g.allies(0) if c.d.key == "fuxi"); assert w.loc != 0 and g.power(l) == P("linlie"); g.move(w, 0); assert g.power(l) == P("linlie") + 8

def test_shanna_gilgamesh(g):
    from pysnap import carddefs
    log, old = [], g.trigger_reveal; g.trigger_reveal = lambda c: (log.append(c), old(c)); s = play(g, ("shanna", 0, 0)); del g.trigger_reveal
    assert log[0] is s and len(log) >= 4 and all(c.base == 1 for c in log[1:4]) and [c.d.key != "shanna" for c in log[1:4]] == [True] * 3
    g.board = [[[], []] for _ in range(3)]; g.next_fx = [[], []]; g.dirty = True; a = put(g, "wasp"); g.buff(a, 1); put(g, "wasp"); assert play(g, ("gilgamesh", 0, 1)).perm == P("gilgamesh") + 1

def test_virus(g):
    a, b = put(g, "typhoidmary"), put(g, "wasp"); play(g, ("virus", 0, 0)); assert g.power(a) == P("typhoidmary") + 1 and g.power(b) == P("wasp") + 1
    v, = g.hand[0]; assert v.d.key == "virus"; play(g, ("virus", 0, 1)); assert g.power(a) == P("typhoidmary") + 2

def test_shadowlands_daredevil_deafening(g):
    g.deck[0] = []; d = play(g, ("shadowdd", 0, 0)); assert [c.d.key for c in g.deck[0]] == ["demon"] * 3; g.draw(0); assert d.perm == P("shadowdd") + 2
    a, b = put(g, "hulk", 1, 1), put(g, "wong", 1, 1); play(g, ("deafening", 0, 1)); assert b.silenced == (b.base <= 3) and not a.silenced

def test_new_skills_reach_scarlet_witch():
    from pysnap.carddefs import SKILLS
    assert {"thehunger", "virus", "deafening"} <= set(SKILLS)


# ---------- v14
def activate(g, c):
    g.staged[c.owner] = [(c, 3)]; g.resolve()

def test_angel_replaces(g):
    a = g.new_card("angel", 0); g.deck[0].insert(3, a); w = put(g, "wasp", 0, 1); g.destroy([w])
    assert keys(g, 1) == ["angel"] and a not in g.deck[0]
    b = g.new_card("angel", 0); b.silenced = True; g.hand[0] = [b]; g.destroy([put(g, "wasp")]); assert keys(g) == []

def test_black_cat_makkari_bruce(g):
    c, m = hand(g, 0, "blackcat", "makkari"); g.resolve()
    assert c in g.discarded[0] and m not in g.hand[0] and m in g.allies(0) and g.last_played[0] is not m
    b = put(g, "brucebanner"); g.buff(b, 3); g.energy = [0, 0]; [g.resolve() for _ in range(20)]; assert b.d.key == "brucebanner"
    g.energy = [1, 0]; [g.resolve() for _ in range(40)]; assert b.d.key == "hulk" and b.perm == P("hulk") + 3

def test_placement_limits_and_war_machine(g):
    gi, cu = hand(g, 0, "giganto", "cullobsidian"); g.energy = [20, 20]
    assert [g.can_play(0, gi, l) for l in range(3)] == [True, False, False] and not any(g.can_play(0, cu, l) for l in range(3))
    put(g, "antman", 0, 2); assert [g.can_play(0, cu, l) for l in range(3)] == [False, False, True]
    put(g, "professorx", 1, 1); g.locs[0] = LOCATIONS["sanctum"]; assert not g.can_play(0, gi, 0)
    put(g, "warmachine", 0, 2); assert all(g.can_play(0, x, l) for x in (gi, cu) for l in range(3))

def test_invisible_woman_hides_until_the_end(g):
    put(g, "invisiblewoman"); h = play(g, ("medusa", 0, 0)); o = play(g, ("wasp", 1, 0))
    assert not h.revealed and o.revealed and g.loc_power(0, 0) == P("invisiblewoman")
    g.turn = 6; g.advance(); assert h.revealed and g.done

def test_leader(g):
    g.priority = 1; play(g, ("cyclops", 1, 1), ("hulk", 1, 2), ("leader", 0, 0)); assert keys(g, 2, 0) == ["hulk"] and keys(g, 1, 0) == []

def test_mojo_orka(g):
    m = put(g, "mojo"); o = put(g, "orka", 0, 1); assert g.power(o) == P("orka") + 7
    for p in (0, 1):
        while len(g.board[0][p]) < 4: put(g, "wasp", p)
    assert g.power(m) == P("mojo") + 6; put(g, "wasp", 0, 1); assert g.power(o) == P("orka")

def test_morph_mirage(g):
    x, = hand(g, 1, "hulk"); g.buff(x, 3); m = play(g, ("morph", 0, 0)); assert m.d.key == "hulk" and m.perm == P("hulk") + 3 and x in g.hand[1]
    y, = [c for c in hand(g, 1, "antman")]; g.hand[1] = [x, y]; play(g, ("mirage", 0, 1)); z = g.hand[0][-1]; assert z.d.key == "antman" and z.perm == P("antman") + 2 and y in g.hand[1]

def test_mysterio(g):
    m = play(g, ("mysterio", 0, 0)); i = next(c for c in g.allies(0) if c.d.key == "illusion"); assert i.loc != 0
    g.buff(m, 1); activate(g, m); assert i.perm == P("mysterio") + 1 and m.perm == 0

def test_random_hand_cards(g):
    play(g, ("nickfury", 0, 0)); assert [c.base for c in g.hand[0]] == [6] * 3; g.hand[0] = []
    play(g, ("coulson", 0, 0)); assert [c.base for c in g.hand[0]] == [4, 5]; g.hand[0] = []
    play(g, ("valentina", 0, 0)); x, = g.hand[0]; assert x.cost == 4 and x.perm == x.d.power - 2; g.hand[0] = []
    play(g, ("katebishop", 0, 1)); assert len({c.d.key for c in g.hand[0]}) == 2 and all("arrow" in c.d.key for c in g.hand[0])

def test_arrows(g):
    a = play(g, ("acidarrow", 0, 0)); assert a.owner == 1
    play(g, ("grapplearrow", 0, 1)); w = play(g, ("wasp", 0, 2)); assert w.loc == 1
    b = play(g, ("arrow", 0, 2)); g.turn += 1; play(g, ("wasp", 0, 2)); assert b.perm == P("arrow") + 4
    p = put(g, "pymarrow", 0, 1); assert g.power(p) == P("pymarrow"); put(g, "wasp", 0, 1); assert g.power(p) == P("pymarrow") + 3

def test_quake_swaps_locations_only(g):
    g.locs = [LOCATIONS[k] for k in ("ruins", "xandar", "necrosha")]; g.open = [True, True, False]; w = put(g, "wasp", 0, 1); g.turn = 2
    play(g, ("quake", 0, 0)); assert [x.key for x in g.locs] == ["ruins", "necrosha", "xandar"] and g.open == [True, False, True] and w.loc == 1
    g.start_turn(); assert g.open == [True] * 3 and [x.key for x in g.locs] == ["ruins", "necrosha", "xandar"]

def test_rhino_yellowjacket_samurai_stature(g):
    w = put(g, "hulk"); play(g, ("yellowjacket", 0, 0)); play(g, ("rhino", 0, 0)); assert w.perm == P("hulk") - 1 and "rock" in keys(g)
    s, = hand(g, 0, "stature"); assert g.cost(s) == 5; a, b = hand(g, 1, "hulk", "wasp"); play(g, ("silversamurai", 0, 1))
    assert g.discarded[1] == [b] and g.discarded[0] == [s]; t, = hand(g, 0, "stature"); assert g.cost(t) == 1

def test_ares_namora_surtur_wiccan(g):
    for p, k in ((0, "hulk"), (1, "wasp")): g.deck[p] = [g.new_card(k, p) for _ in range(3)]
    assert play(g, ("ares", 0, 0)).perm == P("ares") + 6 and play(g, ("ares", 1, 0)).perm == P("ares")
    s, b, c = put(g, "surtur", 0, 1), put(g, "wasp", 0, 2), put(g, "hulk", 1, 2); play(g, ("namora", 0, 0)); assert s.perm == P("surtur") + 5 and b.perm == P("wasp") + 5 and c.perm == P("hulk")
    play(g, ("hulk", 0, 2)); assert s.perm == P("surtur") + 7; play(g, ("cyclops", 0, 2)); assert s.perm == P("surtur") + 7
    g.turn, g.full_turns, g.max_energy = 3, [2, 1], [0, 0]; play(g, ("wiccan", 0, 1), ("wiccan", 1, 1)); assert g.max_energy == [2, 0]

def test_black_knight(g):
    put(g, "blackknight"); a, b = hand(g, 0, "hulk", "thing"); g.discard(0, [a]); e = g.hand[0][-1]; assert e.d.key == "ebonyblade" and e.perm == P("hulk")
    g.discard(0, [b]); assert g.hand[0] == [e]; e = put(g, "ebonyblade", 0, 1); assert not g.destroy([e])

def test_loki_pixie(g):
    play(g, ("loki", 0, 0)); assert sorted(c.d.key for c in g.deck[0]) == sorted(c.d.key for c in g.roster[1]) and all(c.cost_mod == -1 and c.created for c in g.deck[0])
    d = g.deck[1]; r = put(g, "rock", 1, 2); d.append(r); v = sorted(c.base for c in d); play(g, ("pixie", 1, 1)); assert sorted(c.base for c in d) == v and r.base == r.d.cost

def test_sersi_victoria(g):
    w = put(g, "cyclops"); play(g, ("sersi", 0, 0)); assert w.base == 4 and w.perm == w.d.power
    v = put(g, "victoriahand", 0, 1); g.create_in_hand("wasp", 0); x = g.hand[0].pop(); y = put(g, "wasp", 0, 1); g.place(x, 1); assert g.power(x) == P("wasp") + 2 and g.power(y) == P("wasp")

def test_ajax_and_auras(g):
    a = put(g, "ajax", 0, 2); assert g.power(a) == P("ajax"); g.buff(put(g, "wasp", 1, 1), -1); assert g.power(a) == P("ajax") + 1
    h, w = put(g, "hulk"), put(g, "wasp"); put(g, "manthing", 1); assert g.power(w) == P("wasp") - 2 and g.power(h) == P("hulk") and g.power(a) == P("ajax") + 2
    put(g, "usagent", 1); assert g.power(h) == P("hulk") - 3 and g.power(w) == P("wasp") - 2

def test_anti_venom_cannonball(g):
    x = g.deck[0][-1]; play(g, ("antivenom", 0, 0)); assert x.cost == 0 and x.perm == 0
    h = put(g, "hulk", 1, 1); put(g, "wasp", 1, 1); play(g, ("cannonball", 0, 1)); assert h.loc != 1
    g.board = [[[], []] for _ in range(3)]; g.dirty = True; h = put(g, "hulk", 1, 1)
    for l in (0, 2):
        for _ in range(4): put(g, "wasp", 1, l)
    play(g, ("cannonball", 0, 1)); assert not g.on_board(h) and keys(g, 1, 1) == ["rock"]

def test_nocturne_2099_hercules(g):
    n = put(g, "nocturne"); g.move(n, 1); assert g.locs[1].key != "ruins" and g.locs[0].key == "ruins"; g.locs[1] = LOCATIONS["ruins"]; g.dirty = True
    e, s = put(g, "hulk", 1, 2), put(g, "spiderman2099"); g.move(s, 2); assert e.perm == P("hulk") - 3
    g.turn = 4; h, w = put(g, "hercules", 0, 1), put(g, "wasp"); g.move(w, 1); assert w.loc != 1; g.move(w, 1); assert w.loc == 1

def test_snowguard(g):
    play(g, ("snowguard", 0, 0)); assert [c.d.key for c in g.hand[0]] == ["snowhawk", "snowbear"]
    g.locs[1] = LOCATIONS["xandar"]; w = put(g, "wasp", 0, 1); g.turn = 3; assert g.power(w) == P("wasp") + 1
    play(g, ("snowhawk", 0, 0)); assert g.power(w) == P("wasp"); g.start_turn(); assert g.power(w) == P("wasp"); g.start_turn(); assert g.power(w) == P("wasp") + 1
    g.locs[2] = LOCATIONS["murderworld"]; put(g, "hulk", 1, 2); g.turn = 5; play(g, ("snowbear", 0, 2)); assert keys(g, 2, 1) == ["hulk"]
    g.locs[2] = LOCATIONS["monster_island"]; play(g, ("snowbear", 0, 2)); assert keys(g, 2, 1) == ["hulk", "monster"]

def test_white_widow(g):
    play(g, ("whitewidow", 0, 0)); assert keys(g, 0, 1) == ["widowskiss"] and g.loc_power(0, 1) == P("widowskiss")
    put(g, "wasp", 1); put(g, "wasp", 1); assert len(keys(g, 0, 1)) == 3; play(g, ("wasp", 1, 0)); assert keys(g, 0, 1) == ["wasp"] * 3

def test_grand_design(g):
    play(g, ("merlinavalon", 0, 0)); d, = g.hand[0]; assert d.d.key == "granddesign" and g.cost(d) == 6
    c = g.new_card("wasp", 0); c.created, c.loc = True, 1; g.board[1][0].append(c); g.staged[0].append((c, None)); g.resolve(); assert g.cost(d) == 5
    h = put(g, "hulk", 0, 2); play(g, ("granddesign", 0, 0)); assert c.perm == P("wasp") + 5 and h.perm == P("hulk") + 5 and keys(g) == ["merlinavalon"]

def test_doomsday_rows(g):
    play(g, ("reedbeast", 0, 0)); x, = g.hand[0]; assert x.perm == x.d.power + 3
    put(g, "wasp"); r = play(g, ("reedbeast", 0, 0)); assert len(g.hand[0]) == 1 and g.power(r) == P("reedbeast") + sum(a.created for a in g.allies(0))
    g.hand[1] = hand(g, 1, "wasp", "wasp", "wasp"); g.energy = [9, 9]; put(g, "iwnamor", 0, 1)
    for _ in range(2): assert any(a < 21 for a in g.legal_actions(1)); g.act(1, next(a for a in g.legal_actions(1) if a < 21))
    assert not any(a < 21 for a in g.legal_actions(1))
    put(g, "wasp", 0, 2); put(g, "wasp", 0, 2); n = put(g, "iwnamor", 0, 2); assert g.power(n) == P("iwnamor") + 6

def test_professor_x_doomsday(g):
    x = put(g, "profxdoomsday"); a, b = hand(g, 0, "wasp", "hulk"); x.t.start_turn(g, x); assert a.perm == P("wasp") + 1 and b.perm == P("hulk")

def test_red_onslaught(g):
    r = put(g, "redonslaught"); assert len({t.key for t in r.trio}) == 3 and r.is_ongoing
    r.trio = tuple(CARDS[k] for k in ("mrfantastic", "armor", "bluemarvel")); g.dirty = True; w = put(g, "wasp")
    assert g.loc_power(1, 0) == 3 and g.power(w) == P("wasp") + 1 and not g.destroy([w])

def test_superior_iron_man(g):
    s = put(g, "superiorironman"); g.buff(s, 2); assert s.perm == P("superiorironman") + 4; put(g, "bluemarvel"); assert g.power(s) == P("superiorironman") + 6; g.buff(s, -1); assert s.perm == P("superiorironman") + 3
    h, = hand(g, 0, "superiorironman"); h.cost_mod = -1; assert g.cost(h) == 3; h.cost_mod = 1; assert g.cost(h) == 6

def test_vampire_chavez_kluh(g):
    put(g, "hulk", 0, 0); put(g, "hulk", 0, 1); t = [c for c in g.deck[1] if not c.skill][-1]; v = t.perm; c = play(g, ("vampchavez", 0, 2)); assert t.perm == v - 3 and c.perm == P("vampchavez") + 3
    hand(g, 0, "wasp", "hulk"); hand(g, 1, "hulk"); play(g, ("kluh", 0, 2)); assert sum(x.cost_mod for x in g.hand[0]) == -3 and sum(x.cost_mod for x in g.hand[1]) == 0

def test_zombies_nova_venom(g):
    n = play(g, ("zombienova", 0, 0)); horde = lambda: next(c for c in g.allies(0) if c.d.key == "zombiehorde"); assert horde().perm == 3
    g.move(horde(), 1) if horde().loc == 0 else None; v = play(g, ("zombievenom", 0, 0)); assert not g.on_board(n) and horde().perm == 9

def test_uatu_sees_locations(g):
    x = Game(["uatu"] + DECKS["destroy"][1:], DECKS["ongoing"], 5); real = [l.key for l in x.locs]
    assert all([l.key for l in x.determinize(0, s).locs] == real for s in range(9)) and any([l.key for l in x.determinize(1, s).locs] != real for s in range(9))

def test_morph_reveals_what_it_copies(g):
    hand(g, 1, "medusa"); m = play(g, ("morph", 0, 1)); assert m.d.key == "medusa" and m.perm == P("medusa") + 3

def test_war_machine_beats_electro(g):
    put(g, "electro"); hand(g, 0, "wasp", "wasp"); g.energy = [9, 9]; g.act(0, 0); assert not any(a < 21 for a in g.legal_actions(0))
    put(g, "warmachine", 0, 1); assert any(a < 21 for a in g.legal_actions(0))

# ---------- lot 4 : Dormammu, Agamotto, Zombie Venom, renforts de la main

def test_tombstone_uncle_ben_weapon_x(g):
    w = put(g, "weaponx", 0, 0); a, h = put(g, "uncleben", 0, 1), put(g, "hulk", 0, 1); b = put(g, "wasp", 0, 2)
    play(g, ("tombstone", 0, 0)); assert not g.on_board(a) and not g.on_board(b) and g.on_board(h) and keys(g, 1) == ["hulk"] and any(c.d.key == "spiderman" and c.loc != 1 for c in g.allies(0)) and w.perm == P("weaponx") + 2
    for _ in range(3): g.destroy([put(g, "wasp", 0, 2)])
    assert w.perm == P("weaponx") + 2 + 1 + 2 + 2
    g.destroy([put(g, "wasp", 1, 2)]); assert w.perm == P("weaponx") + 7

def test_dormammu_rituals():
    g = Game(["dormammu"] + DECKS["destroy"][1:], DECKS["ongoing"], 3, ["ruins"] * 3); g.open = [True] * 3
    d = g.roster[0][0]; r, = [c for c in g.hand[0] if c.d.key == "ritual1"]; assert g.cost(r) == 0 and not any(c.d.key == "ritual1" for c in g.hand[1])
    g.hand[0] = []; g.deck[0] = [d]; play(g, ("ritual1", 0, 0)); assert not g.hand[0]                      # rien de détruit : perdu
    g.destroy([put(g, "hulk"), put(g, "wasp")]); play(g, ("ritual1", 0, 0)); assert d.perm == P("dormammu") + P("hulk") and [c.d.key for c in g.hand[0]] == ["ritual2"] and [c.d.key for c in g.grave[0]] == ["wasp"]
    a, b = put(g, "hulk", 0, 0), put(g, "hulk", 1, 0); play(g, ("ritual2", 0, 0)); assert a.perm == b.perm == P("hulk") - 1 and d.perm == P("dormammu") + P("hulk") + 2 and g.hand[0][-1].d.key == "ritual3"
    play(g, ("ritual3", 0, 0)); assert not g.on_board(d) and g.on_board(a)
    c = put(g, "wasp"); play(g, ("ritual3", 0, 0)); assert keys(g) == ["dormammu"] and not g.on_board(a) and not g.on_board(c)

def test_agamotto():
    g = Game(["agamotto"] + DECKS["destroy"][1:], DECKS["ongoing"], 3, ["ruins"] * 3); g.open = [True] * 3
    a = g.roster[0][0]; assert sum(c.created for c in g.deck[0] + g.hand[0]) == 4
    g.hand[0], g.deck[0] = [], [a]; play(g, ("temporal", 0, 0)); assert g.hand[0] == [a] and a.perm == P("agamotto") + 3
    h = put(g, "hulk", 1, 0); play(g, ("winds", 0, 0)); assert h.loc == 1 and h.perm == P("hulk") - 5
    n = g.next_energy[0]; play(g, ("bolts", 0, 0)); assert g.next_energy[0] == n + 4
    put(g, "wasp", 0, 2); put(g, "hulk", 0, 2); play(g, ("images", 0, 2)); assert keys(g, 2) == ["hulk", "hulk"]

def test_morgan_and_death(g):
    a, b = hand(g, 0, "wasp", "hulk"); g.discard(0, [a]); c = put(g, "thing"); g.destroy([c])
    play(g, ("morganlefay", 0, 0)); assert a in g.hand[0] and c in g.hand[0] and a.perm == P("wasp") + 3 and c.perm == P("thing") + 3 and not g.grave[0]
    x, y = put(g, "wasp"), put(g, "hulk", 0, 1); g.destroy([x, y]); play(g, ("deathff", 0, 2)); assert g.on_board(x) and g.on_board(y) and not g.grave[0]

def test_horsemen(g):
    from pysnap.carddefs import HOOKS
    a = put(g, "archangel"); f = lambda c: c.t.objective(g, c)
    v = [put(g, "hulk", 0, 1) for _ in range(4)]; g.destroy(v[:3]); assert not f(a) or not a.t.objective; g.destroy(v[3:]); assert f(a)
    assert "hulk" in keys(g) and max(c.perm for c in g.board[0][0]) == P("hulk") + 5
    j = put(g, "juggernauthow", 0, 1); assert not f(j)
    for i, l in enumerate((1, 1, 2, 2, 2)): g.set_power(put(g, "wasp", 0, l), 20 + i)
    assert f(j) and j.perm == P("juggernauthow") + 6

def test_wolverine_and_storm(g):
    w, a = put(g, "wolverinehow"), put(g, "wasp", 0, 1); assert not w.t.objective(g, w); g.buff(w, 2); assert w.t.objective(g, w) and w.perm == P("wolverinehow") + 6 and a.perm == P("wasp") + 4
    s = put(g, "stormhof", 0, 1); h, = hand(g, 0, "hulk"); g.idle = [1, 0]; assert not s.t.objective(g, s)
    g.idle = [2, 0]; assert s.t.objective(g, s) and h.perm == P("hulk") + 2 and a.perm == P("wasp") + 6 and s.perm == P("stormhof")

def test_idle_streak():
    g = Game(DECKS["destroy"], DECKS["ongoing"], 0, ["ruins"] * 3)
    for n in (1, 2): g.act(0, 21); g.act(1, 21); assert g.idle == [n, n]
    g.energy = [0, 1]; g.act(0, 21); g.act(1, 21); assert g.idle == [0, 3]

def test_stick_and_jubilee(g):
    play(g, ("stick", 0, 0)); w = play(g, ("wasp", 0, 1)); assert w.perm == P("wasp") + P("stick"); assert play(g, ("wasp", 0, 1)).perm == P("wasp")
    j = put(g, "jubileess", 0, 1); g.buff(j, 2); d = g.deck[0]; x = next(c for c in reversed(d) if not c.skill); d.remove(x); d.append(x); v = x.perm; g.draw(0); assert x.perm == v + P("jubileess") + 2

def test_captain_carter_jack_flag_diamondback(g):
    a, b, c, cc = (put(g, k) for k in ("wasp", "wasp", "wasp", "captaincarter")); g.buff(cc, 3)
    assert g.power(a) == P("wasp") and g.power(c) == P("wasp") + P("captaincarter") + 3 and g.power(cc) == P("captaincarter") + 3
    j, x, y = put(g, "jackflag", 0, 1), put(g, "wasp", 0, 1), put(g, "wasp", 0, 1); g.buff(x, 1); assert g.power(x) == P("wasp") + 3 and g.power(y) == P("wasp") and g.power(j) == P("jackflag")
    put(g, "diamondback", 0, 2); x, y = put(g, "hulk", 1, 2), put(g, "hulk", 1, 2); g.buff(x, -1); assert g.power(x) == P("hulk") - 3 and g.power(y) == P("hulk")

def test_dolphin_and_sub_mariner(g):
    d = put(g, "dolphin"); assert play(g, ("wasp", 0, 0)).perm == P("wasp") + 1 and play(g, ("wasp", 0, 1)).perm == P("wasp") and play(g, ("wasp", 1, 0)).perm == P("wasp") and "move_once" in d.d.rules
    s = put(g, "submariner", 0, 1); g.buff(s, 3); x = g.hand[0][0]; assert x.d.cost == 1 and x.created and x.perm >= x.d.power + 3; n = len(g.hand[0]); g.buff(s, -1); assert len(g.hand[0]) == n

def test_helicarrier_bastion_askani_victory(g):
    h, = hand(g, 0, "helicarrier"); g.discard(0, [h]); assert len(g.hand[0]) == 7 and all(c.created and c.cost_mod == -1 for c in g.hand[0])
    g.hand[0] = []; put(g, "hulk"); put(g, "wasp"); play(g, ("bastion", 0, 0)); assert [(c.d.key, g.cost(c), c.perm) for c in g.hand[0]] == [("hulk", 2, 3), ("wasp", 2, 3)]
    a, b = hand(g, 0, "thing", "wasp"); play(g, ("motheraskani", 0, 1)); x = g.hand[0][-1]; assert x.d.key == "thing" and g.cost(x) == 3 and x.perm == P("thing") + 2 and a.perm == P("thing")
    g.hand[0] = []; play(g, ("majorvictory", 0, 2)); k = {c.d.key for c in g.hand[0]}; assert len(k) == 2 and k <= {"starlord", "gamora", "drax", "groot", "rocket", "mantis"}

def test_drax_shou_lao(g):
    assert play(g, ("drax", 0, 0)).perm == P("drax") and play(g, ("drax", 0, 1), ("wasp", 1, 1)).perm == P("drax") + 4
    g.multi = [2, 0]; w = play(g, ("wasp", 0, 2)); play(g, ("shoulao", 0, 2)); assert w.perm >= P("wasp") + 4

def test_stryfe(g):
    s = put(g, "stryfe"); hand(g, 0, "wasp", "medusa", "odin", "hulk"); assert not s.t.objective(g, s)
    n = g.reveals[0]; play(g, ("cable", 0, 1), ("wasp", 0, 1)); assert g.reveals[0] == n + 1
    g.reveals = [3, 0]; assert s.t.objective(g, s)

def test_first_ghost_rider_doom_witch(g):
    a, b = hand(g, 0, "thing", "hulk"); r = play(g, ("firstghostrider", 0, 0)); assert a in g.discarded[0] and r.perm == P("firstghostrider") - P("thing")
    put(g, "doomwitch"); assert [g.loc_power(l, 1) for l in range(3)] == [0, -4, -4]

def test_tarantula_lasher(g):
    t = put(g, "tarantula"); a, b = hand(g, 0, "wasp", "hulk"); t.t.end_turn(g, t); assert t.perm == P("tarantula") + 1 and a.perm == P("wasp") + 1 and b.perm == P("hulk") + 1
    e = put(g, "hulk", 1, 1); t.t.end_turn(g, t); assert t.perm == P("tarantula") + 1
    l = put(g, "lasher", 0, 1); l.t.on_activate(g, l); assert e.perm == P("hulk") - P("lasher")

def test_xorn_mole_man_viv(g):
    put(g, "xorn"); assert play(g, ("thing", 1, 0)).loc != 0 and play(g, ("thing", 0, 0)).loc != 0 and play(g, ("hulk", 1, 0)).loc == 0 and play(g, ("wasp", 0, 0)).loc == 0
    n, v = len(g.deck[0]), g.deck[0][-1].d.cost; play(g, ("moleman", 0, 1)); assert len(g.deck[0]) == n - 1 and [(c.d.key, c.perm) for c in g.hand[0]] == [("rock", v)] * 2
    x = put(g, "vivvision", 0, 2); a, = hand(g, 0, "wasp"); g.buff(x, 50); x.t.start_turn(g, x); assert a.perm == P("wasp") + 1 and x.loc == 2; g.buff(x, -60); x.t.start_turn(g, x); assert x.loc != 2

def test_sandstorm_toxie_kale(g):
    put(g, "wasp"); put(g, "wasp", 0, 1); play(g, ("sandstorm", 0, 2)); assert [(c.d.key, c.perm) for c in g.hand[0]] == [("rock", P("rock") + 2)] * 2 and not keys(g, 2)
    a, b = hand(g, 0, "wasp", "wasp")[-2:]; g.hand[0] = [a, b]; play(g, ("toxiedoxie", 0, 2)); assert a.perm == b.perm == P("wasp") + 2
    g.start_turn() if hasattr(g, "start_turn") else None; g.hand[0] = [a, b]; g.energy = [9, 9]; assert not any(x < 21 for x in g.legal_actions(0)); g.turn += 1; assert any(x < 21 for x in g.legal_actions(0))
    k = put(g, "jenniferkale", 0, 1); n = g.next_energy[0]; k.t.on_activate(g, k); assert g.next_energy[0] == n + 1

def test_air_walker_ross_eson(g):
    g.deck[0] = [g.new_card("wasp", 0)]; a, = hand(g, 0, "thing"); w = put(g, "airwalker"); g.destroy([w]); assert keys(g) == ["thing"] and g.on_board(a) and a not in g.hand[0]
    r = put(g, "ross"); h = g.new_card("hulk", 0); g.deck[0] = [h, g.new_card("wasp", 0)]; g.energy = [0, 0]; r.t.end_turn(g, r); assert not g.hand[0]; g.energy = [0, 1]; r.t.end_turn(g, r); assert g.hand[0] == [h]
    e = put(g, "eson", 0, 1); e.t.end_turn(g, e); assert keys(g, 1) == ["eson"]; g.create_in_hand("wasp", 0); e.t.end_turn(g, e); assert keys(g, 1) == ["eson", "wasp"] and g.hand[0] == [h]

def test_sub_mariner_never_adds_himself(g):
    s = put(g, "submariner")
    for _ in range(150): g.hand[0] = []; g.buff(s, 1); assert g.hand[0] and all(c.d.key != "submariner" for c in g.hand[0])

def test_air_walker_reveals(g):
    g.deck[0] = []; hand(g, 0, "bastion")
    put(g, "wasp"); g.destroy([put(g, "airwalker")]); assert keys(g) == ["wasp", "bastion"] and [c.d.key for c in g.hand[0]] == ["wasp"]

# ---------- lot 5 : toutes les cartes qui manquaient

def fresh(d0, seed=3):
    g = Game(d0 + [k for k in DECKS["destroy"] if k not in d0][:12 - len(d0)], DECKS["ongoing"], seed, ["ruins"] * 3); g.open = [True] * 3
    return g

def test_herbie(g):
    h = put(g, "herbie"); seen = []
    for _ in range(4): h.t.start_turn(g, h); seen.append(h.t.key)
    assert sorted(seen) == ["herbie1", "herbie2", "herbie3", "herbie4"]
    n = g.next_energy[0]; CARDS["herbie1"].on_activate(g, h); assert g.next_energy[0] == n + 2
    a, b = put(g, "wasp", 0, 1), put(g, "wasp", 0, 2); CARDS["herbie2"].on_activate(g, h); assert a.perm == b.perm == P("wasp") + 1
    CARDS["herbie3"].on_activate(g, h); assert [(c.d.key, c.perm) for c in g.board[0][0]][1] == ("rock", 4)
    CARDS["herbie4"].on_activate(g, h); assert h.perm == 2 * P("herbie")
    h.used = True; t = h.t; h.t.start_turn(g, h); assert h.t is t

def test_kang_and_nightmare(g):
    k = fresh(["kang"]); v = [c for c in k.deck[0] + k.hand[0] if c.d.key == "kang"]; assert len(v) == 4 and len(k.deck[0] + k.hand[0]) == 15 and all(c.t.cost >= 3 and c.t is not c.d for c in v) and len({c.t.key for c in v}) == 4
    a, b = hand(g, 0, "hulk", "wasp"); play(g, ("nightmare", 0, 0)); assert a.t.cost == 6 and b.t.cost == b.base and a.perm == P("hulk") and a.d.key == "hulk"

def test_rama_tut_keeps_his_text(g):
    n = g.fuel; r = play(g, ("ramatut", 0, 0)); assert g.fuel <= n - 4 and (r.t.key == "ramatut" or r.t.on_reveal or r.t.is_ongoing)

def test_magus_and_adaptoid(g):
    m = put(g, "magus"); g.deck[0] = [g.new_card("wasp", 0), g.new_card("ironman", 0)]; g.energy = [5, 5]; m.t.on_activate(g, m); assert m.t.key == "ironman" and m.d.key == "magus"; m = put(g, "magus"); g.deck[0] = [g.new_card("cable", 0)]; g.energy = [g.deck[0][0].cost, 5]; m.t.on_activate(g, m); assert m.t.key == "magus"
    x = put(g, "lasher", 1, 1); s = play(g, ("superadaptoid", 0, 1)); assert s.t.key == "lasher" and x.silenced and not s.used

def test_doom_guard_fan_fei_agent_venom(g):
    play(g, ("doomguard", 0, 2)); assert g.hand[0][-1].d.key == "doctordoom"
    f, a = put(g, "fanfei"), put(g, "wasp"); f.t.on_activate(g, f); assert a.loc == 1 and a.perm == P("wasp") + 1 and f.loc == 0
    play(g, ("agentvenom", 0, 0)); assert all(c.perm == 3 for c in g.deck[0] if not c.skill)

def test_astral_and_chameleon(g):
    hand(g, 0, "medusa", "hulk"); g.hand[0] = g.hand[0][-2:]; play(g, ("astral", 0, 1)); assert not keys(g, 1)
    g.hand[0] = []; x = put(g, "cable"); g.staged[0] = [(x, None)]; n = len(g.deck[1]); c = put(g, "chameleon"); c.t.on_reveal(g, c); assert c.t.key == "cable" and len(g.deck[1]) == n - 1
    g.staged[0] = []; c = put(g, "chameleon"); c.t.on_reveal(g, c); assert c.t.key == "chameleon"

def test_aunt_may_needs_a_chosen_move(g):
    m = put(g, "auntmay"); v, w = hand(g, 0, "vision", "wasp"); m.t.end_turn(g, m); assert v.perm == P("vision")
    g.glided[0] = g.turn; m.t.end_turn(g, m); assert v.perm == P("vision") + 2 and v.cost_mod == -1 and w.perm == P("wasp")

def test_aurora_and_andy(g):
    a, b, e = put(g, "medusa", 0, 1), put(g, "antman", 0, 1), put(g, "wasp", 0, 2); play(g, ("aurora", 0, 0)); assert a.perm == P("medusa") + 2 and b.perm == P("antman") + 2
    v = e.perm; y = put(g, "awesomeandy"); y.t.on_activate(g, y); assert e.perm == v + 2 and a.perm + b.perm == P("medusa") + P("antman") + 6

def test_black_swan(g):
    s = put(g, "blackswan"); a, b = hand(g, 0, "antman", "hulk"); assert g.cost(a) == 1; s.t.on_activate(g, s); assert g.cost(a) == 0 and g.cost(b) == 6; g.turn += 2; g.dirty = True; assert g.cost(a) == 1

def test_boomerang(g):
    b = put(g, "boomerang"); g.hand[1] = []; x, y = hand(g, 1, "hulk", "thing"); b.t.on_activate(g, b); assert b in g.hand[0] and b.perm == P("boomerang") + 4 and x.perm + y.perm == P("hulk") + P("thing") - 4

def test_caiera_mercury(g):
    a, b, d = put(g, "antman", 0, 1), put(g, "hulk", 0, 1), put(g, "thing", 0, 1); put(g, "caiera"); assert g.destroy([a, b, d]) == [d]
    put(g, "mercury", 1, 2); x = put(g, "vision", 0, 2); assert not g.move(x, 0) and not g._move_targets(x); y = put(g, "vision", 1, 2); assert g._move_targets(y)

def test_cobra_danger(g):
    x, y = put(g, "hulk", 1), put(g, "wasp", 1); y.created = False; c = put(g, "cobra"); c.t.on_activate(g, c); assert keys(g, 0, 1) == ["wasp"]
    d = put(g, "danger"); z = put(g, "hulk", 1); d.t.on_activate(g, d); assert keys(g, 0, 1) == ["hulk"]

def test_colonel_america_and_zombies(g):
    a = put(g, "wasp"); put(g, "colonelamerica"); g.discard(0, hand(g, 0, "wasp", "wasp")[:]); assert g.power(a) == P("wasp") + 1
    x, z = hand(g, 0, "apocalypse", "zombieblackcat")[:]; put(g, "wasp", 0, 1); g.discard(0, [z]); assert z in g.board[2][0] and x in g.hand[0] and x.perm == P("apocalypse") + 4
    m = put(g, "zombiepowerman", 0, 1); m.t.end_turn(g, m); assert x.perm == P("apocalypse") + 8

def test_doctor_octopus_twice(g):
    g.hand[1] = []; a, b = hand(g, 1, "hulk", "wasp"); play(g, ("docock", 0, 0)); assert keys(g, 0, 1) == ["wasp"] and g.hand[1] == [a]
    g.hand[0] = []; x, y = hand(g, 0, "thing", "hulk"); play(g, ("docockff", 0, 1)); assert g.deck[0][-1] is x and x.perm == P("thing") + 3 and g.hand[0][-1].created and g.hand[0][-1].perm >= g.hand[0][-1].d.power + 3

def test_drax_avatar(g):
    d = put(g, "draxavatar"); d.t.end_turn(g, d); assert d.perm == P("draxavatar"); x = put(g, "thing", 1, 1); g.staged[1] = [(x, None)]; d.t.end_turn(g, d); assert d.perm == P("draxavatar") + 3 and d.loc == 0 if P("thing") >= P("draxavatar") + 3 else d.loc == 1

def test_elixir_firelord_fenris(g):
    a, b = put(g, "wasp", 0, 1), put(g, "thing", 0, 1); g.destroy([a]); a.died = g.turn - 1; g.destroy([b]); play(g, ("elixir", 0, 0)); assert "wasp" in keys(g) and b in g.grave[0]
    c, = hand(g, 0, "mystique"); g.discard(0, [c]); play(g, ("firelord", 0, 2)); assert keys(g, 2) == ["firelord", "mystique"] and c not in g.discarded[0]
    h, i = put(g, "hulk", 1, 2), put(g, "wasp", 1, 2); g.destroy([h, i]); f = put(g, "fenris", 0, 1); f.t.on_activate(g, f); assert h in g.board[1][0] and h.owner == 0 and g.grave[1] == [i]

def test_bonus_energy(g):
    j, e = put(g, "jimhammond"), put(g, "entropichavok"); g.energy = [g.turn + 2, g.turn + 1]; j.t.start_turn(g, j); assert j.perm == P("jimhammond") + 2
    e.t.start_turn(g, e); assert g.energy == [g.turn + 3, g.turn]; e.t.start_turn(g, e); assert g.energy[1] == g.turn
    g.max_energy[1] = 1; g.energy[1] += 1; assert g.bonus(1) == 1; g.max_energy[1] = 0; g.energy[1] -= 1; q = put(g, "quicksand"); q.t.start_turn(g, q); assert not q.used; g.energy[1] += 4; q.t.start_turn(g, q); assert g.energy[1] == g.turn and q.used

def test_esme_ezekiel(g):
    n = len(g.deck[0]); play(g, ("esme", 0, 0)); x = g.hand[0][-1]; assert g.cost(x) == 3 and x.perm == 4 and len(g.deck[0]) == n
    e = put(g, "ezekiel", 0, 1); play(g, ("hulk", 0, 1)); assert e.loc != 1 and e.perm == P("ezekiel") + 2

def test_ghost_goliath_muse(g):
    a, b = put(g, "tarantula"), put(g, "hulk"); play(g, ("ghost", 0, 0)); assert a.silenced and not b.silenced
    go = put(g, "goliath", 0, 1); assert g.power(go) == P("goliath"); put(g, "antman", 0, 2); assert g.power(go) == P("goliath") + 1
    m = put(g, "muse", 0, 1); assert g.power(m) == P("muse"); g.destroy([a]); g.destroy([b]); assert g.power(m) == P("muse") + 3; g.destroy([put(g, "wasp", 0, 2)]); assert g.power(m) == P("muse") + 6

def test_headpool_moira_wade(g):
    h, x = put(g, "headpool"), hand(g, 0, "wasp")[0]; g.destroy([h]); assert h in g.hand[0] and x.perm == P("wasp") + 1 and h.perm == P("headpool") + 1
    g.hand[0] = []; g.destroy([put(g, "moirax")]); assert [c.d.key for c in g.hand[0]] == [c.d.key for c in g.opening[0]]
    g.hand[0] = []; a, = hand(g, 0, "antman"); g.deck[0] = []; g.destroy([put(g, "wadewilson", 0, 2)]); assert keys(g, 2) == ["antman"] and a.perm == P("antman") + 2

def test_hellion_and_web_sling(g):
    a = put(g, "wasp", 0, 0); play(g, ("hellion", 0, 2)); g.turn += 1; assert g._move_targets(a) == [2] and not g._move_targets(put(g, "wasp", 1, 0)); g.turn -= 1
    b, c = put(g, "wasp", 0, 1), put(g, "wasp", 0, 1); play(g, ("websling", 0, 1)); g.turn += 1; g.pull[0] = (0, 0); assert g._move_targets(b) == [0, 2]
    g.staged[0] = [(b, 0)]; assert not g._move_targets(c); g.resolving = True; g.move(b, 0); g.move(c, 0); assert b.perm == P("wasp") + 1 and c.perm == P("wasp")

def test_hydro_man_kraglin(g):
    play(g, ("hydroman", 0, 0)); assert all(d[-1].cost == 1 for d in g.deck)
    g.deck[0] += [g.new_card("wasp", 0), g.new_card("hulk", 0)]; n = g.next_energy[0]; k = play(g, ("kraglin", 0, 1)); assert g.next_energy[0] == n + 2 and k.perm == P("kraglin"); assert play(g, ("kraglin", 0, 1)).perm == P("kraglin") + 4

def test_infinity_ultron(g):
    play(g, ("infinityultron", 0, 0)); assert len(g.hand[0]) >= 2 and all(c.d.key.startswith("u") for c in g.hand[0][-2:]); u = g.board[0][0][0]
    play(g, ("upower", 0, 1)); assert u.perm == 2 * P("infinityultron"); play(g, ("ureality", 0, 1)); assert g.board[1][0][-1].d.key == "drone" and g.board[1][0][-1].perm == u.perm
    x = put(g, "wasp", 1, 1); play(g, ("uspace", 0, 1)); assert x.loc == 0
    g.hand[0] = []; a, = hand(g, 0, "thing"); play(g, ("utime", 0, 0)); assert a in g.board[0][0]
    p = put(g, "wasp"); assert len(g.revealed(0, 0)) == 4; s = sum(c.perm for c in g.board[0][0]); play(g, ("usoul", 0, 2)); assert sum(c.perm for c in g.board[0][0]) == s + 3
    put(g, "umind", 0, 2); assert play(g, ("medusa", 0, 2)) and "repeat_reveal_here" in CARDS["umind"].rules

def test_kid_omega(g):
    k = put(g, "kidomega"); g.next_fx[0] = [("kidomega", k.uid)]; h = play(g, ("hulk", 0, 1)); assert not g.on_board(h) and k.perm == P("kidomega") + P("hulk")

def test_kid_omega_expires():
    g = Game(DECKS["destroy"], DECKS["ongoing"], 0, ["ruins"] * 3); g.next_fx[0] = [("kidomega", 1), ("stick", 3)]; g.act(0, 21); g.act(1, 21); assert g.next_fx[0] == [("stick", 3)]

def test_small_end_of_turns(g):
    l, e = put(g, "lockheed"), put(g, "hulk", 1); l.t.end_turn(g, l); assert e.perm == P("hulk"); a = put(g, "antman", 0, 1); g.staged[0] = [(a, None)]; l.t.end_turn(g, l); assert e.perm == P("hulk") - 2
    m = put(g, "moondragon", 0, 1); g.energy[0] = 1; m.t.end_turn(g, m); assert m.perm == P("moondragon"); g.energy[0] = 0; m.t.end_turn(g, m); assert m.perm == P("moondragon") + 2
    j = put(g, "maryjane", 0, 2); g.move(a, 0); j.t.end_turn(g, j); assert a.perm == P("antman") + 1 and j.perm == P("maryjane")
    t = put(g, "madthinker", 0, 2); g.hand[0] = []; t.t.start_turn(g, t); assert t.perm == P("madthinker"); hand(g, 0, *["wasp"] * 7); t.t.start_turn(g, t); assert t.perm == P("madthinker") + 2

def test_namorita(g):
    n = put(g, "namorita"); g.hand[0] = []; g.draw(0); assert g.hand[0][-1].cost_mod == -1; put(g, "wasp"); g.draw(0); assert g.hand[0][-1].cost_mod == 0

def test_nova_topaz_rocket(g):
    n = put(g, "novafrankie"); play(g, ("wasp", 0, 1)); assert n.perm == P("novafrankie"); play(g, ("hulk", 0, 1)); play(g, ("hulk", 0, 1)); assert n.perm == 2 * P("novafrankie")
    put(g, "topaz", 0, 2); assert play(g, ("wasp", 0, 2)).loc == 1
    r = put(g, "rocketgroot", 1, 0); w = play(g, ("thing", 0, 0)); assert r.perm == P("rocketgroot") + 1 and w.perm == P("thing") - 1

def test_punisher_war_machine(g):
    c = g.new_card("punisherwm", 0); g.deck[0].append(c); g.hand[0] = []; put(g, "wasp", 0, 0); g.draw(0); assert c in g.hand[0] and c.n in (2, 3)
    g.hand[0] = []; c.loc, c.revealed = 0, True; g.board[0][0].append(c); g.dirty = True; assert not c.t.objective(g, c); put(g, "hulk", 0, c.n - 1); n = g.max_energy[0]; assert c.t.objective(g, c) and g.max_energy[0] == n + 1

def test_red_hulk_ff(g):
    put(g, "wasp", 1), put(g, "wasp", 1); assert play(g, ("redhulkff", 0, 0)).perm == P("redhulkff") - 2; c = put(g, "redhulkff"); c.quick = g.turn; c.t.on_reveal(g, c); assert c.perm == P("redhulkff") + 2

def test_redwing_and_spider_punk(g):
    r = put(g, "redwing"); g.hand[0] = []; x, = hand(g, 0, "thing"); g.move(r, 1); assert keys(g) == ["thing"] and keys(g, 1) == ["redwing"]; y, = hand(g, 0, "wasp"); g.move(r, 2); assert y in g.hand[0]
    a, b = put(g, "hulk", 1, 1), put(g, "wasp", 1, 1); s = put(g, "spiderpunk"); g.move(s, 1); assert a.perm == P("hulk") - 2 and b.perm == P("wasp") and s.perm == P("spiderpunk") + 2

def test_ten_rings():
    g = fresh(["shangchirings"]); r, = [c for c in g.hand[0] if c.d.key == "tenrings"]; assert not any(c.d.key == "tenrings" for c in g.hand[1])
    a = put(g, "wasp"); play(g, ("tenrings", 0, 0)); assert a.perm == P("wasp") + 1
    play(g, ("shangchirings", 0, 1)); assert r.t.key == "tenringsfree"; x = next(c for c in g.board[0][0] if c.d.key == "tenrings"); assert a.perm == P("wasp") + 2; x.t.end_turn(g, x); assert a.perm == P("wasp") + 3

def test_spider_sense(g):
    s, = hand(g, 0, "spidersense"); assert g.cost(s) == 5; play(g, ("nightcrawler", 0, 1)); play(g, ("wasp", 0, 1)); assert g.cost(s) == 4; a = put(g, "wasp"); play(g, ("spidersense", 0, 0)); assert a.perm == P("wasp") + 3

def test_spider_man_noir(g):
    x = g.new_card("wasp", 0); g.deck[0].append(x); put(g, "hulk", 0, 1); play(g, ("spidernoir", 0, 0)); assert x.perm == 8 and x in g.deck[0]
    g.remove(g.board[0][0][0]); put(g, "lizard", 0, 1); play(g, ("spidernoir", 0, 0)); assert x in g.board[0][0]

def test_star_lord_sun_and_fallen_one(g):
    g.full_turns = [1, 0]; g.turn = 5; n = g.next_energy[0]; play(g, ("starlordsun", 0, 0)); assert g.next_energy[0] == n + 3
    play(g, ("fallenone", 0, 1)); assert g.max_energy[0] == P("fallenone") - 5

def test_starbrand_starhawk(g):
    put(g, "starbrand"); assert [g.loc_power(l, 1) for l in range(3)] == [0, 3, 3]
    a, b = put(g, "wasp", 0, 0), put(g, "wasp", 0, 2); g.turn = 3; play(g, ("starhawk", 0, 1)); assert a.perm == P("wasp") + 1 and b.perm == P("wasp"); g.turn = 4; play(g, ("starhawk", 0, 1)); assert b.perm == P("wasp") + 1

def test_ancient_one_and_inversion(g):
    play(g, ("ancientone", 0, 1)); assert g.hand[0][-1].d.key == "taomandala"; a, b, c = put(g, "antman"), put(g, "wasp"), put(g, "hulk"); play(g, ("taomandala", 0, 0)); assert b.t.key == c.t.key == "antman" and b.perm == P("wasp")
    x, y = put(g, "thing", 0, 2), put(g, "hulk", 1, 2); g.buff(y, -20); play(g, ("inversion", 0, 2)); assert y.perm == 20 - P("hulk") and x.perm == P("thing")

def test_triton(g):
    a, b, c = put(g, "wasp"), put(g, "wasp", 1), put(g, "wasp", 0, 1); g.prev_last = [a, b]; play(g, ("triton", 0, 2)); assert a.perm == b.perm == P("wasp") + 3 and c.perm == P("wasp")

def test_warlock_weapon_h_sentry(g):
    w = put(g, "warlock"); g.hand[0] = []; a, = hand(g, 0, "hulk"); g.energy[0] = 3; w.t.on_activate(g, w); assert g.cost(a) == 3
    h, = hand(g, 0, "weaponh"); g.discard(0, [h]); assert h in g.hand[0] and g.cost(h) == 5
    put(g, "wasp", 0, 2); put(g, "wasp", 0, 2); play(g, ("zombiesentry", 0, 2)); z = next(c for c in g.allies(0) if c.d.key == "zombiehorde"); assert z.perm == 2

def test_same_lists_in_both_engines():
    from pysnap.carddefs import POOL
    src = open("src/cards.rs").read(); line = src[src.index("fn when_discarded"):]; line = line[:line.index("\n}")]
    assert {k for k, d in CARDS.items() if d.on_discard} == {k.lower() for k in __import__("re").findall(r"k::(\w+)", line)}

def test_cards_put_down_reveal(g):
    """Doctor Octopus, Redwing, Ultron Time Stone, Spider-Man Noir, Elixir, Firelord, Fenris : la carte posée fait sa Révélation."""
    def cable(p): c = g.new_card("cable", p); c.base = 3; return c
    def ok(p, f): n = len(g.deck[1 - p]); f(); assert len(g.deck[1 - p]) == n - 1, n
    g.hand = [[], [cable(1)]]; ok(1, lambda: play(g, ("docock", 0, 0)))
    r = put(g, "redwing", 0, 1); g.hand[0] = [cable(0)]; ok(0, lambda: g.move(r, 0))
    g.hand[0] = [cable(0)]; ok(0, lambda: play(g, ("utime", 0, 2)))
    g.board = [[[], []] for _ in range(3)]; g.dirty = True; x = put(g, "hulk", 0, 1); x.base = 8; g.deck[0].append(cable(0)); ok(0, lambda: play(g, ("spidernoir", 0, 0)))
    c = cable(0); c.died = g.turn - 1; g.grave[0] = [c]; ok(0, lambda: play(g, ("elixir", 0, 0)))
    g.grave[0] = [cable(0)]; ok(0, lambda: play(g, ("firelord", 0, 2)))
    g.discarded[1], g.grave[1] = [], [cable(1)]; f = put(g, "fenris", 0, 2); ok(0, lambda: f.t.on_activate(g, f))

def test_horde_arrives_elsewhere(g):
    """« If you don't have one, create one at another location first » : jamais sur le lieu de la carte ou du lieu qui la crée."""
    play(g, ("thehunger", 0, 1)); z, = [c for c in g.allies(0) if c.d.key == "zombiehorde"]; assert z.loc != 1 and z.perm == 3
    play(g, ("thehunger", 0, z.loc)); assert z.perm == 6 and sum(c.d.key == "zombiehorde" for c in g.allies(0)) == 1
    for l in (0, 1): [put(g, "wasp", 1, l) for _ in range(4)]
    play(g, ("thehunger", 1, 2)); assert not any(c.d.key == "zombiehorde" for c in g.allies(1))            # pas d'autre place : pas de Horde

def test_copying_locations(g):
    """Bar Sinister et Sinister London : les copies se révèlent, une seule fois, même si la carte est un sort, a bougé ou est détruite."""
    horde = lambda: next(c.perm for c in g.allies(0) if c.d.key == "zombiehorde")
    g.set_location(1, "bar_sinister"); play(g, ("thehunger", 0, 1)); assert horde() == 15 and not keys(g, 1)          # le sort, puis 4 copies
    play(g, ("venom", 0, 1)); assert keys(g, 1) == ["venom"] and g.board[1][0][0].perm == 4 * P("venom")              # 4 Venom, un seul reste
    g.board[1] = [[], []]; g.dirty = True; play(g, ("greengoblin", 0, 1)); assert keys(g, 1, 1) == ["greengoblin"] * 4 and keys(g, 1) == ["greengoblin"]     # la 4e copie n'a plus de place en face
    g.board = [[[], []] for _ in range(3)]; g.dirty = True; g.set_location(1, "sinister_london")
    play(g, ("thehunger", 0, 1)); assert horde() == 6

def test_great_web(g):
    """Une carte au hasard parmi celles qui ne sont pas dessus, des deux joueurs : il s'en déplace une dès qu'il y en a une ailleurs."""
    g.set_location(1, "great_web"); put(g, "wasp", 0, 1); put(g, "thing", 1, 0)
    g.resolve(); assert keys(g, 1, 1) == ["thing"] and keys(g, 1) == ["wasp"]

def test_herald_and_red_hulk_are_public():
    """L'adversaire voit le héraut de Galactus First Steps, et voit Galactus et Red Hulk grandir dans une main."""
    import pysnap
    from pysnap.carddefs import POOL
    rest = [k for k in ("wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker")]
    for key in ("galactusfs", "redhulk"):
        told = 0
        for s in range(40):
            g = pysnap.Game([key] + rest, rest + ["quicksilver"], s, ["ruins"] * 3)
            for _ in range(3):
                for p in (0, 1):
                    a = [x for x in g.legal_actions(p) if x < 21 and g.hand[p][x // 3].d.key != key]
                    if a and p == 0:
                        g.act(p, a[0])
                    g.act(p, 21)
            c = next((c for c in g.hand[0] if c.d.key == key), None)
            inside = [any(x.d.key == key for x in g.determinize(1, i).hand[0]) for i in range(12)]
            if c and c.shown:
                told += 1
                assert all(inside)
                if key == "galactusfs":
                    assert c.n and c.n == next(x.uid for x in g.allies(0) if x.uid == c.n)
            elif c:
                assert not all(inside)          # rien vu : l'adversaire ne sait pas qu'il est là
        assert told > 3, key

def test_zola_copies_stay_silenced():
    """Une carte dont la capacité a été retirée est copiée muette par Arnim Zola."""
    import pysnap
    for mute in (False, True):
        g = pysnap.Game(["zola", "wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker"],
                        ["wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker", "quicksilver"], 1, ["ruins"] * 3)
        x = g.new_card("cassandranova", 0); g.place(x, 0); x.silenced = mute; g.gain(x, 9)
        z = g.new_card("zola", 0); g.place(z, 0); g.trigger_reveal(z)
        ys = [c for l in (1, 2) for c in g.board[l][0]]
        assert [(y.d.key, y.perm, y.silenced) for y in ys] == [("cassandranova", 9 + pysnap.CARDS["cassandranova"].power, mute)] * 2

def test_zola_copies_keep_a_copied_text():
    """Mystique avec le texte d'Iron Man : les copies d'Arnim Zola doublent aussi leur lieu."""
    import pysnap
    g = pysnap.Game(["zola", "wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker"],
                    ["wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker", "quicksilver"], 1, ["ruins"] * 3)
    x = g.new_card("mystique", 0); x.t = pysnap.CARDS["ironman"]; g.place(x, 0)
    w = g.new_card("wasp", 0); g.place(w, 1); g.gain(w, 4)
    z = g.new_card("zola", 0); g.place(z, 0); g.trigger_reveal(z)
    ys = [c for l in (1, 2) for c in g.board[l][0] if c.d.key == "mystique"]
    assert len(ys) == 2 and all(y.t.key == "ironman" for y in ys)
    assert g.loc_power(1, 0) == 2 * sum(g.power(c) for c in g.board[1][0])

def test_victoria_hand_boosts_copies_of_played_cards():
    """Une copie créée dans la main reçoit le bonus de Victoria Hand, même si l'original avait déjà été joué ; l'original et une carte créée en jeu, non."""
    import pysnap
    rest = ["wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker"]
    g = pysnap.Game(["frigga"] + rest, rest + ["quicksilver"], 1, ["ruins"] * 3)
    g.hand[0].clear()
    v = g.new_card("victoriahand", 0); g.place(v, 0)
    g.last_played[0] = v
    f = g.new_card("frigga", 0); g.place(f, 0); g.trigger_reveal(f)
    y = next(c for c in g.hand[0] if c.d.key == "victoriahand"); g.hand[0].remove(y); g.place(y, 1)
    b = g.new_card("bastion", 0); g.place(b, 0); g.trigger_reveal(b)
    zs = list(g.hand[0]); g.hand[0].clear()
    assert sorted(z.d.key for z in zs) == ["frigga", "victoriahand"]
    for z in zs:
        g.place(z, 2)
    n = 3                                                             # Victoria Hand en jeu : l'original et deux copies
    p = pysnap.CARDS["victoriahand"].power
    assert g.power(v) == p and g.power(f) == pysnap.CARDS["frigga"].power and g.power(y) == p + 2 * n
    assert all(g.power(z) == 3 + 2 * n for z in zs)
    w = g.copy_card(f, 0); g.place(w, 1)
    assert g.power(w) == g.power(f)                                    # créée directement en jeu

def test_uncle_ben_brings_spiderman_with_his_effect():
    """Uncle Ben détruit : Spider-Man arrive, part sur un autre lieu et y entraîne une carte adverse."""
    import pysnap
    rest = ["wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker"]
    for block in (False, True):
        g = pysnap.Game(["uncleben"] + rest, rest + ["quicksilver"], 1, ["ruins"] * 3)
        u = g.new_card("uncleben", 0); g.place(u, 0)
        e = g.new_card("hulk", 1); g.place(e, 0)
        if block:
            g.place(g.new_card("cosmo", 1), 0)
        g.destroy([u])
        s = next(c for c in g.allies(0) if c.d.key == "spiderman")
        assert (s.loc != 0 and e.loc == s.loc) if not block else (s.loc == 0 and e.loc == 0)     # Cosmo l'en empêche

def test_luke_cage_pauses_losses_before_and_after():
    """Luke Cage met en pause les pertes du premier rang, déjà subies ou à venir ; elles reviennent s'il part ou si la carte change de rang."""
    import pysnap
    rest = ["wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker"]
    g = pysnap.Game(["lukecage"] + rest, rest + ["quicksilver"], 1, ["ruins"] * 3)
    s = g.new_card("scorpion", 0); g.place(s, 0)
    P = pysnap.CARDS["scorpion"].power
    g.buff(s, -10); g.buff(s, 2); assert g.power(s) == P - 8
    u = g.new_card("lukecage", 0); g.place(u, 1)
    assert g.power(s) == P + 2                                         # la perte est en pause, le bonus reste
    g.buff(s, -3); assert g.power(s) == P + 2
    d = g.new_card("diamondback", 1); g.place(d, 0); assert g.power(s) == P + 2     # elle ne compte plus comme affaiblie
    g.destroy([d])
    u.silenced = g.dirty = True; assert g.power(s) == P - 11           # Luke Cage n'agit plus : tout revient
    u.silenced, g.dirty = False, True; assert g.power(s) == P + 2
    for _ in range(2):
        g.place(g.new_card("wasp", 0), 2)
    g.move(s, 2); assert g.power(s) == P - 11                          # au second rang, plus protégé
    g.set_location(2, "hospice"); assert g.power(s) == P - 22

def test_thieves_against_luke_cage_and_colossus():
    """Luke Cage ne protège que le plateau : Silver Sable vole dans le deck, Laufey et Scream ne prennent rien à une carte protégée. Colossus refuse les
    pertes tant qu'il a sa capacité ; seules celles d'après comptent."""
    import pysnap
    rest = ["wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker"]
    P = lambda k: pysnap.CARDS[k].power
    g = pysnap.Game(["scream"] + rest, rest + ["lukecage"], 1, ["ruins"] * 3)
    h = g.new_card("hulk", 1); g.place(h, 0)
    g.place(g.new_card("lukecage", 1), 1)
    s = g.new_card("silversable", 0); g.place(s, 2); g.trigger_reveal(s)
    assert g.power(s) == P("silversable") + 2
    y = g.new_card("laufey", 0); g.place(y, 0); g.trigger_reveal(y)
    assert g.power(y) == P("laufey") and g.power(h) == P("hulk")
    z = g.new_card("scream", 0); g.place(z, 0)
    g.move(h, 2)
    assert g.power(z) == P("scream") and g.power(h) == P("hulk")
    c = g.new_card("colossus", 0); g.place(c, 1)
    g.buff(c, -3); c.silenced = g.dirty = True
    assert g.power(c) == P("colossus")
    g.buff(c, -2); assert g.power(c) == P("colossus") - 2

def test_misery_spares_cards_without_reveal_and_frigga_copies_herself():
    """Misery ne détruit que les cartes dont elle rejoue la Révélation ; Frigga relancée est la dernière carte jouée, donc elle se copie."""
    import pysnap
    rest = ["wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker"]
    g = pysnap.Game(["misery"] + rest, rest + ["quicksilver"], 1, ["ruins"] * 3)
    g.hand[0].clear()
    m = g.new_card("mobius", 0); g.place(m, 0)
    f = g.new_card("frigga", 0); g.place(f, 0); g.last_played[0] = f
    q = g.new_card("frigga", 0); g.place(q, 0); q.silenced = True
    x = g.new_card("misery", 0); g.place(x, 0); g.trigger_reveal(x)
    assert [c.d.key for c in g.hand[0]] == ["frigga"]
    assert g.board[0][0] == [m, q, x]                                  # Frigga muette : rien à rejouer, donc épargnée

def test_replayed_effects_use_the_last_card_fully_played():
    """Relancées par Misery ou Odin, Frigga et Blink visent la dernière carte dont la révélation est terminée, si elle est encore en jeu : elles-mêmes ou une autre."""
    import pysnap
    rest = ["wasp", "thing", "hulk", "medusa", "cyclops", "ironheart", "wolverine", "wolfsbane", "abomination", "mistyknight", "shocker"]
    for between, gone in ((None, 0), ("wasp", 0), ("wasp", 1)):
        g = pysnap.Game(["odin"] + rest, rest + ["quicksilver"], 1, ["ruins"] * 3)
        g.energy = [20, 20]
        play(g, ("thing", 0, 1)); g.hand[0].clear(); play(g, ("frigga", 0, 0))
        assert "thing" in [c.d.key for c in g.hand[0]]
        if between:
            play(g, (between, 0, 1))
            if gone:
                g.destroy([g.last_played[0]])
        g.hand[0].clear(); play(g, ("odin", 0, 0))
        got = [c.d.key for c in g.hand[0]]
        assert ("frigga" in got) == (not between), got
        assert got.count("wasp") >= 1 if between and not gone else True
    for between in (None, "wasp"):
        g = pysnap.Game(["odin"] + rest, rest + ["quicksilver"], 1, ["ruins"] * 3)
        b = put(g, "blink"); w = put(g, between, 0, 1) if between else None
        g.last_played[0] = w or b
        g.deck[0] = [g.new_card("hulk", 0)]
        o = g.new_card("odin", 0); g.place(o, 0); g.trigger_reveal(o)
        assert g.deck[0] == [w or b] and "hulk" in keys(g, 1 if between else 0)
