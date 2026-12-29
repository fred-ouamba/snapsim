/* Tuteur : recopier une partie, demander le meilleur coup, puis la suivre tour par tour.
   Toute la situation tient dans une description (D) que le moteur relit à chaque changement (src/setup.rs) : il la complète, calcule les
   puissances, ou explique ce qui est impossible. Les champs qui commencent par « _ » sont calculés et ne lui sont jamais renvoyés. */
{
const {side:side_,size,longest,$,CARDS,LOCS,DECKS,FAMILIES,PLAY,KIND,burst,SHOTS,signs,omen,land,tile,faces,nameOf,deckOf,byKey,esc,flat,store,cmd,locName,openBuilder,own,real}=window.DUEL;
document.head.insertAdjacentHTML('beforeend',`<style>
#modes{max-width:1280px;margin:0 auto;padding:12px 16px 0;display:flex;gap:6px}
#modes button{flex:1 1 0;max-width:260px;min-height:48px;border:0;border-radius:10px;background:var(--deep);font:900 22px/1 var(--thin)}#modes [aria-pressed=true]{background:var(--btn);color:var(--btnt)}
#tut{display:none}body.tut>main,body.tut #stat,body.tut #menu,body.tut #setup,body.watch #totut,body.tut #chooser{display:none!important}body.tut #tut{display:grid}
body.tut header{grid-template-columns:1fr;padding-bottom:6px}
#tut{max-width:1280px;margin:0 auto;padding:6px 16px 28px;gap:14px}#tut>div{display:grid;gap:14px;align-content:start}
#tut h2{font-size:29px}#tut p{margin:0}
.tbar{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:end;background:var(--deep);border-radius:14px;padding:12px 14px}.tbar>div{font-size:15px}
.tbar .box{min-width:210px}
.num{display:inline-flex;align-items:center;margin-top:3px;border-radius:10px;background:var(--field);height:46px}
.num button{width:44px;height:46px;border:0;background:none;font:900 28px/1 var(--thin)}.num button:disabled{opacity:.3}
.num b,.num input{min-width:30px;text-align:center;font:900 26px/1 var(--thin)}.num input{width:76px;margin:0;padding:0;min-height:0;height:46px;background:none}
.two{display:inline-flex;margin-top:3px;border-radius:10px;overflow:hidden;background:var(--field)}.two button{min-height:46px;border:0;background:none;padding:0 14px}.two [aria-pressed=true]{background:var(--btn);color:var(--btnt)}
.chips{display:flex;flex-wrap:wrap;gap:7px;align-items:center}.chips h2{margin-right:6px}
.chips .num{margin:0}.chips span{font-size:15px}
.chip{min-height:46px;border:0;border-radius:10px;padding:0 13px;background:var(--deep)}.chip b{font:900 21px/1 var(--thin);margin-left:5px}
.tb{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:clamp(8px,1.8vw,24px)}
.slot.plus{color:var(--text);font:900 30px/1 var(--thin);opacity:.75}.slot.plus:hover{opacity:1;background:var(--deep)}
.slot.goal{display:grid;place-items:center;text-align:center;box-shadow:inset 0 0 0 3px var(--hot);background:none;color:var(--text);font:800 clamp(14px,1.6vw,18px)/1.05 var(--thin);padding:4px;opacity:1}
.th{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:clamp(5px,.9vw,10px)}.th .c,.th .slot{aspect-ratio:1.02}
#tut .c .hit,#tdlg .c .hit{position:absolute;inset:0;width:100%;height:100%;border:0;background:none;z-index:1;border-radius:8px}#tut div.c,#tdlg div.c{cursor:pointer}
#tut .c button.p,#tut .c button.q,#tut .c .pen{z-index:2;border:0;min-height:0;margin:0;cursor:text;display:block;width:auto}
#tut .c button.p::after,#tut .c button.q::after{content:"";display:block;border-bottom:2px dotted currentColor;margin-top:1px;opacity:.65}#tut .c button.p::before,#tut .c button.q::before{content:"";position:absolute;inset:-4px -6px -8px}
#tut .c button.p:hover,#tut .c button.q:hover{background:var(--hot);color:var(--ink)}
#tut .c .pen{width:62px;max-width:60%;padding:4px 5px;text-align:center;background:#fff;color:var(--ink);outline:3px solid var(--hot);outline-offset:0;font:900 24px/1 var(--thin)}
.tip{font-size:15px}.tbar .tip{align-self:center;flex:1 1 180px}.stake{display:block;font:900 26px/46px var(--thin);margin-top:3px}
.bet{border-radius:12px;background:var(--red);color:#fff;padding:12px 14px;display:grid;gap:4px}.bet.calm{background:var(--sheet);color:var(--text)}.bet h2{font-size:30px}
#tut .c.db{outline:4px dashed var(--hot);outline-offset:-1px}#tut .c.aim{outline:4px solid var(--hot)}#tut .c .tag{white-space:normal}
.tnote{background:var(--sheet);border-radius:12px;padding:12px 14px;display:grid;gap:9px}.tnote ul:not(.moves){margin:0;padding-left:20px;display:grid;gap:5px}
.tnote.now{box-shadow:inset 0 0 0 3px var(--hot)}
.tgo{display:flex;flex-wrap:wrap;gap:10px}.tgo .go{flex:1 1 260px;min-height:58px;font:900 26px/1 var(--thin)}
.plan{border:0;border-radius:12px;background:var(--sheet);display:grid;grid-template-columns:auto minmax(0,1fr);gap:2px 14px;padding:12px 14px;text-align:left;width:100%;font-weight:500;line-height:1.3;align-items:center}
.plan[aria-pressed=true]{box-shadow:inset 0 0 0 3px var(--hot)}.plan>b{font:900 40px/1 var(--thin);grid-row:span 2}.plan>em{font-style:normal;font-size:15px}
.moves{list-style:none;margin:0;padding:0;display:grid;gap:6px}.moves li{display:flex;gap:10px;align-items:center;background:var(--field);border-radius:10px;padding:0 0 0 12px;min-height:46px}.moves li span{flex:1}.moves button{width:46px;height:46px;border:0;background:none;font:900 24px/1 var(--thin)}
.halves{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}.halves>div{display:grid;gap:8px;align-content:start}.halves h3{font-size:23px}
.tgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:7px}.tgrid .c{aspect-ratio:auto;height:108px}
#tsay{font:800 clamp(21px,2.4vw,27px)/1.1 var(--thin);min-height:30px}
#tut details{background:var(--sheet);border-radius:12px;padding:12px 14px}#tut summary,#tdlg summary{cursor:pointer;font-weight:700;min-height:30px}#tut details ul{margin:8px 0 0;padding-left:20px;display:grid;gap:6px}
#tlog p{margin:3px 0}
#tdlg{border:0;border-radius:16px;padding:0;width:min(760px,calc(100vw - 20px));max-height:min(88vh,900px);background:var(--deep);color:var(--text);overflow:hidden}
#tdlg[open]{display:grid;grid-template-rows:auto minmax(0,1fr)}#tdlg::backdrop{background:#000a}
#tdlg>header{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;padding:14px 16px 10px;margin:0;max-width:none}#tdlg>header h2{font-size:30px}#tdlg>header p{grid-column:1/-1;margin:0}
#tdlg>div{overflow-y:auto;padding:4px 16px 18px;display:grid;gap:12px;align-content:start}#tdlg h3{font-size:23px;margin-top:4px}#tdlg p{margin:0}
#tdlg .c.on{outline:4px solid var(--hot)}
.dests,.opts{display:flex;flex-wrap:wrap;gap:7px}.dests button,.opts button{min-height:46px;border:0;border-radius:10px;padding:0 13px;background:var(--field)}.opts [aria-pressed=true]{background:var(--leaf);color:#fff}.opts [aria-pressed=true]::before{content:"✓ "}
.cardhead{display:grid;grid-template-columns:110px minmax(0,1fr);gap:14px;align-items:center}.cardhead>svg,.cardhead .art{width:110px;height:78px;border-radius:8px;background:var(--k);overflow:hidden}.cardhead svg{width:100%;height:100%;display:block}
.line{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center}.line>span{flex:1 1 200px}.line .num{margin:0;flex:none}#tdlg .two{justify-self:start}
.lgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:7px}.lgrid button{border:0;border-radius:10px;padding:10px 12px;background:var(--plate);color:var(--platet);text-align:left;min-height:64px;line-height:1.15;font-weight:500;font-size:15px}.lgrid b{display:block;font:900 21px/1 var(--thin);margin-bottom:3px}
#toast{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:9;max-width:min(560px,calc(100vw - 24px));background:var(--paper);color:var(--ink);border-radius:12px;padding:13px 18px;font-weight:600;box-shadow:0 6px 24px #0007}#toast[hidden]{display:none}#toast.bad{background:var(--red);color:#fff}
@media(min-width:1000px){#tut.on2{grid-template-columns:minmax(0,1fr) 370px;gap:32px}#tut .side .c,#tut .side .slot{aspect-ratio:1.62}}
@media(max-width:560px){.th{grid-template-columns:repeat(4,minmax(0,1fr))}.th .c,.th .slot{aspect-ratio:1}.tbar .box{min-width:0}.tbar>div:first-child{flex:1 1 100%}.chips h2{flex:1 1 100%}.chip{padding:0 10px;font-size:16px}#tut .plan>b{font-size:34px}#modes button{max-width:none}}
</style>`);
document.querySelector('header').insertAdjacentHTML('beforebegin','<nav id="modes" aria-label="Choisir l\'outil"><button data-mode="">Jouer</button><button data-mode="tut">Tuteur</button></nav>');
document.querySelector('main').insertAdjacentHTML('afterend','<section id="tut" aria-label="Tuteur"></section>');
document.body.insertAdjacentHTML('beforeend','<dialog id="tdlg" aria-labelledby="tdt"></dialog><div id="toast" role="status" hidden></div>');

/* ---- état ---- */
const locKey=Object.fromEntries(LOCS.map((l,i)=>[l[2],i]));
const cardOf=c=>c.d?byKey[c.d]:0, nm=c=>c.d?CARDS[cardOf(c)][0]:'Carte cachée', T=k=>CARDS[byKey[k]]?.[1]||'';
let D=null;                                  // la situation, complétée par le moteur
let S={phase:'edit',moves:[],next:'?',todo:[],drawn:0,seed:0,log:[],from:null};   // ce qui accompagne la situation
let advice=null, show=0, busy=false, back=[], lift=null, over=null, wait=0;
const clone=x=>JSON.parse(JSON.stringify(x));
const bare=d=>({g:{...d.g},deck:[...d.deck],locs:[...d.locs],cards:d.cards.map(c=>Object.fromEntries(Object.entries(c).filter(([k])=>k[0]!=='_')))});
function text(d,more=[]){
  const kv=o=>Object.entries(o).filter(([k])=>k[0]!=='_').map(([k,v])=>`${k}=${v}`).join(' ');
  return [`g ${kv(d.g)}`,`deck ${d.deck.join(',')}`,`locs ${d.locs.join(' ')}`,...d.cards.map(c=>'c '+kv(c)),...more].join('\n')}
const ask=(what,d,more)=>cmd(`tuteur ${what}\n${text(d,more)}`);
const save=()=>{store.set('tuteur',D?{D:bare(D),S,back:back.slice(-12)}:null)};
let hush=0;
function toast(t,bad){const e=$('toast');e.textContent=t;e.className=bad?'bad':'';e.hidden=false;clearTimeout(hush);hush=setTimeout(()=>e.hidden=true,bad?6500:3500)}
const place=l=>D.locs[l]==='?'?`lieu ${l+1}`:LOCS[locKey[D.locs[l]]][0];

/* Tout changement passe ici : le moteur vérifie, et l'ancien état reste s'il refuse. */
async function change(f,{keep=true,s=null}={}){
  if(busy)return false;busy=true;
  const old=JSON.stringify({D:D&&bare(D),S});
  try{
    const d=bare(D);f(d);const r=await ask('voir',d);
    if(r.err){toast(r.err.replace(/@(\d+)@/g,(_,i)=>LOCS[i][0]),true);return false}
    if(keep)back.push(old);if(back.length>60)back.shift();
    D=r;advice=null;over=null;if(s)Object.assign(S,s);save();return true
  }catch(e){console.error(e);toast('Le moteur n\'a pas pu lire cette situation. Rien n\'a changé.',true);return false}
  finally{busy=false;draw()}}
async function undo(){
  if(!back.length||busy)return;busy=true;
  const o=JSON.parse(back.pop());advice=null;over=null;lift=null;
  if(o.D){const r=await ask('voir',o.D);if(!r.err)D=r}else D=null;
  S=o.S;busy=false;save();draw()}

/* ---- cartes ---- */
const LOSE=['seq','last','lm','her','zz','used','moved','n','mark','roam','db','disp','stole'];
/* place une carte ailleurs. Elle garde sa puissance et son coût, sauf si elle retourne se cacher dans le deck. */
function put(d,i,z){
  const c=d.cards[i];d.cards.splice(i,1);
  if(z==='k'&&!c.cr&&!c.os&&c.s===0)return;                        // le moteur la remet dans le deck
  for(const k of LOSE)delete c[k];c.z=z;d.cards.push(c)}
/* l'adversaire montre une carte : elle vient de sa main */
const less=(d,n)=>{if(d.g.hand1!=null)d.g.hand1=Math.max(0,Math.min(7,d.g.hand1+n))};
function add(d,s,z,k,fromHand=true){
  const same=d.cards.findIndex(c=>c.s===s&&c.d===k&&!c.cr&&!c.o),hid=c=>c.z==='h'||c.z==='k';
  if(same>=0&&hid(d.cards[same])&&!(s===0&&z==='h'&&d.cards[same].z==='h')&&!(s===1&&z==='h')){put(d,same,z);if(s===1&&fromHand)less(d,-1);return ''}
  const token=CARDS[byKey[k]][5],mine=s===0&&d.deck.includes(k),dup=same>=0,cr=dup||token||(s===0&&!mine);
  const c={s,z,d:k},ari=s===0&&cr&&!token&&d.deck.includes('arishem');if(cr)c.cr=1;
  if(ari){c.ar=1;if(+d.g.fog0>0)d.g.fog0--}                          // une des 12 cartes au hasard d'Arishem, qui n'est plus à piocher
  if(s===1&&!dup&&['greengoblin','hobgoblin'].includes(k)&&d.deck.includes(k)){const i=d.cards.findIndex(x=>x.s===0&&x.d===k);if(i>=0)d.cards.splice(i,1);c.os=0;delete c.cr}
  d.cards.push(c);if(s===1&&!cr&&c.os==null&&fromHand&&z!=='h')less(d,-1);
  if(ari)return `${CARDS[byKey[k]][0]} ajoutée comme carte créée par Arishem.`;
  return dup?`${CARDS[byKey[k]][0]} était déjà là : ajoutée comme copie.`:s===0&&!mine&&!token?`${CARDS[byKey[k]][0]} n'est pas dans ton deck : ajoutée comme carte créée.`:''}
const inZone=(s,z)=>D.cards.map((c,i)=>[c,i]).filter(([c])=>c.s===s&&String(c.z)===String(z));
/* cartes adverses probables : celles des decks connus qui ressemblent à ce que tu as saisi */
function likely(){
  const seen=new Set(D.cards.filter(c=>c.s===1&&c.d&&!c.cr).map(c=>c.d)),sc={};
  for(const l of Object.values(DECKS)){const w=6**l.filter(k=>seen.has(k)).length;for(const k of l)if(!seen.has(k))sc[k]=(sc[k]||0)+w}
  return Object.entries(sc).sort((a,b)=>b[1]-a[1]).slice(0,24).map(x=>byKey[x[0]])}

/* ---- dessin ---- */
function face(c,i,live){
  if(c.hid)return `<button class="c back" data-do="card:${i}" aria-label="Carte cachée de l'adversaire"></button>`;
  const k=cardOf(c),[n,t,cost,pw]=CARDS[k],cls=['c'];cls.push(size(n));if(c.sil||c._nb)cls.push('hush');if(c._ch)cls.push('ill');if(c._ev)cls.push('evil');if(c.ar)cls.push('star');if(c.db)cls.push('db');if(c._wait||c.zz)cls.push('wait');
  if(lift===i)cls.push('sel');
  const step=advice?.plans[show]?.moves.map((m,j)=>[m,j]).filter(([m])=>m.i===i)||[];
  if(step.length)cls.push('aim');
  const tag=c._tag||(step.length?step.map(([m,j])=>`${j+1}. ${m.k==='act'?'active':'→ '+place(m.l)}`).join(', '):'')||(c.zz?'cachée':c._act?'à activer':c._mv?.length?'déplaçable':c.used&&T(c.t||c.d).startsWith('Activation')?'déjà activée':c.t&&c.t!==c.d?(CARDS[byKey[c.t]][0]==='Evolved '+n?'évoluée':'= '+CARDS[byKey[c.t]][0]):c.sp&&c.d==='nicominoru'?`sort : ${SPELL[c.sp-1]}`:c._ob?`objectif ${c._ob[0]}/${c._ob[1]}`:'');
  const fig=(id,cl,v,l)=>live&&(id==='p'||c.z==='h')?pen?.i===i&&pen.id===id?`<input class="${cl} pen" id="pen" inputmode="numeric" value="${v}" aria-label="${l} de ${esc(n)}">`:`<button class="${cl}" data-do="pen:${i}:${id}" title="Changer ${id==='p'?'la puissance':'le coût'}" aria-label="Changer ${id==='p'?'la puissance':'le coût'} de ${esc(n)} : ${v}">${v}</button>`:`<span class="${cl}">${v}</span>`;
  return `<div class="${cls.join(' ')}" style="--n:${longest(n)};--k:${KIND(CARDS[byKey[c.t]||k][1])}"><button class="hit" data-do="card:${i}" aria-label="${esc(n)}, coût ${c._c}, puissance ${c._p}${tag?', '+esc(tag):''}${omen(c._ch,c._ev,c.ar,c.her)}"></button>${burst(k)}${signs(c._ch,c._ev,c.ar,c.her)}${fig('c',`q ${c._c>cost?'down':c._c<cost?'up':''}`,c._c,'Coût')}${fig('p',`p ${c._p>pw?'up':c._p<pw?'down':''}`,c._p,'Puissance')}${tag?`<span class="tag">${esc(tag)}</span>`:''}<span class="n">${esc(n)}</span></div>`}
/* le chiffre en cours de saisie : Entrée valide, Tab passe à la carte suivante, Échap annule */
let pen=null;
async function ink(next){
  const e=$('pen'),q=pen;if(!e||!q)return;pen=null;
  const v=parseInt(e.value.replace('−','-').replace(',','.'),10),c=D.cards[q.i];
  const L=[...inZone(1,0),...inZone(1,1),...inZone(1,2),...inZone(0,0),...inZone(0,1),...inZone(0,2),...inZone(0,'h')].map(x=>x[1]).filter(i=>D.cards[i].d);
  const to=next?L[(L.indexOf(q.i)+next+L.length)%L.length]:null;
  if(!Number.isNaN(v)&&v!==c['_'+q.id])await change(d=>{d.cards[q.i][q.id]=v;delete d.cards[q.i].db});
  if(to!=null)pen={i:to,id:'p'};draw()}
const num=(id,v,lo,hi,label)=>`<span class="num" role="group" aria-label="${label}"><button data-do="${id}:-1" aria-label="Moins" ${v<=lo?'disabled':''}>−</button><b>${v}</b><button data-do="${id}:1" aria-label="Plus" ${v>=hi?'disabled':''}>+</button></span>`;
const chip=(s,z,t)=>`<button class="chip" data-do="pile:${s}:${z}">${t}<b>${inZone(s,z).length}</b></button>`;
const steps=s=>S.moves.map((m,j)=>[m,j]).filter(([m])=>m.s===s);
const said=m=>{const n=m.i!=null?nm(D.cards[m.i]):m.d?CARDS[byKey[m.d]][0]:'Une carte cachée';return m.k==='act'?`${n} activée`:m.k==='move'?`${n} déplacée vers ${place(m.l)}`:`${n} sur ${place(m.l)}`};

function board(){
  const play=S.phase==='play';
  return `<div class="tb">${[0,1,2].map(l=>{
    const [n,t]=LOCS[locKey[D.locs[l]]],shut=D.locs[l]==='?',lead=D._.lead[l];
    const side=s=>{
      const v=inZone(s,l).map(([c,i])=>{const m=S.moves.filter(m=>m.i===i);return face(play&&m.length?{...c,_tag:m.map(m=>m.k==='act'?'activée':'part vers '+place(m.l)).join(', ')}:c,i,!play)});
      if(play)for(const [m] of steps(s))if(m.k==='play'&&m.l===l){const c=m.i!=null?D.cards[m.i]:!m.d?{hid:1}:{d:m.d,_c:CARDS[byKey[m.d]][2],_p:CARDS[byKey[m.d]][3]};v.push(face({...c,_wait:1,_tag:'jouée ce tour'},m.i??-1))}
      const room=Math.max(0,4-v.length),out=[];
      if(room&&s===0&&play&&lift!=null)out.push(`<button class="slot can" data-do="lay:${l}">Poser ici</button>`);
      else if(room&&s===0&&advice){const w=advice.plans[show].moves.map((m,j)=>[m,j]).filter(([m])=>m.k!=='act'&&m.l===l);out.push(...w.slice(0,room).map(([m,j])=>`<div class="slot goal">${j+1}. ${esc(nm(D.cards[m.i]))}</div>`))}
      if(out.length<room&&!(play&&s===0&&lift!=null)&&!(advice&&s===0&&out.length))out.push(`<button class="slot plus" data-do="more:${s}:${l}" aria-label="Ajouter une carte ${s?'adverse':'à toi'} sur ${esc(place(l))}">+</button>`);
      while(out.length<room)out.push('<div class="slot"></div>');
      return side_([...v,...out],s)};
    return `<div class="loc">${side(1)}<button class="plate ${shut?'shut':''}" data-do="loc:${l}">${shut?'':land(locKey[D.locs[l]])}<i class="${lead<0?'lead':''}" aria-label="Adversaire">${D._.pw[l][1]}</i><b>${shut?(D.g.turn>l?'Quel lieu ?':'Lieu '+(l+1)):esc(n)}</b><span>${shut?(D.g.turn>l?'Touche pour le choisir':'Pas encore révélé'):esc(t)}</span><i class="me ${lead>0?'lead':''}" aria-label="Toi">${D._.pw[l][0]}</i></button>${side(0)}</div>`}).join('')}</div>`}

/* qui a snappé : 0 non, 1 ce tour-ci, 2 avant. Un snap de ce tour ne double la mise qu'au tour suivant. */
function snaps(){const [,n]=D._.cubes,s=D._.snap,both=s[0]&&s[1],now=D.g.now;
  return s.map((x,i)=>!x?0:n===0?2:n===2||!both||(now==null?1:now)===i?1:2)}
function betting(){
  const b=advice.bet,q=(advice.plans[0].q+1)/2,[c,n]=D._.cubes,end=c*2**(n+1),last=D.g.turn>=D._.last,cu=x=>`${x} cube${x>1?'s':''}`,vrai=real(advice.plans[0].q,D._.last-D.g.turn),ev=(vrai/50-1)*end,f=x=>(x<0?'−':'+')+Math.abs(x).toFixed(1).replace('.',',');
  const hot=snaps()[1]===1&&q<(last?.72:D.g.turn+1>=D._.last?.5:.33);                  // un snap tout frais dit qu'il se croit devant : seuils de mises_regle.py, un peu plus prudents
  const [t,x]=hot?['Fuis',`Il vient de snapper : il se croit devant. Quand c'est le cas, tes vraies chances sont bien plus basses que ${vrai} %, d'après des parties IA contre IA. Fuir coûte ${cu(c)}, rester met ${cu(last?end:c*2**n)} en jeu${last?'':' dès le prochain tour'}. Reste seulement si tu penses qu'il bluffe.`]:b.flee?['Fuis',last?`Fuir coûte ${cu(c)}. Rester coûterait ${f(ev).slice(1)} en moyenne, avec ${cu(end)} en jeu.`:n?`Fuir maintenant coûte ${cu(c)}. Au prochain tour, la mise passe à ${c*2**n}.`:`Fuir coûte ${cu(c)}, et la partie semble perdue.`]
    :b.snap?['Snappe',last?`Tu gagnes en moyenne ${f(ev)} cubes sans snapper, et le double si l'adversaire reste.`:'Tu as assez d\'avance pour doubler la mise. S\'il fuit, tu gagnes la mise actuelle.']
    :['Reste, sans snapper',D._.snap[0]?'Tu as déjà snappé, et tes chances suffisent pour rester.':last?`Fuir coûterait ${cu(c)}. Rester vaut ${f(ev)} en moyenne.`:q<.3&&!n?'Tes chances sont faibles, mais fuir au prochain tour coûtera le même prix si personne ne snappe. Attends de voir.':'Tes chances suffisent pour rester, pas pour doubler la mise.'];
  return `<div class="bet ${hot||b.flee||b.snap?'':'calm'}"><h2>${t}</h2><p>${x}</p></div>`}
function hint(){
  if(S.phase==='play')return lift!=null?`Où as-tu posé ${nm(D.cards[lift])} ?`:'Indique ce qui a été joué ce tour, des deux côtés.';
  if(S.todo.length||S.drawn)return `Tour ${D.g.turn}. Complète ce que le moteur ne peut pas savoir.`;
  if(advice)return 'Voilà ce que ferait l\'IA.';
  const miss=[0,1,2].find(l=>D.g.turn>l&&D.locs[l]==='?');
  if(!inZone(0,'h').length)return 'Touche le + de ta main pour y mettre tes cartes.';
  if(miss!=null)return `Touche le lieu ${miss+1} pour dire lequel c'est.`;
  if(![0,1,2].some(l=>inZone(0,l).length+inZone(1,l).length)&&D.g.turn>1)return 'Touche un + du plateau pour y poser les cartes déjà jouées.';
  return 'Quand tout y est, demande le meilleur coup.'}

function results(){
  if(over){const w=over.winner;return `<div class="tnote now"><h2>${w===0?'Gagné !':w===1?'Perdu':'Égalité'}</h2><p>Lieux à la fin : ${over.pw.map(p=>`${p[0]} contre ${p[1]}`).join(', ')}.${over.sure?'':' Le hasard ou une carte cachée peut changer ce résultat.'}</p><button class="big" data-do="wipe">Nouvelle partie</button></div>`}
  if(!advice)return '';
  const P=advice.plans,pc=q=>real(q,D._.last-D.g.turn),raw=q=>Math.round((q+1)*50),near=p=>p.gap*50<Math.max(1.5,2*p.err*50);
  const ties=P.slice(1).filter(near).length,lost=P.every(p=>raw(p.q)<=1),won=P.every(p=>raw(p.q)>=99);
  const head=lost?'L\'IA ne voit aucun coup qui gagne.':won?'Tous ces coups gagnent, d\'après l\'IA.':!ties?P.length>1?'Un coup se détache.':'L\'IA ne voit qu\'un seul coup.':ties===P.length-1?`Ces ${P.length} coups se valent : l'écart est trop petit pour trancher.`:'Les deux premiers coups se valent.';
  return `${advice.bet?betting():''}<h2>Le meilleur coup</h2><p>${head}</p>${P.map((p,i)=>`<button class="plan" data-do="plan:${i}" aria-pressed="${i===show}"><b>${pc(p.q)} %</b><span>${esc(cap(locName(p.x)))}</span><em>${i===0?'chances de gagner estimées':near(p)?'écart trop petit pour trancher':`${Math.max(2,pc(P[0].q)-pc(p.q))} points de moins`}</em></button>`).join('')}
  <p>Touche un plan pour le voir sur le plateau.</p>`}
const cap=s=>s[0].toUpperCase()+s.slice(1);

function after(){                              // ce que le moteur ne peut pas savoir après un tour
  const o=[];
  if(S.drawn)o.push(`<div class="tnote now"><h2>Qu'as-tu pioché ?</h2><p>${S.drawn>1?`Il manque ${S.drawn} cartes. Touche-les`:'Touche ta carte'} parmi celles qui restent dans ton deck.${D._.fog?` Il y a aussi ${D._.fog} carte${D._.fog>1?'s':''} au hasard que personne ne connaît.`:''}</p>${D._.fog?`<button class="big alt" data-do="drewfog">${D.deck.includes('arishem')?'Une carte créée par Arishem':'Une autre carte, venue du hasard'}</button>`:''}<div class="tgrid">${inZone(0,'k').map(([c,i])=>face(c,i).replace(`card:${i}`,`drew:${i}`)).join('')}</div><button class="chip" data-do="nodraw">Je n'ai rien pioché</button></div>`);
  if(S.todo.length)o.push(`<div class="tnote now">${S.todo.map((t,j)=>`<p>${WHAT(t)}</p><div class="opts"><button data-do="name:${j}">Choisir la carte</button><button data-do="skip:${j}">Je ne sais pas</button></div>`).join('')}</div>`);
  if(S.from)o.push(`<div class="tnote"><p>${D.cards.some(c=>c.db)||S.places?.length?'Les cartes entourées en pointillé dépendent du hasard : touche-les pour les corriger. ':''}Compare les puissances avec ta partie, surtout pour les cartes qu'il vient de jouer. Clique sur un chiffre pour le changer.</p>${D.cards.some(c=>c.db)||S.places?.length?'<div class="opts"><button data-do="again">Essayer un autre tirage</button><button data-do="fine">Tout est bon</button></div>':''}</div>`);
  return o.join('')}
const WHAT=t=>t.s===0?'Tu as reçu une carte de l\'adversaire. Laquelle ?':t.z==='x'?'L\'adversaire a défaussé une carte. Laquelle ?':t.z==='g'?'Une carte de l\'adversaire que tu n\'avais pas vue est détruite. Laquelle ?':t.z==='b'?'Une carte de l\'adversaire est bannie. Laquelle ?':`Une carte adverse est arrivée sur ${place(+t.z)}. Laquelle ?`;

function playing(){                            // ce qui s'est joué ce tour
  const li=s=>`<ul class="moves">${steps(s).map(([m,j])=>`<li><span>${esc(said(m))}</span><button data-do="drop:${j}" aria-label="Enlever ${esc(said(m))}">×</button></li>`).join('')||'<li><span>Rien pour l\'instant</span></li>'}</ul>`,t=D.g.turn;
  return `<div class="tnote"><h2>Tour ${t} : que s'est-il passé ?</h2><p>Dans l'ordre où les cartes ont été jouées.</p><div class="halves"><div><h3>Toi</h3>${li(0)}<p>Touche une carte de ta main puis un lieu. Touche une carte du plateau pour la déplacer ou l'activer.</p></div>
  <div><h3>L'adversaire</h3>${li(1)}<button class="big alt" data-do="foe">Ajouter une carte qu'il a jouée</button></div></div>
  ${t<3&&D.locs[t]==='?'?`<h3>Le lieu ${t+1} révélé juste après</h3><button class="big alt" data-do="next">${S.next==='?'?'Choisir ce lieu':esc(LOCS[locKey[S.next]][0])}</button>`:''}</div>
  <div class="tgo"><button class="big go" data-do="solve">${t>=D._.last?'Voir le résultat':'Passer au tour '+(t+1)}</button><button class="big alt" data-do="edit">Revenir à la saisie</button></div>`}

const LIMITS=['La vraie main et le vrai deck de l\'adversaire : l\'IA les imagine à partir des cartes que tu as saisies et des decks connus.',
'Les effets sur les cartes qu\'il cache : Iceman, Scorpion, Leech ou Spider-Ham sur sa main, Zabu ou Mister Negative chez lui. Quand il joue la carte, corrige sa puissance.',
'L\'ordre d\'arrivée des cartes : je prends l\'ordre dans lequel tu les ajoutes. Il compte pour les effets de fin de tour.',
'Une carte de ton deck volée sans être montrée, par Cable par exemple : elle reste comptée dans ton deck.',
'Les bonus reçus par toute sa main, avec Wakandan Embassy par exemple : corrige la puissance de ses cartes quand il les joue.',
'La carte de ton deck qui sera piochée.',
'Ce que l\'adversaire pense de sa partie : le conseil pour snapper ou fuir vient de tes chances et de la mise, pas de ses réactions.',
`${PLAY.length-271} cartes et 126 lieux récents que l'IA joue sans les avoir appris : son avis y est moins sûr.`];
function draw(){paint();const e=$('pen');if(e){e.focus({preventScroll:true});e.select()}}
function paint(){
  document.body.classList.toggle('tut',mode==='tut');
  for(const b of $('modes').children)b.setAttribute('aria-pressed',b.dataset.mode===mode);
  const t=$('tut');if(mode!=='tut')return;
  t.classList.toggle('on2',!!D);
  if(!D){t.innerHTML=`<div class="tnote" style="max-width:760px"><h2>Quel est le meilleur coup ?</h2><p>Recopie ici une partie, à n'importe quel tour. L'IA te dit quoi jouer et avec quelles chances de gagner. Tu peux ensuite suivre la partie tour par tour.</p>
    <div class="tgo"><button class="big go" data-do="deck">Choisir mon deck</button>${window.DUEL.game()?'<button class="big" data-do="mine">Reprendre ma partie contre l\'IA</button>':''}<button class="big alt" data-do="demo">Voir un exemple</button>${back.length?'<button class="big alt" data-do="undo">Annuler</button>':''}</div></div>`;return}
  const g=D.g,_=D._,play=S.phase==='play',played=new Set(play?S.moves.filter(m=>m.k==='play'&&m.i!=null).map(m=>m.i):[]);
  const v=Object.keys(DECKS).find(k=>DECKS[k].join()===D.deck.join())||own().find(d=>d.cards.join()===D.deck.join())?.id;
  const notes=D.notes.filter(n=>!S.drawn||!n.startsWith('Il reste'));
  t.innerHTML=`<div>
  ${play?'':`<div class="tbar"><div>Mon deck<button class="box" data-do="deck">${v?faces(v,2):'<span class="strip dice">12</span>'}<span>${v?esc(nameOf(v)):'Mes 12 cartes'}</span></button></div>
    <div>Tour<br>${num('turn',g.turn,1,_.last)}</div><div>Mon énergie<br>${num('energy',_.energy,0,30)}</div>
    <div>Révèle en premier<br><span class="two"><button data-do="prio:0" aria-pressed="${_.prio===0}">Moi</button><button data-do="prio:1" aria-pressed="${_.prio===1}">Lui</button></span></div></div>`}
  ${play?'':`<div class="tbar"><div>Mise<br><b class="stake">${_.cubes[0]} cube${_.cubes[0]>1?'s':''}</b></div>${[['J\'ai snappé',0],['Il a snappé',1]].map(([l,s])=>`<div>${l}<br><span class="two">${['Non','Ce tour','Avant'].map((x,v)=>`<button data-do="snapped:${s}:${v}" aria-pressed="${snaps()[s]===v}">${x}</button>`).join('')}</span></div>`).join('')}<div class="tip">À la fin, la partie vaut ${_.cubes[0]*2**(_.cubes[1]+1)} cubes si personne d'autre ne snappe.</div></div>`}
  ${play?'':`<div class="chips"><h2>L'adversaire</h2><span>Main</span>${num('hand1',_.hand1,0,7,'Cartes dans sa main')}<span>Deck</span>${num('deck1',_.deck1,0,30,'Cartes dans son deck')}${chip(1,'x','Défaussées')}${chip(1,'g','Détruites')}${chip(1,'b','Bannies')}${chip(1,'h','Vues puis cachées')}</div>`}
  ${board()}
  ${play?'':'<p class="tip">Clique sur le chiffre d\'une carte pour changer sa puissance. Entrée valide, Tab passe à la carte suivante.</p>'}
  <div id="tsay" role="status">${esc(hint())}</div>
  <div class="chips"><h2>Ma main</h2>${play?'':chip(0,'k','Mon deck')}${play?'':chip(0,'x','Défaussées')+chip(0,'g','Détruites')+chip(0,'b','Bannies')+'<button class="chip" data-do="extra">Compteurs et effets</button>'}</div>
  <div class="th">${inZone(0,'h').filter(([,i])=>!played.has(i)).map(([c,i])=>face(c,i,!play)).join('')}${play||inZone(0,'h').length>=7?'':'<button class="slot plus" data-do="more:0:h" aria-label="Ajouter une carte à ma main">+</button>'}</div>
  ${play?'':after()}
  ${play?playing():`<div class="tgo"><button class="big go" data-do="think" ${busy||over?'disabled':''}>${wait?'L\'IA réfléchit…':'Quel est le meilleur coup ?'}</button><button class="big" data-do="play" ${busy?'disabled':''}>Le tour est joué : le noter</button></div>`}
  <div class="tgo"><button class="big alt" data-do="undo" ${back.length?'':'disabled'}>Annuler</button><button class="big alt" data-do="wipe">Tout effacer</button>${play||!window.DUEL.game()?'':'<button class="big alt" data-do="mine">Reprendre ma partie contre l\'IA</button>'}</div>
  </div><div>
  <div id="tres" class="tres" style="display:grid;gap:10px">${results()}</div>
  ${notes.length?`<div class="tnote"><h2>À savoir</h2><ul>${notes.map(n=>`<li>${esc(locName(n))}</li>`).join('')}${_.tie&&g.prio==null?'<li>Personne ne mène : dis qui révèle en premier.</li>':''}</ul></div>`:_.tie&&g.prio==null&&g.turn>1&&!play?'<div class="tnote"><p>Personne ne mène : dis qui révèle en premier.</p></div>':''}
  ${S.log.length?`<details open><summary>Ce qui s'est passé au tour ${over?g.turn:g.turn-1}</summary><div id="tlog">${S.log.map(x=>`<p>${esc(locName(x))}</p>`).join('')}</div></details>`:''}
  <details><summary>Ce que le tuteur ne sait pas</summary><ul>${LIMITS.map(x=>`<li>${x}</li>`).join('')}</ul></details>
  </div>`}

/* ---- fenêtres ---- */
const dlg=$('tdlg');let redo=null;             // redo : redessine la fenêtre ouverte après un changement
function open(title,sub,body,f){
  const top=dlg.open?dlg.lastElementChild?.scrollTop:0,same=f&&f===redo;redo=f||null;
  dlg.innerHTML=`<header><h2 id="tdt">${title}</h2><button class="big" data-do="close">Terminé</button>${sub?`<p>${sub}</p>`:''}</header><div tabindex="-1">${body}</div>`;
  if(!dlg.open)dlg.showModal();if(same)dlg.lastElementChild.scrollTop=top}
const close=()=>{redo=null;if(dlg.open)dlg.close()};
dlg.addEventListener('close',()=>{redo=null});
dlg.addEventListener('click',e=>{if(e.target===dlg)close()});

/* choisir une carte : d'abord les plus probables, puis toutes, avec une recherche */
let P=null;
const TOKENS=CARDS.map((c,i)=>i).filter(i=>i&&CARDS[i][5]&&!CARDS[i][0].startsWith('Evolved ')).sort((a,b)=>CARDS[a][0].localeCompare(CARDS[b][0],'fr'));
function picker(o){                            // {title, sub(), groups:()=>[[titre, cartes]], pick(clé), all}
  P=o;open(o.title,'<span id="psub"></span>',`${o.extra||''}<label for="pfind">Chercher par nom ou par effet<input id="pfind" type="search" autocomplete="off" placeholder="Wong, pioche…"></label><div id="plist" style="display:grid;gap:10px"></div>`);
  $('pfind').oninput=list;$('pfind').onkeydown=e=>{if(e.key==='Enter')$('plist').querySelector('[data-c]')?.click()};
  list();if(matchMedia('(pointer:fine)').matches)$('pfind').focus()}
function list(){
  const f=flat($('pfind').value.trim()),hit=i=>flat(CARDS[i][0]).includes(f),eff=i=>!hit(i)&&flat(CARDS[i][1]).includes(f);
  $('psub').textContent=P.sub?.()||'';
  let g=P.pool?[['Capacités Continu',P.pool]]:P.groups();if(P.all!==false)g=[...g,[P.rest||'Toutes les cartes',PLAY],['Cartes créées par des effets',TOKENS]];
  const seen=new Set;
  if(f){const u=[...new Set(g.flatMap(x=>x[1]))],s=i=>flat(CARDS[i][0]).startsWith(f)?0:1;g=[['',u.filter(hit).sort((a,b)=>s(a)-s(b))],['Dans le texte de la carte',f.length>2?u.filter(eff):[]]]}
  $('plist').innerHTML=g.map(([t,l])=>[t,l.filter(i=>!seen.has(i)&&seen.add(i))]).filter(x=>x[1].length).map(([t,l])=>`${t?`<h3>${t}</h3>`:''}<div class="tgrid">${l.map(i=>tile(i)).join('')}</div>`).join('')||'<p>Aucune carte ne porte ce nom.</p>'}
const mineLeft=()=>inZone(0,'k').filter(([c])=>c.d).map(([c])=>cardOf(c));
const ZN={h:'ta main',k:'ton deck',x:'les cartes défaussées',g:'les cartes détruites',b:'les cartes bannies'};
/* ajouter des cartes quelque part, plusieurs à la suite */
function adder(s,z){
  const at=/\d/.test(z),name=at?place(+z):s?ZN[z].replace('ta main','sa main ou son deck'):ZN[z],max=z==='h'&&!s?7:at?4:99,n=()=>inZone(s,z).length;
  const ari=!s&&D.deck.includes('arishem');
  picker({rest:ari?'Créées par Arishem : toutes les autres cartes':'',extra:ari?`<div class="opts"><button data-do="toall">Une carte créée par Arishem</button></div>`:'',title:s?`Adversaire : ${esc(name)}`:z==='h'?'Ma main':`Moi : ${esc(name)}`,
    sub:()=>`${n()?`Déjà ${n()} : ${inZone(s,z).map(([c])=>nm(c)).join(', ')}. `:''}Touche chaque carte à ajouter.${ari?' Pour une carte hors de ton deck, cherche son nom.':''}`,
    groups:()=>s?[[D.cards.some(c=>c.s===1&&c.d)?'Probables, d\'après ce qu\'il a montré':'Souvent jouées',likely()]]:[...(z==='h'?[]:[['Dans ma main',inZone(0,'h').map(([c])=>cardOf(c))]]),['Dans mon deck',mineLeft()]],
    async pick(k){let msg='';if(await change(d=>{msg=add(d,s,at?+z:z,k)})){if(n()>=max)close();else{$('pfind').value='';list()}toast(msg||`${CARDS[byKey[k]][0]} ajoutée.`)}}})}
/* ce qu'un lieu a déjà fait : effet par joueur, ou une fois pour toute la partie */
const EACH=['aunt_mays','black_vortex','castle_zemo','crimson_citadel','krakoa','ottos_lab','vormir'],ONCE=['raft','white_hot_room','sacred_timeline','abbey'];
const lu=()=>(D.g.lu||'0.0.0.0.0.0').split('.').map(Number);
function done(l){
  const k=D.locs[l],v=lu(),b=(s,t,on)=>`<button data-do="used:${l}:${s}" aria-pressed="${!!on}">${t}</button>`;
  return EACH.includes(k)?b(0,'J\'ai déjà joué ici : effet utilisé',v[2*l])+b(1,'Il a déjà joué ici : effet utilisé',v[2*l+1])
    :ONCE.includes(k)?b(0,'Quelqu\'un l\'a déjà obtenu',v[2*l])
    :k==='brooklyn_bridge'?b(0,'J\'y ai joué au tour précédent',v[2*l]&&v[2*l]===D.g.turn-1)+b(1,'Il y a joué au tour précédent',v[2*l+1]&&v[2*l+1]===D.g.turn-1):''}
function locs(l,f){
  const all=()=>LOCS.map((x,i)=>i).filter(i=>i).sort((a,b)=>LOCS[a][0].localeCompare(LOCS[b][0],'fr'));
  const st=D.locs[l]!=='?'&&S.phase!=='play'?done(l):'';
  open(st?esc(place(l)):`Lieu ${l+1}`,'',`${st?`<div class="opts">${st}</div><h3>Changer ce lieu</h3>`:''}<label for="lfind">Chercher un lieu<input id="lfind" type="search" autocomplete="off" placeholder="Wakanda, détruit…"></label><div class="lgrid" id="llist"></div>`);
  const go=()=>{const q=flat($('lfind').value.trim());$('llist').innerHTML=(q?'':'<button data-loc="?"><b>Pas encore révélé</b></button>')+all().filter(i=>flat(LOCS[i][0]+' '+LOCS[i][1]).includes(q)).sort((a,b)=>q?flat(LOCS[b][0]).includes(q)-flat(LOCS[a][0]).includes(q):0).map(i=>`<button data-loc="${LOCS[i][2]}"><b>${esc(LOCS[i][0])}</b>${esc(LOCS[i][1])}</button>`).join('')||'<p>Aucun lieu ne porte ce nom.</p>'};
  $('lfind').oninput=go;$('lfind').onkeydown=e=>{if(e.key==='Enter')$('llist').querySelector('button')?.click()};
  $('llist').onclick=e=>{const b=e.target.closest('[data-loc]');if(b){close();f(b.dataset.loc)}};go();if(matchMedia('(pointer:fine)').matches)$('lfind').focus()}
function decks(){
  open('Mon deck','Touche le deck avec lequel tu joues.',`<div class="tgo"><button class="big alt" data-do="build">Composer mes 12 cartes</button></div><label for="kfind">Chercher un deck, ou une carte qu'il contient<input id="kfind" type="search" autocomplete="off" placeholder="Thanos, Carnage…"></label><div id="klist" style="display:grid;gap:10px"></div>`);
  const go=()=>{const f=flat($('kfind').value.trim()),hit=v=>!f||flat(nameOf(v)).includes(f)||deckOf(v).some(k=>flat(CARDS[byKey[k]][0]).includes(f));
    $('klist').innerHTML=[['Mes decks',own().map(d=>d.id)],...Object.entries(FAMILIES)].map(([n,l])=>[n,l.filter(hit)]).filter(x=>x[1].length).map(([n,l])=>`<h3>${n}</h3><div class="tgrid" style="grid-template-columns:repeat(auto-fill,minmax(160px,1fr))">${l.map(v=>`<button class="deck" data-pick="${esc(v)}">${faces(v,4)}<b>${esc(nameOf(v))}</b></button>`).join('')}</div>`).join('')||'<p>Aucun deck trouvé.</p>'};
  $('kfind').oninput=go;$('klist').onclick=e=>{const b=e.target.closest('[data-pick]');if(b){close();useDeck(deckOf(b.dataset.pick))}};go()}
async function useDeck(cards){
  if(D)return change(d=>{d.deck=[...cards];d.cards=d.cards.filter(c=>c.s===1||(c.z!=='k'&&!c.o)).map(c=>{if(c.s===0&&c.os==null){if(cards.includes(c.d))delete c.cr;else c.cr=1}return c})});
  back.push(JSON.stringify({D:null,S}));D={g:{turn:1},deck:[...cards],locs:['?','?','?'],cards:[]};S=fresh();
  if(!await change(()=>{},{keep:false})){D=null;draw()}}
const fresh=()=>({phase:'edit',moves:[],next:'?',todo:[],drawn:0,seed:0,log:[],from:null});

/* une carte : sa puissance, son état, et où elle est */
const SPELL=['Demon','pioche 2','à droite','+2','change lieu','copie','double Nico'];
const NEXT={forge:0,shuri:0,zero:0,ironfist:0,arana:0,lockjaw:0,maverick:0,stick:0,nicominoru:0,grapplearrow:0};           // « ta prochaine carte »
const COPIES=['mystique','rogue','absorbingman','doctordoomdoomsday','ironlad','copycat','prodigy','hulkling','ssfs','symbiotespiderman','roguescion','firehair','kang','magus','chameleon','superadaptoid'];
const has=k=>D.deck.includes(k)||D.cards.some(c=>c.d===k||c.t===k);
let at=-1;
function sheet(i){
  const c=D.cards[i];if(!c)return close();at=i;
  if(c.hid)return open('Carte cachée','Une carte adverse face cachée jusqu\'à la fin de la partie.',`<div class="dests"><button data-do="known">Je sais laquelle c'est</button><button data-do="rm">L'enlever</button></div>`);
  const k=cardOf(c),[n,t]=CARDS[k],tx=T(c.t||c.d),on=typeof c.z==='number',mine=c.s===0,o=[],plus=[],b=(id,l,v)=>`<button data-do="flag:${id}" aria-pressed="${!!v}">${l}</button>`,turn=D.g.turn;
  if(S.phase==='play'){
    const to=[0,1,2].filter(l=>l!==c.z);
    return open(esc(n),esc(tx||'Sans capacité'),on?`<h3>Ce tour-ci, cette carte…</h3><div class="dests">${to.map(l=>`<button data-do="mv:${l}">se déplace vers ${esc(place(l))}</button>`).join('')}${tx.includes('Activation')?'<button data-do="act">s\'active</button>':''}</div>`:'')}
  if(on){
    if(tx.includes('Activation')||tx.startsWith('Objectif')||['negasonic','blackknight'].includes(c.d))o.push(b('used',tx.startsWith('Objectif')?'Objectif déjà accompli':c.d==='negasonic'?'A déjà détruit une carte':c.d==='blackknight'?'A déjà créé son Ebony Blade':'Activation déjà utilisée',c.used));
    if(mine)o.push(b('roam','Peut se déplacer ce tour',c._mv?.length||c.roam===turn));
    if(tx)o.push(b('sil','Capacité retirée',c.sil));
    if((c.t||c.d) in NEXT)o.push(b('next','Son effet attend la prochaine carte',(D.g['fx'+c.s]||'').split(',').some(x=>x.startsWith((c.t||c.d)+':'))));
    if(['hawkeye','rescue','jessicajones','arrow'].includes(c.t||c.d))o.push(b('prev','Jouée au tour précédent',c.mark===turn-1));
    if(['htfs','thingfs'].includes(c.t||c.d))o.push(b('once','Son effet unique a déjà servi',c.n));
    if(has('galactusfs'))o.push(b('her','C\'est le héraut de Galactus',c.her));
    (['mystique','absorbingman','taskmaster','ghostspider','frigga','manspider','blink','aero'].some(has)?o:plus).push(b('last',mine?'C\'est ma dernière carte jouée':'C\'est sa dernière carte jouée',c._last));
    plus.push(b('zz',mine?'Cachée jusqu\'à la fin (Supergiant)':'Cachée jusqu\'à la fin, je ne la connais pas',c.zz));
  }else if(tx)plus.push(b('sil','Capacité retirée',c.sil));
  if(mine&&D.deck.includes('zombiegalacti')&&!c.cr)o.push(b('ch','Choisie par Zombie Galacti',c.ch||c._ch));
  if(mine&&D.deck.includes('arishem')&&c.cr)o.push(b('ar','Créée par Arishem',c.ar));
  if(mine&&D.deck.includes('sinistersix')&&!c.cr)plus.push(b('evil','Carte EVIL de Sinister Six',c._ev));
  if(c.z==='h'&&mine&&/ondée ce tour|Quickdraw|pioch/.test(tx)||c.d==='thanosff')plus.push(b('quick','Piochée ce tour-ci',c.quick===turn));
  if(mine&&has('victoriahand'))o.push(b('gift','Créée dans ma main (Victoria Hand)',c.gift));
  if(!CARDS[k][5])plus.push(b('cr','Copie, ou créée par un effet',c.cr));
  if(mine&&!c.cr&&D.locs.includes('sacred_timeline'))o.push(b('op','Dans ma main de départ',c.op));
  if(c.z==='x'&&D.locs.includes('sanctum_infinitum'))o.push(b('held','Défaussée par Sanctum Infinitum',c.held));
  if(on&&!c.cr)plus.push(b('os',mine?'Vient du deck adverse':'Vient de mon deck',c.os!=null));
  const val=(id,l,v)=>`<div class="line"><span>${l}</span><span class="num"><button data-do="step:${id}:-1" aria-label="Moins">−</button><input id="v_${id}" inputmode="numeric" value="${v}" aria-label="${l}"><button data-do="step:${id}:1" aria-label="Plus">+</button></span></div>`;
  const D0=mine?[['h','Ma main'],[0,place(0)],[1,place(1)],[2,place(2)],['x','Défaussées'],['g','Détruites'],['b','Bannies'],['k','Mon deck']]:[[0,place(0)],[1,place(1)],[2,place(2)],['x','Défaussées'],['g','Détruites'],['b','Bannies'],['h','Sa main ou son deck']];
  const copy=COPIES.includes(c.d)?`<div class="line"><span>Texte copié : <b>${c.t&&c.t!==c.d?esc(CARDS[byKey[c.t]][0]):'aucun'}</b></span><span class="opts"><button data-do="copy">Choisir</button>${c.t&&c.t!==c.d?'<button data-do="uncopy">Aucun</button>':''}</span></div>`:'';
  open(esc(n),'',`<div class="cardhead" style="--k:${KIND(t)}"><div class="art">${burst(k)}</div><p>${esc(t&&t!=='jeton'?t:'Sans capacité')}</p></div>
    ${val('p','Puissance affichée',c._p)}${on?'':val('c','Coût affiché',c._c)}${copy}${(c.t||c.d)==='redonslaught'?`<div class="line"><span>Ses 3 capacités</span><span class="opts">${[0,1,2].map(j=>`<button data-do="trio:${j}">${trio(c)[j]?esc(CARDS[trio(c)[j]][0]):'Choisir'}</button>`).join('')}</span></div>`:''}
    ${c.d==='nicominoru'?`<h3>Son sort${on?'':' du moment'}</h3><div class="opts">${SPELL.map((s,j)=>`<button data-do="spell:${j+1}" aria-pressed="${c.sp===j+1}">${s}</button>`).join('')}</div>`:''}
    ${o.length?`<div class="opts">${o.join('')}</div>`:''}
    <h3>La mettre ailleurs</h3><div class="dests">${D0.filter(x=>x[0]!==c.z).map(([z,l])=>`<button data-do="to:${z}">${esc(cap(l))}</button>`).join('')}<button data-do="rm">${mine?'L\'enlever':'Jamais vue : l\'enlever'}</button></div>
    ${plus.length?`<details><summary>Cas particuliers</summary><div class="opts" style="margin-top:8px">${plus.join('')}</div></details>`:''}`,reSheet);
  for(const id of ['p','c']){const e=$('v_'+id);if(e){e.onchange=()=>set(id,e.value);e.onfocus=()=>e.select()}}}
const trio=c=>[1,1000,1e6].map(k=>Math.floor((c.trio||0)/k)%1000);
const reSheet=()=>sheet(at);
async function set(id,v){v=parseInt(String(v).replace('−','-'),10);if(Number.isNaN(v))return sheet(at);
  await change(d=>{d.cards[at][id]=v;delete d.cards[at].db});sheet(at)}
/* change la carte ouverte, sans perdre sa place dans la liste */
async function tweak(f){if(await change(d=>{delete d.cards[at].db;f(d.cards[at],d)}))sheet(at)}
function flag(id){
  const turn=D.g.turn,v=D.cards[at];
  tweak((c,d)=>{
    const tog=k=>{if(c[k])delete c[k];else c[k]=1};
    if(id==='roam'){if(v._mv?.length||c.roam===turn){delete c.roam;c.moved=1;if((c.t||c.d)==='spidermanbnd')c.n=2}else{c.roam=turn;delete c.moved}}
    else if(id==='next'){const k='fx'+c.s,key=c.t||c.d,l=(d.g[k]||'').split(',').filter(Boolean),r=l.filter(x=>!x.startsWith(key+':'));if(r.length===l.length)r.push(`${key}:${key==='shuri'||key==='grapplearrow'?c.z:key==='maverick'?v._p:key==='nicominoru'?c.sp||4:0}`);if(key==='nicominoru'&&!c.sp)c.sp=4;if(r.length)d.g[k]=r.join(',');else delete d.g[k]}
    else if(id==='prev'){if(c.mark===turn-1){delete c.mark;delete c.n}else{c.mark=turn-1;c.n=1}}
    else if(id==='once')tog('n');
    else if(id==='last'){for(const x of d.cards)if(x.s===c.s)delete x.last;if(!v.last)c.last=1;delete d.g['nolast'+c.s]}
    else if(id==='her'){const w=c.her;for(const x of d.cards)if(x.s===c.s)delete x.her;if(!w)c.her=1}
    else if(id==='zz'){if(c.zz)delete c.zz;else{c.zz=1;if(c.s===1){for(const k of Object.keys(c))if(!['s','z','zz'].includes(k))delete c[k];c.hid=1}}}
    else if(id==='ch'){if(!d.cards.some(x=>x.ch))for(const x of d.cards)delete x.ch;tog('ch')}
    else if(id==='evil'){if(v._ev)c.evil=0;else c.evil=typeof c.z==='number'?2:1}
    else if(id==='quick'){if(c.quick===turn)delete c.quick;else c.quick=turn}
    else if(id==='os'){if(c.os!=null)delete c.os;else{c.os=1-c.s;const j=d.cards.findIndex(x=>x!==c&&x.s===0&&x.z==='k'&&x.d===c.d);if(c.os===0&&j>=0){d.cards.splice(j,1);if(j<at)at--}}}
    else tog(id)})}

/* compteurs : d'abord ceux qui servent à une carte de cette partie */
const COUNT=[['lostx','Cartes détruites en tout',['death','knull','wildchild','fantomex','deadpool'],'lost'],['discx','Cartes défaussées en tout',['morbius','wildchild','fantomex','apocalypse','stature'],'disc'],
  ['last','Cartes jouées au tour précédent',['sasquatch','infinaut']],['unsp','Énergie non dépensée au tour précédent',['shehulk']],['moved','Déplacements depuis le début',['hydrastomper']],
  ['made','Coût total des cartes créées qui ont été jouées',['gambithod']],['maden','Cartes créées qui ont été jouées',['granddesign','merlinavalon']],['full','Tours où toute l\'énergie a été dépensée',['speed','wiccan']],['thief','Cartes qui ont volé de la puissance',['deaconfrost']],
  ['virus','Techno-Organic Virus joués',['virus','infection']],['max','Énergie en plus à chaque tour',['electro','corvusglaive','havok']]];
const NOW=[['wave','Wave a été jouée au tour précédent',['wave'],t=>t],['sandman','Sandman a été joué au tour précédent',['sandman'],t=>t],['veil','Supergiant a été jouée au tour précédent',['supergiant'],t=>t],['mute','Snowguard Hawk a été jouée au tour précédent',['snowhawk','snowguard'],t=>t],['mt','Une carte s\'est déplacée au tour précédent',['miles','prowler'],t=>t-1]];
NOW.push(['judge1','L\'adversaire a Arishem : 12 cartes au hasard de plus',['arishem'],()=>1]);
const WHERE=[['cloak','Cloak, joué au tour précédent : on peut se déplacer vers',['cloak']],['loose','Incursion Event, joué au tour précédent : on peut partir de',['incursion']]];
function extra(){
  const g=D.g,row=([k,l,,d])=>[0,1].map(s=>{const v=(d?D._[d][s]:g[k+s])||0;return `<div class="line"><span>${s?'Lui':'Moi'} : ${l.toLowerCase()}</span>${num(`cnt:${k}:${s}`,v,k==='max'?-9:0,99,l)}</div>`}).join('');
  const now=([k,l,,f])=>`<button data-do="now:${k}" aria-pressed="${g[k]===f(g.turn)}">${l}</button>`,wh=([k,l])=>`<div class="line"><span>${l}</span><span class="opts">${[0,1,2].map(i=>`<button data-do="where:${k}:${i}" aria-pressed="${g[k+'t']===g.turn&&g[k+'l']===i}">${esc(place(i))}</button>`).join('')}</span></div>`;
  const split=(l,f)=>[l.filter(x=>x[2].some(has)).map(f).join(''),l.filter(x=>!x[2].some(has)).map(f).join('')];
  const [a,b]=split(COUNT,row),[c,d]=split(NOW,now),[e,f]=split(WHERE,wh),fx=[0,1].flatMap(s=>(g['fx'+s]||'').split(',').filter(Boolean).map((x,j)=>`<div class="line"><span>${s?'Lui':'Moi'} : l'effet de ${esc(CARDS[byKey[x.split(':')[0]]][0])} attend la prochaine carte</span><span class="opts"><button data-do="unfx:${s}:${j}">Enlever</button></span></div>`));
  const sh=(String(g.shots0??'').match(/\d/g)||[]).map(Number),shot=D.deck.includes('thanosff')?`<h3>Tirs chargés de Thanos, dans l'ordre</h3><div class="opts">${SHOTS.map(([n,t],i)=>`<button data-do="shot:${i}" aria-pressed="${sh.includes(i)}" title="${esc(t)}">${sh.includes(i)?sh.indexOf(i)+1+'. ':''}${n}</button>`).join('')}</div>`:'';
  open('Compteurs et effets','Seulement si ta partie en a besoin. Le reste est déjà calculé.',`${shot}${a||c||e||fx.length?`<h3>Utiles pour cette partie</h3>${fx.join('')}${a}${c?`<div class="opts">${c}</div>`:''}${e}`:shot?'':'<p>Aucune carte de cette partie n\'en a besoin.</p>'}
    <details><summary>Tous les autres</summary><div style="display:grid;gap:10px;margin-top:8px">${b}<div class="opts">${d}</div>${f}</div></details>`,extra)}

function pile(s,z){
  const l=inZone(s,z),t=s?{x:'Défaussées par l\'adversaire',g:'Cartes détruites de l\'adversaire',b:'Cartes bannies de l\'adversaire',h:'Vues, puis de nouveau cachées'}[z]:{k:'Mon deck : ce qui reste',x:'Mes cartes défaussées',g:'Mes cartes détruites',b:'Mes cartes bannies'}[z];
  if(!l.length&&z!=='k')return adder(s,z);
  open(t,z==='k'?`Ce sont les cartes que tu n'as mises nulle part. Touche une carte pour la déplacer.${D._.fog?` Il reste aussi ${D._.fog} carte${D._.fog>1?'s':''} au hasard, inconnue${D._.fog>1?'s':''}.`:''}`:z==='h'?'Dans sa main ou dans son deck, par exemple une carte revenue en main.':'Touche une carte pour la corriger.',`${z==='k'?'':`<div class="tgo"><button class="big go" data-do="more:${s}:${z}">Ajouter des cartes</button></div>`}<div class="tgrid">${l.map(([c,i])=>face(c,i)).join('')||'<p>Vide.</p>'}</div>`)}

/* ---- réfléchir, et avancer ---- */
async function think(){
  if(busy)return;busy=true;wait=1;advice=null;lift=null;draw();
  try{const r=await ask('conseil 400',D);if(r.err)toast(r.err,true);else{const {plans,bet,...d}=r;D=d;advice={plans,bet};show=0}}
  catch(e){console.error(e);toast('L\'IA n\'a pas pu réfléchir sur cette situation.',true)}
  busy=false;wait=0;draw();
  if(advice)(innerWidth<1000?$('tres'):$('tut')).scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'})}
function startPlay(){
  back.push(JSON.stringify({D:bare(D),S}));lift=null;
  S={...S,phase:'play',moves:advice?advice.plans[show].moves.map(m=>({...m})):[],next:'?',drawn:0,todo:[],from:null};advice=null;save();draw()}
const lines=()=>[...S.moves.map(m=>`m s=${m.s} k=${m.k} l=${m.l||0}${m.i!=null?` i=${m.i}`:m.d?` d=${m.d}`:''}`),`next ${S.next}`,`seed ${S.seed}`];
async function solve(){
  if(busy)return;busy=true;const old=JSON.stringify({D:bare(D),S});
  try{
    const from={D:bare(D),S:{...S,from:null}},r=await ask('tour',D,lines());
    if(r.err){toast(cap(r.err.replace(/@(\d+)@/g,(_,i)=>LOCS[i][0])),true);return}
    back.push(old);
    if(r.done){over=r;S={...fresh(),log:r.log};return}
    const {drawn,todo,locDoubt,log,...d}=r;for(const c of d.cards)if(c._doubt)c.db=1;
    D=d;S={...fresh(),drawn,todo,log,places:locDoubt,seed:S.seed,from}
  }catch(e){console.error(e);toast('Le moteur n\'a pas pu résoudre ce tour. Vérifie les cartes indiquées.',true)}
  finally{busy=false;lift=null;save();draw()}}
const move=m=>{back.push(JSON.stringify({D:bare(D),S}));S={...S,moves:[...S.moves,m]};lift=null;close();save();draw()};
const full=(s,l)=>inZone(s,l).filter(([,i])=>!S.moves.some(m=>m.i===i&&m.k==='move')).length+S.moves.filter(m=>m.s===s&&m.l===l&&m.k!=='act').length>=4;
function foe(l){                               // une carte qu'il a jouée ce tour
  picker({l,extra:'<button class="chip" data-do="hidden">Elle est restée face cachée</button>',title:'Quelle carte a-t-il jouée ?',sub:()=>l!=null?`Sur ${place(l)}.`:'',groups:()=>[['Vues, puis de nouveau cachées',inZone(1,'h').map(([c])=>cardOf(c))],['Probables, d\'après ce qu\'il a montré',likely()]],
    pick(k){
      if(l!=null)return move({s:1,k:'play',d:k,l});
      open(`Où a-t-il joué ${esc(CARDS[byKey[k]][0])} ?`,'',`<div class="dests">${[0,1,2].map(x=>`<button data-do="there:${k}:${x}" ${full(1,x)?'disabled':''}>${esc(cap(place(x)))}</button>`).join('')}</div>`)}})}

const DEMO={g:{turn:5},deck:DECKS.zoo||Object.values(DECKS)[0],locs:['xandar','kamar_taj','wakanda'],cards:[]};
async function demo(){
  const k=DEMO.deck.map(k=>byKey[k]).sort((a,b)=>CARDS[a][2]-CARDS[b][2]).filter(i=>/^(Continu|$)/.test(CARDS[i][1])||CARDS[i][1].startsWith('Rév')).map(i=>CARDS[i][4]);
  back.push(JSON.stringify({D:null,S}));D=clone(DEMO);S=fresh();
  D.cards=[...k.slice(0,4).map((d,i)=>({s:0,z:i%3,d})),...k.slice(-4).map(d=>({s:0,z:'h',d})),{s:1,z:0,d:'wong'},{s:1,z:1,d:'captain'},{s:1,z:2,d:'colossus'}];
  if(await change(()=>{},{keep:false}))toast('Un exemple au tour 5. Touche ce que tu veux pour le modifier.');else D=null;draw()}

/* ma partie contre l'IA, telle que je la vois au début du tour : ni sa main ni son deck n'y sont */
async function mine(){
  const g=window.DUEL.game();if(!g||busy)return;if(g.busy)return toast('Attends la fin de l\'animation du tour.',true);
  const r=await cmd('tuteur partie '+g.deck.join(','));if(r.err)return toast(r.err,true);
  back.push(JSON.stringify({D:D&&bare(D),S}));D=r;S=fresh();advice=null;over=null;pen=null;
  if(mode!=='tut'){mode='tut';store.set('mode',mode)}
  save();draw();toast('Ta partie est reprise au début du tour. L\'IA ne voit que ce que tu vois.')}
const DO={
  deck:decks,demo,undo,think,play:startPlay,solve,extra,close(){close()},build(){close();openBuilder(true);$('builder').scrollIntoView()},
  wipe(){if(D)back.push(JSON.stringify({D:bare(D),S}));D=null;S=fresh();advice=null;over=null;lift=null;save();draw();toast('Tout est effacé. « Annuler » le fait revenir.')},
  turn:v=>change(d=>{d.g.turn+=+v;for(const k of ['energy','hand1','deck1','prio'])delete d.g[k]}),
  energy:v=>change(d=>{d.g.energy=D._.energy+ +v}),
  hand1:v=>change(d=>{d.g.hand1=D._.hand1+ +v;if(d.g.deck1!=null)d.g.deck1=Math.max(0,d.g.deck1- +v)}),
  deck1:v=>change(d=>{d.g.deck1=D._.deck1+ +v;d.g.hand1=D._.hand1}),
  prio:v=>change(d=>{d.g.prio=+v}),
  snapped:(s,v)=>change(d=>{const a=snaps();a[s]=+v;const now=a.filter(x=>x===1).length;a.forEach((x,i)=>{if(x)d.g['snap'+i]=1;else delete d.g['snap'+i]});
    d.g.cubes=2**a.filter(x=>x===2).length;d.g.pending=now;if(now===1&&a[0]&&a[1])d.g.now=a.indexOf(1);else delete d.g.now}),
  used(l,s){close();return change(d=>{const v=lu(),i=2*l+ +s,on=d.locs[l]==='brooklyn_bridge'?d.g.turn-1:1;v[i]=v[i]===on?0:on;d.g.lu=v.join('.')})},
  hidden(){const l=P.l;if(l!=null)return move({s:1,k:'play',l});open('Où l\'a-t-il posée ?','',`<div class="dests">${[0,1,2].map(x=>`<button data-do="blind:${x}" ${full(1,x)?'disabled':''}>${esc(cap(place(x)))}</button>`).join('')}</div>`)},
  blind:l=>move({s:1,k:'play',l:+l}),
  pen(i,id){pen={i:+i,id};draw()},mine,
  loc:l=>S.phase==='play'?null:locs(+l,k=>change(d=>{d.locs[l]=k;const v=lu();v[2*l]=v[2*l+1]=0;if(v.some(x=>x))d.g.lu=v.join('.');else delete d.g.lu;delete d.g.mk;if(k==='lemuria')delete d.g.doze})),
  next:()=>locs(D.g.turn,k=>{S.next=k;save();draw()}),
  pile:(s,z)=>pile(+s,z),
  more:(s,z)=>S.phase==='play'?(+s?foe(+z):toast('Touche d\'abord une carte de ta main.')):adder(+s,z),
  card(i){i=+i;if(i<0)return;
    if(S.phase==='play'&&D.cards[i].z==='h'&&D.cards[i].s===0){lift=lift===i?null:i;return draw()}
    if(S.phase==='play'&&typeof D.cards[i].z!=='number')return;sheet(i)},
  lay(l){l=+l;move({s:0,k:'play',i:lift,l})},
  mv(l){if(full(D.cards[at].s,+l))return toast('Ce lieu est déjà plein.',true);move({s:D.cards[at].s,k:'move',i:at,l:+l})},act:()=>move({s:D.cards[at].s,k:'act',i:at}),
  foe:()=>foe(),there:(k,l)=>move({s:1,k:'play',d:k,l:+l}),
  drop(j){S={...S,moves:S.moves.filter((_,i)=>i!==+j)};save();draw()},
  edit(){S={...S,phase:'edit',moves:[]};lift=null;save();draw()},
  drew:i=>change(d=>{const c=d.cards[+i];d.cards.splice(+i,1);c.z='h';c.quick=d.g.turn;d.cards.push(c)},{s:{drawn:S.drawn-1}}),
  toall(){const h=[...$('plist').querySelectorAll('h3')].find(e=>e.textContent===P.rest);if(h)h.scrollIntoView({block:'start'});$('pfind').focus({preventScroll:true})},
  drewfog(){picker({title:'Quelle carte as-tu piochée ?',sub:()=>'Une carte au hasard ajoutée à ton deck, par Arishem par exemple.',groups:()=>[],
    pick:async k=>{if(await change(d=>{d.g.fog0=Math.max(0,D._.fog-1);d.cards.push({s:0,z:'h',d:k,cr:1,quick:d.g.turn,...d.deck.includes('arishem')&&{ar:1}})},{s:{drawn:S.drawn-1}}))close()}})},
  nodraw(){S.drawn=0;save();draw()},
  skip(j){S.todo=S.todo.filter((_,i)=>i!==+j);save();draw()},
  name(j){const t=S.todo[+j];picker({title:'Quelle carte ?',sub:()=>WHAT(t),groups:()=>[['Probables, d\'après ce qu\'il a montré',likely()]],
    async pick(k){if(await change(d=>{if(t.s===0)d.cards.push({s:0,z:/\d/.test(t.z)?+t.z:t.z,d:k,cr:1});else add(d,1,/\d/.test(t.z)?+t.z:t.z,k,false)},{s:{todo:S.todo.filter((_,i)=>i!==+j)}}))close()}})},
  async again(){const f=S.from;if(!f||busy)return;const keep=back.length,seed=S.seed+1;D=await ask('voir',f.D);S={...f.S,seed};await solve();back.length=Math.min(back.length,keep);save();toast('Autre tirage au sort.')},
  fine:()=>change(d=>{for(const c of d.cards)delete c.db},{s:{from:null,places:[]}}),
  plan(i){show=+i;draw()},
  flag,step:(id,v)=>set(id,(id==='p'?D.cards[at]._p:D.cards[at]._c)+ +v),spell:v=>tweak(c=>{c.sp=+v;c.past=1<<v}),
  copy(){const i=at;picker({title:'Quel texte a-t-elle pris ?',groups:()=>[['En jeu',D.cards.filter(c=>c.d&&typeof c.z==='number').map(cardOf)]],async pick(k){at=i;await change(d=>{d.cards[i].t=k});sheet(i)}})},trio(j){const i=at;picker({title:'Quelle capacité ?',groups:()=>[],all:false,pool:CARDS.map((c,k)=>k).filter(k=>k&&CARDS[k][1].startsWith('Continu')&&!CARDS[k][5]),
    async pick(k){at=i;const v=trio(D.cards[i]);v[j]=byKey[k];await change(d=>{d.cards[i].trio=v[0]+v[1]*1000+v[2]*1e6});sheet(i)}})},uncopy:()=>tweak(c=>{delete c.t}),
  known(){const i=at;picker({title:'Quelle est cette carte cachée ?',groups:()=>[['Probables',likely()]],async pick(k){if(await change(d=>{const c=d.cards[i];delete c.hid;c.d=k}))close()}})},
  async to(z){const i=at,n=nm(D.cards[i]);if(await change(d=>{const c=d.cards[i],hid=c.s===1&&c.z==='h';put(d,i,/\d/.test(z)?+z:z);if(hid)less(d,-1);if(c.s===1&&z==='h'&&!hid)less(d,1)})){close();toast(`${n} est déplacée.`)}},
  async rm(){const i=at,n=nm(D.cards[i]);if(await change(d=>{const [c]=d.cards.splice(i,1);if(c.s===1&&!c.cr&&c.z!=='h')less(d,1)})){close();toast(`${n} est enlevée.`)}},
  cnt:(k,s,v)=>change(d=>{const w=k+s;d.g[w]=(d.g[w]||0)+ +v}).then(extra),
  shot:i=>change(d=>{const v=String(d.g.shots0??'').match(/\d/g)||[],n=v.includes(i)?v.filter(x=>x!==i):[...v,i];if(n.length)d.g.shots0=n.join(',');else delete d.g.shots0}).then(extra),
  now:k=>change(d=>{const v=NOW.find(x=>x[0]===k)[3](d.g.turn);if(d.g[k]===v)delete d.g[k];else d.g[k]=v}).then(extra),
  where:(k,l)=>change(d=>{if(d.g[k+'t']===d.g.turn&&d.g[k+'l']===+l){delete d.g[k+'t'];delete d.g[k+'l']}else{d.g[k+'t']=d.g.turn;d.g[k+'l']=+l}}).then(extra),
  unfx:(s,j)=>change(d=>{const l=d.g['fx'+s].split(',');l.splice(+j,1);if(l.length)d.g['fx'+s]=l.join(',');else delete d.g['fx'+s]}).then(extra)};
function click(e){
  if(e.target.id==='pen')return;
  const b=e.target.closest('[data-do]'),go=b?.dataset.do;
  if(pen&&$('pen')){ink().then(()=>go&&run(go));return}            // un chiffre en cours de saisie : on le garde, puis on fait le geste
  if(go)return run(go);
  const c=e.target.closest('#plist [data-c]');if(c&&!busy)Promise.resolve(P.pick(CARDS[c.dataset.c][4])).catch(x=>console.error(x))}
function run(go){
  const [f,...a]=go.split(':');
  Promise.resolve(DO[f](...a)).catch(x=>{console.error(x);busy=false;toast('Quelque chose a coincé. « Annuler » revient en arrière.',true)})}
$('tut').addEventListener('keydown',e=>{if(e.target.id!=='pen')return;
  if(e.key==='Enter'||e.key==='Tab'){e.preventDefault();ink(e.key==='Tab'?e.shiftKey?-1:1:0)}
  else if(e.key==='Escape'){pen=null;draw()}
  else if(e.key==='ArrowUp'||e.key==='ArrowDown'){e.preventDefault();e.target.value=(parseInt(e.target.value,10)||0)+(e.key==='ArrowUp'?1:-1)}});
$('go').insertAdjacentHTML('beforeend','<button class="big alt" id="totut">Demander au tuteur</button>');$('totut').onclick=()=>mine().catch(x=>{console.error(x);toast('Impossible de reprendre cette partie.',true)});
$('tut').addEventListener('click',click);dlg.addEventListener('click',click);
$('dsave').addEventListener('click',()=>{if(mode!=='tut')return;const d=own().find(d=>d.id===$('mine').value);if(d){openBuilder(false);useDeck(d.cards)}});

/* ---- démarrage ---- */
let mode=location.hash==='#tuteur'||store.get('mode')==='tut'?'tut':'';
$('modes').onclick=e=>{const b=e.target.closest('[data-mode]');if(!b)return;mode=b.dataset.mode;store.set('mode',mode);openBuilder(false);draw()};
draw();
window.DUEL.ready.then(async()=>{
  const o=store.get('tuteur');if(!o?.D)return;
  try{const r=await ask('voir',o.D);if(!r.err){D=r;S={...fresh(),...o.S};back=Array.isArray(o.back)?o.back:[];draw()}}catch(e){console.error(e)}});
}
