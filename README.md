# snapsim : un simulateur façon Marvel Snap pour entraîner une IA

Moteur en Python pur (NumPy uniquement pour les observations). 157 cartes jouables + 10 jetons, 69 lieux, 9 decks de 12.
Projet de fan, sans lien avec Marvel ni Second Dinner.

    pip install numpy pytest
    python -m pytest -q
    python benchmark.py 100

## Fichiers
- `RULES.md` : ordre de résolution, avec ce qui est sourcé et ce qui est un choix
- `snapsim/cards.json` : coût, puissance, résumé de l'effet, source des stats
- `snapsim/carddefs.py` : effets des cartes
- `snapsim/locations.py` : lieux
- `snapsim/engine.py` : règles, cubes, `clone` et `determinize` pour la recherche
- `snapsim/env.py` : environnement self-play (observations, masque d'actions, récompenses)
- `snapsim/agents.py` : agents hasard et glouton, pour mesurer les progrès

## Ajouter une carte
1. Ajoute une ligne **à la fin** de `cards.json` (l'ordre donne l'index utilisé par le modèle).
2. Code l'effet dans `carddefs.py` (les hooks disponibles sont listés en haut du fichier) :

       @hook("on_reveal", "ma_carte")
       def _(g, c):
           g.buff(c, 3)

3. Ajoute un test. Le fuzz vérifie tout seul que la carte est jouable en vraie partie.

Un résumé qui commence par « Continu » fait de la carte une carte Ongoing. Pour un lieu, même principe dans `locations.py`.

## Boucle d'entraînement

    env = SnapEnv(snap=False)
    obs, done = env.reset(), False
    while not done:
        joueur = env.player
        obs, recompenses, done = env.step(ton_modele(obs, joueur))

Le joueur qui décide change en cours de tour : garde une trajectoire par joueur.
Commence avec `snap=False` (±1), puis `snap=True` (récompense en cubes).

## Limites connues
- Stats : 5 cartes vérifiées sur leur fiche snap.fan (X-23, Death, Captain America, Gamora, Onslaught). Les autres
  viennent surtout d'une liste de juillet 2024 : voir `stats_source`, et corrige directement dans le JSON.
- Les effets des cartes suivent les textes snap.fan de décembre 2026, reformulés. Ceux des lieux datent de 2023.
- Les lieux sont tirés à probabilité égale.
- Pas encore gérés : capacités « Activate », Super-Skrull, Living Tribunal, Galactus, annulation d'un coup avant la fin du tour.
- L'agent glouton connaît la liste du deck adverse (pas sa main). L'observation de `env.py` ne la donne pas.
