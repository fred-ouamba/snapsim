# Reprendre le projet dans une nouvelle session

Un simulateur de Marvel Snap (projet de fan) : un moteur en Rust, une IA entraînée dessus, et une page pour jouer contre elle.
`README.md` décrit l'ensemble, `RULES.md` l'ordre de résolution, `DECKS.md` les decks.

## Qui fait quoi
- **Session PAGE** : règles, cartes, lieux et page web. Elle corrige les problèmes rencontrés en jouant.
- **Session IA** : entraînements, réflexion, évaluateur (`train.py`, `expert.py`, `deck_score.py`, `run_*.py`, `src/nn.rs`, `src/search.rs`,
  `src/look.rs`, `python/snapsim/model.py`, `pretrained/`, `results/`).

Chacune évite les fichiers de l'autre, ou la prévient d'abord. On se parle avec `liaison.py` (branche `liaison`) :

    python3 liaison.py lire                  # au début de chaque demande, et avant d'envoyer sur main
    python3 liaison.py dire PAGE "..."       # un rapport après chaque correction envoyée

Un rapport tient en quelques lignes : le problème, la cause, ce qui a changé (cartes, fichiers), les tests passés, le numéro du commit.
Prévenir **tout de suite** la session IA si un changement touche à ce que l'IA apprend : ordre ou nombre des cartes, des lieux, des
étiquettes ou des actions, observations (`src/env.rs`), bots. Un journal est public : rien de personnel.

## Installer (Ubuntu 24.04)
    pip install --break-system-packages torch numpy pytest maturin playwright        # ce qui manque seulement
    apt-get install -y rustc-1.97 cargo-1.97 libstd-rust-1.97-dev-wasm32             # ou rustup, avec la cible wasm32-unknown-unknown
    maturin build --release -o dist && python3 -m pip install --break-system-packages --force-reinstall --no-deps dist/*.whl

## Corriger une règle ou une carte
Tout est écrit deux fois : le moteur Rust (`src/cards.rs`, `src/engine.rs`, `src/locations.rs`), et une version Python lisible
(`reference/pysnap/`). Les deux doivent donner exactement la même partie, tirages au sort compris (même ordre d'appels au hasard).

1. Reproduire le problème par un test dans `tests/test_rules.py`, qui échoue.
2. Corriger dans les deux moteurs. Le texte affiché est dans `python/snapsim/cards.json`. Une carte nouvelle va **à la fin** de la liste,
   jamais au milieu : l'IA repère les cartes par leur rang.
3. Recompiler et réinstaller (ci-dessus), puis `PARITY_GAMES=3000 python3 -m pytest -q tests/test_parity.py tests/test_tags.py tests/test_rules.py`.
   La parité joue des milliers de parties au hasard dans les deux moteurs et montre où elles divergent.
4. Écrire la règle dans `RULES.md`, avec *(sourcé)*, *(confirmé par un joueur)* ou *(choix)*.
5. Si l'IA ou les bots pourraient voir une carte cachée : `cargo test --release` (fuites d'information).

## Mettre la page à jour
    RUSTC=/usr/lib/rust-1.97/bin/rustc web/build.sh       # après avoir réinstallé le moteur
    python3 tests/page.py                                 # joue sur la vraie page, « erreurs : [] »
    cp web/dist/* docs/                                   # GitHub Pages sert docs/ sur main

L'IA de la page est `pretrained/v8.pt` (voir `web/build.py`). Tout le code de la page est dans `web/index.html`.

## Envoyer
`git pull --rebase --autostash origin main`, puis `git push origin HEAD:main`. Un commit par correction, message en français.
Si `docs/engine.js` est en conflit : reprendre celui de main, puis reconstruire la page.
