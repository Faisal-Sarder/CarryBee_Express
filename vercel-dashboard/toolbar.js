window.refreshToolbar=()=>{
 const fmt=d=>d?new Intl.DateTimeFormat('en-US',{month:'short',day:'2-digit',timeZone:'UTC'}).format(new Date(d+'T00:00:00Z')):'';
 const year=dateTo?dateTo.slice(0,4):'';
 $('#dateLabel').textContent=dateFrom&&dateTo?fmt(dateFrom)+' – '+fmt(dateTo)+', '+year:'Date range';
 const list=scoped(),b=sum(list,'b'),n=sum(list,'n');
 $('#slaSummary').textContent=b+' breaches · '+pct(b,n)+' of '+n+' orders';
};
const search=$('#dashboardSearch'),results=$('#searchResults');
function closeSearch(){results.hidden=true}
search.addEventListener('input',()=>{
 const q=search.value.trim().toLowerCase();
 if(!q){closeSearch();return}
 const entries=[
 ...sections.map(([n])=>({type:'section',name:n})),
 ...[...new Set(summary.cities.map(x=>x.city))].sort().map(n=>({type:'city',name:n})),
 ...[...new Set(summary.riders.map(x=>x.name))].sort().map(n=>({type:'rider',name:n}))
 ].filter(x=>x.name.toLowerCase().includes(q)).slice(0,10);
 results.innerHTML=entries.length?entries.map(x=>'<button type="button" data-search-type="'+x.type+'" data-search-value="'+esc(x.name)+'"><span>'+esc(x.name)+'</span><small>'+x.type+'</small></button>').join(''):'<p>No matches found.</p>';
 results.hidden=false;
});
results.addEventListener('click',e=>{
 const b=e.target.closest('[data-search-type]');if(!b)return;
 const value=b.dataset.searchValue;
 riderQuery='';
 if(b.dataset.searchType==='city'){cityFilter=value;$('#cityFilter').value=value;page='Dashboard'}
 else if(b.dataset.searchType==='rider'){riderQuery=value;cityFilter='all';$('#cityFilter').value='all';page='Teams'}
 else page=value;
 pageIndex=0;search.value='';closeSearch();render();
});
document.addEventListener('click',e=>{
 if(e.target.closest('[data-reset-dashboard]')){if(dateFrom&&dateTo){$('#resetFilters').click();page='Dashboard';render()}}
 if(!e.target.closest('.search-control'))closeSearch();
 document.querySelectorAll('.public-shell details[open]').forEach(d=>{if(!d.contains(e.target))d.open=false});
});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){closeSearch();document.querySelectorAll('.public-shell details[open]').forEach(d=>d.open=false)}});
$('#applyDates').onclick=()=>{$('.date-control').open=false};
window.refreshToolbar();
