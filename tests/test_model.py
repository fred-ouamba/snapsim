from pathlib import Path
import numpy as np
import pytest
torch = pytest.importorskip("torch")
from snapsim import STARTER, VecEnv
from snapsim import model as M

V1 = Path(__file__).parents[1] / "pretrained/v1.pt"

def test_pretrained_plays_legal_moves_and_beats_random():
    net, _ = M.load(V1)
    env = VecEnv(500, list(STARTER.values()), seed=3, opponent="random")
    o, wins, games = env.observe(), 0, 0
    for _ in range(80):
        seat = o["player"].copy()
        o = env.step(M.choose(net, o, True))          # une action illégale lèverait une erreur
        wins += (o["reward"][np.arange(500), seat] > 0).sum()
        games += o["done"].sum()
    assert games > 500 and wins / games > 0.75

def test_load_after_adding_cards(tmp_path):
    """Un modèle entraîné avec moins de cartes se recharge en gardant ce qu'il a appris."""
    net, _ = M.load(V1)
    st = {k: (v[:-5] if k in ("card.weight", "text.weight") else v) for k, v in net.state_dict().items()}
    torch.save(dict(cfg=net.cfg, state=st, cards=M.CARD_KEYS[:-5], locs=M.LOC_KEYS), tmp_path / "old.pt")
    new, _ = M.load(tmp_path / "old.pt")
    assert torch.equal(new.card.weight[:-5], net.card.weight[:-5]) and len(new.card.weight) == len(net.card.weight)

@pytest.mark.parametrize("look", [0, 1, 2])
@pytest.mark.parametrize("name", ["v2", "v4"])
def test_rust_network_matches_pytorch(name, look):
    from snapsim import Brain, DECKS, Game
    torch.manual_seed(1)
    net, _ = M.load(V1.with_name(name + ".pt"), look=look)
    for k, w in net.named_parameters():
        if "look" in k:
            torch.nn.init.normal_(w, std=0.1)
    brain, rng, seen = Brain(list(M.export(net, None))), np.random.default_rng(0), 0
    ds = list(DECKS.values())
    for s in range(60):
        g = Game(ds[s % len(ds)], ds[(s * 7 + 3) % len(ds)], s)
        while not g.done:
            for p in (0, 1):
                if g.done or g.passed(p):
                    continue
                with torch.no_grad():
                    lg, v = net(M.to_torch({**g.obs(p, False), "look": g.look(p)[None]}))
                a, b = brain.eval(g, p)
                ok = np.isfinite(a)
                assert np.array_equal(ok, g.obs(p, False)["mask"][0])
                assert np.abs(np.array(a)[ok] - lg[0].numpy()[ok]).max() < 0.05 and abs(b - float(v.clamp(-1, 1))) < 0.02
                seen += (np.flatnonzero(ok) >= 24).any()
                g.act(p, int(rng.choice(np.flatnonzero(ok))))
    assert seen > 50

def test_tags_reach_the_rust_network_and_new_cards():
    """Identité cachée ou carte nouvelle : seules les étiquettes comptent, en Python comme dans l'export Rust."""
    from snapsim import Brain, CARDS, Game, DECKS
    net = M.Net()
    torch.nn.init.normal_(net.tag_card); torch.nn.init.normal_(net.tag_text)
    net.hide_ids(1.0)
    a, b = (M.CARD_KEYS.index(k) for k in ("carnage", "venom"))
    assert CARDS["carnage"]["tags"] == CARDS["venom"]["tags"] and torch.equal(net.tables()[0][a], net.tables()[0][b])
    g = Game(DECKS["destroy"], DECKS["zoo"], 5)
    lg, _ = net(M.to_torch(g.obs(0, False)))
    r = np.array(Brain(list(M.export(net, None))).eval(g, 0)[0])
    ok = np.isfinite(r)
    assert np.abs(r[ok] - lg[0].detach().numpy()[ok]).max() < 0.05
    net.hide_ids(0)
    assert not torch.equal(net.tables()[0][a], net.tables()[0][b])

def test_spread_tags_keeps_learned_cards():
    net, _ = M.load(V1)
    learned = {k for d in STARTER.values() for k in d}
    ix = [M.CARD_KEYS.index(k) for k in learned]
    before = [t[ix].clone() for t in net.tables()]
    M.spread_tags(net, learned)
    assert all(torch.allclose(x, t[ix], atol=1e-4) for x, t in zip(before, net.tables()))


def test_adding_look_changes_nothing_at_first():
    from snapsim import TRAIN, VecEnv
    p = V1.with_name("v4.pt")
    a, b = M.load(p)[0], M.load(p, look=2)[0]
    env = VecEnv(256, list(TRAIN.values()), seed=2, look=2)
    o = env.observe()
    for _ in range(12):
        x, y = a(M.to_torch(o)), b(M.to_torch(o))
        assert torch.allclose(x[0], y[0], atol=1e-5) and torch.allclose(x[1], y[1], atol=1e-5)
        o = env.step(M.choose(a, o))


def test_betting_matches_pytorch():
    """Chances de snapper et de fuir : les mêmes en Rust et en PyTorch."""
    from snapsim import Brain, DECKS, Game
    net = M.load(V1.with_name("v6.pt"))[0]
    brain, r, ds, n = Brain(list(M.export(net, None))), np.random.default_rng(3), list(DECKS.values()), 0
    for s in range(30):
        g = Game(ds[s % 16], ds[(s * 7 + 3) % 16], s)
        while not g.done:
            p = int(g.passed(0))
            if 22 in g.legal_actions(p) and r.random() < 0.15:
                g.act(p, 22)
            with torch.no_grad():
                lg = net(M.to_torch({**g.obs(p, True), "look": g.look(p)[None]}))[0]
            q = torch.softmax(lg, 1)[0, 22:24].tolist()
            assert np.allclose(brain.stake(g, p), q, atol=0.01)
            n += 1
            g.act(p, int(r.choice(g.legal_actions(p, False))))
    assert n > 300


def test_snap_and_retreat_only_at_the_start_of_a_turn():
    from snapsim import TRAIN
    env = VecEnv(300, list(TRAIN.values()), seed=4, snap=True)
    o, r, seen = env.observe(), np.random.default_rng(0), 0
    for _ in range(60):
        m = o["mask"]
        a = np.where(m[:, :21].any(1), (r.random((300, 21)) * m[:, :21]).argmax(1), 21)
        who = o["player"].copy()
        o = env.step(a)
        same = (a < 21) & (o["player"] == who) & ~o["done"]
        assert not o["mask"][same][:, 22:24].any()
        seen += same.sum()
        assert o["mask"][o["done"]][:, 23].all()
    assert seen > 500
