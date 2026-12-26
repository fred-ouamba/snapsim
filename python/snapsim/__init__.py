"""Simulateur façon Marvel Snap pour entraîner une IA. Moteur en Rust (snapsim._core).

VecEnv(n, decks, snap=False, seed=0, opponent="self", threads=0) fait avancer n parties en parallèle.
observe() et step(actions) renvoient un dict de tableaux NumPy, un rang par partie, du point de vue de `player` :
  card_ids   (n, 59)      index de carte (0 = vide) : 7 main, 12 mon plateau, 12 plateau adverse,
                          20 mon deck (trié), 8 dernières cartes que j'ai défaussées
  text_ids   (n, 59)      index du texte actif (diffère après Mystique, Rogue, Absorbing Man, Symbiote)
  card_feats (n, 59, 11)  présent, coût, puissance, révélée, neutralisée, jouable, déplaçable, activable,
                          action déjà prévue ce tour, capacité Activate déjà utilisée, Quickdraw actif
  loc_ids    (n, 3)       0 = pas encore révélé
  loc_feats  (n, 3, 5)    ma puissance, puissance adverse, mon avance, mes places, places adverses
  glob       (n, 18)      tour, énergie, priorité, compteurs, cubes...
  mask       (n, 72)      actions légales
  player     (n,)         qui doit jouer (0 ou 1)
  decks      (n, 2)       index du deck de chaque joueur (pour les stats, à ne pas donner au modèle)
  reward     (n, 2)       récompense de chaque joueur pour la partie qui VIENT de finir
  done       (n,)         vrai si la partie vient de finir ; l'observation est déjà celle de la suivante
Actions : 0-20 jouer (main*3 + lieu), 21 fin de tour, 22 snap, 23 fuite,
          24-59 déplacer ((lieu*4 + place)*3 + cible), 60-71 activer (lieu*4 + place).
"""
import json
from pathlib import Path
import numpy as np
from ._core import (Game, VecEnv, Brain, play_many, CARD_KEYS, LOC_KEYS, DRAFT_LOCS,
                    N_ACTIONS, N_CARDS_OBS, N_FEATS, N_LOC_FEATS, N_GLOB, N_LOOK)
from .decks import DECKS, STARTER, CLASSIC, TRAIN, HELD_OUT, META, FRESH, LOT, LOT2, LATE, RECENT, FAMILIES

CARDS = {c["key"]: c for c in json.loads((Path(__file__).parent / "cards.json").read_text(encoding="utf-8"))}
POOL = [k for k, c in CARDS.items() if not c["token"]]
N_CARD_IDS, N_LOC_IDS = len(CARD_KEYS), len(LOC_KEYS)
from .etiquettes import DE_DECK
# Étiquettes de chaque carte (cards.json et etiquettes.py), une ligne par index de carte. Le modèle les range par nom : un modèle qui n'a
# pas appris une étiquette l'ignore (poids nul), donc en ajouter une ne change pas sa façon de jouer.
TAGS = sorted({t for k, c in CARDS.items() for t in DE_DECK.get(k, c["tags"])})
TAG_MATRIX = np.array([[False] * len(TAGS)] + [[t in DE_DECK.get(k, c["tags"]) for t in TAGS] for k, c in CARDS.items()], np.float32)
END_TURN, SNAP, RETREAT = 21, 22, 23
