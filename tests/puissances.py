"""Le détail des puissances : dans de vraies parties, la base et les lignes font toujours le total, et presque aucune ligne n'est sans origine.

    python3 tests/puissances.py
"""
import functools, http.server, json, shutil, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(Path(__file__).parents[1] / "web/dist"))
H.func.log_message = lambda *a: None
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=server.serve_forever, daemon=True).start()
PLAY = """async()=>{const names=Object.keys(DUEL.DECKS),bad=[],vague={};let n=0,k=0,rows=0;
 const at=v=>{for(const c of [...v.hand,...v.locs.flatMap(l=>l.b.flat())]){if(c.h||(!c.r&&!v.hand.includes(c)))continue;n++;const a=[...c.w||[],...c.o||[]],s=DUEL.CARDS[c.d][3]+a.reduce((s,x)=>s+x[2],0);
   rows+=a.length;for(const x of a)if(x[0]===4){k++;const q=DUEL.CARDS[c.d][0]+' '+x[2];vague[q]=(vague[q]||0)+1}
   if(s!==c.p)bad.push([DUEL.CARDS[c.d][0],c.p,s,JSON.stringify([c.w,c.o]),v.turn])}};
 for(let s=1;s<260;s++){let v=await DUEL.cmd(`new ${DUEL.DECKS[names[s%names.length]]} ${DUEL.DECKS[names[(s*7+3)%names.length]]} ${s} finisher planner`);
  for(let t=0;t<9;t++){const w=v.view||v;at(w);for(const x of v.steps||[])if(x.v)at(x.v);if(w.done)break;const a=(await DUEL.cmd('bot finisher 0')).plan;const b=(await DUEL.cmd('bot planner 1')).plan;v=await DUEL.cmd('both '+a.join(',')+' '+b.join(','))}}
 return {n,k,rows,bad:bad.length,ex:bad.slice(0,12),vague:Object.entries(vague).sort((a,b)=>b[1]-a[1]).slice(0,25)}}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"), args=["--no-sandbox"])
    pg, err = b.new_page(), []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html")
    pg.wait_for_function("document.querySelector('#end').textContent=='Fin du tour'&&!document.querySelector('#end').disabled", timeout=120000)
    r = pg.evaluate(PLAY)
    if "-v" in sys.argv:
        print(json.dumps(r, ensure_ascii=False, indent=0))
    print(r["n"], "cartes lues,", r["rows"], "lignes,", r["k"], "sans origine,", r["bad"], "faux totaux | erreurs :", err)
    assert r["n"] > 5000 and not r["bad"] and r["k"] < .02 * r["rows"] and not err
