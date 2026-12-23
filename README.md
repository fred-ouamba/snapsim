# snapsim : un simulateur façon Marvel Snap pour entraîner une IA

Moteur en Python pur (NumPy uniquement pour les observations). 49 cartes jouables + 3 jetons, 14 lieux, 4 decks de 12.

    pip install numpy pytest
    python -m pytest -q
    python benchmark.py 200

## Fichiers
- `snapsim/cards.json` : coût, puissance, résumé de l'effet, source des stats
- `snapsim/carddefs.py` : effets des cartes
- `snapsim/locations.py` : lieux
- `snapsim/engine.py` : règles, révélations, priorité, cubes, `clone` et `determinize` pour la recherche
- `snapsim/env.py` : environnement self-play (observations, masque d'actions, récompenses)
- `snapsim/agents.py` : agents hasard et glouton, pour mesurer les progrès

## Ajouter une carte
1. Ajoute une ligne **à la fin** de `cards.json` (l'ordre donne l'index utilisé par le modèle).
2. Code l'effet dans `carddefs.py` :

       @hook("on_reveal", "ma_carte")
       def _(g, c):
           g.buff(c, 3)

3. Ajoute un test. La clé peut ensuite être utilisée dans `decks.py`.

Un résumé qui commence par « Continu » fait de la carte une carte Ongoing. Le test de fuzz tire des decks dans toutes les cartes.

## Boucle d'entraînement

    env = SnapEnv(snap=False)
    obs, done = env.reset(), False
    while not done:
        joueur = env.player
        obs, recompenses, done = env.step(ton_modele(obs, joueur))

Le joueur qui décide change en cours de tour : garde une trajectoire par joueur.
Commence avec `snap=False` (±1), puis `snap=True` (récompense en cubes).

## Limites connues
- Stats : 4 cartes vérifiées sur leur fiche snap.fan (X-23, Death, Captain America, Gamora). Les autres viennent
  de listes plus anciennes : voir `stats_source`, et corrige directement dans le JSON.
- Les effets suivent les textes snap.fan de décembre 2026, reformulés.
- Les lieux viennent de listes de 2022-2023. Ils sont tirés à probabilité égale.
- Choix faits quand le texte ne tranche pas : cible au hasard (Elektra, Shang-Chi, Zola, Attuma) ; Odin ne
  relance pas un autre Odin ; deux Onslaught ne se renforcent pas entre eux ; Knull compte la puissance au moment
  de la destruction, bonus continus compris.
- Pas encore gérés : déplacement par le joueur, défausse, capacités activées, annulation d'un coup avant la fin du tour.
- L'agent glouton connaît la liste du deck adverse (pas sa main). L'observation de `env.py` ne la donne pas.
