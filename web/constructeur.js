/* Constructeur de deck : on dit quelles cartes on veut et lesquelles on refuse, la page cherche les 12 cartes que l'évaluateur préfère.
   La note est celle de deck_score.py (classe Fast) : ses tables arrivent toutes faites dans DATA.SCORE (web/constructeur.py). */

/* ---- la note et la recherche : une fonction sans rien d'extérieur, qui tourne aussi dans un fil à part ---- */
function deckSolver(T){
  const M=T.ids.length,H=T.tetes.length,S=T.cotes.length,cubes=H>1;
  const slot=Uint8Array.from(T.slot,Number),n=new Uint8Array(M*S),L=T.lin.map(l=>Float64Array.from(l));
  T.cotes.forEach((t,s)=>{for(let k=0;k<M;k++)n[k*S+s]=+t[k]});
  const root=Float64Array.from({length:4000},(_,i)=>Math.sqrt(i));
  const pairs=T.paires.filter(p=>p[2].some(w=>w.some(x=>x))).map(([,uv,[a,b,c]])=>({uv:uv.flat(),a,b,c,miss:c.some(x=>x)}));
  /* les cartes identiques pour les synergies (même coût, mêmes côtés) partagent leur calcul */
  const names=new Map,kind=new Uint16Array(M),model=[];
  for(let k=0;k<M;k++){const id=T.slot[k]+n.subarray(k*S,k*S+S).join('');if(!names.has(id)){names.set(id,model.length);model.push(k)}kind[k]=names.get(id)}
  const sum=new Int32Array(S),cur=new Int32Array(6),lin=new Float64Array(H),zq=new Float64Array(model.length*H),fresh=new Int32Array(model.length);let stamp=0;
  const clip=x=>x<1?1:x>8?8:x;
  const worth=(z,g,l)=>{const p=1/(1+Math.exp(-z));return p*clip(g)-(1-p)*clip(l)};
  const load=d=>{sum.fill(0);cur.fill(0);lin.fill(0);for(const k of d)put(k,1)};
  const put=(k,s)=>{for(let i=0,o=k*S;i<S;i++)sum[i]+=s*n[o+i];cur[slot[k]]+=s;for(let h=0;h<H;h++)lin[h]+=s*L[h][k]};
  /* ce qu'une synergie ajoute au logit et aux cubes, avec la carte k en plus (ou aucune) */
  function pair(q,k,out,at){
    const {uv,a,b,c,miss}=pairs[q],o=k*S,add=k>=0;let v=0,m=0;
    for(let i=0;i<uv.length;i+=2){const x=sum[uv[i]]+(add?n[o+uv[i]]:0),y=sum[uv[i+1]]+(add?n[o+uv[i+1]]:0);v+=x*y;if(miss&&y)m+=y/(1+x)}
    const r=root[v];for(let h=0;h<H;h++)out[at+h]+=a[h]*v+b[h]*r+(miss?c[h]*m:0)}
  /* le logit, puis les cubes par victoire et par défaite, des cartes comptées dans sum, cur et lin (plus une carte du genre q).
     Une carte de plus ne change que les synergies où elle compte (touch) : le reste vient de ground(), à refaire quand sum change. */
  const touch=model.map(k=>pairs.flatMap(({uv},q)=>uv.some(s=>n[k*S+s])?[q]:[])),each=new Float64Array(pairs.length*H),soil=new Float64Array(H);
  function ground(){soil.fill(0);each.fill(0);for(let q=0;q<pairs.length;q++){pair(q,-1,each,q*H);for(let h=0;h<H;h++)soil[h]+=each[q*H+h]}}
  function heads(out,at,k){
    const add=k>=0;let sq=0;if(!add)ground();
    for(let i=0;i<6;i++){const v=cur[i]+(add&&slot[k]===i?1:0);sq+=v*v}
    for(let h=0;h<H;h++)out[at+h]=T.c[h]+T.sq[h]*sq+soil[h];
    if(add)for(const q of touch[kind[k]]){pair(q,k,out,at);for(let h=0;h<H;h++)out[at+h]-=each[q*H+h]}}
  const one=new Float64Array(H);
  const final=z=>cubes?worth(z[0],z[1],z[2]):z[0];
  function value(d){load(d);heads(one,0,-1);for(let h=0;h<H;h++)one[h]+=lin[h];return final(one)}
  /* ce que la page affiche : chances de gagner, cubes par victoire, par défaite, cubes par partie */
  function note(d){value(d);const p=1/(1+Math.exp(-one[0]));return cubes?{p,gain:clip(one[1]),perte:clip(one[2]),cubes:worth(...one)}:{p}}

  const rng=s=>()=>{s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
  /* un deck commence par les cartes voulues : seules les suivantes changent. On retire une carte, on remet la meilleure, jusqu'à ce que
     plus aucun échange n'améliore la note. `rivals` : decks déjà proposés, à ne pas trop répéter. */
  /* un style : au moins a cartes de u (la mécanique), b de v (celles qui en profitent) et n en tout. Chaque carte qui manque coûte bien plus que tout échange ne rapporte. */
  const styles=(T.styles||[]).map(([name,u,a,v,b,n])=>({name,u:Uint8Array.from(u,Number),a,v:Uint8Array.from(v,Number),b,all:Uint8Array.from(u,(x,i)=>+x|+v[i]),n}));
  const lack=(g,x,y,z)=>Math.max(0,g.a-x)+Math.max(0,g.b-y)+Math.max(0,g.n-z), count=(m,d)=>d.reduce((s,k)=>s+m[k],0), short=(g,d)=>g?lack(g,count(g.u,d),count(g.v,d),count(g.all,d)):0;
  function climb(d,w,ok,rivals,common,r,g){
    const inside=new Uint8Array(M),over=rivals.map(t=>d.reduce((s,k)=>s+t[k],0));for(const k of d)inside[k]=1;
    load(d);let calm=0,i=w+Math.floor(r()*(12-w)),z=value(d)-9*short(g,d);load(d);
    while(calm<12-w){
      const old=d[i];put(old,-1);inside[old]=0;
      const shut=rivals.filter((t,j)=>over[j]-t[old]>=common);
      const gx=g?count(g.u,d)-g.u[old]:0,gy=g?count(g.v,d)-g.v[old]:0,gz=g?count(g.all,d)-g.all[old]:0;
      ground();stamp++;let best=old,top=-Infinity;
      for(let k=0;k<M;k++){
        if(!ok[k]||inside[k]||shut.length&&shut.some(t=>t[k]))continue;
        const q=kind[k]*H;if(fresh[kind[k]]!==stamp){fresh[kind[k]]=stamp;heads(zq,q,k)}
        const v=(g?-9*lack(g,gx+g.u[k],gy+g.v[k],gz+g.all[k]):0)+(cubes?worth(zq[q]+lin[0]+L[0][k],zq[q+1]+lin[1]+L[1][k],zq[q+2]+lin[2]+L[2][k]):zq[q]+lin[0]+L[0][k]);
        if(v>top){top=v;best=k}}
      if(top>z+1e-9){z=top;calm=0;d[i]=best;rivals.forEach((t,j)=>over[j]+=t[best]-t[old])}else{best=old;calm++}
      put(best,1);inside[best]=1;i=i+1<12?i+1:w}
    return z}
  /* rend un départ valable : les cartes voulues d'abord, aucune exclue, pas trop de cartes d'un deck déjà proposé */
  function fit(d,want,free,ok,rivals,common,r){
    const out=[...want],has=new Set(want),over=rivals.map(t=>want.reduce((s,k)=>s+t[k],0));
    const take=k=>{if(out.length<12&&ok[k]&&!has.has(k)&&rivals.every((t,j)=>over[j]+t[k]<=common)){out.push(k);has.add(k);rivals.forEach((t,j)=>over[j]+=t[k])}};
    for(const k of shuffle([...d],r))take(k);
    for(let i=0;i<60&&out.length<12;i++)take(free[Math.floor(r()*free.length)]);
    if(out.length<12)for(const k of shuffle([...free],r))take(k);
    return out.length===12?out:null}
  const shuffle=(a,r)=>{for(let i=a.length-1;i>0;i--){const j=Math.floor(r()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a};

  /* generator : rend la main à chaque départ, pour qu'une nouvelle demande puisse interrompre celle-ci.
     want, ban : rangs dans T.ids ; known : decks connus ; n propositions, toutes du style `style` s'il y en a un.
     mix : le meilleur deck, puis le meilleur de chaque style. Une carte à la fois voulue et exclue est voulue. */
  function* search({want=[],ban=[],known=[],n=5,seed=1,effort=1,style=null,mix=false}){
    want=[...new Set(want)].slice(0,12);
    const ok=new Uint8Array(M).fill(1);for(const k of [...ban,...T.inconnues||[]])ok[k]=0;for(const k of want)ok[k]=1;
    const all=[];for(let k=0;k<M;k++)if(ok[k])all.push(k);
    if(all.length<12)return {left:all.length,decks:[]};
    const r=rng(seed),w=want.length,common=mix&&w<9?w+3:w+Math.ceil((12-w)/2)-(w===11?1:0),free=all.filter(k=>!want.includes(k)),rivals=[],decks=[],seen=[];
    const goals=mix?[null,...styles]:Array(n).fill(styles.find(g=>g.name===style)||null);
    for(let j=0;j<goals.length;j++){
      const g=goals[j],own=mix&&j>0;if(own&&w>=10)break;
      let best=null,top=-Infinity;
      const go=d=>{const s=fit(d,want,free,ok,rivals,common,r);if(!s)return;const z=climb(s,w,ok,rivals,common,r,g);if(!j)seen.push([z,s]);if(z>top+1e-9){top=z;best=s}};
      const few=w>10||free.length<=13;
      const near=g&&(!j||own)?shuffle([...known],r).sort((a,b)=>short(g,a)-short(g,b)):null;
      if(own)for(const d of near.slice(0,8)){go(d);yield}
      else if(!j)for(const d of (near||shuffle([...known],r)).slice(0,Math.round(50*effort))){go(d);yield}
      else{seen.sort((a,b)=>b[0]-a[0]);for(const [,d] of seen.slice(0,few?4:Math.round(12*effort))){go(d);yield}}
      for(let i=0;i<(few?6:Math.round((own?3:j?8:20)*effort));i++){go([]);yield}
      if(!best){if(own)continue;break}
      if(g&&top<-5){if(own)continue;if(!j)return {left:all.length,decks,lack:g.name};break}      // pas de quoi faire ce style avec ces choix
      /* puis des secousses : on change quelques cartes du meilleur deck et on recommence */
      if(!few)for(let i=0;i<(own?8:j?12:20)*effort;i++){const m=2+Math.floor(r()*4),keep=shuffle(best.slice(w),r).slice(m);go(keep);yield}
      const t=new Uint8Array(M);for(const k of best)t[k]=1;rivals.push(t);
      const d=[...best].sort((a,b)=>slot[a]-slot[b]||a-b);decks.push({d,z:top,style:g?g.name:null,...note(d)});
      yield decks}
    return {left:all.length,decks}}
  function solve(o){const g=search(o);for(;;){const s=g.next();if(s.done)return s.value}}
  return {value,note,search,solve,short:(name,d)=>short(styles.find(g=>g.name===name),d)}}

{
const {$,CARDS,DECKS,PLAY,KIND,burst,tile,byKey,esc,flat,store}=window.DUEL,T=window.DATA.SCORE,LIMIT=11,CUBES=T.tetes.length>1;
document.head.insertAdjacentHTML('beforeend',`<style>
#cons [hidden]{display:none!important}body.cons #toast{bottom:76px;width:max-content}
#cons{display:none;max-width:1280px;margin:0 auto;padding:6px 16px 28px;gap:18px;align-items:start}
body.cons #cons{display:grid}body.cons>main,body.cons #stat,body.cons #menu,body.cons #setup,body.cons #chooser,body.cons #builder,body.cons #tut{display:none!important}
body.cons header{grid-template-columns:1fr;padding-bottom:6px}
#cons h2{font-size:29px}#cons h3{font-size:22px}#cons p{margin:0}
.cbox{background:var(--deep);border-radius:14px;padding:14px;display:grid;gap:12px;align-content:start}
.chead{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:baseline}.chead h3{margin-right:auto}.chead b{font:900 22px/1 var(--thin)}
.lk{border:0;background:none;padding:0 4px;min-height:44px;text-decoration:underline;text-underline-offset:3px;color:var(--text)}.lk:disabled{opacity:.35;text-decoration:none}
#ccosts{display:flex;gap:5px;margin-top:3px}#ccosts button{flex:1 1 0;min-width:0;min-height:44px;padding:0;border:0;border-radius:10px;background:var(--field)}#ccosts [aria-pressed=true]{background:var(--btn);color:var(--btnt)}
#clist{max-height:min(56vh,560px);overflow-y:auto;overscroll-behavior:contain;display:grid;gap:6px;align-content:start;grid-auto-rows:max-content}#clist:empty{display:none}
.crow{display:grid;grid-template-columns:50px minmax(0,1fr) auto;gap:10px;align-items:center;background:var(--field);border-radius:10px;overflow:hidden;padding-right:5px}
.crow .art{border:0;padding:0;min-height:54px;height:100%;position:relative;width:50px;background:var(--k);overflow:hidden}.crow .art svg{position:absolute;inset:0;width:100%;height:100%;display:block}.crow>div:nth-child(2){padding:5px 0}
.crow b{display:block;font:800 20px/1 var(--thin);overflow-wrap:anywhere}.crow small{font-size:14px;opacity:.85}
.yn{display:flex;gap:5px}.yn button{min-height:44px;border:0;border-radius:8px;background:var(--deep);padding:0 10px;font:800 18px/1 var(--thin);color:var(--text)}
.yn [data-w][aria-pressed=true]{background:var(--leaf);color:#fff}.yn [data-x][aria-pressed=true]{background:var(--red);color:#fff}
.ctags{display:flex;flex-wrap:wrap;gap:6px}.ctags button{min-height:44px;border:0;border-radius:10px;padding:0 12px;background:var(--red);color:#fff;font:800 19px/1 var(--thin)}.ctags button::after{content:" ✕";opacity:.8}.ctags.yes button{background:var(--leaf)}
.ctags .lk{background:none;color:var(--text);font:inherit}.ctags .lk::after{content:none}
#cscore{display:flex;flex-wrap:wrap;gap:4px 16px;align-items:baseline}#cscore b{font:900 clamp(46px,7vw,64px)/.9 var(--thin)}#cscore span{font-size:18px}
#csay{min-height:24px;font-weight:600}
#cdeck{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:12px 8px}#cdeck.old{opacity:.45}
.kc{display:grid;gap:4px}#cdeck .c{aspect-ratio:1.2}#cdeck .mine .c{outline:4px solid var(--leaf);outline-offset:-1px}#cdeck .c .tag{background:var(--sun);color:var(--ink)}
.kc .yn{gap:3px}.kc .yn button{flex:1 1 0;min-width:0;padding:0 2px;background:var(--field);font-size:17px}
#cwhy{margin:0;padding:0;list-style:none;display:grid;gap:7px}#cwhy li{display:grid;grid-template-columns:78px minmax(0,1fr);gap:10px;align-items:baseline;line-height:1.25}#cwhy b{font:900 23px/1 var(--thin)}
#cwhy strong{font-weight:700}#cgo{display:flex;flex-wrap:wrap;gap:10px}#cgo .go{flex:1 1 220px;min-height:54px;font:900 24px/1 var(--thin)}#cgo .alt{flex:1 1 180px}
#cmore{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}#cmore .deck small{display:block;font:500 15px/1.15 "Sofia Sans",sans-serif;margin-top:3px}
.cnote{font-size:15px;line-height:1.35;background:var(--sheet);border-radius:12px;padding:12px 14px}
#cjump{position:fixed;left:12px;right:12px;bottom:12px;z-index:5;min-height:52px;box-shadow:0 6px 24px #0008;font:900 22px/1 var(--thin)}#cjump[hidden]{display:none}
@media(min-width:1000px){#cjump{display:none}#cons{grid-template-columns:390px minmax(0,1fr);gap:28px}#ctop{position:sticky;top:12px;max-height:calc(100vh - 24px);overflow-y:auto}}
@media(max-width:560px){#cdeck{grid-template-columns:repeat(3,minmax(0,1fr))}#cmore{grid-template-columns:repeat(2,minmax(0,1fr))}#modes button{font-size:20px;padding:0 4px}.ckeys{display:none}}
</style>`);
$('modes').insertAdjacentHTML('beforeend','<button data-mode="cons">Construire</button>');
document.querySelector('main').insertAdjacentHTML('afterend',`<section id="cons" aria-label="Constructeur de deck">
<div class="cbox" id="ctop">
  <div><h2>Construire un deck</h2><p>Choisis des cartes à mettre et des cartes à éviter : la page trouve le meilleur deck autour.</p></div>
  <label for="cq">Chercher une carte<input id="cq" type="search" autocomplete="off" enterkeyhint="search" placeholder="Hulk, Carnage…"></label>
  <label for="cstyle">Style du deck<select id="cstyle"></select></label>
  <div><span>Ou voir toutes les cartes d'un coût</span><div id="ccosts" role="group" aria-label="Voir toutes les cartes d'un coût"></div></div>
  <div id="clist" aria-label="Cartes trouvées"></div>
  <div id="cmine"></div>
</div>
<div class="cbox" id="cout">
  <div class="chead"><h2 id="ctitle">Le meilleur deck</h2></div>
  <div id="cscore"></div><p id="csay" role="status"></p><div id="cdeck"></div>
  <div id="cgo"><button class="big go" id="cplay">Jouer avec ce deck</button><button class="big alt" id="cedit2">Ouvrir dans « Créer un deck »</button></div>
  <h3 id="cwhyt">Ce qui compte le plus, en points de victoire</h3><ul id="cwhy"></ul>
  <h3 id="cmoret">Autres propositions</h3><div id="cmore"></div>
  <p class="cnote" id="cnote"></p>
</div><button class="big" id="cjump" hidden></button></section>`);

/* ---- état : clés des cartes, pour survivre à une nouvelle liste de cartes ---- */
const rank=new Map(T.ids.map((i,k)=>[CARDS[i][4],k])), key=k=>CARDS[T.ids[k]][4], name=k=>CARDS[byKey[k]][0];
const valid=l=>[...new Set(Array.isArray(l)?l:[])].filter(k=>rank.has(k));
const old=store.get('constructeur')||{};
const STYLES=T.styles.map(s=>s[0]);let style=STYLES.includes(old.style)?old.style:'';
let want=valid(old.want).slice(0,LIMIT), ban=valid(old.ban).filter(k=>!want.includes(k)), back=[];
let found=null, at=0, free=null, said='', price=null, all=false, wide=false, sure=0;      // found : { decks, left } ; at : proposition affichée
const save=()=>store.set('constructeur',{want,ban,style});
let hush=0;
function toast(t,bad){const e=$('toast');e.textContent=t;e.className=bad?'bad':'';e.hidden=false;clearTimeout(hush);hush=setTimeout(()=>e.hidden=true,bad?6000:4500)}
const plural=(n,w)=>`${n} ${w}${n>1?'s':''}`;
const dec=(n,d)=>n.toFixed(d).replace('.',',').replace('-','−'), signed=(n,d)=>(n>0?'+':'')+dec(n,d);
const pct=p=>Math.round(100*p)+' %';

/* Tout changement de contrainte passe ici. */
function change(f,text){
  const was=JSON.stringify({want,ban});f();
  if(JSON.stringify({want,ban})===was)return;
  back.push(was);if(back.length>50)back.shift();save();said=text;marks();mine();ask()}
function wish(k){
  if(want.includes(k))return change(()=>{want=want.filter(x=>x!==k)},`${name(k)} n'est plus imposée`);
  if(want.length>=LIMIT)return toast(`Tu as déjà ${LIMIT} cartes voulues, c'est le maximum : la 12e est choisie pour toi. Retires-en une d'abord.`,true);
  if(T.inconnues.includes(rank.get(k)))toast(`L'évaluateur n'a pas encore appris ${name(k)} : la note de ce deck ne tient pas compte de son effet.`);
  change(()=>{want=[...want,k];ban=ban.filter(x=>x!==k)},`Avec ${name(k)}`)}
function shun(k){
  if(ban.includes(k))return change(()=>{ban=ban.filter(x=>x!==k)},`${name(k)} est de nouveau permise`);
  change(()=>{ban=[k,...ban];want=want.filter(x=>x!==k)},`Sans ${name(k)}`)}

/* ---- la recherche tourne dans un fil à part ; une nouvelle demande interrompt la précédente ---- */
function work(){
  let V,known,last=0;const pause=()=>new Promise(r=>setTimeout(r));
  onmessage=async({data:m})=>{
    if(m.T){V=deckSolver(m.T);known=m.known;return}
    last=m.id;const g=V.search({...m,known});let t=performance.now();
    for(;;){
      const s=g.next();
      if(s.done){postMessage({id:m.id,done:true,...s.value});return}
      if(s.value)postMessage({id:m.id,decks:s.value});
      if(performance.now()-t>25){await pause();if(last!==m.id)return;t=performance.now()}}}}
const thread=new Worker(URL.createObjectURL(new Blob([`${deckSolver};(${work})()`],{type:'text/javascript'})));
thread.postMessage({T,known:Object.values(DECKS).map(d=>d.map(k=>rank.get(k)))});
let asked=0, timer=0, before=null, open=false;
function ask(){
  if(!open)return;
  $('cdeck').classList.add('old');clearTimeout(timer);
  timer=setTimeout(()=>{const p=found?.decks[at];before=p?{...p}:null;thread.postMessage({id:++asked,want:want.map(k=>rank.get(k)),ban:ban.map(k=>rank.get(k)),style,mix:!style})},120)}
thread.onmessage=({data:m})=>{
  if(m.id!==asked)return;
  const first=!found||found.id!==m.id;found=m;if(first)at=0;
  if(!want.length&&!ban.length&&!style&&m.decks[0])free=m.decks[0];
  if(first||m.done&&!m.decks.length)result();else others()};
thread.onerror=e=>{console.error(e);$('csay').textContent='La recherche a échoué. Recharge la page.'};

/* ---- pourquoi cette note : Score.why, en points de victoire par rapport au deck connu moyen ---- */
const side=(s,k)=>+T.cotes[s][k];
function why(d){
  const x={},c=[0,0,0,0,0,0];for(const k of d)c[+T.slot[k]]++;
  const tags=d.map(k=>CARDS[T.ids[k]][6].split(' '));
  const val=([g,n])=>{
    if(g==='coût')return T.courbe.includes(n)?c[T.courbe.indexOf(n)]:c.reduce((s,v)=>s+v*v,0);
    if(g==='puissance')return d.reduce((s,k)=>s+T.puissance[k][T.forces.indexOf(n)],0);
    if(g==='étiquette')return tags.filter(t=>t.includes(n)).length;
    const uv=T.paires.find(p=>p[0]===n)[1].map(p=>p.map(s=>d.reduce((t,k)=>t+side(s,k),0)));
    return g==='manque'?uv.reduce((s,[u,v])=>s+v/(1+u),0):g==='synergie'?uv.reduce((s,[u,v])=>s+u*v,0):Math.sqrt(uv.reduce((s,[u,v])=>s+u*v,0))};
  const v=T.noms.map(val),w=T.poids,sg=z=>1/(1+Math.exp(-z)),dot=a=>a.reduce((s,b,i)=>s+b*w[i],T.c[0]),z0=dot(T.base),z1=dot(v);
  const slope=Math.abs(z1-z0)>1e-9?(sg(z1)-sg(z0))/(z1-z0):sg(z1)*(1-sg(z1));
  T.noms.forEach(([g,n],i)=>{const h=g.replace(' (racine)',''),o=x[h+'|'+n]||={g:h,n,pts:0,v:v[i],b:T.base[i]};o.pts+=100*slope*w[i]*(v[i]-T.base[i])});
  return Object.values(x).sort((a,b)=>b.pts-a.pts)}
/* en français courant ; un nom absent d'ici s'affiche tel quel */
const PAIR={"affaiblir l'adversaire × en avoir besoin":"Tu affaiblis l'adversaire, et ces cartes en ont besoin","affaiblir × affaiblir encore":"Beaucoup de cartes qui affaiblissent l'adversaire","créer des cartes en main × en avoir besoin":"Tu crées des cartes en main, et ces cartes en ont besoin","créer des cartes en jeu × en avoir besoin":"Tu crées des cartes en jeu, et ces cartes en ont besoin","créer des cartes dans le deck × les piocher":"Tu crées des cartes dans ton deck, et tu vas les chercher","détruire ses cartes × ressusciter ou compter les morts":"Tes cartes détruites resservent","défausser × ressusciter ou compter les défausses":"Tes cartes défaussées resservent","détruire ou défausser chez l'adversaire × en profiter":"Ce que l'adversaire perd te sert","renforcer pour de bon × aimer les alliés renforcés":"Tu renforces tes cartes, et d'autres en profitent","renforcer pour de bon × aimer être renforcé":"Tu renforces les cartes qui aiment ça","voler de la puissance × en avoir besoin":"Plusieurs cartes qui volent de la puissance","jouer des sorts × les aimer":"Des sorts, et des cartes qui les aiment","énergie en plus × vouloir de l'énergie en trop":"De l'énergie en trop, et des cartes qui s'en servent","petites cartes × tout dépenser":"De quoi dépenser toute ton énergie","remplir ses lieux × vouloir un côté plein":"Tu remplis tes lieux, et ces cartes le demandent","remplir ses lieux × vouloir être seul (conflit)":"Des cartes qui veulent être seules","fins de tour × en avoir besoin":"Des fins de tour, et des cartes qui les renforcent","activations × en avoir besoin":"Des Activation, et des cartes qui s'en servent","cartes à 4 × qui les veut":"Des cartes à 4, et des cartes qui les aiment","cartes à 6 × qui les veut":"Des cartes à 6, et des cartes qui les aiment","cartes chères × les vouloir en main":"Des cartes chères à poser ou à réduire","cartes à 3 et 4 × les vouloir en main":"Des cartes à 3 et 4 à poser gratuitement","petites puissances × qui les veut":"De petites puissances, et des cartes qui en profitent","grosses puissances × qui les veut":"De grosses puissances, et des cartes qui en profitent","puissance négative × s'en servir":"De la puissance négative dont tu te sers","rochers × les aimer":"Des rochers, et une carte qui les aime","déplacer l'adversaire × en profiter":"Tu déplaces l'adversaire, et ça te sert","cartes mobiles × en profiter":"Des cartes mobiles, et des cartes qui en profitent","cartes fortes tôt × devoir mener":"Des cartes fortes tôt, pour mener quand il le faut","charger l'adversaire × en profiter":"Tu remplis la main ou le deck adverse, et ça te sert","remplir sa main × vouloir une grande main":"Tu remplis ta main, et des cartes en profitent","vider sa main × vouloir une petite main":"Tu vides ta main, et une carte en profite","belles Révélations × les répéter ou les copier":"De belles Révélations à répéter ou à copier","beaux Continu × les copier ou les renforcer":"De beaux Continu à copier ou à renforcer","malus Continu × les enlever":"Des malus que tu sais enlever","tricher sur le coût × grosses cartes":"De grosses cartes posées sans payer leur coût","Zombie Horde × Zombie Horde":"Plusieurs cartes pour ta Zombie Horde","jouer une seule carte par tour × grosses cartes":"Une seule grosse carte par tour, comme il faut","bloquer un effet × s'en servir soi-même (conflit)":"Des cartes qui bloquent tes propres effets","défausse choisie × revenir de la défausse":"Tu défausses des cartes qui reviennent","grosses destructions × aimer être détruit":"De grosses destructions, et des cartes qui aiment ça","reprendre en main × jouer beaucoup":"Tu rejoues tes cartes, et ça rapporte","gêner la main adverse × gêner encore":"Plusieurs cartes qui gênent la main adverse",
'détruire × aimer être détruit':'Tu détruis tes cartes, et elles aiment ça','détruire × en profiter':'Des destructions qui servent à d\'autres cartes','défausser × aimer être défaussé':'Tu défausses, et ces cartes aiment ça',
'défausser × en profiter':'Des défausses qui servent à d\'autres cartes','déplacer × aimer bouger':'Tu déplaces des cartes qui aiment bouger','continus × qui les aime':'Des Continu, et des cartes qui les aiment','révélations × qui les aime':'Des Révélations, et des cartes qui les aiment',
'cartes à 1, à 3 ou sans capacité × qui les aime':'Des cartes à 1, à 3 ou sans capacité, et des cartes qui les aiment','cartes chères × qui les aime':'Des cartes chères, et des cartes qui les aiment','cartes chères × énergie ou réductions':'Des cartes chères, et de quoi les payer',
'petites cartes × jouer beaucoup':'Beaucoup de petites cartes, et des cartes qui en profitent','poser des cartes × renforcer les alliés':'Tu remplis tes lieux, et tu renforces tout le monde','fins de tour × les répéter ou renforcer':'Des effets de fin de tour, répétés ou renforcés',
'capacités retirées × malus pour soi':'Tu retires les capacités qui te gênent','puissance en main × gros textes':'Tu renforces ta main, et des cartes en profitent'};
const TAG={"surprise_finale":"Des cartes qui surprennent au dernier tour","se_voit_venir":"Des cartes que l'adversaire voit venir","forte_tot":"Des cartes fortes dès le début","puissance_10_ou_plus":"De très grosses puissances","puissance_1_ou_moins":"Des cartes à 1 de puissance ou moins","affaiblit_en_jeu":"Des cartes qui affaiblissent en jeu","cree_en_main":"Des cartes créées en main","cree_en_jeu":"Des cartes créées sur les lieux","renforce_durable":"Des renforts qui durent","vole_puissance":"Du vol de puissance","belle_revelation":"De belles Révélations","beau_continu":"De beaux Continu","triche_sur_le_cout":"Des cartes posées sans payer","tient_un_lieu":"Des cartes qui verrouillent un lieu","vise_la_main_adverse":"Des cartes qui gênent la main adverse","utilise_ma_derniere_carte":"Des cartes qui se servent de la précédente","garde_de_l_energie":"De l'énergie en réserve","fait_des_sorts":"Des sorts","dure_a_jouer":"Des cartes difficiles à jouer","revient_souvent":"Des cartes qui reviennent","besoin_mener":"Des cartes qui demandent de mener","besoin_cote_plein":"Des cartes qui veulent un côté plein","besoin_grande_main":"Des cartes qui veulent une grande main",
aime_les_cartes_cheres:'Des cartes qui aiment les cartes chères',quand_detruite:'Des cartes qui réagissent quand elles sont détruites',fin_de_tour:'Des effets de fin de tour',quand_revelee:'Des Révélations',en_continu:'Des Continu',puissance_allies:'Des cartes qui renforcent les autres',
puissance_soi:'Des cartes qui se renforcent',affaiblit_adverse:'Des cartes qui affaiblissent l\'adversaire',grosse_carte_nue:'De grosses cartes simples',depend_du_deck_adverse:'Des cartes qui profitent du deck adverse',donne_energie:'De l\'énergie en plus',reduit_ses_couts:'Des coûts réduits',pioche:'De la pioche',
detruit_adverses:'Des cartes qui détruisent chez l\'adversaire',ajoute_plateau:'Des cartes ajoutées sur les lieux',ajoute_main:'Des cartes ajoutées en main',quand_activee:'Des Activation',sans_capacite:'Des cartes sans capacité'};
const list=(l,n=3)=>{const a=l.slice(0,n).map(k=>CARDS[T.ids[k]][0]);return a.join(', ')+(l.length>n?` et ${plural(l.length-n,'autre')}`:'')};
/* une étiquette déjà racontée par une synergie n'est pas répétée */
const covers=(pair,tag)=>{const c=T.ids.map((i,k)=>k).filter(k=>CARDS[T.ids[k]][6].split(' ').includes(tag));return T.paires.find(p=>p[0]===pair)[1].some(p=>p.some(s=>c.every(k=>side(s,k)>0)))};
function reason({g,n,v},d){
  if(g==='synergie'){const p=T.paires.find(p=>p[0]===n)[1],on=i=>d.filter(k=>p.some(s=>side(s[i],k)));return [PAIR[n]||n,`${list(on(0))} → ${list(on(1))}`]}
  if(g==='étiquette')return [TAG[n]||n.replace(/_/g,' '),list(d.filter(k=>CARDS[T.ids[k]][6].split(' ').includes(n)))];
  if(g==='puissance')return n.includes('énergie')?['Des cartes puissantes pour leur coût','']:[`Beaucoup de ${n}`,`${Math.round(v)} en tout`];
  return n.startsWith('coût')?[`Des cartes à ${n.slice(5)}`,plural(v,'carte')]:[n,'']}

/* ---- dessin ---- */
const yn=(k,a,b)=>`<div class="yn"><button data-w="${k}" aria-pressed="${want.includes(k)}" aria-label="${a} ${esc(name(k))}">${a}</button><button data-x="${k}" aria-pressed="${ban.includes(k)}" aria-label="${b} ${esc(name(k))}">${b}</button></div>`;
function marks(){for(const b of $('cons').querySelectorAll('.yn button'))b.setAttribute('aria-pressed',(b.dataset.w?want.includes(b.dataset.w):ban.includes(b.dataset.x)));bulk()}
let groups=[];
function look(){                                                  // les cartes trouvées : par leur nom d'abord, puis par leur texte
  const f=flat($('cq').value.trim()),on=PLAY.filter(i=>price===null||(price===6?CARDS[i][2]>=6:CARDS[i][2]===price));
  $('ccosts').innerHTML=[0,1,2,3,4,5,6].map(c=>`<button data-price="${c}" aria-pressed="${price===c}" aria-label="Cartes à ${c}${c===6?' et plus':''}">${c===6?'6+':c}</button>`).join('');
  if(!f&&price===null){groups=[];$('clist').innerHTML='';return}
  const at=i=>{const n=flat(CARDS[i][0]);return n.startsWith(f)?0:n.split(/[^a-z0-9]+/).some(w=>w.startsWith(f))?1:n.includes(f)?2:9};
  const byName=on.filter(i=>at(i)<9).sort((a,b)=>f?at(a)-at(b):0),inText=f.length>2?on.filter(i=>at(i)===9&&flat(CARDS[i][1]).includes(f)):[];
  groups=[[f?'Dans le nom':`Cartes à ${price===6?'6 et plus':price}`,byName],['Dans le texte',inText]].filter(g=>g[1].length).map(([t,l])=>[t,l.map(i=>CARDS[i][4])]);
  const row=k=>{const [n,,c,p]=CARDS[byKey[k]];return `<div class="crow" style="--k:${KIND(CARDS[byKey[k]][1])}"><button class="art" data-read="${k}" aria-label="Lire l'effet de ${esc(n)}">${burst(byKey[k])}</button><div><b>${esc(n)}</b><small>coût ${c}, puissance ${p}</small></div>${yn(k,'Je veux','Exclure')}</div>`};
  $('clist').innerHTML=groups.map(([t,l],g)=>`<div class="chead"><h3>${t} : ${l.length}</h3>${l.length>1?`<button class="lk" data-bulk="${g}"></button>`:''}</div>`+l.slice(0,all?999:40).map(row).join('')+(l.length>40&&!all?`<button class="lk" data-all>Voir les ${l.length-40} autres</button>`:'')).join('')||'<p>Aucune carte ne correspond.</p>';
  bulk()}
function bulk(){for(const b of $('clist').querySelectorAll('[data-bulk]')){const l=groups[b.dataset.bulk][1].filter(k=>!want.includes(k)),done=l.length&&l.every(k=>ban.includes(k));b.disabled=!l.length;b.textContent=done?`Ne plus les exclure`:`Exclure les ${l.length}`}}
function mine(){
  const few=wide?ban:ban.slice(0,6);
  $('cmine').innerHTML=`<div class="chead"><h3>Je veux</h3><b>${want.length} / ${LIMIT}</b></div>${want.length?`<div class="ctags yes">${want.map(k=>`<button data-w="${k}" aria-label="Ne plus vouloir ${esc(name(k))}">${esc(name(k))}</button>`).join('')}</div>`:'<p>Aucune carte imposée.</p>'}
  <div class="chead" style="margin-top:12px"><h3>Exclues</h3><b>${ban.length}</b></div>${ban.length?`<div class="ctags">${few.map(k=>`<button data-x="${k}" aria-label="Ne plus exclure ${esc(name(k))}">${esc(name(k))}</button>`).join('')}${ban.length>6?`<button class="lk" data-wide>${wide?'Réduire':`Voir les ${ban.length-6} autres`}</button>`:''}</div>`:'<p>Aucune carte exclue.</p>'}
  <div class="chead" style="margin-top:6px"><button class="lk" data-undo ${back.length?'':'disabled'}>Annuler le dernier geste</button><button class="lk" data-wipe ${want.length+ban.length?'':'disabled'}>Tout effacer</button></div>`}
/* le score affiché : les cubes attendus par partie, fois 10 */
const grade=d=>CUBES?`score ${signed(10*d.cubes,0)}`:pct(d.p);
const gap=(a,b)=>{const x=CUBES?10*(a.cubes-b.cubes):100*(a.p-b.p);return Math.abs(x)<.5?'presque pareil':`${signed(x,0)} point${Math.abs(x)>=1.5?'s':''}`};
function title(d){                                                // deux cartes pour le nommer : les tiennes, sinon les plus chères
  const l=d.d.map(key),a=[...l.filter(k=>want.includes(k)).slice(0,2),...l.filter(k=>!want.includes(k)).sort((a,b)=>CARDS[byKey[b]][2]-CARDS[byKey[a]][2])];
  return `${name(a[0])} et ${name(a[1])}`}
function others(){
  const l=found.decks,sort=l.map((d,j)=>j);if(!style)sort.sort((a,b)=>!a?-1:!b?1:l[b].z-l[a].z);
  $('cmoret').hidden=l.length<2;$('cmoret').textContent=style?'Autres propositions':'Le meilleur de chaque style';
  $('cmore').innerHTML=l.length<2?'':sort.map(j=>{const d=l[j];
    const own=d.d.filter(k=>!want.includes(key(k))&&!l.some((e,i)=>i!==j&&e.d.includes(k))),f=[...own,...d.d.filter(k=>!own.includes(k)&&!want.includes(key(k)))].slice(0,3);
    return `<button class="deck" data-at="${j}" aria-pressed="${j===at}"><span class="strip">${f.map(k=>`<i style="--k:${KIND(CARDS[T.ids[k]][1])};display:block;min-height:0">${burst(T.ids[k])}</i>`).join('')}</span><b>${!style?`${esc(d.style||'Le meilleur')}<small>${grade(d)}</small>`:grade(d)}<small>${j||!style?'':'Le meilleur. '}Avec ${esc(list(f,3).replace(/, ([^,]*)$/,' et $1'))}</small></b></button>`}).join('')}
function result(){
  const l=found.decks,d=l[at];$('cdeck').classList.remove('old');
  for(const i of ['cgo','cwhy','cwhyt','cnote'])$(i).hidden=!d;$('cgo').style.display=d?'':'none';
  if(!d){$('ctitle').textContent='Pas assez de cartes';$('cscore').innerHTML='';$('cdeck').innerHTML='';others();
    if(found.lack){$('ctitle').textContent=`Pas de deck ${found.lack}`;$('csay').textContent='Avec tes choix, il n\'y a pas assez de cartes de ce style. Retire une carte voulue ou exclue, ou change de style.';jump();return}
    jump();$('csay').textContent=`Il ne reste que ${plural(found.left,'carte')} : il en faut 12. Réautorise au moins ${plural(12-found.left,'carte')}.`;return}
  $('ctitle').textContent=!style&&d.style?`Le meilleur deck ${d.style}`:at?`${style?style+', proposition':'Proposition'} ${at+1}`:`Le meilleur deck${style?' '+style:''}${want.length+ban.length?' avec tes choix':''}`;
  $('cscore').innerHTML=CUBES?`<b>${signed(10*d.cubes,0)}</b><span>de score, soit ${signed(d.cubes,1)} cube par partie et ${pct(d.p)} de victoires, d'après l'évaluateur</span>`:`<b>${pct(d.p)}</b><span>de victoires, d'après l'évaluateur</span>`;
  const fresh=before&&!at&&said?d.d.filter(k=>!before.d.includes(k)&&!want.includes(key(k))):[],same=fresh.length>8;
  $('csay').textContent=at||!said?(!at&&free&&(want.length+ban.length||style)?`Sans tes choix, le meilleur deck a ${grade(free)}.`:''):`${said}${before?` : ${gap(d,before)}${same?', un deck très différent.':fresh.length?`. Nouveau : ${list(fresh,5)}.`:'.'}`:'.'}`;
  $('cdeck').innerHTML=d.d.map(k=>{const q=key(k),m=want.includes(q);return `<div class="kc${m?' mine':''}">${tile(T.ids[k],CARDS[T.ids[k]][0].length>18?'long':'').replace('</button>',fresh.includes(k)&&!same?'<span class="tag">nouvelle</span></button>':'</button>')}${yn(q,'Garder','Exclure')}</div>`}).join('');
  const all=why(d.d).filter(x=>x.pts>=.5&&x.v>x.b),w=[];
  for(const x of all)if(w.length<3&&!(x.g==='étiquette'&&w.some(y=>y.g==='synergie'&&covers(y.n,x.n))))w.push(x);
  $('cwhyt').hidden=!w.length;$('cwhy').innerHTML=w.map(x=>{const [t,c]=reason(x,d.d);return `<li><b>+${Math.round(x.pts)||1} pt${Math.round(x.pts)>1?'s':''}</b><span><strong>${esc(t)}</strong>${c?` : ${esc(c)}`:''}</span></li>`}).join('');
  others();jump()}
/* sur téléphone, le deck est sous la recherche : un bouton rappelle sa note et y mène */
let away=false;
function jump(){const d=found?.decks[at];$('cjump').hidden=!(open&&away&&found);$('cjump').textContent=d?`Voir le deck : ${grade(d)}`:'Pas assez de cartes'}
new IntersectionObserver(([e])=>{away=!e.isIntersecting&&e.boundingClientRect.top>0;jump()}).observe($('cscore'));
{ /* ce que vaut la note, en peu de mots */
  const e=T.erreurs,f=CUBES?e.favoris[1]!=null&&`${Math.round(10*e.favoris[1])} points de score`:e.favoris[0]!=null&&`${Math.round(e.favoris[0])} points`;
  $('cnote').textContent=`${CUBES?'Le score, ce sont les cubes attendus par partie, multipliés par 10. ':''}C'est une estimation, pas une garantie. Elle est apprise sur des parties IA contre IA avec réflexion, contre des decks variés. ${f?`Elle se trompe en moyenne de ${f} sur les decks qu'elle préfère : un écart plus petit entre deux decks ne veut pas dire grand-chose. `:''}Comme on garde les decks les mieux notés, la vraie valeur est souvent un peu plus basse. Les points de victoire comparent à un deck connu moyen.`}

/* ---- gestes ---- */
$('cstyle').innerHTML='<option value="">Tous : le meilleur de chaque style</option>'+STYLES.map(s=>`<option>${esc(s)}</option>`).join('');$('cstyle').value=style;
$('cstyle').onchange=()=>{style=$('cstyle').value;said=style?`Style ${style}`:'Tous les styles';save();ask()};
const read=i=>{const [n,t,c,p]=CARDS[i];toast(`${n}, coût ${c}, puissance ${p}. ${t||'Sans capacité'}`)};
$('cons').addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;const s=b.dataset;
  if(b.id!=='cplay'&&sure){sure=0;$('cplay').textContent='Jouer avec ce deck'}
  if(b.id==='cjump')document.activeElement.blur();
  if(s.w)wish(s.w);else if(s.x)shun(s.x);
  else if(s.read)read(byKey[s.read]);else if(s.c)read(+s.c);
  else if(s.price){price=price===+s.price?null:+s.price;all=false;look();$('clist').scrollTop=0;$('ccosts').querySelector(`[data-price="${s.price}"]`).focus()}
  else if('all' in s){all=true;look()}
  else if(s.bulk){const l=groups[s.bulk][1].filter(k=>!want.includes(k)),done=l.every(k=>ban.includes(k));
    change(()=>{ban=done?ban.filter(k=>!l.includes(k)):[...l.filter(k=>!ban.includes(k)),...ban]},done?`${plural(l.length,'carte')} de nouveau permise${l.length>1?'s':''}`:`${plural(l.length,'carte')} exclue${l.length>1?'s':''}`)}
  else if('wide' in s){wide=!wide;mine()}
  else if('undo' in s){const o=JSON.parse(back.pop());want=o.want;ban=o.ban;save();said='Geste annulé';marks();mine();ask()}
  else if('wipe' in s)change(()=>{want=[];ban=[]},'Tout est effacé');
  else if(s.at){at=+s.at;before=null;result();$('cout').scrollIntoView({block:'start'})}
  else if(b.id==='cjump')$('cout').scrollIntoView({block:'start'});
  else if(b.id==='cedit2'){const d=found.decks[at];leave();window.DUEL.edit(d.d.map(key),title(d));$('builder').scrollIntoView({block:'start'})}
  else if(b.id==='cplay'){
    if(window.DUEL.begun()&&!sure){sure=1;b.textContent='Abandonner la partie en cours ?';return}
    sure=0;b.textContent='Jouer avec ce deck';const d=found.decks[at];
    window.DUEL.ready.then(()=>{leave();window.DUEL.fight(d.d.map(key),title(d));scrollTo(0,0)})}});
$('cq').oninput=()=>{all=false;look();$('clist').scrollTop=0};
$('cq').onkeydown=e=>{                                            // au clavier : Entrée veut la première carte, Maj + Entrée l'exclut
  if(e.key!=='Enter')return;e.preventDefault();const k=groups[0]?.[0]!=='Dans le nom'?null:groups[0][1][0];
  if(k){e.shiftKey?shun(k):wish(k);e.target.select()}};

/* ---- passer d'un outil à l'autre : le tuteur gère les boutons, on ajoute seulement le nôtre ---- */
const leave=()=>$('modes').querySelector('[data-mode=""]').click();
$('modes').addEventListener('click',e=>{
  const b=e.target.closest('[data-mode]');if(!b)return;
  open=b.dataset.mode==='cons';document.body.classList.toggle('cons',open);
  if(open&&!found)ask()});
look();mine();
if(location.hash==='#constructeur'||(!location.hash&&store.get('mode')==='cons'))$('modes').querySelector('[data-mode=cons]').click();
window.CONS={why:d=>why(d.map(k=>rank.get(k))),state:()=>({want,ban,style,found:found&&{...found,decks:found.decks.map(d=>({...d,cards:d.d.map(key)}))}})};      // pour tests/constructeur.py
}
