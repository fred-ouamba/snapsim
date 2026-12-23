"""Moteur de référence : lent mais lisible. Le moteur Rust doit donner exactement les mêmes parties."""
from .carddefs import CARDS, N_CARD_IDS
from .locations import LOCATIONS, N_LOC_IDS
from .engine import Game, N_ACTIONS, END_TURN, SNAP, RETREAT
