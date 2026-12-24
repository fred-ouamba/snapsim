# snapsim : un simulateur façon Marvel Snap pour entraîner une IA

Moteur en Rust, utilisable depuis Python. 356 cartes jouables + 50 jetons, 69 lieux, 75 decks de 12.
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

## Entraîner

    pip install .[train]
    python train.py --minutes 45 --lr 2.5e-3 --batch 2048 --ent 0.02     # reprend models/latest.pt s'il existe
    python train.py --eval-only

Pour partir du modèle fourni : `mkdir models && cp pretrained/v8.pt models/latest.pt`.

## Réfléchir avant de jouer
`snapsim/search.py` : à chaque tour, l'IA compare plusieurs plans complets dans plusieurs mondes possibles (main adverse,
pioches et lieux cachés tirés au sort), puis joue le meilleur. Elle ne voit jamais la main adverse ni l'ordre des pioches.

La liste du deck adverse : **sur la page et dans les mesures « deck adverse à deviner », l'IA ne la connaît pas** (`src/search.rs`).
Elle la devine d'après les cartes montrées et les decks connus. Seul l'ancien outil Python `snapsim/search.py`, qui a servi à
entraîner v2, la suppose connue : les chiffres « + réflexion » du tableau ci-dessous en profitaient.

    python arena.py --model pretrained/v2.pt --plans 16 --worlds 16 --rollouts 1
    python expert.py --model pretrained/v2.pt --rounds 4 --minutes 13      # apprendre de sa propre réflexion

Victoires (nul = 0,5), sur les 4 decks de `STARTER` (47 cartes), tous les lieux, sans snap ni fuite :

| IA | contre le bot glouton | contre le bot au hasard |
|---|---|---|
| v1 seule | 54,6 % ±0,7 | 87,6 % |
| v2 seule | 56,2 % ±0,7 | 88,5 % |
| v1 + réflexion | 67,8 % ±1,7 | |
| v2 + réflexion | 71,4 % ±1,6 | 94,0 % |
| v2 + réflexion profonde (32 plans, 48 mondes) | 73,2 % ±2,5 | |

- `v1.pt` : 45 minutes de PPO sur 2 coeurs, sans carte graphique.
- `v2.pt` : v1 + 55 minutes d'apprentissage sur ses propres parties jouées avec réflexion.
- `v3.pt` : v2 + 19,7 M de décisions en self-play sur 9 decks (`run_v3.py`). Les cartes jamais apprises partent de leurs étiquettes.
- `v4.pt` : v3 + 7 M de décisions avec toutes les cartes, 40 % de decks connus, 30 % modifiés, 30 % au hasard (`run_v4.py`).
  Contre le glouton, sans réflexion : 42,6 % avec des cartes au hasard (v3 : 39,1), 37,7 % en Doomsday (34,3), et pas de
  différence mesurable sur les autres decks (±1,1).
- `v5.pt` : v4 + 7 M de décisions où le modèle voit, pour chaque coup, ce qu'il donnerait (aperçu) et le meilleur tour complet
  qui commence par ce coup (plan). Calculé par `src/look.rs` sans rien des cartes cachées (`run_v5.py`).

Sans réflexion (nul = 0,5 ; ±1,1 contre le glouton, ±1,6 contre le finisher) :

| Decks joués | glouton : v4 | v5 | finisher : v4 | v5 |
|---|---|---|---|---|
| 9 decks de v3 | 49,6 % | 58,7 % | 34,7 % | 43,6 % |
| 6 decks jamais vus | 40,8 % | 54,5 % | 27,7 % | 41,6 % |
| Doomsday | 37,7 % | 53,4 % | 26,7 % | 40,2 % |
| cartes au hasard | 42,6 % | 53,4 % | 30,4 % | 39,5 % |

Avec réflexion, contre le finisher, deck adverse à deviner avec 3 cartes changées (400 parties par case, ±5) :

| Decks joués | v2 | v3 | v4 | v5 |
|---|---|---|---|---|
| 9 decks de v3 | 57,6 % | 66,0 % | 64,8 % | 68,6 % |
| 6 decks jamais vus | 53,5 % | 53,1 % | 56,4 % | 60,1 % |
| Doomsday | 61,5 % | 62,2 % | 59,6 % | 72,1 % |

- `v7.pt` : v5 + 7 M de décisions avec les 231 cartes, les valeurs de décembre 2026 et 18 decks (`run_v7.py`). Sans réflexion :

| Decks joués | contre le glouton | contre le finisher |
|---|---|---|
| 9 decks de v3 | 59,2 % | 43,9 % |
| 9 decks récents | 59,1 % | 44,0 % |
| 7 decks jamais vus | 55,5 % | 40,9 % |
| cartes au hasard | 54,6 % | 40,5 % |

- `v8.pt` : v7 + 9 M de décisions avec les 271 cartes et 27 decks (`run_v8.py`). C'est le modèle de la page. Avec réflexion, contre
  le finisher, deck adverse à deviner avec 3 cartes changées (500 parties par ligne) :

| Decks joués | v8 |
|---|---|
| 27 decks d'entraînement | 67,7 % ±4,1 |
| dont fins de tour | 67,7 % ±4,1 |
| dont 9 decks ajoutés | 71,0 % ±4,0 |
| 12 decks jamais vus | 64,9 % ±4,2 |

- `v9.pt` : v8 + 9 M de décisions avec les 356 cartes et 55 decks (`run_v9.py`). Mêmes mesures, 400 parties par ligne :

| Decks joués | v9 |
|---|---|
| 55 decks d'entraînement | 66,1 % ±4,6 |
| 28 decks des deux derniers lots | 62,5 % ±4,7 |
| 27 decks de v8 | 67,0 % ±4,6 |
| 20 decks jamais vus | 65,1 % ±4,7 |

  En duel direct avec réflexion des deux côtés, v9 gagne 50,2 % ±1,8 de 3 000 parties contre v8 : même niveau. La page garde donc v8.

- Si on interdit à v1 d'activer ses cartes, le deck Activate tombe de 57 % à 46 %.

## Snap et fuite (cubes)
Snap et fuite se décident au début du tour. `cubes.py` fait des matchs où l'on compte les cubes. Tout est sans réflexion ici,
sur les 10 decks d'entraînement (8 000 parties par ligne) :

| Match | cubes par partie |
|---|---|
| v5 + règle simple, contre v5 qui ne mise jamais | +0,50 ±0,06 |
| `v6.pt` (v5 + 5,5 M de décisions récompensées en cubes, `run_v6.py`), contre v5 qui ne mise jamais | +0,44 ±0,08 |
| v6 contre v5 + règle simple | −0,05 ±0,09 |

La règle : snapper au-dessus de 70 % de chances de gagner, fuir sous 25 %. Avec réflexion, v6 fait un peu moins bien que v5 +
règle (−0,28 ±0,26, 1 000 parties, 16 decks avec cartes changées). La page utilise donc un modèle sans mise et la règle.

## Jouer contre l'IA
Sur la page, chaque côté a son deck et son joueur : toi (à gauche seulement), l'IA avec réflexion ou un bot. Sans toi, la partie
se regarde, avec pause, tour par tour ou saut à la fin. Chaque joueur choisit son tour sans voir ce que l'autre pose.

Le dessin de chaque carte est calculé à partir de ses étiquettes (`MOTIFS` et `READ` dans `web/index.html`) : une carte nouvelle a donc
son illustration sans rien faire. Polices : Sofia Sans et Sofia Sans Extra Condensed (licence OFL, `web/fonts`).

`web/build.sh` compile le moteur et le modèle v8 pour le navigateur et écrit la page dans `web/dist` (à ouvrir via un
serveur local, par exemple `python -m http.server -d web/dist`). Tout tourne dans la page. L'IA n'y connaît pas le deck
adverse.

## Mesure réaliste
`realistic.py` : contre le bot le plus fort (finisher), avec 3 cartes changées au hasard dans chaque deck adverse, donc
jamais dans la liste de l'IA. Modèle v2, 16 plans, 16 mondes, 800 parties par ligne (marge ±3,4), mêmes parties partout.

| Réflexion | 9 decks de TRAIN | 6 decks de HELD_OUT |
|---|---|---|
| plans du modèle, deck deviné | 52,7 % | 46,6 % |
| + plans du bot planner, deck deviné | 60,8 % | 53,1 % |
| + plans du planner, aucune idée du deck | 57,7 % | |
| + plans du planner, liste connue (triche) | 60,8 % | |

Le deck est deviné par ressemblance avec les decks de `decks.py` ; un test vérifie que rien ne dépend des cartes cachées.
Ces améliorations sont dans la réflexion en Rust (`src/search.rs`), pas encore dans `python/snapsim/search.py`.

## Fichiers
- `RULES.md` : ordre de résolution, avec ce qui est sourcé et ce qui est un choix
- `python/snapsim/cards.json` : coût, puissance, résumé de l'effet, source des stats
- `src/cards.rs`, `src/locations.rs` : effets des cartes et des lieux
- `src/engine.rs` : règles ; `src/env.rs` : observations, bots, self-play ; `src/py.rs` : liaison Python
- `python/snapsim/model.py`, `train.py` : réseau et entraînement PPO
- `python/snapsim/search.py`, `arena.py`, `expert.py` : réflexion, mesures, apprentissage par la réflexion
- `src/nn.rs`, `src/search.rs`, `src/web.rs`, `web/` : réseau et réflexion en Rust, page de jeu
- `reference/pysnap` : le même moteur en Python, lent mais lisible
- `tests/test_parity.py` : joue les mêmes parties sur les deux moteurs et compare tout après chaque coup

## Score d'un deck
`deck_score.py` estime le taux de victoire moyen d'un deck quand v7 joue des deux côtés, sans réflexion. Le champ de référence :
un adversaire sur deux est un des 25 decks connus, l'autre un des 3 400 decks variés (modifiés, cohérents, au hasard).

    python deck_score.py score destroy          # ou 12 cartes : le score, et ce qui le tire vers le haut ou le bas
    python deck_score.py classement             # les 25 decks connus
    python deck_score.py ameliorer destroy      # les échanges d'une carte à essayer

Aucun paramètre par carte : 98 poids sur la courbe de coût, la puissance, les étiquettes portées par 3 cartes ou plus et 14 synergies.
Une carte ajoutée à `cards.json` a donc un score tout de suite. Appris sur 753 664 parties. Erreur moyenne en points, et corrélation r
entre taux prédit et mesuré (le bruit des parties limite r à 0,95 sur les decks et 0,93 sur les cartes) :

| Modèle | poids | decks jamais vus | 20 cartes jamais vues |
|---|---|---|---|
| taux constant | 0 | 8,2 | 7,2 |
| coûts + puissance | 11 | 8,1 (r 0,21) | 6,8 (r 0,32) |
| étiquettes + coûts | 66 | 7,8 (r 0,34) | 6,1 (r 0,55) |
| + puissance | 70 | 7,8 (r 0,35) | 6,1 (r 0,57) |
| + synergies | 84 | 7,0 (r 0,53) | 5,7 (r 0,62) |
| + racine des synergies (livré) | 98 | 6,7 (r 0,58) | 5,7 (r 0,63) |
| repère non livré : un effet par carte | 315 | 6,1 (r 0,66) | 5,1 (r 0,72) |

- Limite principale : un vrai deck que le score n'a pas appris est sous-estimé de 13 points en moyenne (25 decks connus, r 0,45).
  Le score trie des decks à la louche ; pour un verdict, il faut faire jouer des parties.
- Avec réflexion des deux côtés (4 500 parties, 60 decks), le taux mesuré suit de près celui sans réflexion (r 0,94) ; le score y fait r 0,63.
- `ameliorer` est trop optimiste. Sur 9 échanges proposés pour 3 decks, le score annonçait +7,4 points en moyenne, les parties ont
  donné +1,5 (9 échanges au hasard : −4,7). Mesuré sur une version du score presque identique, avant le regroupement de 3 synergies.
- C'est la force du deck entre les mains de cette IA et avec les règles de ce simulateur, pas son taux dans le vrai jeu.
- Tout refaire : `parties`, puis `apprendre`, `reflexion`, `evaluer` et `echanges`.

## Étiquettes d'effet
Chaque carte de `cards.json` a des étiquettes (`tags`, 75 en tout) : quand l'effet se produit et ce qu'il fait. Le vecteur
d'une carte = ce qui lui est propre + la somme de ses étiquettes, donc une carte nouvelle ne part pas de zéro.
`tests/test_tags.py` vérifie que les étiquettes collent au code. À l'entraînement, `--hide-ids 0.15` cache l'identité de
15 % des cartes à chaque collecte, pour forcer le modèle à apprendre ce que valent les étiquettes.

Effet pas encore prouvé : appliquées après coup à v2, elles ne font pas mieux que de simples vecteurs nuls (39,1 % contre
38,7 % face au glouton sur HELD_OUT, 34,2 % sans rien, marge ±1,1). Il faut un entraînement complet avec pour juger.

## Ajouter une carte
1. Une ligne **à la fin** de `cards.json`, avec ses étiquettes (l'ordre donne l'index appris par le modèle). Le début du texte dit au moteur
   quoi appeler : « Révélation », « Continu », « Activation ».
2. L'effet dans `reference/pysnap/carddefs.py`, avec un test dans `tests/test_rules.py`.
3. L'effet dans `src/cards.rs` : un bras `k::MA_CARTE => ...`.
4. `pip install . && PARITY_GAMES=3000 python -m pytest -q`. Si les deux versions diffèrent, le test montre où.

## Limites connues
- Stats : 271 cartes jouables et 20 jetons ont été recoupés le 23 décembre 2026, les 85 dernières cartes relevées le 24 (voir `stats_source`). Les autres jetons
  viennent de sources plus anciennes ou de mémoire. Tout se corrige dans le JSON, sans toucher au code.
- Les deux moteurs partagent la même lecture des règles : la comparaison détecte les bugs, pas une règle mal comprise.
- Les textes des lieux datent de 2023. Les lieux sont tirés à probabilité égale.
- Dans l'entraînement et les mesures, les bots connaissent la liste du deck adverse (pas sa main) : c'est un avantage pour eux.
  Sur la page, ils la devinent, comme l'IA. Les observations du modèle ne la donnent jamais.
