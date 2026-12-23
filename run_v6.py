"""v6 : apprend à miser. Comme v5, mais la récompense est en cubes, avec snap et fuite permis au début du tour. Part de v5
et d'une règle simple : snapper au-dessus de 70 % de chances de gagner, fuir sous 25 %.

    python run_v6.py
"""
import json, subprocess, sys
from pathlib import Path
import torch
from cubes import Rule, imitate, match
from snapsim import HELD_OUT, META, TRAIN
from snapsim.model import load, save
from run_v3 import COMMON
from train import evaluate

GOAL = 5_500_000
if __name__ == "__main__":
    D = Path("models/v6")
    D.mkdir(parents=True, exist_ok=True)
    p, start = D / "latest.pt", D / "depart.pt"
    if not start.exists():                                      # commence par imiter une règle simple
        net = load("pretrained/v5.pt", cubes=True)[0]
        imitate(net, Rule(load("pretrained/v5.pt")[0], 0.4, -0.5), {**TRAIN, **META})
        save(net, start)
    if not p.exists() or torch.load(p, weights_only=True)["st"]["decisions"] < GOAL:
        subprocess.run([sys.executable, "train.py", "--dir", str(D), "--start", str(start), "--span", f"0,{GOAL}", "--cubes",
                        "--lr", "1.5e-3", "--hide-ids", "0.1", "--random-decks", "0.3", "--mutate-decks", "0.3",
                        *COMMON, "--decks", "train+meta", "--eval-every", "500"], check=True)
    new, old = load(p)[0], load("pretrained/v5.pt")[0]
    save(new, D / "v6.pt")
    res, rule = {}, Rule(old, 0.4, -0.5)                        # la meilleure règle de mise trouvée pour v5

    def note(k, v):
        res[k] = v
        print(k, v, flush=True)
        (D / "resultats.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    for g, decks in (("10 decks d'entraînement", {**TRAIN, **META}), ("6 decks jamais vus", HELD_OUT)):
        note(f"cubes par partie, v6 contre v5 avec règle, {g}", match(new, rule, decks, 8000))
        note(f"cubes par partie, v6 contre v5 sans mise, {g}", match(new, Rule(old), decks, 8000))
        note(f"cubes par partie, v5 avec règle contre v5 sans mise, {g}", match(rule, Rule(old), decks, 8000))
        note(f"victoires sans mise contre le glouton, {g}", {nm: round(evaluate(n, decks, "greedy", 8000, seed=99)[0], 4) for nm, n in (("v6", new), ("v5", old))})
    print("terminé", flush=True)
