"""« Ton total » : un clic demande confirmation, même si l'écran se redessine, un deuxième remet à zéro ; sans deuxième clic, rien ne change.

    python3 tests/total.py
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
    pg, err = b.new_page(viewport=dict(width=390, height=844)), []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html")
    pg.wait_for_function("document.querySelector('#end').textContent=='Fin du tour'&&!document.querySelector('#end').disabled", timeout=120000)
    pg.evaluate("()=>{DUEL.store.set('cubes',-37);DUEL.store.set('score',[2,9,1]);DUEL.redraw()}")
    text = lambda: pg.inner_text("#total")
    pg.click("#total"); pg.evaluate("DUEL.redraw()"); assert "zéro" in text()
    pg.wait_for_timeout(4300); assert "37" in text() and pg.evaluate("DUEL.store.get('cubes')") == -37
    pg.click("#total"); pg.click("#total")
    assert text() == "Ton total 0" and pg.evaluate("DUEL.store.get('score').join()") == "0,0,0"
    print("erreurs :", err)
