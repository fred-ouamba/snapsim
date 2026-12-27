"""Infinity Shots de Thanos Fractured Frontier : visibles pour leur joueur, nommés dans le journal, secrets pour l'autre ; saisis dans le tuteur.

    python3 tests/tirs.py [dossier pour les images]
"""
import functools, http.server, shutil, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(Path(__file__).parents[1] / "web/dist"))
H.func.log_message = lambda *a: None
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=server.serve_forever, daemon=True).start()
READY = "document.querySelector('#end').textContent=='Fin du tour'&&!document.querySelector('#end').disabled"
PLAY = """async mine=>{const d=DUEL.DECKS.elsa.join(','),o=DUEL.DECKS.zoo.join(','),out={max:0,seen:0,text:[],best:null};for(let s=1;s<40;s++){
 const h=[`new ${mine?d:o} ${mine?o:d} ${s} moi ia`];let v=await DUEL.cmd(h[0]);
 for(let t=0;t<9;t++){const w=v.view||v,n=w.shots?.[0]?.length||0;if(w.shots?.[1])out.seen++;out.text.push(...(v.steps||[]).map(x=>x.x).filter(x=>x.includes('le tir ')));if(w.done)break;
  if(n>out.max&&w.hand.some(c=>DUEL.CARDS[c.d][4]==='thanosff')){out.max=n;out.best=h.slice()}
  for(const x of (await DUEL.cmd('bot finisher 0')).plan)if(x!==21){await DUEL.cmd('act '+x);h.push('act '+x)}
  const b=(await DUEL.cmd('bot finisher 1')).plan.join(',');v=await DUEL.cmd('end '+b);h.push('end '+b)}}return out}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"), args=["--no-sandbox"])
    pg, err = b.new_page(viewport=dict(width=390, height=844)), []
    pg.on("pageerror", lambda e: err.append(str(e)))
    url = f"http://127.0.0.1:{server.server_address[1]}/index.html"
    pg.goto(url); pg.wait_for_function(READY, timeout=120000)
    foe, me = pg.evaluate(PLAY, 0), pg.evaluate(PLAY, 1)
    assert not foe["seen"] and not any("charge" in x for x in foe["text"]), "les tirs adverses restent secrets"
    assert me["max"] >= 2 and any("charge le tir" in x for x in me["text"]) and any("utilise le tir" in x for x in me["text"])
    pg.evaluate("h=>localStorage.setItem('duel-game',JSON.stringify(h))", me["best"])
    pg.reload(); pg.wait_for_function(READY, timeout=60000)
    pg.click(".shots"); a = pg.inner_text("#info"); assert f"{me['max']} sur 6" in a, a
    if len(sys.argv) > 1: pg.locator("#info").screenshot(path=sys.argv[1] + "/tirs.png"); pg.locator("#stat").screenshot(path=sys.argv[1] + "/stat.png")
    pg.locator("#hand .c", has_text="Thanos").first.click(force=True); assert f"{me['max']} sur 6" in pg.inner_text("#info")
    # le tuteur reprend les tirs, et on peut les corriger
    pg.click("text=Demander au tuteur"); pg.wait_for_selector("#tut .loc", timeout=60000)
    pg.click("text=Compteurs et effets"); on = "#tpanel [data-do^=shot][aria-pressed=true], dialog [data-do^=shot][aria-pressed=true], [data-do^=shot][aria-pressed=true]"
    pg.wait_for_timeout(500); n = pg.locator(on).count(); assert n == me["max"], n
    pg.locator("[data-do^=shot][aria-pressed=false]").first.click(); pg.wait_for_timeout(600); assert pg.locator(on).count() == n + 1
    if len(sys.argv) > 1: pg.screenshot(path=sys.argv[1] + "/tuteur.png")
    print(len(me["text"]), "tirs lus dans le journal, par exemple :", me["text"][:3], "| erreurs :", err)
