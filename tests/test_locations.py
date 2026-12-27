"""Les lieux ajoutés le 24 décembre 2026, un par un, et le tirage selon la rareté. Moteur de référence ; test_parity compare avec le Rust."""
from collections import Counter
import pytest
from pysnap import *
from pysnap.locations import DRAFT, LOCATIONS, RARITY, WEIGHT
from snapsim.decks import DECKS
from test_rules import g, hand, keys, play, put  # noqa: F401
import snapsim

P = lambda k: CARDS[k].power

def at(g, key, l=0, mark=None):
    g.locs[l], g.loc_mark[l], g.loc_used[l], g.dirty = LOCATIONS[key], g.turn if mark is None else mark, [0, 0], True

def end(g, turn):
    """Fin d'un tour où personne ne joue."""
    g.turn, g.staged = turn, [[], []]
    g.resolve()


def test_odds_follow_rarity():
    n = Counter(k for s in range(6000) for k in (x.key for x in Game(DECKS["zoo"], DECKS["zoo"], s).locs))
    for r, share in (("commun", 115), ("peu commun", 72), ("rare", 43), ("ultra rare", 9)):
        ks = RARITY[r].split()
        want = 18000 * len(ks) * share / sum(WEIGHT.values())
        assert abs(sum(n[k] for k in ks) - want) < 5 * want ** 0.5 + 0.03 * want, r
    assert not {"plunder", "black_vortex", "lamentis", "district_x"} & set(DRAFT) and len(DRAFT) == 189

def test_next_card_here(g):
    at(g, "black_vortex"); c = play(g, ("wasp", 0, 0)); assert c.d.cost == 6 and play(g, ("wasp", 0, 0)).d.key == "wasp" and play(g, ("wasp", 1, 0)).d.cost == 6
    at(g, "vormir", 1); play(g, ("wasp", 0, 1), ("thing", 0, 1)); assert keys(g, 1) == ["thing"]
    at(g, "castle_zemo", 2); play(g, ("wasp", 0, 2)); assert keys(g, 2) == [] and keys(g, 2, 1) == ["wasp"]
    at(g, "aunt_mays", 1); c = play(g, ("wasp", 0, 1)); assert c.perm == P("wasp") + 3 and c.loc != 1

def test_steal_and_krakoa(g):
    e = put(g, "thing", 1, 1); at(g, "crimson_citadel"); c = play(g, ("wasp", 0, 0)); assert (c.perm, e.perm) == (P("wasp") + 2, P("thing") - 2)
    at(g, "krakoa", 2); top = g.deck[0][-1]; v = top.perm; play(g, ("thing", 0, 2)); assert top.perm == v + P("thing")

def test_reveal_bonus(g):
    at(g, "proscenium"); assert play(g, ("wasp", 0, 0)).perm == P("wasp") + 2
    at(g, "josies", 1); assert play(g, ("wasp", 0, 1)).perm == P("wasp"); c = play(g, ("wasp", 1, 1), ("thing", 1, 1)); assert c.perm == P("wasp") + 2

def test_island_prison_and_schools(g):
    c = put(g, "vision"); at(g, "island_prison"); assert not g.move(c, 1) and not [x for x in g.legal_actions(0) if x >= 24]
    w = put(g, "wasp", 0, 1); at(g, "jean_grey_school", 1); g.turn = 5; assert g._own_targets(w) == [0, 2]; g.turn = 4; assert g._own_targets(w) == []

def test_where_to_play(g):
    hand(g, 0, "wasp"); g.energy = [9, 9]
    where = lambda: {x % 3 for x in g.legal_actions(0) if x < 21}
    at(g, "pet_mansion", 1); assert where() == {1}; g.turn += 1; assert where() == {0, 1, 2}
    at(g, "avengers_compound", 2); g.turn = 5; assert where() == {2}; g.turn = 4
    at(g, "avengers_compound", 2); at(g, "miniaturized_lab", 1); assert where() == {0, 2}; g.turn = 6; assert where() == {0, 1, 2}
    at(g, "morag", 0); assert where() == {1, 2}
    at(g, "space_throne", 1); put(g, "wasp", 0, 1); assert where() == {2} and g.spawn("wasp", 0, 1) is None
    at(g, "brooklyn_bridge", 2); play(g, ("wasp", 0, 2)); g.energy = [9, 9]; g.turn += 1; assert 2 not in where(); g.turn += 1; assert 2 in where()

def test_pit_and_parker(g):
    a, b = hand(g, 0, "wasp", "hulk"); a.perm = 9; b.perm = 10; g.energy = [9, 9]; at(g, "pit_of_exile"); assert [x for x in g.legal_actions(0) if x < 6] == [0, 1, 2, 4, 5]
    at(g, "ruins"); at(g, "parker_industries", 1); g.act(0, 0); assert not [x for x in g.legal_actions(0) if x < 21]

def test_hidden_cards(g):
    at(g, "dark_dimension"); c = play(g, ("wasp", 0, 0)); assert not c.revealed and g.asleep; g.wake(); assert c.revealed
    at(g, "lemuria", 1); g.set_location(1, "lemuria"); c = play(g, ("wasp", 0, 2)); assert not c.revealed; g.turn += 1; d = play(g, ("thing", 1, 2)); assert c.revealed and d.revealed and c.seq < d.seq

def test_deep_space_and_hospice(g):
    a = put(g, "antman"); g.set_location(0, "deep_space"); assert a.silenced and play(g, ("medusa", 0, 0)).silenced
    m = put(g, "vulture"); g.move(m, 1); assert not m.silenced and m.perm == P("vulture") + 4; g.move(m, 0); assert m.silenced and m.perm == P("vulture") + 4     # coupée seulement là-bas
    d = put(g, "deadpool"); g.destroy([d]); assert d in g.grave[0] and not g.hand[0]; g.board[1][0].clear()
    e = put(g, "antman", 0, 2); e.silenced = True; g.board[0] = [[a], []]; g.set_location(0, "ruins"); assert not a.silenced and e.silenced                      # le lieu change : elle revient
    at(g, "hospice", 1); c = put(g, "wasp", 0, 1); g.buff(c, 3); assert g.power(c) == P("wasp") + 6; g.buff(c, -1); assert g.power(c) == P("wasp") + 4
    g.set_location(2, "ruins"); g.move(c, 2); assert g.power(c) == P("wasp") + 2                       # ailleurs, plus rien n'est doublé
    d = put(g, "wasp", 0, 2); g.buff(d, 5); g.buff(d, -7); g.move(d, 1); assert g.power(d) == P("wasp") - 4     # même ce qu'elle a reçu avant d'arriver
    e = put(g, "wasp", 0, 1); g.set_power(e, 8); assert g.power(e) == 8; g.buff(e, 1); assert g.power(e) == 10
    f = put(g, "wasp", 0, 1); put(g, "bluemarvel", 0, 2); assert g.power(f) == P("wasp") + 2            # les effets continus aussi

def test_continuous(g):
    for k in ("wasp", "thing", "hulk", "wasp"): put(g, k)
    o = put(g, "wasp", 0, 1); at(g, "clubhouse"); assert g.power(o) == P("wasp") + 1
    at(g, "throne_of_doom"); assert [g.power(c) - c.perm for c in g.board[0][0]] == [0, 0, 5, 0]
    at(g, "throne_room"); assert [g.power(c) - c.perm for c in g.board[0][0]] == [0, 0, P("hulk"), 0]
    at(g, "nexus"); v = g.loc_power(0, 0); assert g.loc_power(1, 0) == v + P("wasp") and g.loc_power(2, 0) == v
    at(g, "crown_city"); assert (g.loc_power(1, 0), g.loc_power(2, 0)) == (P("wasp") + 4, 0)
    at(g, "cancun"); put(g, "wasp", 1, 2); assert g.leader() is None or g.loc_power(0, 0) and g.leader() in (None, 0, 1); g.board[1][0].clear(); g.dirty = True; assert g.leader() == 1

def test_first_to_fill(g):
    for k in ("wasp", "thing", "hulk"): put(g, k)
    at(g, "raft"); play(g, ("wasp", 0, 0)); c, = g.hand[0]; assert c.d.cost == 6 and g.cost(c) == 0; play(g, ("wasp", 1, 1)); assert len(g.hand[0]) == 1
    at(g, "white_hot_room"); g.sweep(); assert g.max_energy == [3, 0]
    g.hand[0] = []; at(g, "sacred_timeline"); g.sweep(); assert [c.d.key for c in g.hand[0]] == [c.d.key for c in g.opening[0]] and len(g.hand[0]) == 3
    at(g, "lady_of_saints"); v = sum(c.perm for c in g.board[0][0]); g.sweep(); assert [(c.d.key, c.perm) for c in g.board[0][0]] == [("symbiote", v)]
    at(g, "abbey", 2); n = len(g.deck[1]); play(g, ("wasp", 1, 2), ("thing", 1, 2)); assert len(g.deck[1]) == n - 1

def test_sanctum_infinitum(g):
    c, = hand(g, 0, "thing"); g.set_location(0, "sanctum_infinitum"); assert g.discarded[0] == [c]
    for _ in range(4): put(g, "wasp")
    g.sweep(); assert g.hand[0] == [c] and c.perm == P("thing") + 5

def test_end_of_turn(g):
    a, b = put(g, "wasp"), put(g, "thing"); at(g, "boardwalk"); end(g, 2); assert (a.perm, b.perm) == (P("wasp") + 1, P("thing"))
    at(g, "madripoor"); end(g, 2); assert b.perm == P("thing") + 2
    at(g, "camelot"); end(g, 4); assert b.perm != 5; end(g, 5); assert a.perm == b.perm == 5
    at(g, "klyntar"); end(g, 4); assert [(c.d.key, c.perm) for c in g.board[0][0]] == [("symbiote", 10)]

def test_end_of_turn_2(g):
    a, b, c = put(g, "wasp"), put(g, "thing"), put(g, "hulk"); at(g, "genosha"); end(g, 5); assert g.board[0][0] == [c]
    at(g, "valley_of_the_hand"); end(g, 5); assert len(g.board[0][0]) == 3 and not g.grave[0]
    v = g.loc_power(0, 0); at(g, "stark_industries"); end(g, 4); assert g.loc_power(0, 0) == v + 8
    v = g.loc_power(0, 0); at(g, "essex_lab"); end(g, 4); assert len(g.board[0][0]) == 2 and g.loc_power(0, 0) == v
    at(g, "asgard_besieged"); end(g, 3); assert keys(g)[-1] == "destroyer"
    at(g, "strange_academy"); end(g, 5); assert not g.board[0][0]

def test_starlight_moves_once(g):
    at(g, "starlight_citadel", 0); at(g, "xandar", 1); at(g, "titan", 2); end(g, 4)
    assert sorted(x.key for x in g.locs) == ["starlight_citadel", "titan", "xandar"] and g.locs[0].key != "starlight_citadel"

def test_hands_and_decks(g):
    a, b = hand(g, 0, "wasp"), hand(g, 1, "thing"); at(g, "mindscape"); g.turn = 5; g.start_turn(); assert b[0] in g.hand[0] and a[0] in g.hand[1] and b[0].owner == 0
    g.set_location(1, "lamentis"); assert g.deck == [[], []]; g.set_location(1, "district_x"); assert [len(d) for d in g.deck] == [10, 10]
    g.hand = [[], []]; g.set_location(1, "triskelion"); assert [len(h) for h in g.hand] == [7, 7]
    g.hand = [[], []]; a, b = hand(g, 0, "wasp")[:], hand(g, 1, "thing")[:]; g.set_location(1, "peak"); assert g.hand == [b, a]

def test_time_theater_and_tokyo(g):
    g.draw(0); c = g.hand[0][-1]; g.set_location(0, "time_theater"); n = len(g.deck[0]); g.draw(0); assert g.hand[0][-1].d is c.d and len(g.deck[0]) == n; g.draw(0); assert len(g.deck[0]) == n - 1
    at(g, "tokyo"); g.discard(0, g.hand[0][:1]); assert not g.discarded[0]

def test_energy(g):
    for _ in range(4): put(g, "hulk")
    at(g, "reeds_lab"); at(g, "castle_blackstone", 1); put(g, "wasp", 1, 1); at(g, "star_brand", 2); put(g, "hulk", 0, 2); g.turn = 3; g.next_energy = [0, 0]; g.start_turn(); assert g.energy == [6, 5]
    at(g, "empire_state", 0); at(g, "ruins", 1); at(g, "ruins", 2); g.turn = 5; g.start_turn(); assert g.energy == [8, 8]
    at(g, "feast"); play(g, ("wasp", 1, 1)); assert g.next_energy == [0, 0]; g.board[0][1].clear(); play(g, ("wasp", 1, 0)); assert g.next_energy == [1, 1]

def test_ego_plays_for_you():
    for s in range(30):
        x = Game(DECKS["zoo"], DECKS["zoo"], s, ["ego", "ruins", "ruins"]); assert x.legal_actions(0, False) == [21]
        x.act(0, 21); x.act(1, 21); assert sum(map(len, x.board[0] + x.board[1] + x.board[2])) or not x.done

def test_end_of_game(g):
    at(g, "sandcastle"); g.turn = 5; assert g.last_turn == 5; at(g, "limbo", 1); assert g.last_turn == 5
    at(g, "mount_vesuvius"); g.turn = 6; assert 23 not in g.legal_actions(0); g.turn = 5; assert 23 in g.legal_actions(0)

def test_tokens(g):
    n = g.next_energy[0]; play(g, ("djinn", 0, 0)); assert g.next_energy[0] == n + 2
    c = put(g, "thing", 0, 1); play(g, ("pizzaslice", 0, 1), ("chimichanga", 0, 1)); assert keys(g, 1) == ["thing"] and c.perm == P("thing") + 3
    v = put(g, "vibranium", 0, 2); assert not g.destroy([v])
    at(g, "savage_land"); g.board[0] = [[], []]; g.set_location(0, "savage_land"); assert keys(g) == ["raptor"] * 2 == keys(g, 0, 1)

def test_fractured_frontier(g):
    a, b = hand(g, 0, "thing", "hulk"); g.deck[0] = []; at(g, "fractured_frontier", 0, g.turn + 1); g.start_turn(); assert (g.cost(a), g.cost(b)) == (4, CARDS["hulk"].cost - 2); g.turn += 1; assert g.cost(b) == CARDS["hulk"].cost

def test_new_card_reveals(g):
    """Black Vortex et Quantum Tunnel : la carte qui arrive fait sa Révélation (confirmé par un joueur)."""
    n = 0
    for _ in range(300):
        g.hand, g.board[0], g.next_fx = [[], []], [[], []], [[], []]; at(g, "black_vortex"); f = g.fuel; c = play(g, ("wasp", 0, 0)); n += c.t.on_reveal is not None and g.fuel < 300
    assert n > 30
    g.board[0], g.deck[0] = [[], []], [g.new_card("medusa", 0)]; at(g, "ruins"); at(g, "quantum_tunnel", 1); play(g, ("wasp", 0, 1)); assert g.board[1][0][-1].perm == P("medusa") + 3

def test_leaving_deep_space_does_not_replay_reveals(g):
    """Une Révélation manquée sur Deep Space est perdue ; un Continu, lui, reprend (confirmé par un joueur)."""
    at(g, "deep_space"); m, a = play(g, ("medusa", 0, 0)), play(g, ("antman", 0, 0)); assert m.perm == P("medusa")
    f = g.fuel; g.move(m, 1); assert not m.silenced and m.perm == P("medusa") and g.fuel == f       # sinon +3 au milieu
    s = play(g, ("sentinel", 0, 0)); g.set_location(0, "ruins"); assert not s.silenced and not g.hand[0]
    for _ in range(2): put(g, "wasp")
    assert len(g.board[0][0]) == 4 and g.power(a) == P("antman") + 4
