"""Tables du constructeur de deck (web/constructeur.js), tirées de deck_score.py et de pretrained/deck_score.json par web/build.py.
Rien n'est recopié à la main : un nouvel évaluateur, une nouvelle carte ou une nouvelle synergie suit à la prochaine construction."""
import re, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R)]
import deck_score as D
from snapsim import CARDS, POOL


# Les styles proposés : au moins a cartes qui font la mécanique, au moins b qui en profitent, et n en tout (étiquettes de snapsim/etiquettes.py, ou coûts).
STYLES = [
    ("Destruction", "detruit_allies", 3, "aime_etre_detruit profite_des_destructions besoin_cartes_detruites", 4, 8),
    ("Défausse", "defausse_soi", 4, "aime_etre_defausse profite_des_defausses besoin_cartes_defaussees", 4, 8),
    ("Déplacement", "deplace_allies", 3, "aime_bouger quand_autre_deplacee besoin_deplacables", 4, 8),
    ("Affaiblissement", "affaiblit_en_jeu", 5, "besoin_adverse_affaibli", 2, 8),
    ("Révélations", "belle_revelation", 4, "besoin_belle_revelation repete_effets", 2, 7),
    ("Continu", "beau_continu", 4, "aime_les_continus besoin_beau_continu", 2, 8),
    ("Fins de tour", "fin_de_tour", 5, "besoin_fins_de_tour repete_effets", 1, 7),
    ("Activations", "quand_activee", 5, "besoin_activations", 1, 7),
    ("Petites cartes", "coût 0-1 coût 2", 7, "aime_jouer_beaucoup puissance_allies besoin_tout_depenser", 2, 9),
    ("Grosses cartes", "coût 5 coût 6+", 5, "aime_les_cartes_cheres triche_sur_le_cout besoin_carte_chere_en_main donne_energie", 2, 8),
    ("Lieux pleins", "cree_en_jeu", 4, "besoin_cote_plein puissance_allies", 3, 8),
    ("Grande main", "ajoute_main cree_en_main pioche", 4, "besoin_grande_main besoin_cree_en_main", 3, 8),
    ("Renforts", "renforce_durable", 5, "besoin_allies_renforces besoin_etre_renforce", 3, 8),
    ("Gêner l'adversaire", "vise_la_main_adverse augmente_couts_adverses", 5, "", 0, 6),
    ("Malus retournés", "malus_pour_soi malus_a_enlever", 3, "retire_capacites enleve_mon_texte protege_du_malus", 2, 7),
    ("Zombies", "horde", 5, "", 0, 7),
]


# Cartes que l'évaluateur n'a jamais vues jouer : proposées seulement si on les demande. À vider au prochain apprentissage.
UNKNOWN = ["arishem"]


def styles():
    def mask(tags):
        t = set(D.parts(tags))
        assert t <= {*D.TAGS, *D.CURVE}, t
        return "".join(str(int(bool(t & {*D.DE_DECK[k], D.CURVE[max(1, min(6, CARDS[k]["cost"])) - 1]}))) for k in POOL)
    out = [[n, mask(u), a, mask(v), b, t] for n, u, a, v, b, t in STYLES]
    assert all(u.count("1") >= a + 2 and (not b or v.count("1") > b) for _, u, a, v, b, _ in out)
    return out


def errors():
    """L'erreur mesurée de l'évaluateur, lue dans results/ : None si le texte change de forme (la page se tait alors sur le chiffre)."""
    f = R / "results/deck_score_evaluation.txt"
    t, out = f.read_text(encoding="utf-8") if f.exists() else "", {}
    for key, name in (("connus", "decks connus"), ("varies", "decks variés"), ("favoris", "ses favoris")):
        m = re.search(rf"^ *{name} +n=.*$", t, re.M)
        p = m and re.search(r"erreur ([\d.]+) points", m[0])
        c = m and re.search(r"cubes : erreur ([\d.]+)", m[0])
        out[key] = [float(p[1]) if p else None, float(c[1]) if c else None]
    return out


def tables(s=None):
    s, rank = s or D.Score(), {k: i + 1 for i, k in enumerate(CARDS)}      # rang dans DATA.CARDS (web/build.py)
    heads = ["champ", "gain", "perte"] if "gain" in s.m and "perte" in s.m else ["champ"]
    f = D.Fast(s, "cubes" if len(heads) > 1 else "champ")
    U, V = np.split(f.rows[:, 6 + f.f:].astype(int), 2, 1)
    sides, at = [], {}

    def side(v):                                    # un côté de synergie : combien chaque carte en porte
        k = tuple(v)
        if k not in at:
            at[k] = len(sides); sides.append(v)
        return at[k]
    ends = [*f.first[1:], f.t]
    pairs = [[name, [[side(U[:, t]), side(V[:, t])] for t in range(a, b)], [[float(x) for x in w[i]] for w in (f.ab, f.root, f.miss)]]
             for i, ((name, *_), a, b) in enumerate(zip(D.PAIRS, f.first, ends))]
    assert max(int(v.max()) for v in sides) < 10
    T = dict(tetes=heads, ids=[rank[k] for k in POOL], c=[float(x) for x in f.c], sq=[float(x) for x in f.sq],
             lin=[[round(float(v), 9) for v in x] for x in f.flat.T],
             slot="".join(str(i) for i in f.slot), cotes=["".join(map(str, v)) for v in sides], paires=pairs,
             courbe=D.CURVE, forces=[k for g, k in s.names if g == "puissance"], puissance=[[round(float(v), 9) for v in r] for r in f.p],
             noms=[list(k) for k in s.names], base=s.m["base"], poids=s.m["champ"]["poids"], erreurs=errors(), styles=styles(), inconnues=[POOL.index(k) for k in UNKNOWN])
    check(T, s)
    return T


def check(T, s, n=30):
    """Refait la note avec ces seules tables : si deck_score.py voit une chose de plus, il faut le savoir ici et pas dans la page."""
    r = np.random.default_rng(0)
    lin, slot, S = np.array(T["lin"]), np.array(list(map(int, T["slot"]))), np.array([list(map(int, v)) for v in T["cotes"]])
    for _ in range(n):
        d = r.choice(len(POOL), 12, False)
        x, c = S[:, d].sum(1), np.bincount(slot[d], minlength=6)
        z = np.array(T["c"]) + lin[:, d].sum(1) + np.array(T["sq"]) * (c ** 2).sum()
        for _, uv, w in T["paires"]:
            v = sum(x[a] * x[b] for a, b in uv)
            z = z + np.array(w[0]) * v + np.array(w[1]) * v ** .5 + np.array(w[2]) * sum(x[b] / (1 + x[a]) for a, b in uv)
        deck = [POOL[i] for i in d]
        want = [s.m[h]["constante"] + s.x(deck) @ np.array(s.m[h]["poids"]) for h in T["tetes"]]
        if not np.allclose(z, want, atol=1e-4):
            raise SystemExit("web/constructeur.py ne suit plus deck_score.py (nouvelle caractéristique ?) : prévenir la session CONSTRUCTEUR.")
