// Calculated from the current session's validated movie cards, without a second profile.
function tasteProfile(movies, ratedIds, watchedIds) {
  const distinct = ids => [...new Set(ids)].map(id=>movies[id]).filter(Boolean);
  const rated = distinct(ratedIds).filter(m=>Number.isInteger(m.stars) && m.stars>=1 && m.stars<=5);
  const watched = distinct(watchedIds);
  const favorites = rated.filter(m=>m.stars>=4);
  const total = rated.reduce((sum,m)=>sum+m.stars,0);
  return {
    sets:{favorites,rated,watched},
    average:rated.length ? (Math.round(total*10/rated.length)/10).toFixed(1) : '—',
    defaultScope:favorites.length ? 'favorites' : rated.length ? 'rated' : 'watched'
  };
}

function tasteGroups(films) {
  const bins={genre:new Map(),language:new Map(),decade:new Map()};
  function add(key,label,movie) {
    const map=bins[key];
    if (!map.has(label)) map.set(label,{label,films:[]});
    map.get(label).films.push(movie);
  }
  for(const m of films) {
    for(const genre of new Set(m.genres || [])) if (genre) add('genre',genre,m);
    add('language',m.language || 'Unknown',m);
    const year=Number(m.year);
    add('decade',Number.isInteger(year) && year>=2000 && year<2100 ? Math.floor(year/10)*10+'s' : 'Unknown',m);
  }
  const ordered=map=>[...map.values()].sort((a,b)=>b.films.length-a.films.length||a.label.localeCompare(b.label,'en'));
  return {
    genre:ordered(bins.genre), language:ordered(bins.language),
    decade:[...bins.decade.values()].sort((a,b)=>a.label.localeCompare(b.label))
  };
}

function tasteSlice(profile, selection={}) {
  const scope=Object.hasOwn(profile.sets,selection.scope) && profile.sets[selection.scope].length
    ? selection.scope : profile.defaultScope;
  const source=profile.sets[scope];
  const groups=tasteGroups(source);
  const group=Object.hasOwn(groups,selection.key) && groups[selection.key].find(g=>g.label===selection.label);
  const matching=group ? group.films : source;
  const counts=[0,0,0,0,0,0];
  for (const m of matching) counts[m.stars||0]++;
  const stars=Number.isInteger(selection.stars) && counts[selection.stars] ? selection.stars : null;
  const films=stars==null ? matching : matching.filter(m=>(m.stars||0)===stars);
  const page=Math.min(Math.max(1,selection.page||1),Math.max(1,Math.ceil(films.length/12)));
  return {scope,source,groups,group,matching,counts,stars,films,page,
          shown:films.slice((page-1)*12,page*12)};
}

function tasteDashboard({data,movies,movieCard,artwork,icon,esc,root,warning,listWarning}) {
  const profile=tasteProfile(movies,data.items,data.tasteWatched||[]);
  const {favorites,rated,watched}=profile.sets;
  const filled=rated.length || watched.length;
  const names={favorites:'Favorites',rated:'All rated',watched:'Watched'};
  const swatches=['#83e3cb','#aa9cff','#ffc451','#ed96b1','#77b9ff','#86a1a3'];
  const privacy=warning || listWarning ? 'Some data may only be available in this tab.'
    : 'Based on this browser’s ratings and watched history.';
  const filter=root.tasteSelection ||= {};
  let state;
  const countLabel=n=>n+' '+(n===1?'film':'films');
  function suggestion() {
    // The Finder accepts one quoted title and year of up to 85 characters and 12 words.
    const film=favorites.find(m=>m.title && m.title.length<=78 && m.title.split(/\s+/).length<=11 && !/["“”]/.test(m.title));
    if (film) {
      const lang=data.languages[film.lang]||'';
      const query=`${lang} movies like "${film.title} (${film.year})"`.trim();
      return `<button class="primary" data-example="${esc(query)}">${icon('spark')}<span>More like ${esc(film.title)}</span></button>`;
    }
    if (!rated.length && watched.length) return '<button class="primary" data-view="watched">Rate watched films</button>';
    if (!rated.length && data.watchCount) return '<button class="primary" data-view="watchlist">Open my watchlist</button>';
    return `<button class="primary" data-view="explore">${icon('explore')}Explore movies</button>`;
  }
  function intro() {
    if (!filled) return 'Rate a movie or mark one as watched to start your dashboard.';
    if (!favorites.length) return 'Give a movie 4 or 5 stars to add it to your favorites.';
    if (favorites.length===1) return 'You have one favorite so far. Rate more films to see what they have in common.';
    const summary=tasteGroups(favorites);
    const [top,second]=summary.genre;
    if(top && top.films.length>1 && top.films.length!==second?.films.length)
      return `${esc(top.label)} appears in ${top.films.length} of your ${favorites.length} favorites.`;
    if(summary.language.length>1) return `Your ${favorites.length} favorites span ${summary.language.length} original languages.`;
    if(summary.decade.length>1) return `Your favorites span ${summary.decade.length} decades, from the ${summary.decade[0].label} to the ${summary.decade.at(-1).label}.`;
    return `You’ve given 4 or 5 stars to ${favorites.length} of the ${rated.length} films you’ve rated.`;
  }
  function hero() {
    const picks=favorites.filter(m=>m.poster).slice(0,3);
    const art=picks.length ? `<div class="ts-posters ts-stack-${picks.length}" aria-hidden="true">${picks.map(m=>
      `<span>${artwork(m.poster,'poster',true)}</span>`).reverse().join('')}</div>`
      : `<div class="ts-ticket" aria-hidden="true"><div>${icon('star',true)}<i></i><i></i></div></div>`;
    return `<section class="ts-hero">
      <div class="ts-copy"><div class="ts-eyebrow">${icon('taste')}Personal dashboard</div>
        <h1>Your movie taste</h1><p>${intro()}</p>${suggestion()}</div>${art}
      </section>`;
  }
  function metrics() {
    return `<dl class="ts-metrics">${[
      ['Rated',rated.length,'star'],['Average',profile.average,'spark'],
      ['Favorites',favorites.length,'love'],['Watched',watched.length,'watched']
    ].map(([name,num,ic])=>`<div><dt>${icon(ic)}${name}</dt><dd>${num}${name==='Average' && rated.length?'<small> / 5</small>':''}</dd></div>`).join('')}</dl>`;
  }
  const scopeTip={
    favorites:'Films you rated 4 or 5 stars.',
    rated:'All your ratings, from 1 to 5 stars.',
    watched:'Only films marked as watched, including unrated films.'
  };
  function segment(key,i,g,inner,color) {
    const active=state.group===g;
    return `<button data-taste="group" data-key="${key}" data-index="${i}" aria-pressed="${active}"
      aria-label="${esc(g.label)} · ${countLabel(g.films.length)}"
      style="--value:${(g.films.length*100/state.source.length).toFixed(3)}%;--tint:${color}">
      ${inner}</button>`;
  }
  function chart(key,title,description,render) {
    const groups=state.groups[key];
    const visible=filter.expanded===key?groups:groups.slice(0,5);
    return `<section class="ts-panel ts-${key}" aria-label="${title}">
      <h3>${title}</h3><p>${description}</p>
      ${!groups.length ? '<p class="ts-missing">No genre information for these movies.</p>' : render(visible)}
      ${groups.length>5?`<button class="ts-expand" data-taste="expand" data-key="${key}"
        aria-expanded="${filter.expanded===key}">${filter.expanded===key?'Show less':'Show all '+groups.length} ${icon('down')}</button>`:''}
    </section>`;
  }
  function genres(groups) {
    return `<div class="ts-bars">${groups.map((g,i)=>segment('genre',i,g,
      `<span>${esc(g.label)}</span><i></i><b>${g.films.length}</b>`,'#ffc142')).join('')}</div>`;
  }
  function languages(groups) {
    let cursor=0;
    const all=state.groups.language;
    const arcs=all.slice(0,5).map((g,i)=>{
      const start=cursor;
      cursor+=g.films.length;
      return `${swatches[i]} ${start*100/state.source.length}% ${cursor*100/state.source.length}%`;
    });
    if(cursor<state.source.length) arcs.push(`${swatches[5]} ${cursor*100/state.source.length}% 100%`);
    return `<div class="ts-languages"><div class="ts-ring" style="background:conic-gradient(${arcs.join(',')})">
      <div><b>${all.length}</b><span>${all.length===1?'language':'languages'}</span></div></div>
      <div class="ts-legend">${groups.map((g,i)=>segment('language',i,g,
        `<i></i><span>${esc(g.label)}</span><b>${g.films.length}</b>`,swatches[Math.min(i,5)])).join('')}
      ${groups.length<all.length ? `<span class="ts-others"><i></i>Others <b>${state.source.length-cursor}</b></span>`:''}
      </div></div>`;
  }
  function decades(groups) {
    return `<div class="ts-decades">${groups.map((g,i)=>segment('decade',i,g,
      `<b>${g.films.length}</b><i></i><span>${g.label}</span>`,'#b4a0ff')).join('')}</div>`;
  }
  function collection() {
    const {scope,group,counts,stars,page,matching,films,shown}=state;
    const pages=Math.ceil(films.length/12);
    const starPicks=[5,4,3,2,1,0].filter(n=>counts[n]);
    const controls=starPicks.map(n=>`<button data-taste="stars" data-stars="${n}" aria-pressed="${stars===n}"
      aria-label="${n?n+(n===1?' star':' stars'):'Unrated'} · ${countLabel(counts[n])}">
      ${n?n+icon('star',true):'Unrated'}<b>${counts[n]}</b></button>`).join('');
    return `<section class="ts-movies" aria-labelledby="ts-films">
      <div class="ts-heading"><h2 id="ts-films" tabindex="-1">${group ? esc(group.label)+' · ' : ''}${names[scope]} <span>(${films.length})</span></h2>
        ${group ? `<button data-taste="clear">${icon('close')}Clear filter</button>`:''}</div>
      <div class="ts-stars" role="group" aria-label="Filter by your stars">
        <button data-taste="stars" aria-pressed="${stars==null}">All <b>${matching.length}</b></button>${controls}
      </div>
      <div class="grid">${shown.map(m=>movieCard(m.id)).join('')}</div>
      ${pages>1?`<div class="pages">
        <button class="secondary" data-taste="prev" ${page<=1?'disabled':''}>${icon('left')} Previous</button>
        <span>${page} / ${pages}</span>
        <button class="secondary" data-taste="next" ${page>=pages?'disabled':''}>Next ${icon('right')}</button>
      </div>`:''}
      <button class="ts-back" data-taste="charts">Back to charts ${icon('down')}</button>
    </section>`;
  }
  function body() {
    state=tasteSlice(profile,filter);
    Object.assign(filter,{scope:state.scope,page:state.page,stars:state.stars});
    if(!state.group) {delete filter.key;delete filter.label;}
    return `<div class="ts-heading">
      <h2 tabindex="-1" id="ts-breakdown">Taste breakdown</h2>
      <div class="ts-scopes" role="group" aria-label="Chart source">${Object.entries(names).map(([key,name])=>
        `<button data-taste="scope" data-scope="${key}" aria-pressed="${state.scope===key}"
          ${profile.sets[key].length?'':'disabled'}>${name}</button>`).join('')}</div></div>
      <p class="ts-hint">${scopeTip[state.scope]} Select a chart item to see the films.</p>
      <div class="ts-charts">
        ${chart('genre','Genres','A film can count in several genres.',genres)}
        ${chart('language','Original languages','Each film counts once.',languages)}
        ${chart('decade','Release decades','Grouped by year of release.',decades)}
      </div>${collection()}`;
  }
  function html() {
    return `<section class="taste">
      ${hero()}${metrics()}
      <div class="mt-from-taste"><span>${icon('love')}Movie Taste Match</span>
        <button class="secondary" data-view="match">Invite a friend ${icon('right')}</button></div>
      ${filled?`<div class="taste-body">${body()}</div>`:`<div class="ts-guide">
        <div>${icon('love')}<h2>Rate your favorites</h2><p>Open a film, choose your stars and save. Ratings of 4 and 5 stars count as favorites.</p></div>
        <div>${icon('watched')}<h2>Keep a watched history</h2><p>Tap Mark watched on a film. Saving it to your watchlist alone won’t count it as watched.</p></div>
      </div>`}
      <p class="ts-privacy">${esc(privacy)} Anyone using this browser profile can see this dashboard.</p>
    </section>`;
  }
  function change(b) {
    const d=b.dataset;
    let target='#ts-films';
    if(d.taste==='scope') {
      Object.assign(filter,{scope:d.scope,key:null,label:null,stars:null,page:1,expanded:null});
      target='#ts-breakdown';
    } else if(d.taste==='group' || d.taste==='clear') {
      const g=d.key && state.groups[d.key]?.[Number(d.index)];
      Object.assign(filter,{key:g && g!==state.group?d.key:null,label:g?.label,stars:null,page:1});
    } else if(d.taste==='stars') {
      const n=Number(d.stars);
      filter.stars=n===state.stars || !Number.isInteger(n) ? null : n;
      filter.page=1;
    } else if(d.taste==='expand') {
      filter.expanded=filter.expanded===d.key?null:d.key;
      target='.ts-'+d.key;
    } else if(d.taste==='charts') {
      target='#ts-breakdown';
    } else if(d.taste==='prev' || d.taste==='next') {
      filter.page+=d.taste==='prev'?-1:1;
    } else return;
    const container=root.querySelector('.taste-body');
    container.innerHTML=body();
    const focus=container.querySelector(target);
    focus?.scrollIntoView({block:'start',behavior:'instant'});
    (focus?.matches('section')?focus.querySelector('button'):focus)?.focus({preventScroll:true});
  }
  return {html,change};
}
