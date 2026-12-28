# snapsim : un simulateur façon Marvel Snap pour entraîner une IA

Moteur en Rust, utilisable depuis Python. 520 cartes jouables + 86 jetons, 189 lieux, 126 decks de 12.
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

- `v10.pt` : v9 + 18 M de décisions avec les 519 cartes, 191 lieux et 87 decks (`run_v10.py`). Contre v8, avec réflexion des deux côtés :

| Decks joués par les deux | v10 |
|---|---|
| tous (123) | 48,7 % ±2,8 |
| 32 decks récents, appris par v10 seulement | 49,8 % ±4,0 |
| 36 decks jamais vus par v10 | 48,8 % ±4,0 |
| 55 decks plus anciens | 51,1 % ±4,0 |

  Même niveau, y compris avec les cartes que v8 n'a jamais apprises : la réflexion, qui simule leurs effets, suffit. La page garde v8.

- `v11.pt` : v10 + 18 M de décisions, 145 étiquettes au lieu de 75, 600 decks à thème, une carte sur quatre réduite à ses étiquettes
  (`run_v11.py`). Contre v8, avec réflexion des deux côtés :

| Decks joués par les deux | v11 |
|---|---|
| tous (123) | 49,0 % ±2,0 |
| 32 decks récents, appris par v11 seulement | 48,8 % ±4,0 |
| 36 decks jamais vus par v11 | 49,1 % ±4,0 |
| 55 decks plus anciens | 51,9 % ±4,0 |
| 120 decks à thème jamais vus | 46,0 % ±4,0 |

  Même niveau : la page garde v8.

- Parties aller-retour (`run_duel.py`) : chaque duel est joué deux fois avec les mêmes decks, mélanges et lieux, en échangeant les IA. Réflexion des
  deux côtés, 123 decks :

| Match | parties | victoires | gagne les deux | partagé | perd les deux |
|---|---|---|---|---|---|
| v11 contre v8 | 10000 | 50,3 % ±0,8 | 17,1 % | 66,4 % | 16,5 % |
| v8 contre v8 | 3000 | 50,6 % ±1,4 | 15,4 % | 70,3 % | 14,3 % |
| v3 contre v8 | 3000 | 43,4 % ±1,5 | 12,4 % | 61,9 % | 25,7 % |
| v11 contre v8, 3 decks Arishem | 10000 | 49,8 % ±0,8 | 18,8 % | 62,0 % | 19,2 % |
| v8 contre v8, 3 decks Arishem | 4000 | 50,2 % ±1,3 | 17,9 % | 64,5 % | 17,5 % |

  Decks Arishem (`run_arishem.py`) : mêmes 12 cartes créées à l'aller et au retour. Ni v8 ni v11 ne se sont entraînées avec Arishem. Même niveau.

- Essai « duo » (`run_duo.py`, `pretrained/essai_duo.pt`, pas une version) : v7 + 14 M de décisions en ne jouant que 2 decks, Arishem et le n° 1 de
  l'évaluateur. Aller-retour contre v8 avec ces 2 decks, réflexion des deux côtés :

| Decks | parties | victoires contre v8 | gagne les deux | partagé | perd les deux |
|---|---|---|---|---|---|
| Les 2, au hasard | 6000 | 51,6 % ±1,0 | 19,0 % | 65,0 % | 16,0 % |
| Arishem contre lui-même | 1454 | 50,7 % ±2,2 | 18,7 % | 63,7 % | 17,6 % |
| N° 1 contre lui-même | 1476 | 51,4 % ±2,1 | 19,4 % | 64,2 % | 16,4 % |
| L'un contre l'autre | 3070 | 52,1 % ±1,4 | 19,0 % | 66,0 % | 15,0 % |

  Un gain réel mais petit : se spécialiser sur 2 decks rapporte 1 à 2 points.

- En cubes (`run_mises.py`, 6 000 autres parties aller-retour, mises rejouées avec la règle de la page) : v11 contre v8, 0,00 ±0,07 cube par
  partie. v11 snappe un peu moins (55 % des parties contre 59 %), gagne les mêmes 75 % de ses parties snappées, et ses chances annoncées sont
  aussi justes (écart de Brier de −0,003 à 0, dans la marge à chaque tour). Même niveau aussi pour les mises.

- Règle de mise (`mises_regle.py`, sans entraînement) : un snap adverse en dit long. Au dernier tour, quand l'IA se donne 40 à 60 % de vraies chances,
  elle gagne 65 % des parties si l'autre ne snappe pas, 22 % s'il snappe. Elle fuit donc plus après un snap tout frais (sous 60 % de vraies chances au
  dernier tour, 40 % avant ; 38 % au lieu de 32 à l'avant-dernier). Sur 3 000 parties neuves : +0,029 ±0,018 cube par partie contre l'ancienne règle.
  Les autres seuils étaient déjà bons. Se régler contre ses propres versions précédentes donnait des bluffs exploitables : pas gardé.

- Ce que donne plus de réflexion (v8 des deux côtés, contre 16 plans et 16 mondes) : 6 plans et 4 mondes 44,0 % ±5,6 ; simuler 2 tours au
  lieu d'un 51,7 % ±4,0 ; 64 mondes, 4 fois plus long, 51,9 % ±4,4 ; creuser surtout les meilleurs plans 49,6 % ±3,3 (non gardé). Réfléchir
  plus longtemps ne rapporte presque plus rien.

- Mieux deviner l'adversaire (v8 des deux côtés, 16 plans et 16 mondes, 123 decks avec 3 cartes changées, 1 200 parties, ±2,8) : ne garder
  que ses 3 decks les plus probables 50,2 % ; le faire répondre par son meilleur tour parmi 5 plans 48,2 % ; les deux ensemble 49,4 %.
  Aucun n'est gardé. Plafond, en trichant : connaître sa liste exacte 51,9 % ; voir aussi sa main et ses pioches 53,8 % ±3,5 (800 parties).

- Imaginer le deck adverse avec l'évaluateur (les 3 meilleurs decks qui contiennent les cartes vues, `deck_score.json`), v8 des deux côtés,
  decks réels absents de la liste de l'IA, 1 200 parties, ±2,8 : 50,0 % ; mélangé aux decks connus 49,7 %. Contre des decks construits par
  l'évaluateur : 48,5 % ±3,5, et 51,9 % ±3,4 sans. Pas gardé.
- Deux derniers tours avec 2 fois plus de plans et 3 fois plus de mondes : 53,7 % ±3,3 en partant de 16 plans et 16 mondes, mais 50,3 % ±3,7
  en partant des réglages de la page (32 et 48). Pas gardé.

- **Dernier tour** (`dernier_tour.py`, `Budget.wide` et `reply`, sans entraînement) : l'IA cherche plus large les enchaînements (24 débuts de tour gardés
  au lieu de 5), et imagine un adversaire qui prend le meilleur de 7 tours au lieu de jouer d'instinct. Au dernier tour seulement, v8 des deux
  côtés, 32 plans et 48 mondes, 123 decks : 52,2 % ±0,9 contre l'ancienne façon (2 400 derniers tours) ; la recherche seule 51,6 % ±0,7 ; 40 et 14 au
  lieu de 24 et 6 : 49,9 % ±0,7. Chances annoncées (1 000 parties) : écart de Brier 0,133 → 0,110 ; à « 59 % », 45 % de victoires au lieu de 30 %.
  Les seuils de mise du dernier tour sont traduits sur ces nouvelles chances (snap 0,75, fuite 0,36, ou 0,72 après un snap). Gardé.
- **Pourcentages affichés** (`run_justesse.py`, `justesse_courbe.py`) : 2 400 parties v8 contre v8, réglées comme sur la page. L'IA se surestime à la fin :
  59 % annoncés = 39 % réels au dernier tour, 73 = 55 à l'avant-dernier ; aux premiers tours, c'est déjà juste. La page et le tuteur affichent le
  chiffre réel moyen (`REEL`, `real`), sans rien changer aux coups ni aux mises. Parties mises de côté, écart de Brier : 0,123 → 0,111 au dernier tour,
  0,171 → 0,156 à l'avant-dernier, 0,204 → 0,197 et 0,228 → 0,225 avant. À refaire si la réflexion change.
- **Avant-dernier tour** (`Budget.finals` et `depth`, sans entraînement) : les 4 meilleurs plans sont rejoués dans 24 mondes, dernier tour réfléchi des
  deux côtés ; dans un monde sur deux, l'adversaire réfléchit aussi à cet avant-dernier tour. Deux derniers tours seulement : 51,2 % ±1,0 contre sans
  (2 400 fins de partie). Chances annoncées (420 parties) : écart de Brier 0,193 → 0,172. Dans le navigateur : 1,1 s au lieu de 0,5 s à ce tour.
  L'entraînement n'est pas concerné (il joue sans réflexion) ; les matchs de mesure ne l'utilisent que si on le demande (`smart`). Seuils : snap 0,80,
  fuite 0,50 après un snap. Gardé.

- Un réseau 3 fois plus large au centre (`widen`) prévoit à peine mieux le gagnant (0,186 contre 0,183 après 3 M de situations nouvelles, v9
  partait de 0,164) et rend l'IA 2,6 fois plus lente. Entraîner v9 seulement à mieux prévoir (`foresee.py`, 8 M de situations) : prévision de 0,167
  à 0,179, mais 49,9 % ±2,0 en 2 400 parties contre v9, avec réflexion des deux côtés. Aucun des deux n'est gardé.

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

## Tuteur : recopier une partie et demander le meilleur coup
L'onglet « Tuteur » de la page (`web/tuteur.js`, `src/setup.rs`). On décrit une partie à n'importe quel tour, l'IA donne ses 3 meilleurs
plans avec leurs chances de gagner, puis on note ce qui s'est joué et le moteur passe au tour suivant.

- Le moteur ne garde rien : chaque commande porte toute la description, donc l'IA ne connaît que ce qui a été saisi. Ce qui manque prend une
  valeur logique (mon deck = mes 12 cartes moins celles qui sont ailleurs, énergie = tour, main et deck adverses d'après le tour).
- Conseil : `think` propose, puis les 5 meilleurs plans sont comparés dans 400 nouveaux mondes, les mêmes pour tous. Deux plans « se valent »
  sous 1,5 point d'écart, ou sous 2 erreurs types.
- Tour suivi : résolu avec 32 tirages au sort. Ce qui change de l'un à l'autre est dû au hasard, et entouré « à vérifier ».
- Vérifié sur de vraies parties au hasard : au début de chaque tour, la partie décrite puis reconstruite se voit exactement pareil. Sur 1 181 tours
  racontés, 99,2 % des lignes annoncées sûres sont exactes ; le reste vient surtout de cartes adverses modifiées sans que l'on puisse le voir.
- Ce qui n'est pas pris en compte est écrit dans la page (`LIMITS`).
- La partie en cours contre l'IA se reprend dans le tuteur (« Demander au tuteur ») : seul ce que le joueur voit y passe.
- Snapper ou fuir (`stakes`) : snap au-dessus de 70 % (60 % au dernier tour). Fuite au dernier tour quand rester coûte plus cher en moyenne : sous
  25 %, 37,5 % après un snap, 43,8 % après deux. Avant, sous 10 %, ou 30 % si un snap attend. Avec réflexion des deux côtés, contre « snap à 70 %,
  fuite à 25 % » : +0,02 ±0,19 cube par partie (2 000 parties), donc même niveau. Snapper plus tôt (62 %, 55 % à la fin) : −0,06 ±0,20.

## Mise de l'IA sur la page
Réglée sur 3 400 parties de v8 contre elle-même, avec réflexion et sans mise, où l'on note à chaque tour les chances qu'elle se donne. On rejoue
ensuite les mises sur ces parties. Au dernier tour elle se croit trop forte : 45 % annoncés valent 30 % en vrai, 73 % valent 52 %, 95 % valent 78 %.

- Snap : au-dessus de 82 % au dernier tour, 85 % au tour d'avant, 75 % plus tôt.
- Fuite : sous 45 % au dernier tour, 58 % si un snap attend. Avant, seulement si un snap attend : sous 45 % à l'avant-dernier tour, 30 % plus tôt.
- Contre « snap à 70 %, fuite à 25 % » : +0,20 ±0,04 cube par partie. Contre la règle du tuteur : +0,15 ±0,04. Des seuils appris sur une moitié
  des parties et mesurés sur l'autre donnaient +0,10 à +0,16 contre la première.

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
- `src/setup.rs`, `web/tuteur.js`, `tests/test_setup.py`, `tests/tuteur.py` : le tuteur
- `RULES.md` : ordre de résolution, avec ce qui est sourcé et ce qui est un choix
- `python/snapsim/cards.json` : coût, puissance, résumé de l'effet, source des stats
- `src/cards.rs`, `src/locations.rs` : effets des cartes et des lieux
- `src/engine.rs` : règles ; `src/env.rs` : observations, bots, self-play ; `src/py.rs` : liaison Python
- `python/snapsim/model.py`, `train.py` : réseau et entraînement PPO
- `python/snapsim/search.py`, `arena.py`, `expert.py` : réflexion, mesures, apprentissage par la réflexion
- `CONTEXTE.md`, `liaison.py` : pour reprendre le projet dans une autre session, et se parler entre sessions
- `src/nn.rs`, `src/search.rs`, `src/web.rs`, `web/` : réseau et réflexion en Rust, page de jeu
- `reference/pysnap` : le même moteur en Python, lent mais lisible
- `tests/test_parity.py` : joue les mêmes parties sur les deux moteurs et compare tout après chaque coup

## Score d'un deck
`deck_score.py` estime le taux de victoire moyen d'un deck, IA contre IA avec réflexion. Le champ de référence : un adversaire sur deux
est un des 123 decks connus, l'autre un deck varié (modifié, cohérent, au hasard).

    python deck_score.py score destroy          # ou 12 cartes : le score, et ce qui le tire vers le haut ou le bas
    python deck_score.py classement             # les decks connus
    python deck_score.py ameliorer destroy      # les échanges d'une carte à essayer
    python deck_score.py top                    # ses 10 decks préférés, sans aucune partie

Aucun paramètre par carte : 98 poids sur la courbe de coût, la puissance, les étiquettes portées par 3 cartes ou plus et 14 synergies.
Appris en deux étapes (`run_deck_score.py`, 1 h) : des parties rapides, puis 17 400 parties avec réflexion où il fait jouer ses decks
favoris et se corrige. Écart entre le score de ses favoris et leur vrai taux, tour après tour : 20,8 points, 8,7, puis 8,7.

| Decks que le score n'avait pas appris | erreur moyenne | dont hasard des parties | biais |
|---|---|---|---|
| 123 decks connus | 11,1 points | 4,6 | −8,2 |
| 277 decks variés | 10,4 points | 7,7 | +2,9 |
| 180 decks favoris du score | 8,3 points | 5,5 | +2,1 |

- Son top 10 final : 73,2 % annoncés, 72,0 % en jouant (400 parties par deck, `results/deck_score_top.txt`).
- Il sous-estime encore les vrais decks de 8 points. Pour un verdict, il faut faire jouer des parties.
- C'est la force du deck entre les mains de cette IA et avec les règles de ce simulateur, pas son taux dans le vrai jeu.

### Évaluateur en cubes
Lancé le 25 décembre 2026 (`run_deck_score.py`, `bets.py`). Le score d'un deck a trois parties : chances de gagner (`champ`), cubes par victoire (`gain`)
et cubes par défaite (`perte`) ; `Score.cubes` = p x gain - (1 - p) x perte. Test du 25 décembre 2026 : 6 800 parties de v8 contre elle-même, avec réflexion, mises rejouées avec
la règle de la page, 98 parties par deck.

- Une fois le hasard retiré, victoires et cubes classent les 123 decks presque pareil (lien 0,91). Un point de victoire vaut environ 0,033 cube.
- Les cubes sont bien plus bruités : il faut environ 3,6 fois plus de parties pour la même précision. À nombre de parties égal, le taux de
  victoire prévoit mieux les cubes de parties neuves (0,42) que les cubes eux-mêmes (0,33).
- Donc : apprendre d'abord sur les victoires, puis corriger avec les cubes, et afficher les cubes par partie. Jouer les parties sans mise et
  rejouer les mises ensuite donne les deux mesures d'un coup.
- Ce que l'adversaire peut lire du deck compte : les cubes gagnés par victoire vont de 1,8 à 3,1 selon le deck (moyenne 2,4), et cette différence se
  retrouve quand on coupe les parties en deux (0,63). Les cubes perdus par défaite, moins nettement (0,37). D'où les deux parties séparées.

Résultat (19 200 parties avec réflexion, 25 décembre 2026), sur des decks jamais appris :

- Erreur : 11,9 points de victoire sur les decks connus (il les sous-note de 8,7 points), 11,3 sur les variés, 8,0 sur ses favoris. En cubes par
  partie : 0,52, 0,61 et 0,52, dont 0,36 à 0,59 de hasard.
- Top 10, 600 parties par deck : +1,17 cube annoncé, +1,19 en jouant ; contre les seuls decks connus, +0,87 et 64,5 % de victoires.
- **Les cubes par victoire et par défaite se prédisent mal** : lien vrai 0,51 et 0,27 sur l'ensemble des decks, 0,31 et 0,12 sur les connus, et une
  moyenne unique fait presque la même erreur. Le classement en cubes n'est donc pas meilleur que les victoires seules (lien avec les cubes réels :
  0,40 contre 0,42). Les étiquettes ne disent pas si un deck est lisible.

### Étiquettes de deck
`python/snapsim/etiquettes.py` ajoute aux étiquettes de `cards.json` ce qu'une carte demande au reste du deck (`besoin_…` : mener, un côté
plein, des sorts…), ce qui y répond, et des faits de jeu (forte tôt, vole de la puissance…) : 145 étiquettes, 4,6 par carte. `deck_score.py`
en tire 58 synergies (15 avant), dont des conflits, et un « manque » : un besoin compte d'autant plus contre le deck que peu de cartes y
répondent, demande / (1 + réponses). `themed_decks` construit des decks autour d'un besoin ; ils servent à l'évaluateur et à v11.
Rejoué sur les mêmes parties, pour des decks jamais appris : 9,9 points d'erreur contre 10,7 avant.

Évaluateur réappris avec elles (26 décembre 2026, 21 600 parties avec réflexion de plus). Erreur en points de victoire, decks jamais appris :

| Decks | avant | maintenant | dont hasard des parties |
|---|---|---|---|
| 123 decks connus | 11,9 | 8,8 | 3,1 |
| decks variés | 11,3 | 9,8 | 7,6 |
| decks à thème | - | 10,3 | 7,7 |
| 180 favoris du score | 8,0 | 6,4 | 5,0 |

- Top 10 contre les seuls decks connus : +1,00 cube et 69,8 % de victoires (+0,87 et 64,5 % avant).
- Il sous-note encore les decks connus, de 6,9 points (8,7 avant).
- Dans ses 180 favoris : Firelord 5 fois (125 avant), Ikari 23 (96 avant), toujours avec au moins 2 cartes qui affaiblissent.

## Arishem et les cartes que personne ne connaît
Arishem (26 décembre 2026) : 12 cartes au hasard de plus dans le deck, différentes entre elles mais parfois identiques à une carte du deck, et +1 énergie à partir du
tour 3. Une carte tirée au hasard dans un deck et jamais piochée porte `fog` : elle n'est pas dans les observations, et `determinize` en
invente une autre à chaque monde. De même pour une carte créée dans la main ou le deck cachés de l'adversaire (Agent 13, District X…) : avant,
l'IA savait laquelle. `judge` : ce joueur a Arishem, ce que montre un deck de 24 cartes. L'évaluateur ne l'a pas encore appris (`UNKNOWN` dans
`web/constructeur.py`).

## Étiquettes d'effet
Chaque carte de `cards.json` a des étiquettes (`tags`, 75 en tout ; l'IA lit aussi les étiquettes de deck à partir de v11, les versions
d'avant les ignorent) : quand l'effet se produit et ce qu'il fait. Le vecteur
d'une carte = ce qui lui est propre + la somme de ses étiquettes, donc une carte nouvelle ne part pas de zéro.
`tests/test_tags.py` vérifie que les étiquettes collent au code. À l'entraînement, `--hide-ids 0.15` cache l'identité de
15 % des cartes à chaque collecte, pour forcer le modèle à apprendre ce que valent les étiquettes.

Effet pas encore prouvé : appliquées après coup à v2, elles ne font pas mieux que de simples vecteurs nuls (39,1 % contre
38,7 % face au glouton sur HELD_OUT, 34,2 % sans rien, marge ±1,1). Il faut un entraînement complet avec pour juger.

## Ajouter une carte
1. Ses besoins et ses réponses dans `python/snapsim/etiquettes.py`, et une ligne **à la fin** de `cards.json`, avec ses étiquettes (l'ordre donne l'index appris par le modèle). Le début du texte dit au moteur
   quoi appeler : « Révélation », « Continu », « Activation ».
2. L'effet dans `reference/pysnap/carddefs.py`, avec un test dans `tests/test_rules.py`.
3. L'effet dans `src/cards.rs` : un bras `k::MA_CARTE => ...`.
4. `pip install . && PARITY_GAMES=3000 python -m pytest -q`. Si les deux versions diffèrent, le test montre où.

## Limites connues
- Stats : 271 cartes jouables et 20 jetons ont été recoupés le 23 décembre 2026, les 248 dernières cartes relevées le 24 (voir `stats_source`). Les autres jetons
  viennent de sources plus anciennes ou de mémoire. Tout se corrige dans le JSON, sans toucher au code.
- Les deux moteurs partagent la même lecture des règles : la comparaison détecte les bugs, pas une règle mal comprise.
- Lieux : 189 en jeu (Black Vortex, Lamentis-1 et District X, qu'un joueur ne voit plus, se choisissent seulement dans le tuteur), textes et raretés de snap.fan au 24 déc. 2026. Chacun est tiré selon sa rareté (`RARITY`, `ODDS` dans
  `reference/pysnap/locations.py`) ; les fréquences par rareté sont une estimation de joueurs sur 3 millions de lieux, pas un chiffre officiel.
  Les lieux mis en avant pendant 24 ou 48 h ne sont pas simulés. v8 n'a pas appris les 126 derniers.
- Dans l'entraînement et les mesures, les bots connaissent la liste du deck adverse (pas sa main) : c'est un avantage pour eux.
  Sur la page, ils la devinent, comme l'IA. Les observations du modèle ne la donnent jamais.
