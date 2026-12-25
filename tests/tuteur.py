"""Se sert du tuteur sur la vraie page, au doigt puis à la souris : saisir, demander conseil, suivre la partie jusqu'au bout.
À lancer après web/build.sh :  python3 tests/tuteur.py [dossier de captures]"""
import asyncio, functools, http.server, shutil, sys, threading
from pathlib import Path
from playwright.async_api import async_playwright

H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(Path(__file__).parents[1] / "web/dist"))
H.func.log_message = lambda *a: None
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None


async def tour(b, url, name, **screen):
    ctx = await b.new_context(reduced_motion="reduce", **screen)
    pg, err = await ctx.new_page(), []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and err.append(m.text))
    await pg.goto(url + "#tuteur")

    async def do(what):
        await pg.click(f"[data-do='{what}']"); await pg.wait_for_timeout(120)
    async def add(*names):                                       # dans la fenêtre de choix : chercher, puis toucher la première carte
        for n in names:
            await pg.fill("#pfind", n); await pg.click("#plist [data-c]"); await pg.wait_for_timeout(120)
    async def close():
        if await pg.query_selector("#tdlg[open]"):
            await do("close")
    async def shot(n):
        if SHOTS:
            await pg.screenshot(path=str(SHOTS / f"{name}-{n}.png"), full_page=True)
    count = lambda sel: pg.locator(sel).count()
    text = lambda sel: pg.inner_text(sel)
    toast = lambda: text("#toast")

    # saisir une partie au tour 3
    await do("deck"); await pg.fill("#kfind", "zoo"); await pg.click("[data-pick=zoo]"); await pg.wait_for_selector(".tb")
    await do("turn:1"); await do("turn:1")
    for l, k in enumerate(("xandar", "kamar", "wakanda")):
        await do(f"loc:{l}"); await pg.fill("#lfind", k); await pg.click("#llist button"); await pg.wait_for_timeout(120)
    await do("more:0:h"); await add("medusa", "blue marvel", "shang", "ka-zar"); await close()
    await do("more:0:0"); await add("ant-man", "squirrel girl"); await close()
    await do("more:1:1"); await add("wong"); await close()
    assert await count(".th .c") == 4 and await count(".tb .c") == 3, await text("#tut")
    # puissance corrigée : 5 affichés, gardés après un ajout ailleurs
    await pg.click(".tb [aria-label^=Wong]"); await pg.fill("#v_p", "5"); await pg.press("#v_p", "Enter"); await pg.wait_for_timeout(150); await close()
    assert await count(".tb [aria-label^='Wong, coût 4, puissance 5']") == 1
    # la puissance se change sur la carte : Entrée, puis Tab pour enchaîner, et un clic ailleurs garde le chiffre
    power = lambda n: pg.get_attribute(f".tb [aria-label^='{n}, coût']", "aria-label")
    await pg.click("[aria-label^='Changer la puissance de Wong']"); await pg.keyboard.type("7"); await pg.keyboard.press("Tab"); await pg.wait_for_timeout(150)
    await pg.keyboard.type("9"); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(150)
    await pg.click("[aria-label^='Changer la puissance de Squirrel Girl']"); await pg.keyboard.type("-2"); await do("snapped:1:1")
    assert [(await power(n)).split("puissance ")[1] for n in ("Wong", "Ant-Man", "Squirrel Girl")] == ["7", "9", "-2"]
    assert "vaut 4 cubes" in await text("#tut")
    for _ in range(4):
        await do("undo")
    # copie, saisies impossibles, annuler
    await do("more:1:1"); await add("wong"); assert "copie" in await toast()
    await add("wasp", "hulk"); assert not await count("#tdlg[open]")                       # le lieu est plein : la fenêtre se ferme
    await pg.click(".th [aria-label^=Medusa]"); await do("to:1"); await pg.click(".tb [aria-label^=Ant-Man]"); await do("to:g")
    assert "Détruites\n1" in (await text("#tut")) or "Détruites1" in (await text("#tut")).replace(" ", "")
    for _ in range(5):
        await do("undo")
    assert await count(".th .c") == 4 and await count(".tb .c") == 3
    # la situation revient après un rechargement
    await pg.reload(); await pg.wait_for_selector(".tb"); assert await count(".tb .c") == 3
    await shot("saisie")
    # suivre la partie jusqu'à la fin
    for turn in range(3, 7):
        await do("think"); await pg.wait_for_selector(".plan", timeout=60000)
        await shot(f"conseil{turn}")
        await do("play"); await do("foe"); await add({3: "cosmo", 4: "gambit", 5: "iron man", 6: "hulk"}[turn])
        await pg.click("[data-do^='there:']:not([disabled])"); await pg.wait_for_timeout(100)
        await shot(f"tour{turn}")
        await do("solve"); await pg.wait_for_timeout(300)
        await shot(f"apres{turn}")
        if turn < 6:
            assert f"Ce qui s'est passé au tour {turn}" in await text("#tut"), await toast()
            if turn == 4 and await count("[data-do=again]"):
                await do("again"); await pg.wait_for_timeout(300)
            while await count("[data-do^='drew:']"):
                await pg.locator("[data-do^='drew:']").first.click(); await pg.wait_for_timeout(120)
            while await count("[data-do='name:0']"):
                await do("name:0"); await pg.locator("#plist [data-c]").first.click(); await pg.wait_for_timeout(150)
            if await count("[data-do=fine]"):
                await do("fine")
    end = await text("#tres")
    assert "Lieux à la fin" in end, end
    print(name, "->", end.split("\n")[0], "| erreurs :", err)
    # reprendre la partie contre l'IA, sans rien savoir de ses cartes
    await pg.click("[data-mode='']"); await pg.wait_for_function("document.querySelector('#end').textContent=='Fin du tour'&&!document.querySelector('#end').disabled", timeout=60000)
    hand = await count("#hand .c")
    await pg.click("#totut"); await pg.wait_for_selector(".tb"); assert await count(".th .c") == hand
    known = await pg.evaluate("(()=>{const t=Object.fromEntries(DATA.CARDS.map(c=>[c[4],c[5]]));return JSON.parse(localStorage.getItem('duel-tuteur')).D.cards.filter(c=>c.s===1&&c.z==='h'&&!t[c.d])})()")
    assert not known, known                                      # seulement les jetons qu'un lieu a donnés aux deux joueurs
    await do("think"); await pg.wait_for_selector(".bet", timeout=60000)
    await shot("reprise")
    # le jeu est toujours là
    await pg.click("[data-mode='']"); assert await pg.is_visible("#board") and not await pg.is_visible("#tut")
    wide = await pg.evaluate("document.documentElement.scrollWidth-innerWidth")
    assert wide <= 0, f"la page déborde de {wide} px"
    await ctx.close()
    return err


async def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"), args=["--no-sandbox"])
        url = f"http://127.0.0.1:{server.server_address[1]}/index.html"
        err = await tour(b, url, "téléphone", viewport=dict(width=390, height=844), has_touch=True, is_mobile=True)
        err += await tour(b, url, "ordinateur", viewport=dict(width=1280, height=900))
        await b.close()
    sys.exit(bool(err))


asyncio.run(main())
