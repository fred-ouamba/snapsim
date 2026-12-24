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
    """Aucune entrée du score ne désigne une seule carte : au moins 3 cartes portent chaque étiquette ou côté de synergie."""
    n = lambda tags: sum(bool(set(tags) & set(c["tags"])) for c in CARDS.values() if not c["token"])
    assert all(n([t]) >= 3 for t in D.COMMON)
    for name, a, b in D.PAIRS:
        for side in (a, b):
            assert "coût" in side or n(side.replace("|", " ").split()) >= 3, name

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
