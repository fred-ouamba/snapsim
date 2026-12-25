"""Les trois styles et leurs couleurs : on change de style en pleine partie, on joue avec la vraie souris, puis on recharge.

    python3 tests/habits.py
"""
import functools, http.server, shutil, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(Path(__file__).parents[1] / "web/dist"))
H.func.log_message = lambda *a: None
READY = "document.querySelector('#end').textContent=='Fin du tour'&&!document.querySelector('#end').disabled"
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=server.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"), args=["--no-sandbox"])
    for w, h in ((1366, 900), (390, 844)):
        pg, err = b.new_context(viewport=dict(width=w, height=h)).new_page(), []
        pg.on("pageerror", lambda e: err.append(str(e)))
        pg.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html"); pg.wait_for_function(READY, timeout=120000)
        assert pg.evaluate("document.documentElement.dataset.skin") == "email"           # le style par défaut
        for skin in ("bassin", "allumettes", "email"):
            pg.click("#dressup"); pg.click(f"[data-habit={skin}]")
            for t in range(pg.locator("[data-tint]").count()):
                pg.locator("[data-tint]").nth(t).click()
                assert pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), (skin, t, w)
            pg.click("#dressok"); pg.wait_for_function(READY)
            n = pg.evaluate("[...document.querySelectorAll('.est')].every(s=>s.querySelector('.o'))"); assert n
            c = pg.locator("#hand .c:not(.off)")
            if c.count():
                c.first.evaluate("e=>e.scrollIntoView({block:'center'})"); x = c.first.bounding_box(); pg.mouse.click(x["x"] + x["width"] / 2, x["y"] + x["height"] / 2)
                can = pg.locator(".slot.can")
                if can.count():
                    before = pg.locator("#board .c").count(); can.first.click(); pg.wait_for_timeout(1200)
                    assert pg.locator("#board .c").count() == before + 1
            pg.locator("#end").click(); pg.wait_for_timeout(400); pg.wait_for_function(READY + "||!document.querySelector('#over').hidden", timeout=60000)
        pg.wait_for_timeout(1000); assert not pg.locator(".gone").count()
        pg.click("#dressup"); pg.click("[data-habit=bassin]"); pg.click("[data-tint=nuit]"); pg.reload(); pg.wait_for_selector("#board .plate")
        assert pg.evaluate("[document.documentElement.dataset.skin,document.documentElement.dataset.look].join()") == "bassin,nuit"
        print(w, "erreurs :", err)
