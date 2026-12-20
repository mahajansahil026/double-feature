// Persist only the provider IDs the viewer confirms. No logins or account details.
function platformStore(storage=()=>window.localStorage) {
  const key='double-feature:platforms:v1';
  let temporary=null;
  function read() {
    if(temporary!==null) return {ids:temporary,warning:'Changes are available only in this tab.'};
    let raw;
    try {raw=storage().getItem(key);}
    catch {return {ids:[],warning:'This browser only supports changes in this tab.'};}
    if(raw===null) return {ids:[]};
    try {
      const ids=raw.length<=512 && JSON.parse(raw);
      if(!Array.isArray(ids)||ids.length>32||ids.some(id=>!Number.isSafeInteger(id)||id<1)) throw Error();
      return {ids:[...new Set(ids)]};
    } catch {
      return {ids:[],warning:'Saved platforms couldn’t be read. Choose your services again.'};
    }
  }
  function save(ids) {
    try {
      if(ids.length) storage().setItem(key,JSON.stringify(ids));
      else storage().removeItem(key);
      temporary=null;
    } catch {temporary=[...ids];}
  }
  return {read,save};
}

function platformLogo(service,esc) {
  return /^\/[\w-]+\.(?:png|jpe?g|webp)$/i.test(service.logo)
    ? `<img src="https://image.tmdb.org/t/p/w92${esc(service.logo)}" alt="" width="32" height="32">` : '';
}

function platformBadges(ott,id,esc) {
  const ids=ott?.matches?.[id];
  if(!ids?.length) return '';
  const providers=ott.services.filter(s=>ids.includes(s.id));
  return `<span class="ott-badges">${providers.map(s=>
    `<span>${platformLogo(s,esc)}${esc(s.name)}</span>`).join('')}</span>`;
}

function streamingView({root,data,store,movieCard,esc,icon,send}) {
  const {services,params,genres,missing,sorts,listSorts}=data.ott;
  const saved=params.source==='watchlist';
  const selected=services.filter(s=>params.ids.includes(s.id));
  const edit=()=>root.ottDraft!=null || !selected.length;
  const ids=()=>root.ottDraft ?? params.ids;
  const btn=(action,label,style='secondary',extra='')=>
    `<button data-ott="${action}" class="${style}" ${extra}>${label}</button>`;
  function picker() {
    const draft=ids();
    return `<div class="ott-picker">
      <div class="ott-row"><h2 tabindex="-1">Choose your platforms</h2>
        <span aria-live="polite">${draft.length} selected</span></div>
      <p>Show films included with any selected subscription in India.</p>
      <div class="ott-services" role="group" aria-label="Subscription platforms">${services.map(s=>
        `<button data-ott="toggle" data-provider="${s.id}" aria-pressed="${draft.includes(s.id)}">
          ${platformLogo(s,esc)}<span>${esc(s.name)}</span><i>${icon('check')}</i></button>`).join('')}</div>
      <div class="ott-actions">
        ${btn('apply',icon('screen')+(saved?'Check watchlist':'Show movies'),'primary',draft.length?'':'disabled')}
        ${selected.length?btn('cancel','Cancel'):''}
        ${btn('clear','Deselect all','ott-text',draft.length?'':'disabled')}
        ${selected.length?btn('forget','Forget platforms','ott-text ott-forget'):''}
      </div>
      <p class="ott-save">${esc(store.read().warning || 'Your choices are saved in this browser. Anyone using this profile can see them.')}</p>
    </div>`;
  }
  function filter(key,label,choices) {
    return `<label>${label}<span class="select-wrap"><select data-ott-filter="${key}" aria-label="${label}">
      ${choices.map(([id,name])=>`<option value="${esc(id)}" ${String(params[key])===String(id)?'selected':''}>${esc(name)}</option>`).join('')}
      </select>${icon('down')}</span></label>`;
  }
  function filters() {
    const genreList=Object.entries(genres).sort((a,b)=>a[1].localeCompare(b[1],'en'));
    const allSorts=saved?listSorts:sorts;
    return `<div class="ott-row ott-top"><div role="group" class="ott-tabs" aria-label="Movies to check">
      ${btn('discover','Discover','',`aria-pressed="${!saved}"`)}
      ${btn('watchlist','My watchlist','',`aria-pressed="${saved}"`)}
      </div>${btn('reset','Reset filters','ott-text')}</div>
      <div class="filters ott-filters">
      ${filter('language','Original language',Object.entries(data.languages))}
      ${filter('genre','Genre',[[0,'All genres'],...genreList])}
      ${filter('year','Release year',data.years.map(y=>[y||0,y||'All years']))}
      ${filter('sort','Sort by',allSorts.map(s=>[s,s]))}</div>`;
  }
  function html(pages) {
    const warning=store.read().warning;
    const empty=saved&&!data.watchCount?'Your watchlist is empty. Tap the bookmark on a poster to add a movie.'
      : missing?'No subscriptions could be confirmed on this page. Retry the missing listings.'
      : 'No matching films on this page. Try another platform, language or year.';
    return `<section class="results ott-page">
      <div class="ott-row"><div><div class="ott-label">${icon('screen')} OTT · India</div>
        <h1>My platforms</h1></div>
        <button class="secondary" data-view="explore">All movies ${icon('right')}</button></div>
      <p class="ott-info">Subscriptions only · JustWatch via TMDB</p>
      <div class="ott-edit" ${edit()?'':'hidden'}>${edit()?picker():''}</div>
      <div class="ott-content" ${edit()?'hidden':''}>
        <div class="ott-selected"><div class="ott-summary">${selected.map(s=>
          `<span>${platformLogo(s,esc)}${esc(s.name)}</span>`).join('')}</div>
          ${btn('edit','Change platforms','ott-text')}</div>
        ${warning?`<p class="ott-warning" role="status">${esc(warning)}</p>`:''}
        ${filters()}
        ${missing?`<div class="ott-warning" role="status">${missing} ${missing===1?'listing':'listings'} couldn’t be checked. ${btn('retry','Retry listings','ott-text')}</div>`:''}
        ${data.items.length?`<h2>${saved?'From your watchlist':'Included with your plans'}</h2>
          <p>${saved?'Watchlist results include rated films.':'Rated and watched titles are hidden.'} Open any movie to see Where to Watch.</p>
          <div class="grid">${data.items.map(id=>movieCard(id,data.personalized)).join('')}</div>`
          :data.errors.length?'':`<div class="ott-empty">${empty}</div>`}
        ${pages}
      </div>
      <p class="ott-foot">Rentals, purchases and free-only offers are excluded. Availability, plans and audio languages can vary.</p>
    </section>`;
  }
  function submit(next) {
    delete root.ottDraft;
    root.ottPending=next;
    send({kind:'streaming',params:next});
  }
  function modify(key,value) {
    const current=root.ottPending||params;
    submit({...current,[key]:key==='year'||key==='genre'?Number(value):value});
  }
  function change(b) {
    const d=b.dataset;
    const box=root.querySelector('.ott-edit');
    const content=root.querySelector('.ott-content');
    switch(d.ott) {
      case 'edit': root.ottDraft=[...params.ids];break;
      case 'toggle': {
        const id=Number(d.provider);
        root.ottDraft=ids().includes(id)?ids().filter(i=>i!==id):[...ids(),id];
        break;
      }
      case 'clear':root.ottDraft=[];break;
      case 'cancel':delete root.ottDraft;break;
      case 'forget':store.save([]);return submit({ids:[],source:params.source});
      case 'apply': {
        const chosen=services.filter(s=>ids().includes(s.id)).map(s=>s.id);
        if(!chosen.length) return;
        store.save(chosen);
        return submit({...params,ids:chosen});
      }
      case 'reset':return submit({ids:params.ids,source:params.source});
      case 'watchlist':
      case 'discover':
        if(d.ott!==params.source) submit({...params,source:d.ott,sort:d.ott==='watchlist'?listSorts[0]:sorts[0]});
        return;
      case 'retry':return send({kind:'retry'});
      default:return;
    }
    box.hidden=!edit();
    content.hidden=edit();
    box.innerHTML=edit()?picker():'';
    if(d.ott==='toggle') box.querySelector(`[data-provider="${d.provider}"]`)?.focus({preventScroll:true});
    else if(d.ott==='edit') box.querySelector('h2')?.focus({preventScroll:true});
    else if(d.ott==='cancel') content.querySelector('[data-ott="edit"]')?.focus({preventScroll:true});
  }
  return {html,change,modify};
}
