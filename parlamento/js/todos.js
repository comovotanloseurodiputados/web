{
const $=id=>document.getElementById(id);
let lang=(()=>{const q=new URLSearchParams(location.search).get('lang');if(q==='en'||q==='es')return q;try{return localStorage.getItem('idioma')==='en'?'en':'es'}catch(e){return'es'}})();
const L=(e,n)=>lang==='en'?n:e,esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const Y={1:'1979-1984',2:'1984-1989',3:'1989-1994',4:'1994-1999',5:'1999-2004',6:'2004-2009',7:'2009-2014',8:'2014-2019',9:'2019-2024',10:'2024-'};
const ord=k=>lang==='en'?k+({1:'st',2:'nd',3:'rd'}[k]||'th'):k+'.ª';
const VT={f:['--vf',()=>L('A favor','For')],c:['--vc',()=>L('En contra','Against')],a:['--va',()=>L('Abstención','Abstention')],n:['--vn',()=>L('No votó','Did not vote')]};
const fe=d=>d?d.split('-').reverse().map(Number).join('/'):'',mil=n=>n.toLocaleString(L('es-ES','en-GB'));
const lim0=s=>String(s).toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'');
const PAIS=c=>{try{return new Intl.DisplayNames([lang],{type:'region'}).of(c==='GB'?'GB':c)}catch(e){return c}};
let t=10,D={},cur=null,vot=null,lim=12,tinte='voto',pais='',REF=null,hit=[];
const trae=u=>fetch(u).then(r=>{if(!r.ok)throw new Error(u);return r.json()});
trae('datos/referencias.json').then(d=>{REF=d;if(vot)pintaVoto()}).catch(()=>{REF={}});
function carga(k){t=+k;if(D[t]){cur=D[t];listo();return}$('cuenta').textContent=L('Cargando…','Loading…');$('lista').innerHTML='';
 trae(`datos/t${t}.json`).then(d=>{d.v.forEach(v=>{v.q=lim0(v[2]+' '+v[3])});D[t]=d;if(+k===t){cur=d;listo()}}).catch(()=>{$('cuenta').textContent=L('No se pudieron cargar los datos.','Could not load the data.')})}
function listo(){vot=cur.v[0];lim=12;pinta()}
function legs(){$('leg').innerHTML=Object.keys(Y).map(k=>`<button data-t="${k}" aria-pressed="${+k===t}"><b>${ord(k)}</b><small>${Y[k]}${k==10?L('hoy','now'):''}</small></button>`).join('')}
const titulo=v=>v[2]?(lang==='en'&&v[3]?v[3]:v[2]):L(`Votación n.º ${String(v[0]).split('-')[1]} sobre un texto completo`,`Vote no. ${String(v[0]).split('-')[1]} on a whole text`);
const otro=v=>v[2]&&v[3]?(lang==='en'?v[2]:v[3]):'';
const cuenta=s=>{const c={f:0,c:0,a:0,n:0};for(const x of s)if(c[x]!==undefined)c[x]++;return c};
const mini=c=>`<div class="mini">${['f','c','a','n'].map(k=>c[k]?`<i style="flex:${c[k]};background:var(${VT[k][0]})"></i>`:'').join('')}</div>`;
function lista(){if(!cur)return;const q=lim0($('q').value.trim()).split(/\s+/).filter(Boolean),r=cur.v.filter(v=>q.every(w=>v.q.includes(w)));
 $('cuenta').textContent=r.length?L(`${mil(r.length)} votaciones de textos completos en la ${t}.ª legislatura`,`${mil(r.length)} votes on whole texts in the ${ord(t)} term`):L('Ninguna votación coincide.','No votes match.');
 $('lista').innerHTML=r.slice(0,lim).map(v=>{const c=cuenta(v[8]);return `<button data-v="${esc(v[0])}" aria-current="${v===vot}"><time>${fe(v[1])}</time><span>${esc(titulo(v))}${otro(v)?`<em lang="${L('en','es')}">${esc(otro(v))}</em>`:''}</span><span>${mini(c)}<small>${c.f} ${L('sí','for')}, ${c.c} no, ${c.a} abst.</small></span></button>`}).join('');$('mas').hidden=r.length<=lim}
function enlaces(v){const R=REF&&REF[v[0]];if(!R)return '';const[d,ref,ta,proc,ty,link]=R,o=[];let m=String(ta||'').match(/^P(\d+)_TA\((\d{4})\)(\d{4})$/);
 if(m)o.push([`https://www.europarl.europa.eu/doceo/document/TA-${m[1]}-${m[2]}-${m[3]}_${L('ES','EN')}.html`,L('Texto aprobado','Adopted text')]);
 m=String(ref).match(/^(RC-B|A|B)(\d+)-(\d{4})\/(\d{4})$/);if(m)o.push([`https://www.europarl.europa.eu/doceo/document/${m[1]==='RC-B'?'RC':m[1]}-${m[2]}-${m[4]}-${m[3]}_${L('ES','EN')}.html`,L(`Documento votado (${ref})`,`Document voted on (${ref})`)]);else if(link)o.push([link,L('Documento en el Parlamento','Document at Parliament')]);
 const pr=String(proc||'').replace(/^(\d{4})\/(\d{4})\/([A-Z]{3})$/,'$1/$2($3)');if(/^\d{4}\/\d{4}\([A-Z]{3}\)$/.test(pr))o.push([`https://oeil.europarl.europa.eu/oeil/en/procedure-file?reference=${pr}`,L('Ficha del procedimiento','Procedure file')]);
 if(t>8)o.push([`https://howtheyvote.eu/votes/${v[0]}`,'HowTheyVote']);
 return o.length?`<ul>${o.map(([u,n])=>`<li><a href="${esc(u)}" target="_blank" rel="noopener">${esc(n)}</a></li>`).join('')}</ul>`:''}
function pintaVoto(){const v=vot;if(!v){$('voto').innerHTML='';return}const c=cuenta(v[8]);
 $('voto').innerHTML=`<div class="vt"><b>${esc(titulo(v))}</b>${otro(v)?`<p lang="${L('en','es')}">${esc(otro(v))}</p>`:''}<p>${fe(v[1])}. ${L(`Resultado oficial: ${v[4]} a favor, ${v[5]} en contra, ${v[6]} abstenciones`,`Official result: ${v[4]} for, ${v[5]} against, ${v[6]} abstentions`)}${v[7]?v[7]==='ADOPTED'?L('. Aprobada','. Adopted'):L('. Rechazada','. Rejected'):''}.</p>${enlaces(v)}</div>`;
 $('ley').innerHTML=tinte==='voto'?Object.keys(VT).map(k=>`<span><i style="background:var(${VT[k][0]})"></i>${VT[k][1]()}: ${c[k]}</span>`).join(''):cur.g.map(g=>`<span><i style="background:var(--${g[3]})"></i>${esc(L(g[1],g[2]))}</span>`).join('');
 plano();tablas()}
function asientos(N,W,H,filas){const cx=W/2,mg=6,cy=H-mg,R=Math.min(W/2-mg,H-mg*2),r0=R*.36,rs=[...Array(filas)].map((_,i)=>r0+(R*.98-r0)*i/(filas-1)),sum=rs.reduce((a,b)=>a+b);let cs=rs.map(r=>Math.round(N*r/sum));cs[filas-1]+=N-cs.reduce((a,b)=>a+b);
 const out=[];let paso=1e9;rs.forEach((r,i)=>{const n=cs[i];paso=Math.min(paso,Math.PI*r/Math.max(1,n-1));for(let k=0;k<n;k++){const a=Math.PI*(1-k/Math.max(1,n-1));out.push({x:cx+r*Math.cos(a),y:cy-r*Math.sin(a),a,r})}});
 const d=Math.min(paso,(R*.98-r0)/(filas-1));out.sort((p,q)=>q.a-p.a||p.r-q.r);out.d=d;return out}
function plano(){const s=$('hemi'),W=s.clientWidth,H=s.clientHeight;if(!W||!vot)return;const pos=vot[8],P=cur.p,idx=[];for(let i=0;i<P.length;i++)if(pos[i]&&pos[i]!=='.')idx.push(i);
 const N=idx.length,filas=N>600?14:N>400?12:10,A=asientos(N,W,H,filas),r=A.d*.42;hit=[];let o='';
 idx.forEach((i,k)=>{const p=A[k],m=P[i],g=cur.g[m[2]],x=pos[i],off=pais&&m[1]!==pais;hit.push([p.x,p.y,i]);
  o+=`<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${(off?r*.8:r).toFixed(1)}" fill="var(${tinte==='voto'?VT[x][0]:'--'+g[3]})"${off?' opacity=".18"':''}><title>${esc(m[0])}, ${esc(PAIS(m[1]))}, ${esc(L(g[1],g[2]))}: ${VT[x][1]().toLowerCase()}</title></circle>`});
 s.innerHTML=o;s.setAttribute('aria-label',L(`Hemiciclo con ${N} eurodiputados`,`Chamber with ${N} MEPs`))}
function grupoDe(c){const o={};const pos=vot[8];cur.p.forEach((m,i)=>{const x=pos[i];if(!x||x==='.')return;const k=c(m);(o[k]??={f:0,c:0,a:0,n:0})[x]++});return o}
function tablas(){const tot=c=>c.f+c.c+c.a+c.n,fila=(n,c,attr='')=>`<${attr?'button':'div'} class="fila"${attr}><span>${esc(n)}</span><small>${c.f} ${L('sí','for')} · ${c.c} no · ${c.a} abst. · ${c.n} ${L('no votó','absent')}</small>${mini(c)}</${attr?'button':'div'}>`;
 const pg=pais?((()=>{const o={},pos=vot[8];cur.p.forEach((m,i)=>{const x=pos[i];if(!x||x==='.'||m[1]!==pais)return;(o[m[2]]??={f:0,c:0,a:0,n:0})[x]++});return o})()):grupoDe(m=>m[2]);
 $('tg').innerHTML=(pais?`<p class="sub" style="margin:0 0 6px">${L('Solo eurodiputados de','Only MEPs from')} ${esc(PAIS(pais))}</p>`:'')+cur.g.map((g,k)=>pg[k]?fila(L(g[1],g[2]),pg[k]):'').join('');
 const pp=grupoDe(m=>m[1]);$('tp').innerHTML=Object.keys(pp).sort((a,b)=>PAIS(a).localeCompare(PAIS(b),lang)).map(c=>fila(PAIS(c),pp[c],` data-p="${c}" aria-pressed="${c===pais}"`)).join('');
 const cs=Object.keys(pp).sort((a,b)=>PAIS(a).localeCompare(PAIS(b),lang));$('pais').innerHTML=`<option value="">${L('Todos','All')}</option>`+cs.map(c=>`<option value="${c}"${c===pais?' selected':''}>${esc(PAIS(c))}</option>`).join('');if(pais&&!cs.includes(pais)){pais='';}}
function pinta(){legs();lista();pintaVoto()}
function idioma(l){lang=l;try{localStorage.setItem('idioma',l)}catch(e){}document.documentElement.lang=l;
 document.querySelectorAll('[data-en]').forEach(e=>{e.dataset.es??=e.textContent;e.textContent=l==='en'?e.dataset.en:e.dataset.es});
 document.querySelectorAll('[data-en-at]').forEach(e=>{const[a,v]=e.dataset.enAt.split('|');e.dataset.esAt??=e.getAttribute(a)||'';e.setAttribute(a,l==='en'?v:e.dataset.esAt)});
 document.querySelectorAll('.idi button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.l===l));document.title=L('Cómo vota el Parlamento Europeo','How the European Parliament votes');if(cur)pinta();else legs()}
document.addEventListener('click',ev=>{const b=ev.target.closest('button');if(!b)return;
 if(b.dataset.l)idioma(b.dataset.l);else if(b.dataset.t){$('q').value='';carga(b.dataset.t);legs()}
 else if(b.dataset.v){vot=cur.v.find(v=>String(v[0])===b.dataset.v);lista();pintaVoto();$('sel').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'})}
 else if(b.dataset.p!==undefined){pais=pais===b.dataset.p?'':b.dataset.p;pintaVoto()}
 else if(b.id==='mas'){lim+=24;lista()}else if(b.id==='c-voto'||b.id==='c-grupo'){tinte=b.id==='c-voto'?'voto':'grupo';$('c-voto').setAttribute('aria-pressed',tinte==='voto');$('c-grupo').setAttribute('aria-pressed',tinte==='grupo');pintaVoto()}});
$('q').addEventListener('input',()=>{lim=12;lista()});$('pais').addEventListener('change',()=>{pais=$('pais').value;pintaVoto()});
$('hemi').addEventListener('click',ev=>{const r=$('hemi').getBoundingClientRect(),x=ev.clientX-r.left,y=ev.clientY-r.top;let best=null,bd=1e9;for(const h of hit){const d=(h[0]-x)**2+(h[1]-y)**2;if(d<bd){bd=d;best=h}}if(best&&bd<900){const m=cur.p[best[2]],g=cur.g[m[2]];$('info').innerHTML=`<b>${esc(m[0])}</b>, ${esc(PAIS(m[1]))}, ${esc(L(g[1],g[2]))}: ${VT[vot[8][best[2]]][1]().toLowerCase()}`}});
let rz;addEventListener('resize',()=>{clearTimeout(rz);rz=setTimeout(plano,150)});
idioma(lang);carga(10);
}
