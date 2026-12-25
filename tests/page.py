"""Joue quelques parties sur la vraie page, dans Chrome, et affiche les erreurs. À lancer après web/build.sh.

    python3 tests/page.py                      # une partie bot contre bot, une IA contre bot, une « moi » contre l'IA
    python3 tests/page.py shanna supergiant    # ces deux decks, tour par tour ; le journal de la partie est affiché
"""
import asyncio, functools, http.server, shutil, sys, threading
from pathlib import Path
from playwright.async_api import async_playwright

H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(Path(__file__).parents[1] / "web/dist"))
H.func.log_message = lambda *a: None
READY = "document.querySelector('#end').textContent=='Fin du tour'&&!document.querySelector('#end').disabled"


async def main(decks):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"), args=["--no-sandbox"])
        pg, err = await b.new_page(reduced_motion="reduce",viewport=dict(width=1280, height=1000)), []
        pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html")
        await pg.wait_for_function(READY, timeout=120000)

        async def start(a, d1, z, d2):
            if not await pg.is_visible("#setup"):
                await pg.click("#menu")
            await pg.select_option("#who1", a); await pg.select_option("#who2", z)
            for box, d in (("#box1", d1), ("#box2", d2)):
                await pg.click(box); await pg.click(f"[data-deck={d}]"); await pg.click("#cok")
            await pg.click("#start"); await pg.wait_for_timeout(500)

        async def watch(*a):
            await start(*a)
            if await pg.is_visible("#fast"):
                await pg.click("#fast")
            await pg.wait_for_selector("#over:not([hidden])", timeout=180000)
            print(*a, "->", (await pg.inner_text("#over")).split("\n")[0])
        if decks:
            await watch("finisher", decks[0], "finisher", decks[1])
            print(await pg.inner_text("#log"))
        else:
            await watch("finisher", "zoo", "finisher", "shanna")
            await watch("ia", "doom4", "finisher", "zombies")
            await start("moi", "patriot", "ia", "destroy")
            await pg.wait_for_function(READY, timeout=60000)
            card = await pg.query_selector("#hand .c:not(.off)")        # rien à jouer au tour 1, parfois
            if card:
                await card.click(); await pg.click(".slot.can")
            await pg.click("#end")
            await pg.wait_for_function("document.querySelectorAll('#log h3').length>=1", timeout=60000)
            print("moi contre l'IA : premier tour joué")
        await pg.screenshot(path="/tmp/page.png")
        print("erreurs :", err)
        await b.close()
    sys.exit(bool(err))


asyncio.run(main(sys.argv[1:3]))
