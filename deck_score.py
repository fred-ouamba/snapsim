"""Score d'un deck : son taux de victoire moyen attendu contre un champ de référence, quand la meilleure IA joue des deux côtés.

    python deck_score.py score destroy                 # un deck de decks.py, ou 12 cartes séparées par des espaces
    python deck_score.py classement                    # les decks connus
    python deck_score.py ameliorer destroy             # les échanges d'une carte les plus prometteurs selon le score
    python deck_score.py top                           # les 10 meilleurs decks possibles selon le score, sans partie
    python deck_score.py parties --minutes 30          # fait jouer l'IA (reprenable), dans data/
    python deck_score.py apprendre                     # apprend le score et écrit pretrained/deck_score.json
    python deck_score.py evaluer                       # compare les modèles sur des decks et des cartes jamais vus

Le score ne connaît aucune carte : seulement ses étiquettes, son coût et sa puissance imprimés. Une carte ajoutée à
cards.json a donc un score tout de suite, sans réapprentissage.

Champ de référence : un adversaire sur deux est un des decks connus, l'autre un deck varié (modifié, cohérent ou au hasard).
"""
import argparse, json, os, sys, time
from pathlib import Path
import numpy as np
from snapsim import CARDS, DECKS, POOL, TAGS

HERE = Path(__file__).parent
DATA, MODEL = HERE / "data", HERE / "pretrained/deck_score.json"
KNOWN = list(DECKS)
K = len(KNOWN)
BEST = next(p for p in ("pretrained/v8.pt", "pretrained/v7.pt") if (HERE / p).exists())     # l'IA qui joue les parties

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


def make_decks(seed=2026, mutants=40, coherent=1300, chance=400, fresh=400, n_hidden=20):
    """Environ 3 600 decks variés + les decks connus. `hidden` : 20 cartes mises de côté, qui n'apparaissent que dans les decks « neuf »."""
    rng = np.random.default_rng(seed)
    cost = {k: CARDS[k]["cost"] for k in POOL}
    used = {c for d in DECKS.values() for c in d}
    hidden, count = [], {t: sum(t in CARDS[k]["tags"] for k in POOL) for t in TAGS}
    free = [k for k in POOL if k not in used]
    per_cost = {}
    for k in rng.permutation(free):                 # variées en coût, et sans faire disparaître une étiquette
        if len(hidden) < n_hidden and per_cost.get(cost[k], 0) < 5 and all(count[t] > 2 for t in CARDS[k]["tags"]):
            hidden.append(str(k)); per_cost[cost[k]] = per_cost.get(cost[k], 0) + 1
            for t in CARDS[k]["tags"]:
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
            w = np.array([0 if k in d else np.exp(pull * len(want & set(CARDS[k]["tags"])) - 1.5 * abs(cost[k] - c)) for k in seen])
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


def pool():
    f = DATA / "decks.json"
    if not f.exists():
        DATA.mkdir(exist_ok=True)
        f.write_text(json.dumps(make_decks(), ensure_ascii=False))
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
    m = len(P["decks"]) - K
    index = np.r_[np.arange(K, K + m), np.repeat(np.arange(K), m // K)]     # moitié connus, moitié variés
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
COMMON = [t for t in TAGS if sum(t in CARDS[k]["tags"] for k in POOL) >= 3]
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
]
GROUPS = {"a": [], "b": ["coût", "puissance"], "c": ["coût", "étiquette"], "d": ["coût", "étiquette", "puissance"],
          "e": ["coût", "étiquette", "puissance", "synergie"],
          "f": ["coût", "étiquette", "puissance", "synergie", "synergie (racine)"]}
LABEL = {"a": "taux constant", "b": "coûts + puissance", "c": "étiquettes + coûts", "d": "c + puissance", "e": "d + synergies", "f": "e + racine des synergies"}


def features(deck):
    """{(groupe, nom): valeur}. L'ordre des cartes n'y change rien."""
    cs = [CARDS[k] for k in deck]
    slot = [max(1, min(6, c["cost"])) - 1 for c in cs]
    n = {t: sum(t in c["tags"] for c in cs) for t in TAGS}
    n.update({k: slot.count(i) for i, k in enumerate(CURVE)})
    x = {("coût", k): n[k] for k in CURVE}
    x[("coût", "courbe déséquilibrée")] = sum(n[k] ** 2 for k in CURVE)
    for name, lo, hi in (("petites cartes (0-2)", 0, 1), ("moyennes (3-4)", 2, 3), ("grosses (5+)", 4, 5)):
        x[("puissance", "puissance des " + name)] = sum(c["power"] for c, s in zip(cs, slot) if lo <= s <= hi)
    x[("puissance", "puissance par énergie")] = round(sum(c["power"] / (c["cost"] + 1) for c in sorted(cs, key=lambda c: c["key"])), 6)
    x.update({("étiquette", t): n[t] for t in COMMON})
    count = lambda s: sum(n[k] for k in n if k in s) if "coût" in s else sum(n[k] for k in s.split())
    both = {name: sum(count(u) * count(v) for u, v in zip(a.split("|"), b.split("|"))) for name, a, b in PAIRS}
    x.update({("synergie", name): v for name, v in both.items()})
    x.update({("synergie (racine)", name): round(v ** 0.5, 6) for name, v in both.items()})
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
    return W / np.maximum(N, 1), N


def ridge(X, y, w, lam):
    """Colonnes centrées et réduites ; renvoie (constante, poids) sur les valeurs d'origine."""
    w = w / w.mean()
    mu = (w[:, None] * X).mean(0); sd = X.std(0); sd[sd == 0] = np.inf
    Z, my = (X - mu) / sd, (w * y).mean()
    b = np.linalg.solve(Z.T @ (w[:, None] * Z) + lam * np.eye(X.shape[1]), Z.T @ (w * (y - my))) / sd
    return my - mu @ b, b


LAMS = (1, 3, 10, 30, 100, 300, 1000)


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
    return dict(P=P, names=names, X=X, p=p, N=N, y=y, w=w, pk=q, Nk=M, yk=yk, wk=wk, kind=np.array(P["kind"]), family=np.array(P["family"]))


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


# ================= vérification avec réflexion =================
def drawn(seed, i, n):
    """Les deux decks que `Brain.cubes` tire pour la partie i (même générateur que src/util.rs)."""
    M = 2 ** 64 - 1
    s, out = (seed ^ (i * 0xD1342543DE82EF95 & M)) & M, []
    for _ in range(2):
        s = (s + 0x9E3779B97F4A7C15) & M
        z = (s ^ s >> 30) * 0xBF58476D1CE4E5B9 & M
        z = (z ^ z >> 27) * 0x94D049BB133111EB & M
        out.append(((z ^ z >> 31) >> 32) * n >> 32)
    return out


def think_games(minutes, model=BEST, extra=21):
    """60 decks (les decks connus + 35 variés) se rencontrent, IA avec réflexion des deux côtés, sans snap ni fuite."""
    from snapsim import Brain
    from snapsim.model import export, load
    net, P = load(HERE / model)[0], pool()
    ix = [*range(K), *map(int, np.random.default_rng(3).choice(np.arange(K, len(P["decks"])), extra, replace=False))]
    decks = [P["decks"][i] for i in ix]
    if not (DATA / "sans_reflexion.npy").exists():      # les mêmes 60 decks entre eux, sans réflexion
        np.save(DATA / "sans_reflexion.npy", np.concatenate([play(net, decks, 77 + s) for s in range(6)]))
    B, t, s = Brain(list(export(net, None))), time.time(), 0
    while time.time() - t < minutes * 60:
        f = DATA / f"reflexion_{s:03d}.npy"
        if not f.exists():
            r = B.cubes(B, (9.0, -9.0), B, B, (9.0, -9.0), decks, decks, 300, plans=16, worlds=16, changed=0, seed=9000 + s)
            g = np.array([[*drawn(9000 + s, i, len(decks)), 1 + np.sign(x if i % 2 == 0 else -x)] for i, x in enumerate(r)], np.int16)
            np.save(str(f) + ".tmp.npy", g); os.replace(str(f) + ".tmp.npy", f)
            print(f.name, round(time.time() - t), "s", flush=True)
        s += 1
    (DATA / "reflexion.json").write_text(json.dumps(ix))


def think_study(q=None):
    """Le taux avec réflexion suit-il le taux sans réflexion, et le score ? `q` : score de chaque deck, appris sans sa famille."""
    ix = json.loads((DATA / "reflexion.json").read_text())
    def mean(g):
        W, N = np.zeros(len(ix)), np.zeros(len(ix))
        for me, r in ((g[:, 0], g[:, 2] / 2), (g[:, 1], 1 - g[:, 2] / 2)):
            W += np.bincount(me, r, len(ix)); N += np.bincount(me, minlength=len(ix))
        return W / N, N
    g = np.concatenate([np.load(f) for f in sorted(DATA.glob("reflexion_???.npy"))]).astype(int)
    p, N = mean(g)
    p0, _ = mean(np.load(DATA / "sans_reflexion.npy").astype(int))
    print(f"\nAvec réflexion : {len(g)} parties entre {len(ix)} decks, {N.mean():.0f} par deck")
    r = np.random.default_rng(0)
    rows = [("taux sans réflexion", p0)] + ([("score (deck jamais vu)", q[ix])] if q is not None else [])
    for part, sel in ((f"{len(ix)} decks", slice(None)), (f"{K} connus", slice(0, K))):
        top = np.sqrt(max(0, 1 - (p * (1 - p) / N)[sel].mean() / p[sel].var()))
        for name, z in rows:
            a, b = p[sel], z[sel]
            B = [np.corrcoef(a[i], b[i])[0, 1] for i in (r.integers(0, len(a), len(a)) for _ in range(2000))]
            print(f"  {part:10s} {name:24s} r={np.corrcoef(a, b)[0, 1]:.3f} [{np.nanpercentile(B, 2.5):.3f} ; {np.nanpercentile(B, 97.5):.3f}]  (plafond {top:.3f})")
    for i in np.argsort(p0[:K] - p[:K])[[0, 1, 2, -3, -2, -1]]:
        print(f"  {KNOWN[i]:12s} sans réflexion {p0[i]:.1%}, avec {p[i]:.1%} ±{196 * np.sqrt(p[i] * (1 - p[i]) / N[i]):.0f}")
    return p, p0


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
    """Les meilleurs échanges d'une carte selon le score : [(taux attendu, carte retirée, carte ajoutée)]."""
    out = [(s([new if c == old else c for c in deck]), old, new) for old in deck for new in POOL if new not in deck]
    return sorted(out, reverse=True)[:top]


class Fast:
    """Le même score que Score, calculé d'un coup pour des milliers de decks."""
    def __init__(self, s, field="champ"):
        cs = [CARDS[k] for k in POOL]
        slot = np.array([max(1, min(6, c["cost"])) - 1 for c in cs])
        cols = [*CURVE, *TAGS]
        self.at = {k: i for i, k in enumerate(cols)}
        self.n = np.array([[i == sl for i in range(6)] + [t in c["tags"] for t in TAGS] for c, sl in zip(cs, slot)], float)
        pw = np.array([c["power"] for c in cs], float)
        self.p = np.stack([pw * (slot <= 1), pw * ((slot == 2) | (slot == 3)), pw * (slot >= 4), pw / np.array([c["cost"] + 1 for c in cs])], 1)
        w = dict(zip(s.names, s.m[field]["poids"]))
        self.c, self.lin = s.m[field]["constante"], np.zeros(len(cols))
        for (g, k), v in w.items():
            if g == "étiquette" or k in CURVE:
                self.lin[self.at[k]] += v
        self.sq = w.get(("coût", "courbe déséquilibrée"), 0)
        self.pw = np.array([w.get(("puissance", k), 0) for k in ("puissance des petites cartes (0-2)", "puissance des moyennes (3-4)", "puissance des grosses (5+)", "puissance par énergie")])
        def side(t):
            v = np.zeros(len(cols))
            v[[i for k, i in self.at.items() if (k in t if "coût" in t else k in t.split())]] = 1
            return v
        self.pairs = [([(side(u), side(v)) for u, v in zip(a.split("|"), b.split("|"))], w.get(("synergie", k), 0), w.get(("synergie (racine)", k), 0)) for k, a, b in PAIRS]

    def __call__(self, idx):
        """idx : (n, 12) numéros dans POOL ; renvoie les logits."""
        n, p = self.n[idx].sum(1), self.p[idx].sum(1)
        z = self.c + n @ self.lin + self.sq * (n[:, :6] ** 2).sum(1) + p @ self.pw
        for uv, a, b in self.pairs:
            v = sum((n @ u) * (n @ t) for u, t in uv)
            z += a * v + b * np.sqrt(v)
        return z


def top_decks(s, n=10, common=6, seed=1, chance=300):
    """Les n meilleurs decks selon le score seul, sans aucune partie, avec toutes les cartes codées. Deux decks de la liste ont au plus
    `common` cartes en commun. Départs : les decks connus et `chance` decks au hasard ; on échange une carte tant que le score monte."""
    f, rng, M = Fast(s), np.random.default_rng(seed), len(POOL)
    at = {k: i for i, k in enumerate(POOL)}
    starts = [np.array([at[k] for k in d]) for d in DECKS.values()] + [rng.choice(M, 12, False) for _ in range(chance)]
    out, taken = [], np.zeros((0, M))
    for _ in range(n):
        best = (-9.0, None)
        for d in starts:
            d, z = d.copy(), None
            if len(taken) and (taken[:, d].sum(1) > common).any():
                continue
            while True:
                new = np.setdiff1d(np.arange(M), d)
                C = np.repeat(d[None], 12 * len(new), 0)
                C[np.arange(len(C)), np.repeat(np.arange(12), len(new))] = np.tile(new, 12)
                if len(taken):
                    C = C[(taken[:, C].sum(2) <= common).all(0)]
                q = f(C); i = int(q.argmax())
                if z is not None and q[i] <= z + 1e-9:
                    break
                if z is None and q[i] <= f(d[None])[0]:
                    z = f(d[None])[0]
                    break
                d, z = C[i], q[i]
            if z > best[0]:
                best = (float(z), d)
        out.append((float(sigm(best[0])), sorted((POOL[i] for i in best[1]), key=lambda k: (CARDS[k]["cost"], k))))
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


def check_swaps(names=("deadpool", "surfer", "galacti"), shards=8):
    """Vraies parties : les 3 meilleurs échanges selon le score, et 3 échanges au hasard (même coût à 1 près), contre le champ."""
    from snapsim.model import load
    s, P, rng = Score(), pool(), np.random.default_rng(11)
    T, what = [], []
    for k in names:
        d = DECKS[k]
        T.append(d); what.append((k, "tel quel", s(d)))
        best = [("échange proposé", o, n) for _, o, n in swaps(s, d, 3)]
        for _ in range(3):
            o = str(rng.choice(d))
            best.append(("échange au hasard", o, str(rng.choice([c for c in POOL if c not in d and abs(CARDS[c]["cost"] - CARDS[o]["cost"]) <= 1]))))
        for kind, o, n in best:
            T.append([n if c == o else c for c in d]); what.append((k, f"{kind} : {CARDS[o]['name']} -> {CARDS[n]['name']}", s(T[-1])))
    m = len(P["decks"]) - K
    field = [*range(K, K + m), *np.repeat(np.arange(K), m // K)]
    copies = len(field) // len(T)
    decks, net = T * copies + [P["decks"][i] for i in field], load(HERE / BEST)[0]
    g = np.concatenate([play(net, decks, 5000 + i) for i in range(shards)]).astype(int)
    cut, W, N = len(T) * copies, np.zeros(len(T)), np.zeros(len(T))
    for me, foe, r in ((g[:, 0], g[:, 1], g[:, 2] / 2), (g[:, 1], g[:, 0], 1 - g[:, 2] / 2)):
        ok = (me < cut) & (foe >= cut)
        W += np.bincount(me[ok] % len(T), r[ok], len(T)); N += np.bincount(me[ok] % len(T), minlength=len(T))
    p = W / N
    for i, (k, w, z) in enumerate(what):
        b = i // 7 * 7
        print(f"{k:9s} score {z:.1%} ({100 * (z - what[b][2]):+.1f})  réel {p[i]:.1%} ({100 * (p[i] - p[b]):+.1f} ±{196 * np.sqrt(.25 / N[i] + .25 / N[b]):.1f})  {w}")


def read_deck(words):
    if len(words) == 1 and words[0] in DECKS:
        return DECKS[words[0]]
    return " ".join(words).replace(",", " ").split()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("quoi", choices=["score", "classement", "ameliorer", "parties", "apprendre", "evaluer", "reflexion", "echanges", "top"])
    ap.add_argument("deck", nargs="*")
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--modele", default="f", choices=list(GROUPS), help="caractéristiques utilisées par `apprendre`")
    a = ap.parse_args()
    if a.quoi == "parties":
        return games(a.minutes)
    if a.quoi == "reflexion":
        return think_games(a.minutes)
    if a.quoi == "echanges":
        return check_swaps()
    if a.quoi == "apprendre":
        return learn(a.modele)
    if a.quoi == "evaluer":
        T, res = study()
        if (DATA / "reflexion.json").exists():
            think_study(next(v["q"] for k, v in res.items() if k.startswith(a.modele + " ")))
        return
    s = Score()
    if a.quoi == "top":
        for q, d in top_decks(s):
            print(f"{q:6.1%}  {' '.join(d)}")
        return
    if a.quoi == "classement":
        for k in sorted(DECKS, key=lambda k: -s(DECKS[k])):
            print(f"{k:12s} {s(DECKS[k]):6.1%}   contre les {K} connus seuls {s(DECKS[k], 'connus'):6.1%}")
        return
    try:
        deck = read_deck(a.deck)
        p = s(deck)
    except ValueError as e:
        sys.exit(str(e))
    print(f"Taux de victoire moyen attendu : {p:.1%} contre le champ de référence, {s(deck, 'connus'):.1%} contre les {K} decks connus")
    if a.quoi == "ameliorer":
        for q, old, new in swaps(s, deck):
            print(f"  {q:6.1%}  {CARDS[old]['name']} -> {CARDS[new]['name']}")
        return
    print(f"Meilleur que {np.searchsorted(s.m['centiles'], p, side='right') - 1:.0f} % des {s.m['decks']} decks de l'étude")
    print("Prudence : ±7 points d'erreur moyenne sur un deck nouveau, et les vrais decks sont plutôt sous-estimés (13 points en moyenne).")
    W = s.why(deck)
    for title, part in (("Ce qui le tire vers le haut", W[:6]), ("Ce qui le tire vers le bas", W[::-1][:6])):
        print(f"{title} (en points, par rapport au deck connu moyen) :")
        for v, g, k, x, b in part:
            if abs(v) >= 0.1:
                print(f"  {v:+5.1f}  {g} : {k} ({x:g}, moyenne {b:g})")


if __name__ == "__main__":
    main()
