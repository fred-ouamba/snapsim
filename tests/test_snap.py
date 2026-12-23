import random
import numpy as np
import pytest
from snapsim import *
from snapsim.env import SnapEnv
from snapsim.agents import RandomAgent, GreedyAgent, play_game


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
        g.staged[p].append(c)
        out.append(c)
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
    assert g.loc_power(0, 0) == (6 + 7 + 3) * 4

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
        if c.text and not c.token:
            assert c.on_reveal or c.on_destroy or c.end_turn or c.cost_fn or c.ongoing or c.rules, c.key

def test_no_hidden_information_leak():
    env = SnapEnv(seed=5)
    for _ in range(200):
        env.reset()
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
    pool, rng = [k for k, c in CARDS.items() if not c.token], random.Random(0)
    for s in range(1500):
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
            assert all(len(h) <= 7 for h in g.hand) and all(len(x) <= 4 for l in g.board for x in l)
            assert min(g.energy) >= 0

def test_greedy_beats_random():
    wins = sum(play_game(DECKS["ongoing"], DECKS["ongoing"], GreedyAgent(s), RandomAgent(s), s).winner == 0
               for s in range(60))
    assert wins > 40
