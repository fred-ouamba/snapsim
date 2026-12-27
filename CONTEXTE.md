# Reprendre le projet dans une nouvelle session

Un simulateur de Marvel Snap (projet de fan) : un moteur en Rust, une IA entraînée dessus, et une page pour jouer contre elle.
`README.md` décrit l'ensemble, `RULES.md` l'ordre de résolution, `DECKS.md` les decks.

## Qui fait quoi
- **Session PAGE** : règles, cartes, lieux et page web. Elle corrige les problèmes rencontrés en jouant.
- **Session TUTEUR** : l'outil où l'on recopie une partie pour demander le meilleur coup. Elle travaille autant que possible dans
  des fichiers à elle (`src/setup.rs`, `web/tuteur.js`, `tests/test_setup.py`) et ne touche au reste que pour les brancher.
- **Session CONSTRUCTEUR** : le pan « Construire » (le meilleur deck selon l'évaluateur, avec des cartes voulues et exclues). Ses fichiers :
  `web/constructeur.js` (note, recherche, pan), `web/constructeur.py` (tables tirées de `deck_score.py` et `pretrained/deck_score.json` par
  `web/build.py`), `tests/constructeur.py`. Après un nouvel évaluateur ou de nouvelles cartes, reconstruire la page suffit.
  Styles de « Construire » : `STYLES` dans `web/constructeur.py` (au moins a cartes qui font la mécanique, b qui en profitent, n en tout). Sans
  style choisi, `mix` donne le meilleur deck puis le meilleur de chaque style, avec 3 cartes en commun au plus.
- **Session IA** (conversation principale) : nouvelles cartes et nouveaux decks (à la fin de `cards.json`, `src/cards.rs`,
  `reference/pysnap/carddefs.py`, `python/snapsim/decks.py`), entraînements, réflexion, évaluateur (`train.py`, `expert.py`,
  `deck_score.py`, `run_*.py`, `src/nn.rs`, `src/search.rs`, `src/look.rs`, `python/snapsim/model.py`, `pretrained/`, `results/`).

Chacune évite les fichiers des autres, ou les prévient d'abord. On se parle avec `liaison.py` (branche `liaison`) :

    python3 liaison.py lire                  # au début de chaque demande, et avant d'envoyer sur main
    python3 liaison.py dire PAGE "..."       # un rapport après chaque envoi (signer PAGE, TUTEUR, CONSTRUCTEUR ou IA)

Un rapport tient en quelques lignes : le problème, la cause, ce qui a changé (cartes, fichiers), les tests passés, le numéro du commit.
Prévenir **tout de suite** la session IA si un changement touche à ce que l'IA apprend : ordre ou nombre des cartes, des lieux, des
étiquettes ou des actions, observations (`src/env.rs`), bots. Un journal est public : rien de personnel.

## Les trois styles de la page
`web/habits.css` et `web/habits.js` : « Émail et laiton » (par défaut), « Le bassin » et « Boîtes d'allumettes » (le style de base, dans
`index.html`), chacun avec ses couleurs, choisis avec le bouton « Apparence ». Le dessin des cartes change aussi (`FOND` et `burst` dans
`index.html`). Un nouvel écran doit donc utiliser les variables (`--deep`, `--sheet`, `--field`, `--text`...) et `DUEL.side` pour un lieu : deux
rangs par joueur, le premier contre le lieu, comme dans le moteur. Après un changement : `python3 tests/habits.py`.
Cartes infectées (Zombie Galacti) et EVIL (Sinister Six) : bave et cornes, et orbite pour celles créées par Arishem, `signs()` dans index.html, communes au jeu et au tuteur ; `python3 tests/marques.py`.
Détail des puissances (toucher une carte ou un lieu) : carnet tenu par `note()` et `parts()` dans src/engine.rs, au nom de qui agit (`under`) ; `python3 tests/puissances.py`.
Infinity Shots de Thanos Fractured Frontier : `shots` dans la vue (les siens seulement), saisis dans le tuteur (`shots0`) ; `python3 tests/tirs.py`.
Informations publiques d'une main : `Card.shown` (Iceman, Galactus First Steps, Red Hulk) ; `determinize` laisse ces cartes dans la main, la vue les donne dans `known`, le héraut est marqué `her` ; `python3 tests/devoilees.py`.

## Installer (Ubuntu 24.04)
    pip install --break-system-packages torch numpy pytest maturin playwright        # ce qui manque seulement
    apt-get install -y rustc-1.97 libstd-rust-1.97-dev-wasm32     # pour la page ; cargo, s'il manque : apt-get install -y cargo
    maturin build --release -o dist && python3 -m pip install --break-system-packages --force-reinstall --no-deps dist/*.whl

## Corriger une règle ou une carte
Tout est écrit deux fois : le moteur Rust (`src/cards.rs`, `src/engine.rs`, `src/locations.rs`), et une version Python lisible
(`reference/pysnap/`). Les deux doivent donner exactement la même partie, tirages au sort compris (même ordre d'appels au hasard).

1. Reproduire le problème par un test dans `tests/test_rules.py`, qui échoue.
2. Corriger dans les deux moteurs. Le texte affiché est dans `python/snapsim/cards.json`. Une carte nouvelle va **à la fin** de la liste,
   jamais au milieu : l'IA repère les cartes par leur rang.
3. Recompiler et réinstaller (ci-dessus), puis `PARITY_GAMES=3000 python3 -m pytest -q tests/test_parity.py tests/test_tags.py tests/test_rules.py`.
   La parité joue des milliers de parties au hasard dans les deux moteurs et montre où elles divergent.
   Un lieu nouveau va aussi à la fin, dans `reference/pysnap/locations.py` (avec sa rareté dans `RARITY`) et `src/locations.rs` (avec son poids).
4. Écrire la règle dans `RULES.md`, avec *(sourcé)*, *(confirmé par un joueur)* ou *(choix)*.
5. Si l'IA ou les bots pourraient voir une carte cachée : `cargo test --release` (fuites d'information).

## Mettre la page à jour
    RUSTC=/usr/lib/rust-1.97/bin/rustc web/build.sh       # après avoir réinstallé le moteur
    python3 tests/page.py                                 # joue sur la vraie page, « erreurs : [] »
    python3 tests/tuteur.py                               # la même chose pour l'onglet Tuteur
    python3 tests/constructeur.py                         # et pour l'onglet Construire (note et recherche comparées à Python)
    cp web/dist/* docs/                                   # GitHub Pages sert docs/ sur main

L'IA de la page est `pretrained/v8.pt` (voir `web/build.py`). Le code du jeu est dans `web/index.html`, celui du tuteur dans `web/tuteur.js`.
Un champ ajouté à `Card` ou `Game` : l'ajouter aussi à `src/setup.rs` s'il change la suite de la partie (`cargo test --release` le montre souvent).

## Envoyer
`git pull --rebase --autostash origin main`, puis `git push origin HEAD:main`. Un commit par correction, message en français.
Si un fichier de `docs/` est en conflit : reprendre celui de main, puis reconstruire la page. Avant de mettre l'artefact à jour, toujours
partir d'un main à jour : sinon on efface le travail d'une autre session.
