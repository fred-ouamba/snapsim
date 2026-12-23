"""v5 : comme v4, mais le modèle voit ce que chaque coup donnerait (aperçu) et le meilleur tour complet qui commence par ce
coup (plan), calculés par le moteur sans rien des cartes cachées. Part de v4.

    python run_v5.py
"""
from run_v4 import run

if __name__ == "__main__":
    run("v5", "v4", "--look", "2")
