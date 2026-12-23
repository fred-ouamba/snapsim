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
