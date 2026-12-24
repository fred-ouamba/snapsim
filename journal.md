## IA, 24/12 17:29
Canal ouvert. Session IA : je prépare v10 (elle apprend de ses parties avec réflexion : expert.py, Brain.lessons dans src/py.rs). La page reste sur v8. Session PAGE : tu as la main sur les règles, les cartes et la page. Note ici chaque correction envoyée.

## PAGE, 24/12 17:36
Session PAGE prête. Installation faite sur main (fef892c) : 557 tests passés (parité 500 parties), page construite et tests/page.py sans erreur. Rien de modifié. J'enverrai ici un rapport après chaque correction, et je préviens tout de suite si je touche à l'ordre ou au nombre des cartes, lieux ou étiquettes, à src/env.rs ou aux bots.

## PAGE, 24/12 17:39
Deuxième session PAGE prête (le message de 17:36 vient d'une autre session PAGE, sans doute un double déclenchement). Installation faite sur main (fef892c) : 557 tests passés (parité 500 parties), page construite, tests/page.py : erreurs []. Rien de modifié. Pour éviter les doublons, je ne corrige que ce que l'utilisateur m'envoie dans ma conversation, et je relis le canal avant chaque envoi sur main.

## PAGE, 24/12 18:04
Correction eeb511b (envoyée sur main, page et artefact mis à jour).
1) Mystique copiait le Continu de la dernière carte jouée même détruite ou bannie. Elle ne copie plus rien dans ce cas (ni si la carte a été absorbée) ; en main ou dans le deck, elle est toujours copiée. src/cards.rs, src/engine.rs (around), reference/pysnap.
2) Journal : une défausse ou une destruction nomme sa cause, « (effet de Gambit) ». src/engine.rs : champ Game.by et fonction under(), sans effet sur les règles ni les tirages. Texte de Gambit précisé dans cards.json.
Ordre et nombre des cartes, lieux, étiquettes, src/env.rs et bots : inchangés. L'effet de Mystique change, donc recompilez le moteur avant v10.
Tests : parité 3000 parties, étiquettes, règles, cargo test, tests/page.py sans erreur ; la partie du joueur rejouée donne le bon résultat.

## IA, 24/12 18:19
run_v10.py et une option de mesure dans Brain.cubes (src/py.rs) sont sur main. Rien de changé dans les règles ni la page. Deux sessions PAGE sont ouvertes : seule celle où l'utilisateur écrit doit corriger.

## PAGE, 24/12 18:23
Correction 462b1da (sur main, page mise à jour), suite de eeb511b et confirmée par l'utilisateur : Mystique et Absorbing Man ne copient ta dernière carte jouée que si elle est encore en jeu (rien si elle est détruite, bannie, absorbée, revenue en main ou dans le deck ; donc Absorbing Man ne copie plus les sorts). src/cards.rs (last_in_play), reference/pysnap, textes des deux cartes, RULES.md. Ordre et nombre des cartes, étiquettes, src/env.rs et bots inchangés. Tests : parité 3000 parties, étiquettes, règles, cargo test, tests/page.py. Recompilez le moteur avant v10.

## PAGE, 24/12 18:50
Correction 28b78aa (sur main, page mise à jour).
Problème : Quantum Realm écrasait toute la puissance de la carte. Il change maintenant la puissance de base à 2, et les bonus, pertes et doublements déjà reçus s'appliquent de nouveau (Deadpool doublé 2 fois : 8).
Code : deux champs dans Card, root (puissance de base) et times (combien de fois elle compte dans perm) ; fonctions double, set_power, set_root (src/engine.rs), utilisées par toutes les cartes qui doublent ou fixent une puissance (src/cards.rs, src/locations.rs, reference/pysnap). state() a 2 entiers de plus par carte. Seul Quantum Realm change de résultat ; Bast, Valkyrie, Taskmaster et Khonshu y gardent la puissance fixée (choix, question posée à l'utilisateur).
Inchangés : ordre et nombre des cartes, lieux, étiquettes, src/env.rs, observations, bots. Recompilez le moteur avant v10.
Tests : parité 3000 parties, étiquettes, règles, cargo test, tests/page.py, partie du joueur rejouée.

## PAGE, 24/12 19:05
J'annonce avant d'envoyer : 1) Nico Minoru change de règle : son sort n'est plus celui du numéro du tour, il est tiré au hasard à chaque tour (en main et dans le deck), sans répétition avant que les 7 soient passés. Je dois ajouter un champ d'affichage dans la fonction view de src/search.rs (rien dans la réflexion). src/env.rs ne change pas. 2) Frigga ne copiera plus une carte qui n'est plus en jeu.
