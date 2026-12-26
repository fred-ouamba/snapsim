"""Score d'un deck contre un champ de référence, quand la meilleure IA joue des deux côtés : cubes attendus par partie (`Score.cubes`), à partir
de ses chances de gagner, de ce qu'il gagne quand il gagne et de ce qu'il perd quand il perd.

    python deck_score.py score destroy                 # un deck de decks.py, ou 12 cartes séparées par des espaces
    python deck_score.py classement                    # les decks connus
    python deck_score.py ameliorer destroy             # les échanges d'une carte les plus prometteurs selon le score
    python deck_score.py top                           # les 10 meilleurs decks possibles selon le score, sans partie
    python deck_score.py parties --minutes 30          # fait jouer l'IA (reprenable), dans data/
    python deck_score.py apprendre                     # apprend le score et écrit pretrained/deck_score.json
    python deck_score.py corriger                      # corrige le score avec des parties IA contre IA avec réflexion
    python deck_score.py tester                        # joue les 10 decks préférés du score, IA contre IA avec réflexion
    python deck_score.py evaluer                       # compare les modèles sur des decks et des cartes jamais vus

Le score ne connaît aucune carte : seulement ses étiquettes, son coût et sa puissance imprimés. Une carte ajoutée à
cards.json a donc un score tout de suite, sans réapprentissage.

Champ de référence : un adversaire sur deux est un des decks connus, l'autre un deck varié (modifié, cohérent ou au hasard).
"""
import argparse, json, os, sys, time
from pathlib import Path
import numpy as np
import bets
from snapsim import CARDS, DECKS, POOL
from snapsim.etiquettes import DE_DECK, TOUTES as TAGS

HERE = Path(__file__).parent
DATA, MODEL = HERE / "data", HERE / "pretrained/deck_score.json"
KNOWN = list(DECKS)
K = len(KNOWN)
BEST = "pretrained/v8.pt"        # l'IA qui joue les parties : celle de la page (v9 et v10 ne font pas mieux)

# ================= decks à faire jouer =================
# Étiquettes qui vont ensemble, pour fabriquer des decks cohérents.
THEMES = {
    "destruction": "detruit_allies aime_etre_detruit profite_des_destructions quand_detruite",
    "défausse": "defausse_soi aime_etre_defausse profite_des_defausses quand_defaussee",
    "mouvement": "deplace_allies aime_bouger quand_deplacee quand_autre_deplacee se_deplace",
    "continus": "en_continu aime_les_continus",
    "révélations": "quand_revelee aime_les_revelations repete_effets",
    "petites cartes": "aime_les_cartes_a_1 aime_jouer_beaucoup ajoute_plateau puissance_allies",
    "sans capacité": "sans_capacite aime_les_sans_capacite puissance_allies",
    "cartes à 3": "aime_les_cartes_a_3 puissance_allies repete_effets",
    "grosses cartes": "donne_energie reduit_ses_couts aime_les_cartes_cheres grosse_carte_nue cout_variable",
    "gêne": "affaiblit_adverse detruit_adverses deplace_adverses encombre_adverse augmente_couts_adverses punit_les_petits",
    "main": "puissance_main_deck ajoute_main depend_de_sa_main pioche fouille_deck",
    "activation": "quand_activee copie_texte",
    "fins de tour": "fin_de_tour repete_effets quand_renforcee",
}


def make_decks(seed=2026, mutants=14, coherent=1300, chance=400, fresh=400, n_hidden=20):
    """Environ 3 600 decks variés + les decks connus. `hidden` : 20 cartes mises de côté, qui n'apparaissent que dans les decks « neuf »."""
    rng = np.random.default_rng(seed)
    cost = {k: CARDS[k]["cost"] for k in POOL}
    used = {c for d in DECKS.values() for c in d}
    hidden, count = [], {t: sum(t in DE_DECK[k] for k in POOL) for t in TAGS}
    free = [k for k in POOL if k not in used]
    per_cost = {}
    for k in rng.permutation(free):                 # variées en coût, et sans faire disparaître une étiquette
        if len(hidden) < n_hidden and per_cost.get(cost[k], 0) < 5 and all(count[t] > 2 for t in DE_DECK[k]):
            hidden.append(str(k)); per_cost[cost[k]] = per_cost.get(cost[k], 0) + 1
            for t in DE_DECK[k]:
                count[t] -= 1
    seen = [k for k in POOL if k not in hidden]
    decks, kind, family = [], [], []

    def add(d, k, f):
        assert len(set(d)) == 12
        decks.append([str(c) for c in d]); kind.append(k); family.append(f)

    def swap(d, c_out, pool):
        near = [k for k in pool if k not in d and abs(cost[k] - cost[c_out]) <= 1] if rng.random() < 0.5 else [k for k in pool if k not in d]
        return [str(rng.choice(near or [k for k in pool if k not in d])) if c == c_out else c for c in d]

    def themed():
        want = {t for th in rng.choice(list(THEMES), rng.integers(1, 3), replace=False) for t in THEMES[th].split()}
        curve = [cost[c] for c in DECKS[KNOWN[rng.integers(K)]]]          # la courbe d'un deck connu, un peu bougée
        pull, d = rng.uniform(0.5, 2.5), []
        for c in curve:
            c = max(0, c + rng.choice([-1, 0, 0, 0, 1]))
            w = np.array([0 if k in d else np.exp(pull * len(want & set(DE_DECK[k])) - 1.5 * abs(cost[k] - c)) for k in seen])
            d.append(str(rng.choice(seen, p=w / w.sum())))
        return d

    for i, k in enumerate(KNOWN):
        add(DECKS[k], "connu", i)
    for i, k in enumerate(KNOWN):
        for _ in range(mutants):
            d = list(DECKS[k])
            for c in rng.choice(d, rng.integers(1, 7), replace=False):
                d = swap(d, c, seen)
            add(d, "modifié", i)
    for _ in range(coherent):
        add(themed(), "cohérent", len(decks))
    for _ in range(chance):
        add(rng.choice(seen, 12, replace=False), "hasard", len(decks))
    for j in range(fresh):                          # 3 à 6 cartes mises de côté, dans un deck modifié ou cohérent
        i = int(rng.integers(K))
        d, f = (list(DECKS[KNOWN[i]]), i) if j % 2 else (themed(), len(decks))
        out = rng.choice(d, rng.integers(3, 7), replace=False)
        for c in out:
            d = swap(d, c, hidden)
        add(d, "neuf", f)
    # deux decks connus qui partagent 5 cartes ou plus sont de la même famille
    root = list(range(K))
    for i in range(K):
        for j in range(i):
            if len(set(DECKS[KNOWN[i]]) & set(DECKS[KNOWN[j]])) >= 5:
                a, b = root[i], root[j]
                root = [b if r == a else r for r in root]
    family = [root[f] if f < K else f for f in family]
    return dict(decks=decks, kind=kind, family=family, hidden=hidden)


SOCLE = HERE / "pretrained/deck_socle.npz"     # decks et parties de l'évaluateur précédent : on repart de là au lieu de tout rejouer
VARIED = 480                                    # decks à thème assis à la table de référence, à côté des decks connus


def socle():
    z = np.load(SOCLE)
    return json.loads(str(z["decks"])), z


def themed_decks(n, seed=77):
    """Decks construits autour d'un besoin : 1 à 3 cartes qui attendent quelque chose, 0 à 5 qui y répondent, un deuxième thème qui partage des
    cartes avec le premier, puis de quoi suivre la courbe d'un deck connu. Un sur quatre repart du noyau d'un deck connu, le mieux relié."""
    rng, M = np.random.default_rng(seed), len(POOL)
    cost, slot = np.array([CARDS[k]["cost"] for k in POOL]), np.array([max(1, min(6, CARDS[k]["cost"])) - 1 for k in POOL])
    has = lambda side: np.array([any(p in DE_DECK[k] or p == CURVE[slot[i]] for p in parts(side)) for i, k in enumerate(POOL)])
    P = [(has(u), has(v)) for _, a, b in PAIRS for u, v in zip(a.split("|"), b.split("|"))]
    P = [(u, v) for u, v in P if v.sum() and u.sum()]
    at = {k: i for i, k in enumerate(POOL)}
    stat = np.array([CARDS[k]["power"] / (CARDS[k]["cost"] + 1) for k in POOL])
    out = []

    def take(d, ok, m, curve):
        for _ in range(m):
            if len(d) >= 12:
                return
            free = ok & ~np.isin(np.arange(M), d)
            if not free.any():
                return
            left = np.array(curve) - np.bincount(slot[d], minlength=6) if d else np.array(curve)
            w = free * np.exp(0.9 * np.clip(left[slot], -2, 1) + 0.4 * np.clip(stat, 0, 2))
            d.append(int(rng.choice(M, p=w / w.sum())))

    seen = set()
    while len(out) < n:
        base = [at[k] for k in DECKS[KNOWN[rng.integers(K)]]]
        curve, d = np.bincount(slot[base], minlength=6), []
        if rng.random() < 0.25:                                             # le noyau d'un deck connu : ses cartes les plus reliées
            link = [sum((u[i] and v[base].sum()) + 2 * (v[i] and u[base].sum()) for u, v in P) + rng.normal(0, 3) for i in base]
            d = [base[i] for i in np.argsort(link)[::-1][:rng.integers(5, 9)]]
            on = [q for q in P if q[1][d].any()] or P
        else:
            u, v = P[rng.integers(len(P))]
            take(d, v, rng.integers(1, 4), curve); take(d, u, rng.integers(0, 6), curve)
            two = [P[i] for i in rng.integers(0, len(P), 12)]               # le deuxième thème : celui que les cartes déjà là servent le mieux
            u2, v2 = max(two, key=lambda q: min(3, q[0][d].sum()) + min(2, q[1][d].sum()) + rng.random())
            take(d, v2, rng.integers(1, 3), curve); take(d, u2, rng.integers(0, 4), curve)
            on = [(u, v), (u2, v2)]
        near = np.any([a | b for a, b in on], 0)
        while len(d) < 12:                                                  # le reste : encore du thème une fois sur deux, sinon une carte à sa place dans la courbe
            take(d, near if rng.random() < 0.5 else np.ones(M, bool), 1, curve)
        t = tuple(sorted(d))
        if len(set(d)) == 12 and t not in seen:
            seen.add(t); out.append([POOL[i] for i in d])
    return out


def pool():
    f = DATA / "decks.json"
    if not f.exists():
        DATA.mkdir(exist_ok=True)
        P = socle()[0]
        new = themed_decks(1400)
        fam = relatives(new, np.array(P["family"]))
        P = dict(decks=P["decks"] + new, kind=P["kind"] + ["thème"] * len(new), family=[*P["family"], *(int(x) if x < 10 ** 6 else 2 * 10 ** 6 + i for i, x in enumerate(fam))])
        f.write_text(json.dumps(P, ensure_ascii=False))
    return json.loads(f.read_text())


def play(net, decks, seed, n=1024, per_env=16):
    """Parties de l'IA contre elle-même : (deck 0, deck 1, résultat du joueur 0). Chaque environnement joue exactement
    `per_env` parties, toutes comptées : les parties courtes ne sont pas favorisées."""
    from snapsim import VecEnv
    from snapsim.model import choose
    env = VecEnv(n, decks, seed=seed, look=net.look)
    o, left, out = env.observe(), np.full(n, per_env), []
    while left.any():
        dk = o["decks"].copy()
        o = env.step(choose(net, o, True))
        new = o["done"] & (left > 0)
        left -= new
        out.append(np.column_stack([dk[new], np.rint(o["reward"][new, 0] + 1).astype(int)]))
    return np.concatenate(out).astype(np.int16)     # résultat : 0 perdu, 1 nul, 2 gagné


def games(minutes, model=BEST):
    from snapsim.model import load
    net, P = load(HERE / model)[0], pool()
    new = np.flatnonzero(np.array(P["kind"]) == "thème")
    old = np.random.default_rng(4).choice(np.arange(K, new[0]), len(new) // 2, replace=False)
    index = np.r_[new, old, np.repeat(np.arange(K), (len(new) + len(old)) // K)]     # moitié connus, moitié variés, surtout à thème
    decks, t = [P["decks"][i] for i in index], time.time()
    s = 0
    while time.time() - t < minutes * 60:
        f = DATA / f"parties_{s:04d}.npy"
        if not f.exists():
            g = play(net, decks, 1000 + s)
            g[:, :2] = index[g[:, :2]]
            np.save(str(f) + ".tmp.npy", g); os.replace(str(f) + ".tmp.npy", f)
            print(f.name, len(g), round(time.time() - t), "s", flush=True)
        s += 1



# ================= ce que le score voit d'un deck =================
# Une étiquette portée par une ou deux cartes serait un paramètre de carte déguisé : elle ne compte pas seule.
COMMON = [t for t in TAGS if sum(t in DE_DECK[k] for k in POOL) >= 3]
CURVE = ["coût 0-1", "coût 2", "coût 3", "coût 4", "coût 5", "coût 6+"]
# Synergies choisies à la main : (nom, étiquettes ou coûts d'un côté, de l'autre). La valeur est le produit des deux comptes.
PAIRS = [
    ("détruire × aimer être détruit", "detruit_allies", "aime_etre_detruit"),
    ("détruire × en profiter", "detruit_allies", "profite_des_destructions"),
    ("défausser × aimer être défaussé", "defausse_soi", "aime_etre_defausse"),
    ("défausser × en profiter", "defausse_soi", "profite_des_defausses"),
    ("déplacer × aimer bouger", "deplace_allies", "aime_bouger quand_autre_deplacee"),
    ("continus × qui les aime", "en_continu", "aime_les_continus"),
    ("révélations × qui les aime", "quand_revelee", "aime_les_revelations repete_effets"),
    # une seule carte porte chacune de ces trois étiquettes « aime_... » : poids commun, sinon ce serait un paramètre de carte
    ("cartes à 1, à 3 ou sans capacité × qui les aime", "coût 0-1|coût 3|sans_capacite", "aime_les_cartes_a_1|aime_les_cartes_a_3|aime_les_sans_capacite"),
    ("cartes chères × qui les aime", "coût 5 coût 6+", "aime_les_cartes_cheres"),
    ("cartes chères × énergie ou réductions", "coût 5 coût 6+", "donne_energie reduit_ses_couts"),
    ("petites cartes × jouer beaucoup", "coût 0-1 coût 2", "aime_jouer_beaucoup"),
    ("poser des cartes × renforcer les alliés", "ajoute_plateau", "puissance_allies"),
    ("fins de tour × les répéter ou renforcer", "fin_de_tour", "repete_effets quand_renforcee puissance_allies"),
    ("capacités retirées × malus pour soi", "retire_capacites", "malus_pour_soi"),
    ("puissance en main × gros textes", "puissance_main_deck", "ajoute_main depend_de_sa_main"),
    # besoins précis, depuis les étiquettes de etiquettes.py
    ("affaiblir l'adversaire × en avoir besoin", "affaiblit_en_jeu", "besoin_adverse_affaibli"),
    ("affaiblir × affaiblir encore", "affaiblit_en_jeu", "affaiblit_en_jeu"),
    ("créer des cartes en main × en avoir besoin", "cree_en_main", "besoin_cree_en_main"),
    ("créer des cartes en jeu × en avoir besoin", "cree_en_jeu", "besoin_cree_en_jeu"),
    ("créer des cartes dans le deck × les piocher", "cree_dans_deck", "besoin_cree_dans_deck"),
    ("détruire ses cartes × ressusciter ou compter les morts", "detruit_allies", "besoin_cartes_detruites"),
    ("défausser × ressusciter ou compter les défausses", "defausse_soi", "besoin_cartes_defaussees"),
    ("détruire ou défausser chez l'adversaire × en profiter", "detruit_adverses defausse_adverse", "besoin_adverse_detruit"),
    ("renforcer pour de bon × aimer les alliés renforcés", "renforce_durable", "besoin_allies_renforces"),
    ("renforcer pour de bon × aimer être renforcé", "renforce_durable", "besoin_etre_renforce"),
    ("voler de la puissance × en avoir besoin", "vole_puissance", "besoin_vol"),
    ("jouer des sorts × les aimer", "fait_des_sorts", "besoin_sorts"),
    ("énergie en plus × vouloir de l'énergie en trop", "garde_de_l_energie reduit_ses_couts", "besoin_energie_en_trop"),
    ("petites cartes × tout dépenser", "coût 0-1 coût 2", "besoin_tout_depenser"),
    ("remplir ses lieux × vouloir un côté plein", "cree_en_jeu coût 0-1 coût 2", "besoin_cote_plein"),
    ("remplir ses lieux × vouloir être seul (conflit)", "cree_en_jeu", "besoin_etre_seul"),
    ("fins de tour × en avoir besoin", "fin_de_tour", "besoin_fins_de_tour"),
    ("activations × en avoir besoin", "quand_activee", "besoin_activations"),
    ("cartes à 4 × qui les veut", "coût 4", "besoin_cartes_a_4"),
    ("cartes à 6 × qui les veut", "coût 6+", "besoin_cartes_a_6"),
    ("cartes chères × les vouloir en main", "coût 5|coût 6+", "besoin_carte_chere_en_main|besoin_carte_chere_en_main"),
    ("cartes à 3 et 4 × les vouloir en main", "coût 3|coût 4", "besoin_carte_3_ou_4_en_main|besoin_carte_3_ou_4_en_main"),
    ("petites puissances × qui les veut", "puissance_1_ou_moins", "besoin_petites_puissances"),
    ("grosses puissances × qui les veut", "puissance_10_ou_plus", "besoin_grosses_puissances"),
    ("puissance négative × s'en servir", "puissance_negative", "besoin_puissance_negative"),
    ("rochers × les aimer", "pose_des_rochers", "besoin_rochers"),
    ("déplacer l'adversaire × en profiter", "deplace_adverses", "besoin_deplacer_adverse"),
    ("cartes mobiles × en profiter", "se_deplace deplace_allies", "besoin_deplacables"),
    ("cartes fortes tôt × devoir mener", "forte_tot", "besoin_mener"),
    ("charger l'adversaire × en profiter", "charge_adversaire", "besoin_adversaire_charge"),
    ("remplir sa main × vouloir une grande main", "ajoute_main pioche", "besoin_grande_main"),
    ("vider sa main × vouloir une petite main", "defausse_soi pose_depuis_main", "besoin_petite_main"),
    ("belles Révélations × les répéter ou les copier", "belle_revelation", "besoin_belle_revelation"),
    ("beaux Continu × les copier ou les renforcer", "beau_continu", "besoin_beau_continu"),
    ("malus Continu × les enlever", "malus_a_enlever", "enleve_mon_texte protege_du_malus"),
    ("tricher sur le coût × grosses cartes", "coût 6+", "triche_sur_le_cout"),
    ("Zombie Horde × Zombie Horde", "horde", "horde"),
    ("jouer une seule carte par tour × grosses cartes", "coût 5|coût 6+", "besoin_jouer_une_carte|besoin_jouer_une_carte"),
    ("bloquer un effet × s'en servir soi-même (conflit)", "bloque_mes_effets", "detruit_allies repete_effets cree_en_jeu"),
    ("défausse choisie × revenir de la défausse", "defausse_ciblee defausse_beaucoup", "aime_etre_defausse"),
    ("grosses destructions × aimer être détruit", "detruit_plusieurs", "aime_etre_detruit revient_souvent"),
    ("reprendre en main × jouer beaucoup", "reprend_en_main", "aime_jouer_beaucoup"),
    ("gêner la main adverse × gêner encore", "vise_la_main_adverse augmente_couts_adverses", "vise_la_main_adverse augmente_couts_adverses"),
]
GROUPS = {"a": [], "b": ["coût", "puissance"], "c": ["coût", "étiquette"], "d": ["coût", "étiquette", "puissance"],
          "e": ["coût", "étiquette", "puissance", "synergie"],
          "f": ["coût", "étiquette", "puissance", "synergie", "synergie (racine)"],
          "g": ["coût", "étiquette", "puissance", "synergie", "synergie (racine)", "manque"]}
LABEL = {"a": "taux constant", "b": "coûts + puissance", "c": "étiquettes + coûts", "d": "c + puissance", "e": "d + synergies", "f": "e + racine des synergies", "g": "f + récompenses sans moteur"}


def parts(s):
    """« cree_en_jeu coût 0-1 coût 2 » : étiquettes et coûts d'un côté de synergie."""
    w, out = s.split(), []
    while w:
        out.append(f"coût {w.pop(1)}" if w[0] == "coût" else w[0]); w.pop(0)
    return out


def features(deck):
    """{(groupe, nom): valeur}. L'ordre des cartes n'y change rien."""
    cs, tg = [CARDS[k] for k in deck], [DE_DECK[k] for k in deck]
    slot = [max(1, min(6, c["cost"])) - 1 for c in cs]
    n = {t: sum(t in v for v in tg) for t in TAGS}
    n.update({k: slot.count(i) for i, k in enumerate(CURVE)})
    x = {("coût", k): n[k] for k in CURVE}
    x[("coût", "courbe déséquilibrée")] = sum(n[k] ** 2 for k in CURVE)
    for name, lo, hi in (("petites cartes (0-2)", 0, 1), ("moyennes (3-4)", 2, 3), ("grosses (5+)", 4, 5)):
        x[("puissance", "puissance des " + name)] = sum(c["power"] for c, s in zip(cs, slot) if lo <= s <= hi)
    x[("puissance", "puissance par énergie")] = round(sum(c["power"] / (c["cost"] + 1) for c in sorted(cs, key=lambda c: c["key"])), 6)
    x.update({("étiquette", t): n[t] for t in COMMON})
    count = lambda s: sum(n[k] for k in parts(s))
    both = {name: sum(count(u) * count(v) for u, v in zip(a.split("|"), b.split("|"))) for name, a, b in PAIRS}
    x.update({("synergie", name): v for name, v in both.items()})
    x.update({("synergie (racine)", name): round(v ** 0.5, 6) for name, v in both.items()})
    # cartes qui attendent une synergie que le deck ne fournit pas (Ikari sans carte qui affaiblit) : 1 sans aucun soutien, 1/2 avec un, 1/3 avec deux
    x.update({("manque", name): round(sum(count(v) / (1 + count(u)) for u, v in zip(a.split("|"), b.split("|"))), 6) for name, a, b in PAIRS})
    return x


# ================= apprentissage : régression ridge sur le logit du taux moyen =================
logit = lambda p: np.log(p / (1 - p))
sigm = lambda z: 1 / (1 + np.exp(-z))


def rates(n_decks, known_only=False, half=None):
    """Taux de victoire (nul = 0,5) et nombre de parties de chaque deck contre le champ, ou contre les decks connus seuls."""
    W, N = np.zeros(n_decks), np.zeros(n_decks)
    for i, f in enumerate(sorted(DATA.glob("parties_????.npy"))):
        g = np.load(f).astype(int)
        if half is not None:
            g = g[half::2]
        for me, foe, r in ((g[:, 0], g[:, 1], g[:, 2] / 2), (g[:, 1], g[:, 0], 1 - g[:, 2] / 2)):
            ok = foe < K if known_only else np.ones(len(g), bool)
            W += np.bincount(me[ok], r[ok], n_decks); N += np.bincount(me[ok], minlength=n_decks)
    z = socle()[1]
    w0, n0 = (np.r_[z[k], np.zeros(n_decks - len(z[k]))] for k in (("Wk", "Nk") if known_only else ("W", "N")))
    if N.sum():
        W, N = aligned(W, N, w0, n0)
    return (W + w0) / np.maximum(N + n0, 1), N + n0


def aligned(W, N, W0, N0):
    """Ramène des résultats obtenus contre une autre table à ceux qu'on aurait eus contre la table de (W0, N0). Les decks connus ont joué
    aux deux : leur écart moyen donne la différence de niveau entre les tables."""
    lo = lambda w, n: logit((w[:K] + 1) / (n[:K] + 2))
    k = (N[:K] >= 5) & (N0[:K] >= 5)
    if k.sum() < 10:
        return W, N
    g = 1 / (1 / N[:K][k] + 1 / N0[:K][k])
    shift = (g * (lo(W0, N0) - lo(W, N))[k]).sum() / g.sum()
    return N * sigm(logit((W + 0.5) / (N + 1)) + shift), N


def ridge(X, y, w, lam):
    """Colonnes centrées et réduites ; renvoie (constante, poids) sur les valeurs d'origine."""
    w = w / w.mean()
    mu = (w[:, None] * X).mean(0); sd = X.std(0); sd[sd == 0] = np.inf
    Z, my = (X - mu) / sd, (w * y).mean()
    b = np.linalg.solve(Z.T @ (w[:, None] * Z) + lam * np.eye(X.shape[1]), Z.T @ (w * (y - my))) / sd
    return my - mu @ b, b


LAMS = (1, 3, 10, 30, 100, 300, 1000, 3000, 10000)


def folds(family, k, seed=0):
    u = np.unique(family)
    return dict(zip(np.random.default_rng(seed).permutation(u), np.arange(len(u)) % k))


def fit(X, y, w, family, seed=1):
    """Choisit la régularisation par validation croisée interne (par famille), puis apprend sur tout."""
    if not X.shape[1]:
        return (w * y).sum() / w.sum(), np.zeros(0), 0
    d = folds(family, 5, seed)
    f = np.array([d[x] for x in family])
    err = []
    for lam in LAMS:
        e = 0
        for j in range(5):
            a, b = ridge(X[f != j], y[f != j], w[f != j], lam)
            e += (w[f == j] * (y[f == j] - a - X[f == j] @ b) ** 2).sum()
        err.append(e)
    lam = LAMS[int(np.argmin(err))]
    return (*ridge(X, y, w, lam), lam)


def table():
    """Tout ce qu'il faut pour apprendre : caractéristiques, taux mesurés, poids, familles."""
    P = pool()
    F = [features(d) for d in P["decks"]]
    names = list(F[0])
    X = np.array([[f[k] for k in names] for f in F], float)
    n = len(X)
    p, N = rates(n)
    q, M = rates(n, known_only=True)
    lo = lambda p, N: (logit((p * N + 1) / (N + 2)), 1 / (0.2 ** 2 + 1 / (N * p * (1 - p) + 1)))
    (y, w), (yk, wk) = lo(p, N), lo(q, M)
    return dict(P=P, names=names, X=X, p=p, N=N, y=y, w=w * (N > 0), pk=q, Nk=M, yk=yk, wk=wk * (M > 0), kind=np.array(P["kind"]), family=np.array(P["family"]))


def columns(names, model):
    return np.array([g in GROUPS[model] for g, _ in names])


def learn(model):
    T = table()
    c = columns(T["names"], model)
    X = T["X"][:, c]
    out = dict(modele=LABEL[model], noms=[list(k) for k, u in zip(T["names"], c) if u], parties=int(T["N"].sum() / 2), decks=len(X))
    for key, y, w in (("champ", T["y"], T["w"]), ("connus", T["yk"], T["wk"])):
        a, b, lam = fit(X, y, w, T["family"])
        out[key] = dict(constante=round(float(a), 5), poids=[round(float(v), 5) for v in b], ridge=lam)
    out["base"] = [round(float(v), 4) for v in X[:K].mean(0)]           # deck connu moyen : le zéro des contributions
    z = np.sort(sigm(out["champ"]["constante"] + X @ np.array(out["champ"]["poids"])))
    out["centiles"] = [round(float(v), 4) for v in np.quantile(z, np.linspace(0, 1, 101))]
    MODEL.write_text(json.dumps(out, ensure_ascii=False, indent=0))
    print(f"{MODEL.name} : {out['modele']}, {len(out['noms'])} poids, {out['parties']} parties")


# ================= évaluation =================
def measures(p, q, N, group, boot=1000, seed=0):
    """Corrélation, erreurs en points, calibration, plafonds dus au nombre fini de parties. Marges : tirage des familles."""
    noise = p * (1 - p) / N
    r = lambda i: np.corrcoef(p[i], q[i])[0, 1] if q[i].std() > 1e-9 else 0.0
    u, inv = np.unique(group, return_inverse=True)
    where = [np.flatnonzero(inv == k) for k in range(len(u))]
    rng, B = np.random.default_rng(seed), []
    for _ in range(boot):
        i = np.concatenate([where[k] for k in rng.integers(0, len(u), len(u))])
        B.append((r(i), 100 * np.abs(p[i] - q[i]).mean()))
    lo, hi = np.percentile(B, [2.5, 97.5], axis=0)
    a = np.arange(len(p))
    slope = np.polyfit(q, p, 1)[0] if q.std() > 1e-9 else float("nan")
    bins = [(round(100 * q[k].mean(), 1), round(100 * p[k].mean(), 1)) for k in np.array_split(np.argsort(q), 5)]
    return dict(n=len(p), r=r(a), r_marge=(lo[0], hi[0]), erreur=100 * np.abs(p - q).mean(), erreur_marge=(lo[1], hi[1]),
                plafond_r=float(np.sqrt(max(0, 1 - noise.mean() / p.var()))), erreur_bruit=100 * float(np.sqrt(2 / np.pi) * np.sqrt(noise).mean()),
                ecart_type=100 * p.std(), biais=100 * float((q - p).mean()), pente=slope, calibration=bins)


def show(name, m):
    print(f"{name:34s} n={m['n']:4d}  r={m['r']:.3f} [{m['r_marge'][0]:.3f} ; {m['r_marge'][1]:.3f}] (plafond {m['plafond_r']:.3f})  "
          f"erreur={m['erreur']:.2f} [{m['erreur_marge'][0]:.2f} ; {m['erreur_marge'][1]:.2f}] pts (bruit {m['erreur_bruit']:.2f})  "
          f"biais={m['biais']:+.1f}  pente={m['pente']:.2f}", flush=True)


def predict(Z, T, train, test):
    a, b, _ = fit(Z[train], T["y"][train], T["w"][train], T["family"][train])
    return sigm(a + Z[test] @ b)


def smooth(Z, T, train, test, g=0.3, lam=0.3):
    """Repère seulement : régression à noyau sur les caractéristiques, un poids par deck d'apprentissage. Illisible, mais
    montre ce qu'on pourrait encore tirer des mêmes informations."""
    mu, sd, y = Z[train].mean(0), Z[train].std(0) + 1e-9, T["y"][train]
    A, B = (Z[train] - mu) / sd, (Z[test] - mu) / sd
    k = lambda a, b: np.exp(-g * ((a ** 2).sum(1)[:, None] + (b ** 2).sum(1) - 2 * a @ b.T) / Z.shape[1])
    return sigm(y.mean() + k(B, A) @ np.linalg.solve(k(A, A) + lam * np.eye(len(A)), y - y.mean()))


def study(extra=True):
    """Tous les modèles sur : decks jamais vus, 20 cartes mises de côté, 10 autres tirages de 20 cartes."""
    T, out = table(), {}
    P, p, N, fam, kind = T["P"], T["p"], T["N"], T["family"], T["kind"]
    has = np.array([[k in d for k in POOL] for d in P["decks"]], float)
    M = {f"{g} : {LABEL[g]}": T["X"][:, columns(T["names"], g)] for g in GROUPS}
    if extra:                                       # repère seulement, jamais livré : un paramètre par carte
        M["repère cartes : e + effet par carte"] = np.c_[M[f"e : {LABEL['e']}"], has]
        M["repère noyau : e, un poids par deck"] = M[f"e : {LABEL['e']}"]
    old = kind != "neuf"
    d = folds(fam, 5, 7)
    f = np.array([d[x] for x in fam])
    alone = fam >= K                               # decks sans parenté avec un deck connu
    h1, h2 = rates(len(p), half=0)[0], rates(len(p), half=1)[0]
    hr = np.corrcoef(h1[old], h2[old])[0, 1]
    print(f"{T['N'].sum() / 2:.0f} parties, {np.median(N[K:]):.0f} par deck varié. Moitié contre moitié : r={hr:.3f}, donc fiabilité {2 * hr / (1 + hr):.3f}")
    res = {}
    for name, Z in M.items():
        predict_ = smooth if "noyau" in name else predict
        q = np.zeros(len(p))
        for j in range(5):
            q[old & (f == j)] = predict_(Z, T, old & (f != j), old & (f == j))
        q[~old] = predict_(Z, T, old, ~old)
        rng, card = np.random.default_rng(5), []
        for _ in range(10):
            hide = np.zeros(len(POOL), bool)
            hide[rng.choice(len(POOL), 20, replace=False)] = True
            k = has[:, hide].sum(1)
            te = (k >= 3) & alone
            card.append((np.flatnonzero(te), predict_(Z, T, k == 0, te)))
        ci, cq = np.concatenate([c[0] for c in card]), np.concatenate([c[1] for c in card])
        res[name] = dict(q=q, ci=ci, cq=cq)
        print(f"\n{name} ({Z.shape[1]} paramètres + 1 constante)")
        sets = {"decks jamais vus": (old, q), "20 cartes jamais vues": (~old, q), "  dont decks sans parenté": (~old & alone, q)}
        out[name] = dict(parametres=Z.shape[1])
        for s, (i, z) in sets.items():
            out[name][s] = m = measures(p[i], z[i], N[i], fam[i]); show(s, m)
        out[name]["10 autres tirages de 20 cartes"] = m = measures(p[ci], cq, N[ci], fam[ci]); show("10 autres tirages de 20 cartes", m)
        for k in ("connu", "modifié", "cohérent", "hasard"):
            i = kind == k
            out[name][k] = m = measures(p[i], q[i], N[i], fam[i], 300); show("    " + k, m)
    # écarts appariés entre modèles, en points d'erreur moyenne
    print("\nErreur moyenne, différence appariée avec le modèle précédent (négatif = mieux)")
    L = list(M)
    for A, B in list(zip(L[:6], L[1:6])) + [(L[2], L[4]), (L[4], L[6]), (L[4], L[7])]:
        for s, i in (("decks jamais vus", old), ("20 cartes jamais vues", ~old), ("10 tirages", None)):
            x = (np.abs(res[B]["q"] - p) - np.abs(res[A]["q"] - p))[i] if i is not None else np.abs(res[B]["cq"] - p[ci]) - np.abs(res[A]["cq"] - p[ci])
            g = fam[i] if i is not None else fam[ci]
            u, inv = np.unique(g, return_inverse=True)
            sx, nx, r2 = np.bincount(inv, x), np.bincount(inv), np.random.default_rng(1)
            b = [100 * sx[t].sum() / nx[t].sum() for t in (r2.integers(0, len(u), len(u)) for _ in range(1000))]
            print(f"  {B.split(" :")[0]:>13s} - {A.split(" :")[0]:13s}  {s:24s} {100 * x.mean():+.2f} [{np.percentile(b, 2.5):+.2f} ; {np.percentile(b, 97.5):+.2f}]")
    (DATA / "evaluation.json").write_text(json.dumps(out, ensure_ascii=False, default=float))
    return T, res


# ================= deuxième étape : parties avec réflexion =================
# Les parties rapides (IA sans réflexion) donnent un premier score. Il se trompe là où la réflexion change tout, et surtout sur les
# decks qu'il préfère. On le corrige donc sur des parties IA contre IA avec réflexion, en lui faisant jouer ses decks favoris.
LIGHT = dict(plans=6, worlds=6)                 # réflexion allégée. Les mises se rejouent ensuite (bets.py), chances recalées


def drawn(seed, i, n, m=0):
    """Les decks que `Brain.cubes` tire pour la partie i (même générateur que src/util.rs) : deux parmi n, puis un parmi m."""
    M = 2 ** 64 - 1
    s, out = (seed ^ (i * 0xD1342543DE82EF95 & M)) & M, []
    for k in (n, n, m)[:3 if m else 2]:
        s = (s + 0x9E3779B97F4A7C15) & M
        z = (s ^ s >> 30) * 0xBF58476D1CE4E5B9 & M
        z = (z ^ z >> 27) * 0x94D049BB133111EB & M
        out.append(((z ^ z >> 31) >> 32) * k >> 32)
    return out


def think(B, decks, foes, known, n, seed):
    """n parties avec réflexion des deux côtés. foes None : tous contre tous ; sinon `decks` contre `foes`.
    Renvoie une ligne par partie : deck, adversaire, résultat du premier (0, 1 ou 2), puis les chances que chacun s'est données, tour par tour."""
    g = B.tracks(decks, known, n, changed=0, seed=seed, foes=foes, **LIGHT)
    P, R = bets.grid(g)
    out = np.zeros((n, 3 + 2 * bets.T), np.float32)
    for i in range(n):
        d, me = drawn(seed, i, len(decks), len(foes or ())), i % 2
        out[i] = np.r_[d[me], d[2] if foes else d[1 - me], 2 * R[i, me], P[i][:, [me, 1 - me]].ravel()]
    return out


def money(r, cal=None):
    """Cubes gagnés par le premier deck de chaque ligne de `think`, mises rejouées, et le recalage des chances utilisé."""
    P, R = r[:, 3:].reshape(len(r), bets.T, 2), np.column_stack([r[:, 2] / 2, 1 - r[:, 2] / 2])
    cal = cal or bets.Calib(P, R)
    return bets.cubes(cal(P), R), cal


def stakes(me, c, X, fam):
    """Ce qu'un deck gagne quand il gagne et perd quand il perd, en cubes, d'après ses caractéristiques (`me` : le deck, `c` : ses cubes).
    Renvoie les deux modèles et leurs prédictions pour des decks jamais appris."""
    out, pred = [], []
    for k, x in ((c > 0, c), (c < 0, -c)):
        n = np.bincount(me[k], minlength=len(X))
        m = np.bincount(me[k], x[k], len(X)) / np.maximum(n, 1)
        ok = n >= 5
        w = 1 / (0.35 ** 2 + x[k].var() / np.maximum(n, 1))
        d, q = folds(fam[ok], 5, 7), np.full(len(X), np.nan)
        f = np.array([d.get(v, -1) for v in fam])
        for j in range(5):
            tr, te = ok & (f != j), ok & (f == j)
            a, b, _ = fit(X[tr], m[tr], w[tr], fam[tr])
            q[te] = a + X[te] @ b
        h = fit(X[ok], m[ok], w[ok], fam[ok])
        out.append(h); pred.append(np.where(np.isnan(q), h[0] + X @ h[1], q))      # trop peu de parties pour l'apprendre : prédit par le modèle entier
    return out, pred


def field(P):
    """La table de référence : les decks connus quatre fois, et presque autant de decks à thème."""
    return [*list(range(K)) * 4, *map(int, np.flatnonzero(np.array(P["kind"]) == "thème")[:VARIED])]


def favorites(s, n, seed, common=8, themed=()):
    """Les decks que le score préfère, en partant de decks connus, de decks à thème et de decks au hasard, sur 2 à 8 échanges : de vrais candidats, pas
    seulement les 10 premiers. Deux d'entre eux ont au plus `common` cartes en commun."""
    f, rng, M = Fast(s, "cubes"), np.random.default_rng(seed), len(POOL)
    at = {k: i for i, k in enumerate(POOL)}
    out = []
    while len(out) < n:
        u = rng.random()
        d = np.array([at[k] for k in (DECKS[KNOWN[rng.integers(K)]] if u < 0.45 else themed[rng.integers(len(themed))])]) if u < 0.45 or (u < 0.8 and len(themed)) else rng.choice(M, 12, False)
        for _ in range(rng.integers(2, 9)):
            new = np.setdiff1d(np.arange(M), d)
            C = np.repeat(d[None], 12 * len(new), 0)
            C[np.arange(len(C)), np.repeat(np.arange(12), len(new))] = np.tile(new, 12)
            z = f(C)
            d = C[int(rng.choice(np.argsort(-z)[:4]))]                  # un des 4 meilleurs échanges, pour varier
        if all(len(np.intersect1d(d, e)) <= common for e in out):
            out.append(d)
    return [sorted((POOL[i] for i in d), key=lambda k: (CARDS[k]["cost"], k)) for d in out]


def tally(rows, n, only_known=False, both=False):
    """Taux et nombre de parties de chaque deck."""
    W, N = np.zeros(n), np.zeros(n)
    for a, b, r in ((rows[:, 0], rows[:, 1], rows[:, 2] / 2), (rows[:, 1], rows[:, 0], 1 - rows[:, 2] / 2))[:1 + both]:
        ok = b < K if only_known else np.ones(len(a), bool)
        W += np.bincount(a[ok], r[ok], n); N += np.bincount(a[ok], minlength=n)
    return W, N


def relatives(decks, family):
    """Famille de chaque deck favori : celle d'un deck connu qui partage 5 cartes ou plus, sinon une nouvelle."""
    out = []
    for i, d in enumerate(decks):
        k = max(range(K), key=lambda j: len(set(d) & set(DECKS[KNOWN[j]])))
        out.append(family[k] if len(set(d) & set(DECKS[KNOWN[k]])) >= 5 else 10 ** 6 + i)
    return out


def logits(W, N):
    p = W / np.maximum(N, 1)
    return logit((W + 1) / (N + 2)), 1 / (0.2 ** 2 + 1 / (N * p * (1 - p) + 1))


def correct(base, X, W, N, Wk, Nk, fam):
    """Corrige le premier score (constante, poids) avec les taux mesurés avec réflexion : d'abord son échelle, puis ses poids, très
    freinés. Renvoie (constante, poids) contre le champ et contre les decks connus, et les prédictions hors famille."""
    a0, b0 = base
    z, ok = a0 + X @ b0, N >= 10
    def line(x, y, w):
        mx, my = (w * x).sum() / w.sum(), (w * y).sum() / w.sum()
        s = (w * (x - mx) * (y - my)).sum() / ((w * (x - mx) ** 2).sum() + 1e-9)
        return my - s * mx, s
    def one(tr):
        y, w = logits(W[tr], N[tr])
        a, s = line(z[tr], y, w)
        c, b, lam = fit(X[tr], y - a - s * z[tr], w, fam[tr])
        return a + c + s * a0, s * b0 + b, lam
    d = folds(fam[ok], 5, 7)
    f, out = np.array([d.get(x, -1) for x in fam]), np.full(len(X), np.nan)
    for j in range(5):
        a, b, _ = one(ok & (f != j))
        out[ok & (f == j)] = sigm(a + X[ok & (f == j)] @ b)
    a, b, lam = one(ok)
    k = Nk >= 10
    if k.sum() < 20:
        return (a, b, lam), (a, b, lam), out
    y, w = logits(Wk[k], Nk[k])
    c, s = line(a + X[k] @ b, y, w)
    return (a, b, lam), (c + s * a, s * b, lam), out


def write(names, champ, connus, gain, loss, n_games, n_think, X, model):
    out = dict(modele=LABEL[model], noms=[list(k) for k in names], parties=int(n_games), parties_reflexion=int(n_think), decks=len(X))
    for key, (a, b, lam) in (("champ", champ), ("connus", connus), ("gain", gain), ("perte", loss)):
        out[key] = dict(constante=round(float(a), 5), poids=[round(float(v), 5) for v in b], ridge=int(lam))
    out["base"] = [round(float(v), 4) for v in X[:K].mean(0)]
    z = np.sort(sigm(out["champ"]["constante"] + X @ np.array(out["champ"]["poids"])))
    out["centiles"] = [round(float(v), 4) for v in np.quantile(z, np.linspace(0, 1, 101))]
    line = lambda k: out[k]["constante"] + X @ np.array(out[k]["poids"])
    p = sigm(line("champ"))
    out["centiles_cubes"] = [round(float(v), 4) for v in np.quantile(worth(p, line("gain"), line("perte")), np.linspace(0, 1, 101))]
    MODEL.write_text(json.dumps(out, ensure_ascii=False, indent=0))


def worth(p, gain, loss):
    """Cubes attendus par partie : chances de gagner, cubes par victoire, cubes par défaite."""
    return p * np.clip(gain, 1, 8) - (1 - p) * np.clip(loss, 1, 8)


def reflect(first=10800, each=3600, rounds=3, n_fav=60, chunk=600):
    """Deuxième étape, reprenable : `first` parties entre decks connus et variés, puis `rounds` tours où le score propose ses decks
    favoris, les voit jouer (`each` parties) et se corrige."""
    from snapsim import Brain
    from snapsim.model import export, load
    T, P = table(), pool()
    n0, fam0 = len(P["decks"]), T["family"]
    # le premier score : la variante qui se trompe le moins sur des decks jamais vus
    d = folds(fam0, 5, 7)
    f, best = np.array([d[x] for x in fam0]), None
    for m in ("f", "g"):
        Z, q = T["X"][:, columns(T["names"], m)], np.zeros(n0)
        for j in range(5):
            q[f == j] = predict(Z, T, (f != j) & (T["N"] > 0), f == j)
        e = 100 * np.abs(q - T["p"])[T["N"] > 0].mean()
        print(f"premier score, {LABEL[m]} : erreur {e:.2f} points sans réflexion", flush=True)
        if best is None or e < best[0]:
            best = (e, m)
    model = best[1]
    c = columns(T["names"], model)
    names, X0 = [k for k, u in zip(T["names"], c) if u], T["X"][:, c]
    a, b, _ = fit(X0, T["y"], T["w"], fam0)
    base, games0 = (a, b), int(T["N"].sum() / 2)
    B, F, known = Brain(list(export(load(HERE / BEST)[0], None))), field(P), list(DECKS.values())
    seats = [P["decks"][i] for i in F]

    def play_all(tag, decks, foes, n, seed):
        rows = []
        for k in range(max(1, n // chunk)):
            g = DATA / f"{tag}_{k:03d}.npy"
            if not g.exists():
                np.save(str(g) + ".tmp.npy", think(B, decks, foes, known, min(n, chunk), seed + k)); os.replace(str(g) + ".tmp.npy", g)
                print(g.name, flush=True)
            rows.append(np.load(g))
        return np.concatenate(rows)

    F, whole = np.array(F), lambda r: r[:, :3].astype(int)
    r = play_all("pense", seats, None, first, 40000)
    z = socle()[1]
    past = z["parties"].astype(int)                                 # les parties de l'évaluateur précédent, contre une autre table
    r0 = np.column_stack([past, z["chances"].astype(np.float32)])
    cal = money(np.r_[r, r0[z["seats"] > 0]])[1]                    # recalage appris une fois pour toutes sur ces parties
    c0, c1 = money(r, cal)[0], money(r0, cal)[0]
    (DATA / "calib.json").write_text(json.dumps(cal.at))
    r = whole(r)
    rows = np.column_stack([F[r[:, 0]], F[r[:, 1]], r[:, 2]])
    fav, fav_rows, log = [], [], []
    both = z["seats"] > 0
    seat, cube = [rows[:, 0], rows[:, 1], past[:, 0], past[both, 1]], [c0, -c0, c1, -c1[both]]      # un deck et ses cubes, pour chaque siège

    def refit():
        decks = P["decks"] + fav
        n = len(decks)
        X = np.r_[X0, np.array([[features(d)[k] for k in names] for d in fav], float).reshape(-1, len(names))]
        fam = np.r_[fam0, relatives(fav, fam0)].astype(int)
        W, N = tally(rows, n, both=True); Wk, Nk = tally(rows, n, True, True)
        for only in (False, True):                                  # les anciennes parties, ramenées à la table d'aujourd'hui
            w, m = tally(past[both], n, only, True)
            u, v = tally(past[~both], n, only)
            w, m = w + u, m + v
            if only:
                Wk += w; Nk += m
            else:
                w, m = aligned(w, m, W, N); W += w; N += m
        for x in fav_rows:
            w, m = tally(x, n); W += w; N += m
            w, m = tally(x, n, True); Wk += w; Nk += m
        champ, connus, q = correct(base, X, W, N, Wk, Nk, fam)
        me, c = np.concatenate(seat), np.concatenate(cube)
        (gain, loss), (g, l) = stakes(me, c, X, fam)
        write(names, champ, connus, gain, loss, games0, len(rows) + sum(map(len, fav_rows)), X, model)
        m = np.bincount(me, minlength=n)
        return W, N, q, np.bincount(me, c, n) / np.maximum(m, 1), worth(q, g, l), c.std() / np.maximum(m, 1) ** 0.5

    W, N, q, C, qc, sd = refit()
    for t in range(rounds):
        g = DATA / f"favoris_{t}.json"
        if not g.exists():
            s = Score()
            new = favorites(s, n_fav, 200 + t, themed=[d for d, k in zip(P["decks"], P["kind"]) if k == "thème"])
            g.write_text(json.dumps([[d, s(d), s.cubes(d)] for d in new]))
        new = json.loads(g.read_text())
        at = n0 + len(fav)
        r = play_all(f"favoris{t}", [d for d, *_ in new], seats, each, 50000 + 1000 * t)
        fav += [d for d, *_ in new]
        c, r = money(r, cal)[0], whole(r)
        x = np.column_stack([at + r[:, 0], F[r[:, 1]], r[:, 2]])
        fav_rows.append(x); seat.append(x[:, 0]); cube.append(c)
        w, m = tally(x, n0 + len(fav))
        p, z = w[at:] / np.maximum(m[at:], 1), np.array([v for _, v, _ in new])
        log.append((100 * z.mean(), 100 * p.mean(), 100 * np.abs(p - z).mean()))
        print(f"tour {t + 1} : ses {len(new)} favoris notés {log[-1][0]:.1f} % en moyenne, {log[-1][1]:.1f} % en jouant (écart moyen {log[-1][2]:.1f} points) ; {np.mean([v for *_, v in new]):+.2f} cube annoncé, {c.mean():+.2f} en jouant", flush=True)
        W, N, q, C, qc, sd = refit()
    # bilan sur des decks que le score n'avait pas appris (validation par famille)
    p, kind = W / np.maximum(N, 1), np.r_[np.array(P["kind"]), ["favori"] * len(fav)]
    p0 = np.r_[T["p"], np.full(len(fav), np.nan)]
    print(f"\n{len(rows) + sum(map(len, fav_rows))} parties avec réflexion. Score de decks jamais appris, comparé à leur taux avec réflexion :")
    for name, k in (("decks connus", kind == "connu"), ("decks variés", (kind != "connu") & (kind != "favori") & (kind != "thème") & (kind != "ancien favori")), ("decks à thème", kind == "thème"), ("ses favoris", kind == "favori")):
        k = k & (N >= 20)
        if not k.any():
            continue
        noise = 100 * np.sqrt(2 / np.pi) * np.sqrt((p * (1 - p) / np.maximum(N, 1))[k]).mean()
        print(f"  {name:13s} n={k.sum():3d}  erreur {100 * np.abs(p - q)[k].mean():.1f} points (dont hasard des parties : {noise:.1f})  biais {100 * (q - p)[k].mean():+.1f}  r={np.corrcoef(p[k], q[k])[0, 1]:.2f}"
              f"  | cubes : erreur {np.abs(C - qc)[k].mean():.2f} (dont hasard : {np.sqrt(2 / np.pi) * sd[k].mean():.2f})  biais {(qc - C)[k].mean():+.2f}  r={np.corrcoef(C[k], qc[k])[0, 1]:.2f}", flush=True)
    k = (kind == "connu") & (N >= 20)
    print(f"  repère : taux sans réflexion des decks connus  r={np.corrcoef(p[k], p0[k])[0, 1]:.2f}")
    return {name: [round(100 * float(p[i]), 1), round(196 * float((p[i] * (1 - p[i]) / N[i]) ** 0.5), 1), round(float(C[i]), 2), round(1.96 * float(sd[i]), 2)] for i, name in enumerate(KNOWN)}


# ================= utilisation =================
class Score:
    """s = Score() ; s(deck) = taux de victoire moyen attendu contre le champ ; s(deck, 'connus') contre les decks connus."""
    def __init__(self, path=MODEL):
        self.m = json.loads(Path(path).read_text())
        self.names = [tuple(k) for k in self.m["noms"]]

    def x(self, deck):
        deck = list(deck)
        bad = [k for k in deck if k not in CARDS or CARDS[k]["token"]]
        if bad or len(deck) != 12 or len(set(deck)) != 12:
            raise ValueError("il faut 12 cartes différentes" + (f" ; inconnues : {' '.join(bad)}" if bad else ""))
        f = features(deck)
        return np.array([f[k] for k in self.names], float)

    def __call__(self, deck, field="champ"):
        h = self.m[field]
        return float(sigm(h["constante"] + self.x(deck) @ np.array(h["poids"])))

    def parts(self, deck):
        """(chances de gagner, cubes par victoire, cubes par défaite) contre le champ."""
        x = self.x(deck)
        v = lambda k: float(self.m[k]["constante"] + x @ np.array(self.m[k]["poids"]))
        return float(sigm(v("champ"))), min(8.0, max(1.0, v("gain"))), min(8.0, max(1.0, v("perte")))

    def cubes(self, deck):
        """Cubes attendus par partie."""
        return float(worth(*self.parts(deck)))

    def why(self, deck, field="champ"):
        """Points de victoire gagnés ou perdus par rapport au deck connu moyen : [(points, groupe, nom, valeur, moyenne)]."""
        h, x, base = self.m[field], self.x(deck), np.array(self.m["base"])
        w = np.array(h["poids"])
        z0, z1 = h["constante"] + base @ w, h["constante"] + x @ w
        slope = (sigm(z1) - sigm(z0)) / (z1 - z0) if abs(z1 - z0) > 1e-9 else sigm(z1) * (1 - sigm(z1))
        out = {}
        for a, v, b, (g, name) in zip(w, x, base, self.names):      # une synergie : son produit et sa racine sont réunis
            g = g.replace(" (racine)", "")
            old = out.get((g, name), (0, v, b))
            out[g, name] = (old[0] + 100 * slope * a * (v - b), *old[1:])
        return sorted(((float(d), *k, float(v), float(b)) for k, (d, v, b) in out.items()), reverse=True)


def swaps(s, deck, top=5):
    """Les meilleurs échanges d'une carte selon le score : [(cubes attendus, carte retirée, carte ajoutée)]."""
    out = [(s.cubes([new if c == old else c for c in deck]), old, new) for old in deck for new in POOL if new not in deck]
    return sorted(out, reverse=True)[:top]


class Fast:
    """Le même score que Score, calculé d'un coup pour des milliers de decks : logit du taux de victoire, ou cubes par partie.
    Chaque carte a une ligne de nombres qui s'additionnent (courbe, poids simples, les deux côtés de chaque synergie) ; le reste se calcule sur la somme."""
    def __init__(self, s, field="champ"):
        self.fields = ("champ", "gain", "perte") if field == "cubes" else (field,)
        cs = [CARDS[k] for k in POOL]
        slot = np.array([max(1, min(6, c["cost"])) - 1 for c in cs])
        cols = [*CURVE, *TAGS]
        at = {k: i for i, k in enumerate(cols)}
        n = np.array([[i == sl for i in range(6)] + [t in DE_DECK[k] for t in TAGS] for k, sl in zip(POOL, slot)], float)
        pw = np.array([c["power"] for c in cs], float)
        p = np.stack([pw * (slot <= 1), pw * ((slot == 2) | (slot == 3)), pw * (slot >= 4), pw / np.array([c["cost"] + 1 for c in cs])], 1)
        names = ("puissance des petites cartes (0-2)", "puissance des moyennes (3-4)", "puissance des grosses (5+)", "puissance par énergie")
        W = [dict(zip(s.names, s.m[k]["poids"])) for k in self.fields]
        self.c = np.array([s.m[k]["constante"] for k in self.fields])
        lin = np.array([[w.get(("étiquette", k), 0) + sum(v for (g, a), v in w.items() if g != "étiquette" and a == k and k in CURVE) for k in cols] for w in W])
        flat = n @ lin.T + p @ np.array([[w.get(("puissance", k), 0) for k in names] for w in W]).T
        self.slot, self.p, self.flat = slot, p, flat
        self.sq = np.array([w.get(("coût", "courbe déséquilibrée"), 0) for w in W])
        side = lambda t: n[:, [at[k] for k in parts(t)]].sum(1)
        U, V, self.first = [], [], []
        for _, a, b in PAIRS:
            self.first.append(len(U))
            for u, v in zip(a.split("|"), b.split("|")):
                U.append(side(u)); V.append(side(v))
        self.ab, self.root, self.miss = (np.array([[w.get((g, k), 0) for k, *_ in PAIRS] for w in W], np.float32).T for g in ("synergie", "synergie (racine)", "manque"))
        self.f, self.t = len(self.fields), len(U)
        self.rows = np.column_stack([n[:, :6], flat, *U, *V]).astype(np.float32)

    def total(self, S):
        """S : (n, …) sommes des lignes des 12 cartes ; renvoie les logits, ou les cubes."""
        a = 6 + self.f
        U, V = S[:, a:a + self.t], S[:, a + self.t:]
        v, m = np.add.reduceat(U * V, self.first, 1), np.add.reduceat(V / (1 + U), self.first, 1)
        z = self.c + S[:, 6:a] + (S[:, :6] ** 2).sum(1)[:, None] * self.sq + v @ self.ab + np.sqrt(v) @ self.root + m @ self.miss
        return worth(sigm(z[:, 0]), z[:, 1], z[:, 2]) if self.f == 3 else z[:, 0]

    def __call__(self, idx):
        """idx : (n, 12) numéros dans POOL."""
        return self.total(self.rows[idx].sum(1))

    def swaps(self, d, new):
        """Tous les échanges d'une carte de d contre une carte de new, comme un tableau (12, len(new))."""
        S = self.rows[d].sum(0) - self.rows[d][:, None] + self.rows[new]
        return self.total(S.reshape(-1, S.shape[-1])).reshape(12, len(new))


def top_decks(s, n=10, common=6, seed=1, chance=300, more=()):
    """Les n meilleurs decks selon le score seul, sans aucune partie, avec toutes les cartes codées. Deux decks de la liste ont au plus
    `common` cartes en commun. Départs : les decks connus et `chance` decks au hasard ; on échange une carte tant que le score monte."""
    f, rng, M = Fast(s, "cubes"), np.random.default_rng(seed), len(POOL)
    at = {k: i for i, k in enumerate(POOL)}
    starts = [np.array([at[k] for k in d]) for d in [*DECKS.values(), *more]] + [rng.choice(M, 12, False) for _ in range(chance)]
    out, taken = [], np.zeros((0, M))
    for _ in range(n):
        best = (-9.0, None)
        for d in starts:
            d = d.copy()
            if len(taken) and (taken[:, d].sum(1) > common).any():
                continue
            z = f(d[None])[0]
            while True:
                new = np.setdiff1d(np.arange(M), d)
                q = f.swaps(d, new)
                if len(taken):                                      # cartes en commun avec les decks déjà choisis, après l'échange
                    q[((taken[:, d].sum(1)[:, None, None] - taken[:, d][:, :, None] + taken[:, None, new]) > common).any(0)] = -99
                i, j = np.unravel_index(q.argmax(), q.shape)
                if q[i, j] <= z + 1e-6:
                    break
                d[i], z = new[j], q[i, j]
            if z > best[0]:
                best = (float(z), d)
        out.append((best[0], sorted((POOL[i] for i in best[1]), key=lambda k: (CARDS[k]["cost"], k))))
        taken = np.vstack([taken, np.isin(np.arange(M), best[1])])
    return out


def ai_games(decks, n=200, seed=5):
    """Taux de victoire (et marge) de chaque deck, IA contre IA, avec réflexion des deux côtés et le deck adverse à deviner.
    En face : un deck connu au hasard, avec 3 cartes changées. Aucune mise."""
    from snapsim import Brain
    from snapsim.model import export, load
    B, field = Brain(list(export(load(HERE / BEST)[0], None))), list(DECKS.values())
    for d in decks:
        known = [x for x in field if set(x) != set(d)]              # l'autre IA ne doit pas l'avoir dans sa liste
        r = (np.sign(B.cubes(B, (9.0, -9.0), B, B, (9.0, -9.0), [list(d)], known, n, plans=16, worlds=16, changed=3, seed=seed, foes=known)) + 1) / 2
        yield float(r.mean()), float(1.96 * r.std() / n ** 0.5)


def top_games(n=10, each=600, chance=40):
    """Le classement des meilleurs decks d'après le score seul, puis leur vrai taux : IA contre IA avec réflexion, contre le champ
    et contre sa moitié de decks connus."""
    from snapsim import Brain
    from snapsim.model import export, load
    s, P = Score(), pool()
    B, F = Brain(list(export(load(HERE / BEST)[0], None))), np.array(field(P))
    seats, real, cal = [P["decks"][i] for i in F], [], bets.Calib.__new__(bets.Calib)
    cal.at = json.loads((DATA / "calib.json").read_text())
    pm = lambda v: 1.96 * v.std() / max(1, len(v)) ** 0.5
    for i, (q, d) in enumerate(top_decks(s, n, chance=chance, more=[d for d, k in zip(P["decks"], P["kind"]) if k == "thème"][:chance])):
        r = think(B, [d], seats, list(DECKS.values()), each, 90000 + i)
        c, x, known = money(r, cal)[0], r[:, 2] / 2, F[r[:, 1].astype(int)] < K
        real.append((q, c.mean()))
        print(f"{i + 1:2d}. {q:+.2f} cube annoncé, {c.mean():+.2f} ±{pm(c):.2f} en jouant ({c[known].mean():+.2f} ±{pm(c[known]):.2f} contre les decks connus)  "
              f"victoires : {s(d):.1%} annoncées, {x.mean():.1%} ±{100 * pm(x):.1f} en jouant ({x[known].mean():.1%} ±{100 * pm(x[known]):.1f})  "
              f"{c[c > 0].mean():.1f} cubes par victoire, {-c[c < 0].mean():.1f} par défaite  {' '.join(d)}", flush=True)
    q, x = np.array(real).T
    print(f"moyenne : {q.mean():+.2f} cube annoncé, {x.mean():+.2f} en jouant")


def read_deck(words):
    if len(words) == 1 and words[0] in DECKS:
        return DECKS[words[0]]
    return " ".join(words).replace(",", " ").split()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("quoi", choices=["score", "classement", "ameliorer", "parties", "apprendre", "evaluer", "corriger", "top", "tester"])
    ap.add_argument("deck", nargs="*")
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--modele", default="f", choices=list(GROUPS), help="caractéristiques utilisées par `apprendre`")
    ap.add_argument("--essai", action="store_true", help="très peu de parties, pour vérifier que tout marche")
    a = ap.parse_args()
    if a.quoi == "parties":
        return games(a.minutes)
    if a.quoi == "corriger":
        real = reflect(360, 120, 2, 12, 60) if a.essai else reflect()
        (DATA / "mesures.json").write_text(json.dumps(dict(sorted(real.items(), key=lambda x: -x[1][0])), indent=0))
        return
    if a.quoi == "tester":
        return top_games(2, 40, 0) if a.essai else top_games()
    if a.quoi == "apprendre":
        return learn(a.modele)
    if a.quoi == "evaluer":
        study()
        return
    s = Score()
    if a.quoi == "top":
        for q, d in top_decks(s):
            print(f"{q:+.2f} cube  {' '.join(d)}")
        return
    if a.quoi == "classement":
        for k in sorted(DECKS, key=lambda k: -s.cubes(DECKS[k])):
            p, g, l = s.parts(DECKS[k])
            print(f"{k:12s} {s.cubes(DECKS[k]):+.2f} cube par partie  victoires {p:6.1%} (contre les connus seuls {s(DECKS[k], 'connus'):6.1%})  {g:.1f} cubes par victoire, {l:.1f} par défaite")
        return
    try:
        deck = read_deck(a.deck)
        p = s(deck)
    except ValueError as e:
        sys.exit(str(e))
    print("Cubes attendus par partie : {:+.2f} ({:.1f} par victoire, {:.1f} par défaite)".format(s.cubes(deck), *s.parts(deck)[1:]))
    print(f"Taux de victoire moyen attendu : {p:.1%} contre le champ de référence, {s(deck, 'connus'):.1%} contre les {K} decks connus du calcul")
    if a.quoi == "ameliorer":
        for q, old, new in swaps(s, deck):
            print(f"  {q:+.2f} cube  {CARDS[old]['name']} -> {CARDS[new]['name']}")
        return
    print(f"Meilleur que {np.searchsorted(s.m['centiles'], p, side='right') - 1:.0f} % des {s.m['decks']} decks de l'étude")
    print("Prudence : l'erreur moyenne sur un deck nouveau est dans results/deck_score_evaluation.txt.")
    W = s.why(deck)
    for title, part in (("Ce qui le tire vers le haut", W[:6]), ("Ce qui le tire vers le bas", W[::-1][:6])):
        print(f"{title} (en points, par rapport au deck connu moyen) :")
        for v, g, k, x, b in part:
            if abs(v) >= 0.1:
                print(f"  {v:+5.1f}  {g} : {k} ({x:g}, moyenne {b:g})")


if __name__ == "__main__":
    main()
