import numpy as np
import pytest
import snapsim
from snapsim import DECKS, POOL, VecEnv


def pick(o, rng):
    return np.array([rng.choice(np.flatnonzero(m)) for m in o["mask"]])

@pytest.mark.parametrize("opponent", ["self", "random", "greedy", "planner", "finisher", "self:0.5,planner:0.3,finisher:0.2"])
@pytest.mark.parametrize("snap", [False, True])
def test_runs(opponent, snap):
    env, rng = VecEnv(32, list(DECKS.values()), snap=snap, seed=1, opponent=opponent), np.random.default_rng(0)
    o, done = env.observe(), 0
    for _ in range(150):
        assert o["mask"].any(1).all() and np.isfinite(o["card_feats"]).all()
        assert o["card_ids"].max() < snapsim.N_CARD_IDS and o["loc_ids"].max() < snapsim.N_LOC_IDS
        assert snap or not o["mask"][:, 22:24].any()
        o = env.step(pick(o, rng))
        done += o["done"].sum()
        assert np.allclose(o["reward"].sum(1), 0) and not o["reward"][~o["done"]].any()
    assert done > 30

def test_deterministic_whatever_threads():
    runs = []
    for t in (1, 2):
        env, rng, out = VecEnv(64, list(DECKS.values()), seed=7, threads=t), np.random.default_rng(1), []
        o = env.observe()
        for _ in range(60):
            o = env.step(pick(o, rng))
            out.append((o["glob"].copy(), o["reward"].copy(), o["player"].copy()))
        runs.append(out)
    assert all(np.array_equal(a, b) for x, y in zip(*runs) for a, b in zip(x, y))

def test_illegal_actions_change_nothing():
    env = VecEnv(2, [DECKS["zoo"]])
    a = env.observe()
    with pytest.raises(ValueError):
        env.step(np.array([21, 22]))
    b = env.observe()
    assert all(np.array_equal(a[k], b[k]) for k in a)

def test_no_hidden_information_leak():
    """Tant que le tour n'est pas résolu, rien de ce que fait un joueur ne change ce que voit l'autre."""
    rng = np.random.default_rng(5)
    for s in range(1500):
        g = snapsim.Game(list(rng.choice(POOL, 12, False)), list(rng.choice(POOL, 12, False)), s)
        while not g.done:
            for p in (0, 1):
                if g.done or g.passed(p):
                    continue
                ref, t = g.obs(1 - p, False), g.turn
                g.act(p, int(rng.choice(g.legal_actions(p, False))))
                if not g.done and g.turn == t:
                    new = g.obs(1 - p, False)
                    assert all(np.array_equal(ref[k], new[k]) for k in ref)

def test_bad_decks():
    for d in (["thing"] * 12, DECKS["zoo"][:11], DECKS["zoo"][:11] + ["rock"], DECKS["zoo"][:11] + ["???"]):
        with pytest.raises(ValueError):
            VecEnv(1, [d])


def test_random_and_mutated_decks():
    from snapsim import CARDS, CARD_KEYS, LOC_KEYS, TRAIN, VecEnv
    pool = list(TRAIN.values())
    playable = {k for k, c in CARDS.items() if not c["token"]}
    seen, known, near = set(), 0, 0
    env = VecEnv(4000, pool, seed=3, random_decks=0.3, mutate_decks=0.3)
    o = env.observe()
    assert (o["glob"][:, 0] > 0).all()
    mix = {LOC_KEYS.index(k) for k in ("district_x", "triskelion", "weirdworld")}                 # ils changent les cartes dès le tour 1
    for ids, pl, dk, ls in zip(o["card_ids"], o["player"], o["decks"], o["loc_ids"]):
        if mix & set(ls.tolist()):
            continue
        d = {CARD_KEYS[i] for i in list(ids[:7]) + list(ids[31:51]) if i}
        seen |= d
        common = max(len(d & set(x)) for x in pool)
        if dk[pl] < len(pool):
            known += 1
            assert len(d - set(pool[dk[pl]]) - {k for k in d if CARDS[k]["token"]}) <= 1     # un lieu peut ajouter une carte
        else:
            near += common >= 5
    assert playable <= seen                                     # toutes les cartes jouables passent
    assert 0.36 < known / 4000 < 0.44 and 0.2 < near / 4000 < 0.4


def test_look_only_uses_what_the_player_sees():
    """Aperçus et plans ne changent pas quand on remplace tout ce qui est caché par autre chose de compatible."""
    from snapsim import CARDS, Game
    r = np.random.default_rng(5)
    pool = [k for k, c in CARDS.items() if not c["token"]]
    checked = 0
    for s in range(250):
        g = Game(list(r.choice(pool, 12, False)), list(r.choice(pool, 12, False)), s)
        while not g.done:
            p = int(r.integers(2))
            for q in (p, 1 - p):                                # le second décide alors que le premier a déjà posé
                while not g.done and not g.passed(q):
                    x = g.look(q)
                    ok = [a for a in g.legal_actions(q, False)]
                    assert (np.abs(x[[a for a in range(72) if a not in ok]]).sum()) == 0
                    for w in range(2):
                        np.testing.assert_array_equal(x, g.determinize(q, 77 * w + s).look(q))
                    checked += 1
                    t = g.turn
                    g.act(q, int(r.choice(ok)))
                    if g.turn != t:
                        break
                if g.done or g.turn != t:
                    break
    assert checked > 3000


def test_look_is_right():
    """L'aperçu d'un coup = ce qui arrive vraiment si l'adversaire ne joue rien (cartes sans hasard)."""
    from snapsim import Game
    d = "wasp mistyknight shocker cyclops thing abomination hulk antman ironman spectrum medusa klaw".split()
    for s in range(60):
        g = Game(d, d, s, ["ruins"] * 3)
        while not g.done:
            ok = g.legal_actions(0, False)
            a, x = ok[s % len(ok)], g.look(0)
            assert (x[ok][:, 13] >= x[ok][:, 6] - 1e-6).all()   # le plan fait au moins aussi bien que le coup seul
            g.act(0, a)
            if a != 21:
                g.act(0, 21)
            g.act(1, 21)
            if not g.done:                                      # l'état a avancé : marges du tour résolu
                m = g.obs(0, False)["loc_feats"][0, :, 2] * 20
                np.testing.assert_allclose(x[a, :3] * 20, m, atol=1e-3)
