const $=s=>document.querySelector(s);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const sections=[['Dashboard','grid'],['Deliveries','file'],['Teams','team'],['Analytics','chart'],['Activity','chat'],['Calendar','calendar'],['Cities','pin']];
let page='Dashboard',summary={cities:[],riders:[],activity:[]},cities=[],cityFilter='all',dateFrom='',dateTo='',pageIndex=0,riderQuery='';
const sum=(a,k)=>a.reduce((n,x)=>n+(Number(x[k])||0),0);
const pct=(a,b)=>b?(100*a/b).toFixed(1)+'%':'0.0%';
const inRange=x=>(!dateFrom||x.day>=dateFrom)&&(!dateTo||x.day<=dateTo)&&(cityFilter==='all'||x.city===cityFilter);
const scoped=()=>summary.cities.filter(inRange);
function grouped(rows,key,fields,meta){
 const m=new Map();rows.forEach(x=>{const k=x[key];if(!m.has(k))m.set(k,{...meta(x)});const g=m.get(k);fields.forEach(f=>g[f]=(g[f]||0)+(Number(x[f])||0))});return [...m.values()];
}
const metrics=['n','d','r','l','b','h'];
function riderSummary(){return grouped(summary.riders.filter(inRange),'name',metrics,x=>({name:x.name,working_area:x.area}))}
function updateCities(){cities=grouped(scoped(),'city',metrics,x=>({city:x.city,orders:0,delivered:0})).map(x=>({...x,orders:x.n,delivered:x.d}))}
function nav(){
 $('#topNav').innerHTML=sections.map(([n])=>'<button class="navtab '+(n===page?'active':'')+'" data-page="'+n+'">'+n+'</button>').join('');
 $('#sideUtilities').innerHTML='<button type="button" data-page="Settings" title="Settings" aria-label="Settings" class="'+(page==='Settings'?'active':'')+'">'+icon('settings')+'<span>Settings</span></button>';
 $('#sideNav').innerHTML=sections.map(([n,i])=>'<button aria-label="'+n+'" title="'+n+'" class="'+(n===page?'active':'')+'" data-page="'+n+'">'+icon(i)+'<span>'+n+'</span></button>').join('');
}
function table(headers,rows){return '<div class="public-table-wrap"><table class="public-table"><thead><tr>'+headers.map(h=>'<th>'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'}
function secondary(){
 const list=scoped();let heading=page,headers=[],rows=[];
 if(page==='Cities'){
  heading='City performance';headers=['City','Orders','Delivered','Returned','Lost','Success rate','SLA breaches'];
  rows=[...cities].sort((a,b)=>b.n-a.n).map(c=>[c.city,c.n,c.d,c.r,c.l,pct(c.d,c.n),c.b]);
 }else if(page==='Teams'){
  heading='Rider performance';headers=['Rider','Area','Orders','Delivered','Returned','Return rate'];
  rows=riderSummary().filter(r=>!riderQuery||r.name===riderQuery).sort((a,b)=>b.d-a.d).map(r=>[r.name,r.working_area,r.n,r.d,r.r,pct(r.r,r.n)]);
 }else if(page==='Activity'){
  heading='Order activity by day';headers=['Log date','City','Status','Events'];
  rows=summary.activity.filter(inRange).sort((a,b)=>b.day.localeCompare(a.day)).map(x=>[x.day,x.city,x.status,x.n]);
 }else if(page==='Analytics'){
  heading='Delivery analytics by weekday';headers=['Weekday','Orders','Delivered','Returned','Lost','SLA breaches','Average hours'];
  rows=['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'].map((name,i)=>{
   const a=list.filter(o=>new Date(o.day+'T00:00:00Z').getUTCDay()===i),n=sum(a,'n');
   return [name,n,sum(a,'d'),sum(a,'r'),sum(a,'l'),sum(a,'b'),n?(sum(a,'h')/n).toFixed(1):'—'];
  });
 }else{
  heading=page==='Calendar'?'Delivery calendar':'Delivery summary by day and city';
  headers=['Date','City','Orders','Delivered','Returned','Lost','SLA breaches','Average hours'];
  rows=[...list].sort((a,b)=>b.day.localeCompare(a.day)).map(x=>[x.day,x.city,x.n,x.d,x.r,x.l,x.b,x.n?(x.h/x.n).toFixed(1):'—']);
 }
 const pages=Math.max(1,Math.ceil(rows.length/40));pageIndex=Math.min(pageIndex,pages-1);
 $('#content').innerHTML='<article class="public-view-card"><h2>'+heading+'</h2>'+(page==='Teams'&&riderQuery?'<button data-clear-rider>Clear rider filter</button>':'')+table(headers,rows.slice(pageIndex*40,(pageIndex+1)*40))+
 '<div class="pager"><button id="prevPage" '+(pageIndex===0?'disabled':'')+'>Previous</button><span>Page '+(pageIndex+1)+' of '+pages+'</span><button id="nextPage" '+(pageIndex===pages-1?'disabled':'')+'>Next</button></div></article>';
}
function settingsPage(){
 const saved=readPreferences();
 $('#content').innerHTML='<article class="public-view-card settings-card"><h2>Workspace settings</h2><p>Choose the default filters for this browser.</p><form id="preferencesForm"><label>Default delivery city<select id="defaultCity" class="select"><option value="all">All delivery cities</option>'+[...new Set(summary.cities.map(x=>x.city))].sort().map(c=>'<option value="'+esc(c)+'">'+esc(c)+'</option>').join('')+'</select></label><div class="settings-actions"><button type="submit">Save settings</button><button type="button" id="restorePreferences">Restore defaults</button></div><p id="settingsFeedback" role="status"></p></form></article>';
 $('#defaultCity').value=saved.city||'all';
 $('#preferencesForm').onsubmit=e=>{e.preventDefault();try{localStorage.setItem('carrybee-display-preferences',JSON.stringify({city:$('#defaultCity').value}));cityFilter=$('#defaultCity').value;$('#cityFilter').value=cityFilter;$('#settingsFeedback').textContent='Settings saved for this browser.'}catch{$('#settingsFeedback').textContent='Browser storage is unavailable.'}};
 $('#restorePreferences').onclick=()=>{try{localStorage.removeItem('carrybee-display-preferences')}catch{}$('#defaultCity').value='all';cityFilter='all';$('#cityFilter').value='all';$('#settingsFeedback').textContent='Default settings restored.'};
}
function readPreferences(){try{return JSON.parse(localStorage.getItem('carrybee-display-preferences')||'{}')||{}}catch{return {}}}
function render(){updateCities();nav();window.refreshToolbar?.();$('#pageTitle').textContent=page==='Dashboard'?'Welcome back, Faisal':page;$('#pageSub').textContent='Delivery and SLA overview · '+sum(scoped(),'n')+' orders';if(page==='Dashboard')dashboard();else if(page==='Settings')settingsPage();else secondary()}
function bindFilters(){
 $('#dateFrom').value=dateFrom;$('#dateTo').value=dateTo;
 $('#cityFilter').innerHTML='<option value="all">All delivery cities</option>'+[...new Set(summary.cities.map(o=>o.city))].sort().map(c=>'<option value="'+esc(c)+'">'+esc(c)+'</option>').join('');
 $('#dateFrom').onchange=e=>{dateFrom=e.target.value;if(dateTo&&dateFrom>dateTo){dateTo=dateFrom;$('#dateTo').value=dateTo}pageIndex=0;render()};
 $('#dateTo').onchange=e=>{dateTo=e.target.value;if(dateFrom&&dateTo<dateFrom){dateFrom=dateTo;$('#dateFrom').value=dateFrom}pageIndex=0;render()};
 $('#cityFilter').onchange=e=>{cityFilter=e.target.value;pageIndex=0;render()};
 $('#resetFilters').onclick=()=>{const days=summary.cities.map(o=>o.day).sort();dateFrom=days[0];dateTo=days.at(-1);cityFilter='all';pageIndex=0;$('#dateFrom').value=dateFrom;$('#dateTo').value=dateTo;$('#cityFilter').value='all';render()};
}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-page]');if(b&&(b.dataset.page==='Settings'||sections.some(([n])=>n===b.dataset.page))){page=b.dataset.page;riderQuery='';pageIndex=0;render();window.scrollTo(0,0)}
 if(e.target.closest('[data-clear-rider]')){riderQuery='';pageIndex=0;secondary()}
 if(e.target.id==='prevPage'){pageIndex=Math.max(0,pageIndex-1);secondary()}
 if(e.target.id==='nextPage'){pageIndex++;secondary()}
});
fetch('/summary.json').then(r=>{if(!r.ok)throw Error('Data unavailable');return r.json()}).then(data=>{
 summary=data;const days=summary.cities.map(o=>o.day).sort();dateFrom=days[0];dateTo=days.at(-1);bindFilters();const preferred=readPreferences().city;if(preferred&&[...$('#cityFilter').options].some(o=>o.value===preferred)){cityFilter=preferred;$('#cityFilter').value=preferred}render();
}).catch(()=>{$('#content').textContent='Could not load dashboard data.'});
