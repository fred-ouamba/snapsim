"""Le score d'un deck : sans dépendance à l'ordre ni à l'identité des cartes, et rechargeable."""
import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0, str(Path(__file__).parents[1]))
import deck_score as D
from snapsim import CARDS, DECKS


def test_loads_and_stays_small():
    s = D.Score()
    assert D.MODEL.stat().st_size < 1_000_000
    for d in DECKS.values():
        assert 0 < s(d) < 1 and 0 < s(d, "connus") < 1


def test_card_order_does_not_matter():
    s, rng = D.Score(), np.random.default_rng(0)
    for d in DECKS.values():
        assert s([str(c) for c in rng.permutation(d)]) == pytest.approx(s(d), abs=1e-9)


def test_no_card_parameter(monkeypatch):
    """Une carte inconnue du score, avec les mêmes étiquettes, coût et puissance, vaut exactement la même chose."""
    s, d = D.Score(), DECKS["destroy"]
    before = s(d)
    monkeypatch.setitem(CARDS, "carte_de_demain", {**CARDS[d[0]], "key": "carte_de_demain", "name": "Carte de demain"})
    monkeypatch.setitem(D.DE_DECK, "carte_de_demain", D.DE_DECK[d[0]])
    assert s(["carte_de_demain", *d[1:]]) == pytest.approx(before, abs=1e-6)
    assert not {n for _, n in s.names} & set(CARDS)


def test_contributions_add_up():
    s = D.Score()
    h = s.m["champ"]
    z0 = h["constante"] + np.array(s.m["base"]) @ np.array(h["poids"])
    for d in DECKS.values():
        assert sum(w[0] for w in s.why(d)) == pytest.approx(100 * (s(d) - D.sigm(z0)), abs=0.01)


def test_bad_decks_are_refused():
    s = D.Score()
    for d in (DECKS["zoo"][:11], ["zola"] * 12, ["pas_une_carte", *DECKS["zoo"][1:]]):
        with pytest.raises(ValueError):
            s(d)


def test_drawn_matches_rust_generator():
    """`drawn` doit suivre src/util.rs : valeurs dans les bornes, et tous les decks tirés."""
    x = np.array([D.drawn(5, i, 7) for i in range(500)])
    assert x.min() == 0 and x.max() == 6 and len(set(map(tuple, x))) == 49


def test_every_input_covers_several_cards():
    """Aucune entrée du score ne désigne une seule carte : au moins 3 cartes portent chaque étiquette notée, et au moins un
    côté de chaque synergie (l'autre peut être un besoin rare, comme « a besoin de sorts »)."""
    n = lambda tags: sum(bool(set(tags) & set(t)) for t in D.DE_DECK.values())
    assert all(n([t]) >= 3 for t in D.COMMON)
    for name, a, b in D.PAIRS:
        assert max(12 * ("coût" in side) + n(D.parts(side.replace("|", " "))) for side in (a, b)) >= 3, name

def test_fast_score_is_the_same():
    from snapsim import POOL
    s, r = D.Score(), np.random.default_rng(0)
    idx = np.array([r.choice(len(POOL), 12, False) for _ in range(50)])
    assert np.allclose(D.sigm(D.Fast(s)(idx)), [s([POOL[i] for i in d]) for d in idx], atol=1e-5)

def test_games_against_other_decks():
    from snapsim import Brain
    from snapsim.model import Net, export
    B, r = Brain(list(export(Net(8, 16, look=0), None))), [(9.0, -9.0)] * 2
    x = B.cubes(B, r[0], B, B, r[1], [DECKS["zoo"]], [DECKS["destroy"]], 4, plans=1, worlds=1, changed=0, foes=[DECKS["ongoing"]])
    assert len(x) == 4 and set(np.abs(x)) <= {0.0, 2.0}


def test_bets_replayed():
    """Quatre parties écrites à la main : fuite, snap refusé, snap tenu, dernier tour sans mise."""
    import bets
    n, T = np.nan, bets.T
    def game(a, b):
        P = np.full((1, T, 2), n); P[0, :len(a), 0], P[0, :len(b), 1] = a, b
        return P
    win = np.array([[1.0, 0.0]])
    assert bets.cubes(game([.5, .5], [.5, .5]), win)[0] == 2                    # la mise double à la fin
    assert bets.cubes(game([.9, .5], [.1, .5]), win)[0] == 1                    # snap au dernier tour, l'autre fuit
    assert bets.cubes(game([.5, .9], [.5, .5]), win)[0] == 4                    # snap à l'avant-dernier tour, tenu
    assert bets.cubes(game([.2, .5], [.5, .5]), 1 - win)[0] == -1               # fuite au dernier tour
    assert bets.cubes(game([.9, .9], [.9, .9]), win)[0] == 8

def test_cube_score():
    s = D.Score()
    if "gain" not in s.m:
        pytest.skip("évaluateur en cubes pas encore appris")
    from snapsim import POOL
    r = np.random.default_rng(0)
    idx = np.array([r.choice(len(POOL), 12, False) for _ in range(50)])
    assert np.allclose(D.Fast(s, "cubes")(idx), [s.cubes([POOL[i] for i in d]) for d in idx], atol=1e-4)

def test_traces_match_the_draws():
    from snapsim import Brain
    from snapsim.model import Net, export
    B = Brain(list(export(Net(8, 16, look=0), None)))
    r = D.think(B, [DECKS["zoo"], DECKS["destroy"]], [DECKS["ongoing"]], [DECKS["zoo"]], 4, 3)
    assert r.shape[0] == 4 and set(r[:, 1]) == {0} and set(r[:, 2]) <= {0, 1, 2} and (~np.isnan(r[:, 3:])).any()


def test_deck_tags():
    """Toutes les cartes jouables ont des étiquettes, chaque synergie cite des étiquettes qui existent, et les decks à thème sont de vrais decks."""
    from snapsim import POOL
    from snapsim.etiquettes import DE_DECK, TOUTES
    assert set(DE_DECK) == set(POOL) and all(set(t) <= set(TOUTES) for t in DE_DECK.values())
    for _, a, b in D.PAIRS:
        assert len(a.split("|")) == len(b.split("|")) and all(t in TOUTES or t in D.CURVE for x in (*a.split("|"), *b.split("|")) for t in D.parts(x))
    for d in D.themed_decks(20):
        assert len(set(d)) == 12 and set(d) <= set(POOL)


def test_fast_is_the_same_score():
    """Le calcul en bloc, échanges compris, donne les mêmes cubes que le calcul deck par deck."""
    import numpy as np
    s, d = D.Score(), np.random.default_rng(4).choice(len(D.POOL), 12, False)
    f, new = D.Fast(s, "cubes"), np.setdiff1d(np.arange(len(D.POOL)), d)
    q, e = f.swaps(d, new), d.copy()
    e[3] = new[7]
    assert abs(q[3, 7] - s.cubes([D.POOL[i] for i in e])) < 1e-4
