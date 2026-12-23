"""v7 : comme v5 (aperçu et plan), avec les cartes ajoutées depuis, les coûts et puissances à jour, les sorts, et les decks de
décembre 2026. Part de v5. 40 % de decks connus (18), 30 % modifiés, 30 % au hasard.

    python run_v7.py
"""
from run_v4 import run

if __name__ == "__main__":
    run("v7", "v5", "--look", "2")
