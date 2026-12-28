"""Cartes infectées par Zombie Galacti et cartes EVIL de Sinister Six : marquées pour leur joueur, jamais montrées à l'adversaire. Iceman nomme la
carte qu'il touche dans le journal.

    python3 tests/marques.py
"""
import functools, http.server, shutil, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(Path(__file__).parents[1] / "web/dist"))
H.func.log_message = lambda *a: None
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=server.serve_forever, daemon=True).start()
DECK = "zombiegalacti,sinistersix,nova,deadpool,angela,bishop,squirrelgirl,ironheart,wolverine,venom,mistyknight,elektra"
PLAY = """async ([d,mine])=>{const seen=[];for(let s=1;s<13;s++){let v=await DUEL.cmd(`new ${mine?d:DUEL.DECKS.ongoing.join(',')} ${mine?DUEL.DECKS.ongoing.join(','):d} ${s} moi finisher`);
 for(let t=0;t<9;t++){v=v.view||v;seen.push([v.hand.filter(c=>c.ev).length,v.hand.filter(c=>c.zo).length+v.ill,v.locs.flatMap(l=>l.b[1]).filter(c=>c.ev||c.zo).length,v.ill,v.evil,(v.evils||[]).length,(v.evils||[]).filter(x=>x[1]===2).length]);if(v.done)break;v=await DUEL.cmd('end '+(await DUEL.cmd('bot finisher 1')).plan.join(','))}}return seen}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"), args=["--no-sandbox"])
    pg, err = b.new_page(), []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html")
    pg.wait_for_function("document.querySelector('#end').textContent=='Fin du tour'&&!document.querySelector('#end').disabled", timeout=120000)
    me, foe = pg.evaluate(PLAY, [DECK, 1]), pg.evaluate(PLAY, [DECK, 0])
    assert max(x[0] for x in me) >= 3 and max(x[1] for x in me) >= 5, "les miennes sont marquées"
    assert max(x[5] for x in me) == 6 and all(x[6] == x[4] for x in me) and not any(x[5] for x in foe), "la liste des EVIL, seulement les siennes"
    assert not any(x[2] for x in me + foe) and not any(sum(x[:2]) for x in foe) , "rien ne trahit l'adversaire"
    says = pg.evaluate("""async()=>{const d=DUEL.DECKS.ongoing.filter(k=>k!=='iceman').slice(0,11).concat('iceman').join(','),out=[];for(let s=1;s<13;s++){let v=await DUEL.cmd(`new ${d} ${d} ${s} moi finisher`);
      for(let t=0;t<9;t++){const w=v.view||v;if(w.done)break;const c=w.hand.find(c=>DUEL.CARDS[c.d][4]==='iceman'&&c.to.length);if(c)await DUEL.cmd('act '+c.to[0]);v=await DUEL.cmd('end '+(await DUEL.cmd('bot finisher 1')).plan.join(','));out.push(...JSON.stringify(v).match(/Iceman dévoile [^"]*/g)||[])}}return out}""")
    assert any("la main adverse" in x for x in says) and any("ta main" in x for x in says), says
    star = """async mine=>{const out=[];for(let s=1;s<7;s++){let v=await DUEL.cmd(`new ${DUEL.DECKS[mine?'arishem':'ongoing']} ${DUEL.DECKS[mine?'ongoing':'arishem']} ${s} moi finisher`);
      for(let t=0;t<9;t++){v=v.view||v;out.push(v.hand.filter(c=>c.ar).length,v.locs.flatMap(l=>l.b[1]).filter(c=>c.ar).length);if(v.done)break;v=await DUEL.cmd('end '+(await DUEL.cmd('bot finisher 1')).plan.join(','))}}return out}"""
    a, b_ = pg.evaluate(star, 1), pg.evaluate(star, 0)
    assert max(a[::2]) >= 2 and not any(a[1::2]) and not any(b_), "Arishem : mes cartes créées sont marquées, jamais les siennes"
    print(len(me), "situations | erreurs :", err)
    print(says[:3])
