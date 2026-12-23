# snapsim : un simulateur façon Marvel Snap pour entraîner une IA

Moteur en Rust, utilisable depuis Python. 163 cartes jouables + 11 jetons, 69 lieux, 9 decks de 12.
Projet de fan, sans lien avec Marvel ni Second Dinner.

## Installer
Il faut [Rust](https://rustup.rs) et Python 3.9 ou plus.

    pip install .[dev]
    python -m pytest -q
    python benchmark.py

## Utiliser

    import numpy as np
    from snapsim import VecEnv, DECKS

    env = VecEnv(4096, list(DECKS.values()), snap=False, seed=0)
    obs = env.observe()
    while True:
        actions = mon_modele(obs)                 # int64, une action légale (obs["mask"]) par partie
        obs = env.step(actions)                   # obs["done"], obs["reward"], obs["player"]

Le format complet est décrit dans `python/snapsim/__init__.py`. `opponent="greedy"` fait jouer l'adversaire par le bot
glouton, pratique pour mesurer les progrès. Commence avec `snap=False` (±1), puis `snap=True` (récompense en cubes).
En self-play, le joueur qui décide change en cours de tour : garde une trajectoire par joueur.

## Fichiers
- `RULES.md` : ordre de résolution, avec ce qui est sourcé et ce qui est un choix
- `python/snapsim/cards.json` : coût, puissance, résumé de l'effet, source des stats
- `src/cards.rs`, `src/locations.rs` : effets des cartes et des lieux
- `src/engine.rs` : règles ; `src/env.rs` : observations, bots, self-play ; `src/py.rs` : liaison Python
- `reference/pysnap` : le même moteur en Python, lent mais lisible
- `tests/test_parity.py` : joue les mêmes parties sur les deux moteurs et compare tout après chaque coup

## Ajouter une carte
1. Une ligne **à la fin** de `cards.json` (l'ordre donne l'index appris par le modèle). Le début du texte dit au moteur
   quoi appeler : « Révélation », « Continu », « Activation ».
2. L'effet dans `reference/pysnap/carddefs.py`, avec un test dans `tests/test_rules.py`.
3. L'effet dans `src/cards.rs` : un bras `k::MA_CARTE => ...`.
4. `pip install . && PARITY_GAMES=3000 python -m pytest -q`. Si les deux versions diffèrent, le test montre où.

## Limites connues
- Stats : 11 cartes vérifiées sur leur fiche snap.fan (voir `stats_source`). Les autres viennent surtout d'une liste de
  juillet 2024. Elles se corrigent dans le JSON, sans toucher au code.
- Les deux moteurs partagent la même lecture des règles : la comparaison détecte les bugs, pas une règle mal comprise.
- Les cartes récentes manquent : sur 11 decks classés relevés en décembre 2026, 29 des 86 cartes différentes sont codées.
- Les textes des lieux datent de 2023. Les lieux sont tirés à probabilité égale.
- Le bot glouton connaît la liste du deck adverse (pas sa main). Les observations ne la donnent pas.
