/* Le choix de l'apparence : trois styles (habits.css), chacun avec ses couleurs. */
{
const {$,store,skin,redraw,burst}=window.DUEL,root=document.documentElement;
const SKINS={
  email:['Émail et laiton',{petrole:['Pétrole','#123b47','#f3d79a'],emeraude:['Émeraude','#0f3d2e','#f3d79a'],grenat:['Grenat','#431720','#f3d79a'],nacre:['Nacre','#dfe8e7','#14252b']}],
  bassin:['Le bassin',{lagon:['Lagon','#1a6072','#fff'],piscine:['Piscine','#8fd6e0','#0c2f3a'],nuit:['Bain de minuit','#0d2742','#fff'],etang:['Étang','#24604a','#fff']}],
  allumettes:["Boîtes d'allumettes",{petrole:['Pétrole','#0e2e37','#fff'],gris:['Gris clair','#dfe4e4','#14161c'],jaune:['Jaune','#f3b51f','#14161c']}]};
const VIEW={
  email:'<rect width="120" height="84" fill="#123b47"/><rect x="33" y="10" width="54" height="64" rx="6" fill="#e3b04b"/><rect x="38" y="15" width="44" height="44" rx="3" fill="#c23a22"/><path d="M60 59L38 30M60 59L48 15M60 59V15M60 59L72 15M60 59L82 30" stroke="#f0c763" stroke-width="1.5"/><circle cx="60" cy="38" r="12" fill="#f3b51f" stroke="#f0c763" stroke-width="2"/><circle cx="84" cy="71" r="9" fill="#f6f3ea" stroke="#d79d30" stroke-width="2.5"/>',
  bassin:'<rect width="120" height="84" fill="#23788a"/><path d="M0 20q18 14 40 2t44 6 40-8M0 62q22-14 46-2t40-4 36 4" fill="none" stroke="#c9f3f7" stroke-width="2" opacity=".5"/><rect x="44" y="24" width="52" height="60" rx="8" fill="#03222c" opacity=".4"/><g transform="rotate(-5 60 42)"><rect x="33" y="9" width="54" height="64" rx="8" fill="#f6f3ea"/><rect x="38" y="14" width="44" height="42" rx="5" fill="#ffd98a"/><circle cx="60" cy="35" r="15" fill="#d8402a"/><path d="M38 44h44M38 50h44" stroke="#ffd98a" stroke-width="3"/><path d="M76 60q12 0 12 0v10a9 9 0 1 1-12-10z" fill="#1d6a7d" stroke="#f6f3ea" stroke-width="2"/></g>',
  allumettes:'<rect width="120" height="84" fill="#0e2e37"/><rect x="33" y="10" width="54" height="64" rx="6" fill="#f6f3ea"/><path d="M33 16a6 6 0 0 1 6-6h42a6 6 0 0 1 6 6v42H33z" fill="#e0391f"/><path d="M60 14l5 14 14-5-8 12 8 12-14-5-5 14-5-14-14 5 8-12-8-12 14 5z" fill="#f3b51f"/>'};
$('modes').insertAdjacentHTML('beforeend','<button class="habit" id="dressup" aria-haspopup="dialog"><span>Apparence</span><svg viewBox="0 0 26 26" aria-hidden="true"><rect x="3" y="7" width="12" height="16" rx="2" fill="none" stroke="currentColor" stroke-width="2.4" transform="rotate(-9 9 15)"/><rect x="11" y="4" width="12" height="16" rx="2" fill="currentColor" transform="rotate(8 17 12)"/></svg></button>');
document.body.insertAdjacentHTML('beforeend',`<dialog id="dress" aria-labelledby="dresst"><h2 id="dresst">Apparence</h2><div id="skins" role="group" aria-label="Style">${Object.entries(SKINS).map(([k,[n]])=>`<button data-habit="${k}"><svg viewBox="0 0 120 84" aria-hidden="true">${VIEW[k]}</svg>${n}</button>`).join('')}</div><h3>Couleur</h3><div id="tints" role="group" aria-label="Couleur"></div><button class="big" id="dressok">Fermer</button></dialog>`);
let looks=store.get('looks')||{allumettes:store.get('look')};
function wear(k,tint){
  if(!SKINS[k])k='email';
  const all=SKINS[k][1],c=all[tint]?tint:all[looks[k]]?looks[k]:Object.keys(all)[0],change=k!==skin();
  root.dataset.skin=k;root.dataset.look=c;looks[k]=c;
  $('tints').innerHTML=Object.entries(all).map(([t,[n,bg,ink]])=>`<button data-tint="${t}" aria-pressed="${t===c}" style="--c:${bg};--i:${ink}">${n}</button>`).join('');
  for(const b of $('skins').children)b.setAttribute('aria-pressed',b.dataset.habit===k);
  if(change){for(const s of document.querySelectorAll('svg.est'))s.outerHTML=burst(+s.dataset.b);redraw()}}
$('dressup').onclick=()=>$('dress').showModal();$('dressok').onclick=()=>$('dress').close();
$('dress').onclick=e=>{
  if(e.target===$('dress')){$('dress').close();return}
  const s=e.target.closest('[data-habit]'),t=e.target.closest('[data-tint]');if(!s&&!t)return;
  wear(s?s.dataset.habit:skin(),t?.dataset.tint);store.set('skin',skin());store.set('looks',looks);
  if(t)$('tints').querySelector('[aria-pressed=true]').focus()};
wear(skin());
/* le reflet des cartes suit la souris */
let wait=0;
for(const z of document.querySelectorAll('.play,#tut'))z.addEventListener('pointermove',e=>{if(e.pointerType!=='mouse'||skin()!=='email'||wait)return;wait=requestAnimationFrame(()=>{wait=0;z.style.setProperty('--mx',(e.clientX/innerWidth*2-1).toFixed(2))})});
}
