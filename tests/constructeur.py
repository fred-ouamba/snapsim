"""Le constructeur de deck : même note que Python, contraintes tenues, recherche au moins aussi bonne, puis un vrai parcours sur la page.
À lancer après web/build.sh :  python3 tests/constructeur.py [dossier de captures]"""
import asyncio, functools, http.server, json, shutil, sys, tempfile, threading, time
from pathlib import Path
import numpy as np
from playwright.async_api import async_playwright
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "web"), str(R)]
import deck_score as D
from constructeur import tables
from snapsim import CARDS, DECKS, POOL

http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
AT, M = {k: i for i, k in enumerate(POOL)}, len(POOL)
known = [[AT[k] for k in d] for d in DECKS.values()]
rng = np.random.default_rng(4)


def fake(kind):
    """L'évaluateur livré, un faux en cubes (gain et perte tirés au sort) et un faux en taux de victoire seul."""
    s = D.Score()
    if kind == "livré":
        return s
    s.m = {k: v for k, v in s.m.items() if k not in ("gain", "perte")}
    if kind == "cubes":
        w, r = np.abs(np.array(s.m["champ"]["poids"])), np.random.default_rng(1)
        for k, c in (("gain", 3.2), ("perte", 2.6)):
            s.m[k] = dict(constante=c, poids=[float(v) for v in r.normal(0, 1, len(w)) * (w + .002)], ridge=1)
    return s


def climb(f, want, ban, starts, seed=0):
    """La recherche de `top_decks` (meilleur échange parmi tous, jusqu'à l'arrêt), avec des contraintes : le repère Python."""
    r, best = np.random.default_rng(seed), -9.0
    ok = np.setdiff1d(np.arange(M), [*ban, *want])
    for i in range(starts):
        base = [k for k in known[r.integers(len(known))] if k in ok] if i % 2 else []
        d = np.array([*want, *base][:12]); d = np.r_[d, r.choice(np.setdiff1d(ok, d), 12 - len(d), False)].astype(int)
        z = f(d[None])[0]
        while True:
            new, pos = np.setdiff1d(ok, d), np.arange(len(want), 12)
            if not len(new):
                break
            C = np.repeat(d[None], len(pos) * len(new), 0)
            C[np.arange(len(C)), np.repeat(pos, len(new))] = np.tile(new, len(pos))
            q = f(C); j = int(q.argmax())
            if q[j] <= z + 1e-9:
                break
            d, z = C[j], q[j]
        best = max(best, float(z))
    return best


async def maths(pg):
    for kind in ("livré", "taux", "cubes"):
        s = fake(kind); T = tables(s); T["inconnues"] = []; cubes = "gain" in s.m
        f = D.Fast(s, "cubes") if cubes else D.Fast(s)
        await pg.evaluate("([T,known])=>{window.V=deckSolver(T);window.KNOWN=known}", [T, known])
        decks = known + [rng.choice(M, 12, False).tolist() for _ in range(400)]
        js = await pg.evaluate("ds=>ds.map(d=>V.note(d))", decks)
        for d, n in zip(decks, js):
            keys = [POOL[i] for i in d]
            assert abs(n["p"] - s(keys)) < 1e-5, (kind, keys)
            if cubes:
                assert np.allclose([n["p"], n["gain"], n["perte"]], s.parts(keys), atol=1e-4) and abs(n["cubes"] - s.cubes(keys)) < 1e-4
        solve = lambda want, ban, n=5: pg.evaluate("o=>{const t=performance.now(),r=V.solve({...o,known:KNOWN});return {...r,ms:performance.now()-t}}", dict(want=want, ban=ban, n=n))
        slow, tj, tp = 0, 0, 0
        for i, (w, b) in enumerate([(0, 0), (1, 0), (2, 100), (4, 300), (6, 0), (8, 450), (10, 200), (11, 0), (11, 400), (0, 500), (3, 504)]):
            a = rng.permutation(M).tolist(); want, ban = a[:w], a[w:w + b]
            o = await solve(want, ban)
            got = [d["d"] for d in o["decks"]]
            assert got and o["left"] == M - b
            for d in got:
                assert len(set(d)) == 12 and set(want) <= set(d) and not set(ban) & set(d)
            assert len({tuple(sorted(d)) for d in got}) == len(got)
            common = w + -(-(12 - w) // 2) if w < 11 else 11
            assert all(len(set(x) & set(y)) <= common for j, x in enumerate(got) for y in got[:j])
            z = float(f(np.array(got[:1]))[0]); t = time.time()
            ref = climb(f, want, ban, 4); tp += time.time() - t; tj += o["ms"] / 1000
            assert z >= ref - 1e-6, (kind, w, b, z, ref)
            slow = max(slow, o["ms"])
        # cas limites : juste 12 cartes, moins de 12, une carte des deux côtés
        a = rng.permutation(M).tolist()
        o = await solve(a[:2], a[12:]); assert [sorted(d["d"]) for d in o["decks"]] == [sorted(a[:12])]
        o = await solve(a[:2], a[9:]); assert o["left"] == 9 and not o["decks"]
        o = await solve(a[:3], a[2:40]); assert all(a[2] in d["d"] for d in o["decks"])
        # les styles : assez de cartes du thème, contraintes tenues, et chaque style une seule fois quand on ne choisit rien
        for g in [x[0] for x in T["styles"]]:
            a = rng.permutation(M).tolist()
            o = await pg.evaluate("o=>{const r=V.solve({...o,known:KNOWN});return {...r,short:r.decks.map(d=>V.short(o.style,d.d))}}", dict(want=a[:2], ban=a[2:60], n=2, style=g))
            assert (o["decks"] and not any(o["short"]) and all(set(a[:2]) <= set(d["d"]) and not set(a[2:60]) & set(d["d"]) for d in o["decks"])) or o.get("lack") == g, (kind, g)
        o = await pg.evaluate("()=>{const r=V.solve({known:KNOWN,mix:true});return {...r,short:r.decks.map(d=>V.short(d.style,d.d))}}")
        got = [d["style"] for d in o["decks"]]
        assert len(got) == len(set(got)) >= 14 and not any(o["short"]) and all(len(set(x["d"]) & set(y["d"])) <= 3 for i, x in enumerate(o["decks"]) for y in o["decks"][:i]), got
        print(f"{kind} : notes identiques sur {len(decks)} decks, contraintes tenues, recherche au moins aussi bonne que Python "
              f"(5 decks par demande en {tj:.1f} s ici, {tp:.1f} s pour 1 deck en Python) ; la plus lente : {slow:.0f} ms")
    s = D.Score()                                      # les raisons affichées viennent de Score.why
    for k in list(DECKS)[:40]:
        want = {(g, n): v for v, g, n, *_ in s.why(DECKS[k])}
        got = {(x["g"], x["n"]): x["pts"] for x in await pg.evaluate("d=>CONS.why(d)", DECKS[k])}
        assert want.keys() == got.keys() and all(abs(want[q] - got[q]) < 1e-2 for q in want), k


async def tour(b, url, name, cubes=False, slow=1, **screen):
    ctx = await b.new_context(reduced_motion="reduce", **screen)
    pg, err = await ctx.new_page(), []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and err.append(m.text))
    if slow > 1:
        await (await ctx.new_cdp_session(pg)).send("Emulation.setCPUThrottlingRate", dict(rate=slow))
    await pg.goto(url + "#constructeur")
    ready = "window.CONS?.state().found?.done&&!document.querySelector('#cdeck.old')"

    async def settle():
        await pg.wait_for_timeout(200); await pg.wait_for_function(ready, timeout=60000); await pg.wait_for_timeout(80)
        st = await pg.evaluate("CONS.state()")
        for d in st["found"]["decks"]:
            assert set(st["want"]) <= set(d["cards"]) and not set(st["ban"]) & set(d["cards"]) and len(set(d["cards"])) == 12
        return st
    async def shot(n):
        if SHOTS:
            await pg.screenshot(path=str(SHOTS / f"{name}-{n}.png"), full_page=True)
    text = lambda sel: pg.inner_text(sel)
    row = lambda k, w: pg.click(f"#clist [data-{w}={k}]")
    t = time.time(); st = await settle(); t = time.time() - t
    assert len(st["found"]["decks"]) >= 14 and ("cube" in await text("#cscore")) == (cubes or "gain" in D.Score().m), await text("#cscore")
    await shot("depart")
    # choisir un style, qui reste après un rechargement, puis revenir à tous
    await pg.select_option("#cstyle", "Déplacement"); st = await settle(); assert st["style"] == "Déplacement" == st["found"]["decks"][0]["style"]
    await pg.reload(); st = await settle(); assert st["style"] == "Déplacement"; await shot("style")
    await pg.select_option("#cstyle", ""); await settle()
    # chercher, vouloir, exclure, changer d'avis : le dernier geste gagne
    await pg.fill("#cq", "hulk"); await row("hulk", "w"); await row("shehulk", "x"); await pg.fill("#cq", "carnage"); await row("carnage", "w")
    st = await settle(); assert st["want"] == ["hulk", "carnage"] and st["ban"] == ["shehulk"]
    await row("carnage", "x"); st = await settle(); assert st["want"] == ["hulk"] and st["ban"] == ["carnage", "shehulk"]
    await shot("recherche")
    # sur une proposition : garder une carte, en exclure une autre
    await pg.fill("#cq", ""); first = pg.locator("#cdeck .kc:not(.mine)").first
    out = await first.locator("[data-x]").get_attribute("data-x"); await first.locator("[data-x]").click(); st = await settle(); assert out in st["ban"]
    await shot("exclue")
    keep = pg.locator("#cdeck .kc:not(.mine) [data-w]").first; k = await keep.get_attribute("data-w"); await keep.click(); st = await settle(); assert k in st["want"]
    # tout un coût d'un coup, annuler, et tout revient après un rechargement
    n = len(st["ban"]); await pg.click("[data-price='6']"); await pg.click("#clist [data-bulk='0']"); st = await settle(); assert len(st["ban"]) > n + 30
    await pg.click("[data-undo]"); st = await settle(); assert len(st["ban"]) == n
    await pg.click("#clist [data-bulk='0']"); old = await settle(); await pg.reload(); st = await settle(); assert (st["want"], st["ban"]) == (old["want"], old["ban"])
    # 11 cartes au maximum, puis presque tout exclu
    await pg.click("[data-wipe]"); await pg.click("[data-price='3']")
    for b_ in (await pg.locator("#clist [data-w]").all())[:12]:
        await b_.click()
    assert "maximum" in await text("#toast"); st = await settle(); assert len(st["want"]) == 11 and st["found"]["decks"]
    assert await pg.evaluate("Math.min(...[...document.querySelectorAll('.crow')].map(e=>e.offsetHeight))") >= 50     # une longue liste ne s'écrase pas
    await shot("onze")
    await pg.click("[data-wipe]")
    for c in range(7):
        await pg.click(f"[data-price='{c}']")
        await pg.click("#clist [data-bulk='0']")
    st = await settle(); assert len(st["ban"]) == M and "Il ne reste que 0" in await text("#csay") and not await pg.is_visible("#cgo") and not await pg.is_visible("#cwhy")
    await shot("vide")
    await pg.click("[data-wipe]"); await settle(); await pg.click("#ccosts [aria-pressed=true]")
    # une autre proposition, vers le créateur, puis en jeu
    await pg.click("[data-at='2']"); st = await pg.evaluate("CONS.state()"); deck = st["found"]["decks"][2]["cards"]
    await pg.click("#cedit2"); assert await text("#count") == "12 / 12"
    assert set(deck) == set(await pg.evaluate("[...document.querySelectorAll('#pick [data-c]')].map(b=>DATA.CARDS[b.dataset.c][4])"))
    await pg.wait_for_function("document.querySelector('#end').textContent=='Fin du tour'&&!document.querySelector('#end').disabled", timeout=120000)
    await pg.click("[data-mode=cons]"); await pg.click("[data-at='2']"); await pg.click("#cplay")
    if await pg.is_visible("#cplay"):
        await pg.click("#cplay")
    await pg.wait_for_function("d=>DUEL.game()?.deck.slice().sort().join()===d.slice().sort().join()", arg=deck, timeout=60000)
    assert await pg.is_visible("#board") and not await pg.is_visible("#cons")
    for m, sel in (("tut", "#tut"), ("cons", "#cons"), ("", "#board")):
        await pg.click(f"[data-mode='{m}']"); assert [await pg.is_visible(x) for x in ("#tut", "#cons", "#board")] == [x == sel for x in ("#tut", "#cons", "#board")]
    await pg.click("[data-mode=cons]"); wide = await pg.evaluate("document.documentElement.scrollWidth-innerWidth"); assert wide <= 0, f"la page déborde de {wide} px"
    print(f"{name} : premier résultat complet en {t:.1f} s | erreurs :", err)
    await ctx.close()
    return err


def serve(folder):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/index.html"


def in_cubes(folder):
    """La même page, avec un faux évaluateur en cubes."""
    shutil.copytree(R / "web/dist", folder, dirs_exist_ok=True)
    T = tables(fake("cubes")); T["erreurs"] = dict(connus=[9.0, .5], varies=[9.0, .5], favoris=[8.0, .4])
    with open(Path(folder) / "data.js", "a", encoding="utf-8") as f:
        f.write(f"window.DATA.SCORE={json.dumps(T)};")
    return serve(folder)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"), args=["--no-sandbox"])
        url = serve(R / "web/dist")
        pg = await b.new_page(); await pg.goto(url); await maths(pg); await pg.close()
        phone = dict(viewport=dict(width=390, height=844), has_touch=True, is_mobile=True)
        err = await tour(b, url, "téléphone", slow=4, **phone)
        err += await tour(b, url, "ordinateur", viewport=dict(width=1280, height=900))
        with tempfile.TemporaryDirectory() as d:
            err += await tour(b, in_cubes(d), "cubes", cubes=True, **phone)
        await b.close()
    sys.exit(bool(err))


asyncio.run(main())
