"""Ce que les deux joueurs voient de Galactus First Steps et de Red Hulk : le héraut est marqué, leur gain en main est écrit dans le journal, et la page
dit qu'ils sont dans la main adverse. Avant ça, rien ne les trahit.

    python3 tests/devoilees.py [dossier des images]
"""
import functools, http.server, shutil, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(Path(__file__).parents[1] / "web/dist"))
H.func.log_message = lambda *a: None
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=server.serve_forever, daemon=True).start()
PLAY = """async mine=>{const base=DUEL.DECKS.ongoing.filter(k=>!['iceman','spectrum','onslaught'].includes(k)).slice(0,10),d=['galactusfs','redhulk',...base].join(','),o=DUEL.DECKS.ongoing.filter(k=>k!=='iceman');while(o.length<12)o.push('thing');
 const out={known:0,her:0,hd:0,says:[],bad:[]};for(let s=1;s<30;s++){let v=await DUEL.cmd(`new ${mine?d:o.join(',')} ${mine?o.join(','):d} ${s} moi finisher`),told=new Set;
 for(let t=0;t<9;t++){const js=(v.steps||[]).map(x=>x.x);v=v.view||v;for(const x of js){if(/devient le héraut|grandit dans/.test(x)){out.says.push(x);for(const n of ['Galactus First Steps','Red Hulk'])if(x.includes(n)&&/la main d/.test(x))told.add(n)}}
   if(!v.locs.some(l=>DUEL.LOCS[l.k][0]==='Mindscape'))for(const k of v.known){out.known++;if(!told.has(DUEL.CARDS[k][0]))out.bad.push([s,v.turn,DUEL.CARDS[k][0]])}
   out.her+=v.locs.flatMap(l=>l.b.flat()).filter(c=>c.her).length;out.hd+=v.hand.filter(c=>c.hd).length;if(v.done)break;
   const c=mine&&v.hand.find(c=>!['galactusfs','redhulk'].includes(DUEL.CARDS[c.d][4])&&c.to.length);if(c)await DUEL.cmd('act '+c.to[0]);
   v=await DUEL.cmd('end '+(await DUEL.cmd('bot finisher 1')).plan.join(','))}}return out}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"), args=["--no-sandbox"])
    pg, err = b.new_page(viewport={"width": 390, "height": 844}), []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.goto(f"http://127.0.0.1:{server.server_address[1]}/index.html")
    pg.wait_for_function("document.querySelector('#end').textContent=='Fin du tour'&&!document.querySelector('#end').disabled", timeout=120000)
    me, foe = pg.evaluate(PLAY, 1), pg.evaluate(PLAY, 0)
    assert me["her"] and me["hd"] and any("ta main" in x for x in me["says"]) and not me["known"], me
    assert foe["her"] and foe["known"] and not foe["bad"] and any("grandit dans la main du bot" in x for x in foe["says"]), foe
    print(sorted(set(foe["says"]))[:4], "| connues :", foe["known"], "| erreurs :", err)
    if len(sys.argv) > 1:
        pg.evaluate("""()=>{const L=DUEL.CARDS.findIndex(c=>c&&c[4]==='lizard'),W=DUEL.CARDS.findIndex(c=>c&&c[4]==='warpath');
          document.querySelector('#info').innerHTML='<div class="wide" style="display:flex;gap:12px">'+[L,W].map((d,i)=>'<div style="width:'+[84,56][i]+'px">'+DUEL.card({u:30+i,d,t:d,c:2,p:5,r:true,s:false,her:1},'opp')+'</div>').join('')+'</div>'}""")
        pg.locator("#info").screenshot(path=sys.argv[1] + "/her.png")
