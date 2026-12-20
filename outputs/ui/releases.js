// Regional release dates are civil dates. Keep them unchanged in every viewer's time zone.
function releaseDay(stamp, offset=0) {
  const day = new Date(stamp+'T00:00:00Z');
  day.setUTCDate(day.getUTCDate()+offset);
  return day;
}

function releaseFile(film, event, market, country, now=new Date()) {
  const encode = text => String(text).replace(/\\/g,'\\\\').replace(/\r\n?|\n/g,'\\n')
    .replace(/([;,])/g,'\\$1').replace(/[\x00-\x1f\x7f]/g,' ');
  // iCalendar folds at 75 octets, including the continuation space.
  const encoder = new TextEncoder();
  function fold(line) {
    let value='', count=0;
    for (const symbol of line) {
      const bytes=encoder.encode(symbol).length;
      if(count+bytes>75) { value+='\r\n '; count=1; }
      value+=symbol;
      count+=bytes;
    }
    return value;
  }
  const day = event.date.replaceAll('-','');
  const tomorrow = releaseDay(event.date,1).toISOString().slice(0,10).replaceAll('-','');
  return ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Double Feature//Movie Releases//EN',
    'CALSCALE:GREGORIAN','BEGIN:VEVENT',
    `UID:${film.id}-${market}-${day}-${event.format.toLowerCase().replaceAll(' ','-')}@double-feature-sahil.streamlit.app`,
    'DTSTAMP:'+now.toISOString().replace(/[-:]/g,'').split('.')[0]+'Z',
    'DTSTART;VALUE=DATE:'+day,'DTEND;VALUE=DATE:'+tomorrow,
    'SUMMARY:'+encode(`${film.title} · ${event.format} (${country})`),
    'DESCRIPTION:'+encode('Double Feature · Release date from TMDB. Dates can change. This event won’t update automatically.'),
    'URL:https://www.themoviedb.org/movie/'+film.id,
    'TRANSP:TRANSPARENT','END:VEVENT','END:VCALENDAR',''].map(fold).join('\r\n');
}

// A direct file URL works in embedded browsers that ignore inline calendar data links.
// A movie's details and its agenda entry share the same file until the page is replaced.
function clearReleaseFiles(root) {
  if(!root.releaseFiles) return;
  for(const url of root.releaseFiles.values()) URL.revokeObjectURL(url);
  delete root.releaseFiles;
}

function releasePlanner({root,data,movies,languages,icon,artwork,esc,send}) {
  const info=data.schedule;
  if (!info) return {html:()=>'<section class="results"><h1>Upcoming movies</h1><p>Release dates are unavailable right now.</p></section>'};
  const {events,params,months,today,regions}=info;
  const {market,month}=params;
  const country=regions[market];
  const grouped=new Map();
  for (const event of events) {
    if(!grouped.has(event.date)) grouped.set(event.date,[]);
    grouped.get(event.date).push(event);
  }
  if(!month || !grouped.has(root.releaseDay)) delete root.releaseDay;

  const fmt = options => new Intl.DateTimeFormat('en-GB',{...options,timeZone:'UTC'});
  const longDate=fmt({weekday:'long',day:'numeric',month:'long',year:'numeric'});
  const compactDate=fmt({day:'numeric',month:'short'});
  const monthName=fmt({month:'long',year:'numeric'});
  const weekDay=fmt({weekday:'long'});
  const display=stamp=>longDate.format(releaseDay(stamp));
  const count=n=>n+' release'+(n===1?'':'s');
  const notice='Dates can change. Digital releases may require a rental or purchase. Calendar downloads won’t update automatically.';

  function picker(key,label,options) {
    return `<label>${label}<span class="select-wrap"><select aria-label="${label}" data-release-filter="${key}">
      ${Object.entries(options).map(([id,name])=>`<option value="${esc(id)}" ${params[key]===id?'selected':''}>${esc(name)}</option>`).join('')}
      </select>${icon('down')}</span></label>`;
  }

  function calendar() {
    const first=releaseDay(month+'-01');
    const offset=(first.getUTCDay()+6)%7;
    const index=months.indexOf(month);
    const days=Array.from({length:releaseDay(info.end).getUTCDate()},(_,i)=>{
      const stamp=month+'-'+String(i+1).padStart(2,'0');
      const n=grouped.get(stamp)?.length||0;
      return `<button data-plan="day" data-day="${stamp}" ${n?'':'disabled'} ${stamp===today?'aria-current="date"':''}
        aria-pressed="${root.releaseDay===stamp}" aria-label="${display(stamp)}, ${count(n)}">
        ${i+1}${n?`<small>${n}</small>`:''}</button>`;
    });
    return `<section class="rl-calendar" aria-label="Calendar by day">
      <div class="rl-month">
        <button data-plan="prev" aria-label="Previous month" ${index===0?'disabled':''}>${icon('left')}</button>
        ${picker('month','Calendar month',Object.fromEntries(months.map(m=>[m,monthName.format(releaseDay(m+'-01'))])))}
        <button data-plan="next" aria-label="Next month" ${index===months.length-1?'disabled':''}>${icon('right')}</button>
      </div>
      <div class="rl-grid">
        ${['Mo','Tu','We','Th','Fr','Sa','Su'].map(d=>`<span>${d}</span>`).join('')}
        ${'<i></i>'.repeat(offset)}${days.join('')}
      </div>
      <p>Choose a highlighted day. Small numbers count the releases loaded so far.</p>
    </section>`;
  }

  const formatTag=event=>`<span class="rl-tag${event.format==='Digital'?' rl-digital':''}">${esc(event.format)}</span>`;
  function download(event) {
    const movie=movies[event.id];
    const name=`double-feature-${movie.id}-${market}-${event.date}-${event.format==='Digital'?'digital':'cinema'}.ics`;
    const files=root.releaseFiles ||= new Map();
    if(!files.has(name)) {
      const blob=new Blob([releaseFile(movie,event,market,country)],{type:'text/calendar;charset=utf-8'});
      files.set(name,URL.createObjectURL(blob));
    }
    return `<a class="rl-download" href="${esc(files.get(name))}" download="${name}"
      aria-label="Add ${esc(movie.title)} to calendar, ${esc(event.format)}, ${display(event.date)}">${icon('release')}Add to calendar</a>`;
  }

  function entry(event) {
    const m=movies[event.id];
    const meta=[m.language,...m.genres.slice(0,2)].filter(Boolean).join(' · ');
    return `<article class="rl-card">
      <button data-open="${m.id}" aria-label="Open ${esc(m.title)}">
        <span class="rl-art">${icon('release')}${artwork(m.poster,'poster')}</span>
        <span class="rl-copy">${formatTag(event)}<strong>${esc(m.title)}</strong><span>${esc(meta)}</span></span>
      </button>
      ${download(event)}
    </article>`;
  }

  function group([stamp,rows]) {
    const diff=(releaseDay(stamp)-releaseDay(today))/86400000;
    const relative=diff===0?'Today':diff===1?'Tomorrow':`In ${diff} days`;
    return `<section class="rl-group" data-stamp="${stamp}" ${root.releaseDay&&root.releaseDay!==stamp?'hidden':''}>
      <h2><span>${compactDate.format(releaseDay(stamp))}</span> ${weekDay.format(releaseDay(stamp))}
      <small>${relative}</small></h2><div class="rl-cards">${rows.map(entry).join('')}</div></section>`;
  }

  function summary() {
    const day=root.releaseDay;
    return day ? `${count(grouped.get(day).length)} on ${compactDate.format(releaseDay(day))}`
      : `${count(events.length)}${info.next?' loaded':''} in ${country}`;
  }

  function html() {
    const fromYear=info.start.slice(0,4)===info.end.slice(0,4)?'':' '+info.start.slice(0,4);
    const dates=`${compactDate.format(releaseDay(info.start))}${fromYear} – ${compactDate.format(releaseDay(info.end))} ${info.end.slice(0,4)}`;
    const more=info.next?`<button class="secondary" data-plan="more">${info.failed?'Retry loading dates':'Load more releases'}</button>`:'';
    return `<section class="results rl-page">
      <div class="rl-header">
        <div><h1>${month?'Release calendar':'Upcoming movies'}</h1>
          <p>${esc(country)} · ${dates}</p></div>
        <div class="rl-tabs" role="group" aria-label="Release view">
          <button data-plan="soon" aria-pressed="${!month}">Next 30 days</button>
          <button data-plan="month" aria-pressed="${!!month}">${icon('release')}Release calendar</button>
        </div>
      </div>
      <div class="rl-filters">
        ${picker('market','Release country',regions)}
        ${picker('language','Original language',languages)}
        ${picker('format','Release type',{all:'All releases',cinema:'Cinema',digital:'Digital'})}
      </div>
      ${info.failed||info.skipped?`<div class="rl-alert" role="status">
        ${info.failed?'Some release listings couldn’t load. ':''}${info.skipped?`Dates unavailable for ${info.skipped} film${info.skipped===1?'':'s'}. <button data-plan="retry">Refresh dates</button>`:''}</div>`:''}
      <div class="rl-body ${month?'rl-monthly':''}">
        ${month?calendar():''}
        <div class="rl-agenda">
          <div class="rl-showing" tabindex="-1"><span aria-live="polite">${esc(summary())}</span>
            ${month?`<button data-plan="all" ${root.releaseDay?'':'hidden'}>All dates</button>`:''}
            ${more}</div>
          <p class="rl-note">${notice}</p>
          ${[...grouped].map(group).join('')||`<div class="empty">${info.failed||info.skipped?'No dates could be confirmed for this selection.':'No matching releases listed for these dates.'}
            ${params.language||params.format!=='all'?'<button class="secondary" data-plan="reset">Show all languages and types</button>':''}</div>`}
          ${more&&events.length>8?`<div class="rl-more">${more}</div>`:''}
        </div>
      </div>
    </section>`;
  }

  function modify(key,value) {
    const next={...(root.pendingRelease||params),[key]:value};
    delete root.releaseDay;
    root.pendingRelease=next;
    send({kind:'upcoming',params:next});
  }

  function change(button) {
    const mode=button.dataset.plan;
    if(mode==='day'||mode==='all') {
      const stamp=button.dataset.day;
      if(!stamp || root.releaseDay===stamp) delete root.releaseDay;
      else root.releaseDay=stamp;
      root.querySelectorAll('[data-day]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.day===root.releaseDay)));
      root.querySelectorAll('[data-stamp]').forEach(g=>g.hidden=!!root.releaseDay&&g.dataset.stamp!==root.releaseDay);
      const heading=root.querySelector('.rl-showing');
      heading.querySelector('span').textContent=summary();
      heading.querySelector('button[data-plan="all"]').hidden=!root.releaseDay;
      heading.focus({preventScroll:true});
      heading.scrollIntoView({block:'start'});
    } else if(mode==='more') send({kind:'moreDates'});
    else if(mode==='retry') send({kind:'retryDates'});
    else if(mode==='reset') send({kind:'upcoming',params:{market,month}});
    else if(mode==='month'&&!month) modify('month',months[0]);
    else if(mode==='soon'&&month) modify('month','');
    else if(mode==='prev'||mode==='next') modify('month',months[months.indexOf(month)+(mode==='prev'?-1:1)]);
  }

  function detail(movie) {
    return `<div class="rl-detail"><strong>Release dates in ${esc(country)}</strong>
      ${events.filter(e=>e.id===movie.id).map(e=>`<div>${formatTag(e)}${display(e.date)}${download(e)}</div>`).join('')}
      <p class="rl-note">${notice}</p></div>`;
  }
  return {html,modify,change,detail};
}
