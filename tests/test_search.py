from pathlib import Path
import numpy as np
import pytest
torch = pytest.importorskip("torch")
from snapsim import DECKS, STARTER, VecEnv
from snapsim import model as M
from snapsim.search import Searcher, search

NET = M.load(Path(__file__).parents[1] / "pretrained/v2.pt")[0]


def test_worlds_match_what_the_player_sees():
    """Les mondes imaginés gardent tout ce que le joueur voit, à tout moment du tour, et changent le reste."""
    env, rng = VecEnv(200, list(DECKS.values()), seed=4), np.random.default_rng(0)
    o = env.observe()
    differ = 0
    for _ in range(60):
        w = env.worlds(list(range(200)), 2, 7)
        a, b = w.observe(np.arange(0, 400, 2), True), w.observe(np.arange(1, 400, 2), True)
        for k in M.KEYS:
            assert np.array_equal(a[k], o[k]) and np.array_equal(b[k], o[k]), k
        x, y = w.observe(np.arange(0, 400, 2), False), w.observe(np.arange(1, 400, 2), False)
        differ += (x["card_ids"][:, :7] != y["card_ids"][:, :7]).any(1).sum()       # mains adverses imaginées
        o = env.step(np.array([rng.choice(np.flatnonzero(m)) for m in o["mask"]]))
    assert differ > 60 * 200 * 0.5

def test_search_changes_nothing_and_finds_legal_plans():
    env = VecEnv(40, list(STARTER.values()), seed=1)
    a = env.observe()
    plans, d = search(NET, env, range(40), plans=8, worlds=4, seed=3)
    b = env.observe()
    assert all(np.array_equal(a[k], b[k]) for k in a)
    assert all(a["mask"][i, p[0]] and p[p >= 0][-1] == 21 for i, p in enumerate(plans))
    for i in range(40):                                 # le plan rendu est bien le mieux noté de sa partie
        assert d["q"][d["best"][i]] == d["q"][d["root"] == i].max()

def test_thinking_beats_greedy_bot():
    n = 900                                             # à 300, la marge (±5,5 points) suffisait à faire échouer le test par malchance
    env, s = VecEnv(n, list(STARTER.values()), seed=9, opponent="greedy"), Searcher(NET, plans=12, worlds=8)
    o, res, got = env.observe(), np.zeros(n), np.zeros(n, bool)
    seat = o["player"].copy()
    while not got.all():
        a = np.full(n, 21)
        ix = np.flatnonzero(~got)
        a[ix] = s(env, ix.tolist())
        o = env.step(a)
        new = o["done"] & ~got
        res[new] = (o["reward"][new, seat[new]] + 1) / 2
        got |= new
    assert res.mean() > 0.55

def test_bad_input():
    w = VecEnv(2, [DECKS["zoo"]]).worlds([0, 1], 2, 0)
    for ix in ([1, 0], [0, 0], [4], [-1]):
        with pytest.raises(ValueError):
            w.observe(np.array(ix), True)
    with pytest.raises(ValueError):
        w.play_plans(np.array([0]), np.array([[23, 21]]))


def test_random_cards_stay_hidden():
    """Arishem, District X, Agent 13… : les mondes imaginés ne suivent jamais la vraie carte. Ni celles de mon deck que je n'ai pas piochées,
    ni celles créées dans la main d'en face."""
    from snapsim import CARD_KEYS, DECKS, Game
    name = lambda v: [CARD_KEYS[int(x)] for x in v[0::14]]
    g = Game(DECKS["arishem"], DECKS["arishemdoom"], 11)
    hidden = [set(name(g.state()[3 + p])) - set(DECKS[k]) for p, k in ((0, "arishem"), (1, "arishemdoom"))]
    assert min(map(len, hidden)) >= 6
    same = [0, 0]
    for s in range(200):
        st = g.determinize(0, s).state()
        same[0] += len(hidden[0] & set(name(st[3])))
        same[1] += len(hidden[1] & (set(name(st[2])) | set(name(st[4]))))
        assert len(st[3]) == len(g.state()[3]) and set(name(g.state()[1])) == set(name(st[1]))
    assert max(same) / 200 < 1, same                                             # environ 12 × 12 / 520 par hasard
