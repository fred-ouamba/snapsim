"""Tuteur avec un deck Arishem : ajouter à sa main une carte hors de son deck, qui compte parmi les 12 cartes au hasard.

    python3 tests/arishem.py
"""
import functools, http.server, shutil, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(Path(__file__).parents[1] / "web/dist"))
H.func.log_message = lambda *a: None
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=server.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"), args=["--no-sandbox"])
    pg, err = b.new_page(viewport={"width": 420, "height": 850}), []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html"); pg.wait_for_timeout(5000)

    def add(name):
        pg.fill("#pfind", name); pg.wait_for_timeout(200); pg.locator("#plist [data-c]").first.click(); pg.wait_for_timeout(700)

    def left():
        pg.locator("[data-do='pile:0:k']").click(); pg.wait_for_timeout(300)
        t = pg.inner_text("#tdlg header"); pg.click("#tdlg [data-do=close]"); return t
    pg.click("[data-mode=tut]"); pg.click("[data-do=deck]"); pg.fill("#kfind", "arishem"); pg.wait_for_timeout(300)
    pg.locator("#klist [data-pick]").first.click(); pg.wait_for_timeout(800)
    assert "12 cartes au hasard" in left()
    pg.click("[data-do='more:0:h']"); pg.click("[data-do=toall]")
    add("wong"); assert "créée par Arishem" in pg.inner_text("#toast")
    add("quinjet"); add("quinjet")                                     # celle du deck, puis un doublon créé par Arishem
    pg.click("#tdlg [data-do=close]")
    assert pg.locator("#tut .th .c").count() == 3 and pg.locator("#tut .th .c.star").count() == 2 and "10 cartes au hasard" in left()
    pg.click("[data-do=play]"); pg.click("[data-do=solve]"); pg.wait_for_timeout(1500)
    pg.click("[data-do=drewfog]"); add("hulk")
    pg.locator("[data-do='more:0:h']").click(); add("domino"); pg.click("#tdlg [data-do=close]")
    assert "8 cartes au hasard" in left()
    print("erreurs :", err)
