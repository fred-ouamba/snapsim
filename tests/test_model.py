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

def test_rust_network_matches_pytorch():
    from snapsim import Brain, DECKS, Game
    net, _ = M.load(V1.with_name("v2.pt"))
    brain, rng, seen = Brain(list(M.export(net, None))), np.random.default_rng(0), 0
    ds = list(DECKS.values())
    for s in range(60):
        g = Game(ds[s % len(ds)], ds[(s * 7 + 3) % len(ds)], s)
        while not g.done:
            for p in (0, 1):
                if g.done or g.passed(p):
                    continue
                with torch.no_grad():
                    lg, v = net(M.to_torch(g.obs(p, False)))
                a, b = brain.eval(g, p)
                ok = np.isfinite(a)
                assert np.array_equal(ok, g.obs(p, False)["mask"][0])
                assert np.abs(np.array(a)[ok] - lg[0].numpy()[ok]).max() < 0.05 and abs(b - float(v.clamp(-1, 1))) < 0.02
                seen += (np.flatnonzero(ok) >= 24).any()
                g.act(p, int(rng.choice(np.flatnonzero(ok))))
    assert seen > 50
