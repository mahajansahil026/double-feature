export default function render({data, parentElement, setTriggerValue}) {
  const root = parentElement.querySelector('#df');
  if (!root || !data) return;
  const {hero, view, filters} = data;
  // The global chart can include languages outside our regular discovery menu.
  const languageNames = Intl.DisplayNames && new Intl.DisplayNames(['en'], {type:'language'});
  function languageName(code, label) {
    if (!languageNames || !/^[a-z]{2,3}$/.test(code) || label !== code.toUpperCase()) return label;
    const local = languageNames.of(code);
    return local && local !== code ? local : label;
  }
  const languages = Object.fromEntries(Object.entries(data.languages).map(([k,v])=>[k,languageName(k,v)]));
  const movies = Object.fromEntries(Object.entries(data.movies).map(([id,film])=>
    [id,{...film,language:languageName(film.lang,film.language)}]));
  const library = root.ratingLibrary ||= ratingLibrary();
  const lists = root.movieLists ||= ratingLibrary(undefined,'lists');
  const saved = library.read();
  const history = lists.read();
  const entries = new Map(history.rows.map(row=>[row.id,row]));
  const listWarning = history.warning || (data.listWarning ? 'Some saved movies could not be restored.' : '');
  const warning = saved.warning || (data.restoreWarning
    ? 'Some ratings could not be restored. You can reset them in My ratings.' : '');
  function changes(ratings, films) {
    const action = {kind:'restore'};
    if (!data.restoreWarning && library.differs(ratings,data.ratingOrder)) {
      action.ratings = ratings.rows.map(({ratedAt,...row})=>row);
    }
    if (!data.listWarning && lists.differs(films,data.listOrder)) action.lists = films.rows;
    return action.ratings || action.lists ? action : null;
  }
  const restoring = changes(saved,history);
  if (restoring && !data.detail && !root.movieNight) {
    // Do not flash a fresh viewer's recommendations or accept input while restoring.
    root.innerHTML = '<div class="restoring" role="status">Restoring your movies…</div>';
    root.setAttribute('aria-busy', 'true');
    const task = setTimeout(() => setTriggerValue('action', restoring), 0);
    return () => clearTimeout(task);
  }
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[c]);
  const paths = {
    star: 'M12 2.3l3.03 6.14 6.78.99-4.91 4.78 1.16 6.75L12 17.77l-6.06 3.19 1.16-6.75-4.91-4.78 6.78-.99Z',
    search: 'M18.5 10.5a8 8 0 1 1-16 0 8 8 0 1 1 16 0ZM16.3 16.3 22 22',
    info: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM12 11v5m0-9v.4',
    left: 'm14.5 5-7 7 7 7', right: 'm9.5 5 7 7-7 7',
    close: 'M5 5l14 14m0-14L5 19',
    play: 'M6 4.1v15.8L20 12Z',
    spark: 'M10 4c.9 5.5 2.5 7.1 8 8-5.5.9-7.1 2.5-8 8-.9-5.5-2.5-7.1-8-8 5.5-.9 7.1-2.5 8-8ZM19 2v6m-3-3h6',
    home: 'M3 10.5 12 3l9 7.5v10H15V14H9v6.5H3Z',
    explore: 'M21.7 12a9.7 9.7 0 1 1-19.4 0 9.7 9.7 0 1 1 19.4 0Zm-6-3.7-2 5.4-5.4 2 2-5.4Z',
    down: 'm6 9 6 6 6-6', external: 'M14 4h6v6M11 13l9-9M11 5H5a1 1 0 0 0-1 1v13a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1v-6',
    check: 'm4 12 5 5L20 6',
    watchlist: 'M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1Z',
    watched: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM7.5 12l3 3 6-6',
    trend: 'M2 18 9 11l4 4 9-10m-7 0h7v7',
    taste: 'M4 19v-5m5 5V5m5 14v-9m5 9V3',
    screen: 'M4 4h16q2 0 2 2v11q0 2-2 2H4q-2 0-2-2V6q0-2 2-2ZM8 22h8M10 8l6 3.5-6 3.5z',
    share: 'M8 11l8-5m-8 7 8 5M8 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0m14-7a3 3 0 1 1-6 0 3 3 0 1 1 6 0m0 14a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
    copy: 'M9 9h12v12H9zM15 5V3H3v12h2',
    gem: 'M2 9l5-6h10l5 6-10 12L2 9Zm0 0h20M8 9l4-6 4 6-4 12L8 9Z',
    release: 'M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM7 3v4m10-4v4M3 10h18m-11 3 5 2.5-5 2.5Z',
    shuffle: 'M3 6h2.8c5 0 7.4 12 12.4 12H21m-3-3 3 3-3 3M3 18h2.8c1.9 0 3.2-1.7 4.3-3.5m3.8-5C15 7.7 16.3 6 18.2 6H21m-3-3 3 3-3 3',
    laugh: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM6.5 10q1.5-3 3 0m5 0q1.5-3 3 0M7 13h10a5 5 0 0 1-10 0Z',
    love: 'M12 21 3.5 12.3C-1.8 6.2 6-1 12 6.6 18-1 25.8 6.2 20.5 12.3Z',
    fear: 'M4 21V10a8 8 0 0 1 16 0v11l-4-3-4 3-4-3ZM9 9v2m6-2v2m-4 4q1-2 2 0',
    action: 'M14 2 4 14h7l-1 8 10-12h-7Z',
    brain: 'M12 12c0-1.6 2.6-1.6 2.6.8 0 3.7-6.4 3.7-6.4-.8 0-6.8 10.4-6.8 10.4 0 0 9.9-14.4 9.9-14.4 0C4.2.3 21.5.3 21.5 12c0 6-4.7 10-10.4 10',
    cry: 'M12 2C10 6 4.8 10.2 4.8 15a7.2 7.2 0 0 0 14.4 0C19.2 10.2 14 6 12 2ZM8 15q0 3 3 3.5',
    sun: 'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4',
    clue: 'M17 10A7 7 0 1 1 3 10a7 7 0 0 1 14 0Zm-2 5 6 6M7.8 8q.2-2 2.4-2c2.1 0 3 2.5 1.2 3.5L10 10.6v.6m0 2.4v.1',
    family: 'M14 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM2 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1M17 5a3 3 0 0 1 0 6m2 3q4 1 3 7'
  };
  const icon = (name, fill = false) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"
    fill="${fill ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="1.85"
    stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
  const logo = `<svg class="logo" viewBox="0 0 46 36" aria-hidden="true">
    <g transform="translate(10 3) skewX(-16)" fill="currentColor">
      <rect width="11" height="30" rx="2.6"/><rect x="14" width="21" height="30" rx="3"/>
      <path d="M20 8.6v12.8L30.6 15Z" fill="#0a0a0c"/>
    </g></svg>`;
  const labels = {home:'Home', explore:'Explore', watchlist:'My lists', rated:'My ratings', taste:'My taste'};
  const inLists = view === 'watchlist' || view === 'watched';
  const sections = data.sections || {};
  const section = view === 'explore' ? sections[filters.collection] : null;
  const nav = Object.entries(labels).map(([key, label]) =>
    `<button data-view="${key}" ${key === view || (key === 'watchlist' && inLists) || (key === 'home' && view === 'ask') || (key === 'explore' && ['streaming','upcoming'].includes(view)) ? 'aria-current="page"' : ''}>
    ${icon(key === 'rated' ? 'star' : key)}${label}${key === 'rated' && data.ratedCount ?
      `<span class="count">${data.ratedCount}</span>` : ''}</button>`).join('');

  const compact = window.matchMedia('(max-width: 540px)').matches;
  const conserve = !!navigator.connection?.saveData;
  function artwork(path, kind, eager = false) {
    if (typeof path !== 'string' || !/^\/[\w-]+\.(?:jpg|jpeg|png|webp)$/i.test(path)) return '';
    const size = kind === 'backdrop' ? (compact || conserve ? 'w780' : 'w1280')
      : kind === 'portrait' || conserve || (compact && devicePixelRatio <= 1) ? 'w185' : 'w342';
    const url = `https://image.tmdb.org/t/p/${size}${path}`;
    return `<img class="${kind}" alt="" decoding="async" ${eager
      ? `src="${url}" fetchpriority="high"` : `data-src="${url}"`}>`;
  }

  const score = movie => movie.score ? `<span class="score">${icon('star', true)}${movie.score.toFixed(1)}</span>` : '';
  const duration = minutes => minutes ? [Math.floor(minutes/60) ? Math.floor(minutes/60)+'h' : '',
    minutes%60 ? minutes%60+'m' : ''].filter(Boolean).join(' ') : '';
  function metadata(movie, minutes) {
    const runtime = duration(minutes || movie.minutes);
    const parts = [movie.year, movie.language, runtime || movie.genres.slice(0, 2).join(' / ')];
    return `<div class="meta">${score(movie)}${parts.filter(Boolean).map(t => `<span>${esc(t)}</span>`).join('')}</div>`;
  }

  function listControls(movie) {
    const list = entries.get(movie.id)?.list;
    const saved = list === 'watchlist', watched = list === 'watched';
    return `<div class="list-actions">
      ${watched ? '' : `<button data-list="${saved ? '' : 'watchlist'}" data-id="${movie.id}"
        aria-pressed="${saved}" aria-label="${saved ? 'Remove from watchlist' : 'Add to watchlist'}">
        ${icon('watchlist',saved)}${saved ? 'Saved' : 'Watchlist'}</button>`}
      <button class="seen" data-list="${watched ? '' : 'watched'}" data-id="${movie.id}"
        aria-pressed="${watched}">${icon('watched')}${watched ? 'Mark unwatched' : 'Mark watched'}</button>
    </div>`;
  }

  const stamp = new Intl.DateTimeFormat(undefined,{day:'numeric',month:'short',year:'numeric'});
  function movieCard(id, explain = false, similar = false, feed = null) {
    const movie = movies[id];
    const note = feed?.icon === 'trend' && movie.chartPosition ? '#' + movie.chartPosition + ' this week'
      : feed?.icon === 'gem' ? movie.votes + ' votes'
      : feed?.icon === 'release' ? stamp.format(new Date(movie.date+'T12:00:00')) : '';
    const entry = entries.get(id);
    const saved = entry?.list === 'watchlist', watched = entry?.list === 'watched';
    const action = saved ? 'Remove from watchlist' : 'Add to watchlist';
    const label = `${esc(movie.title)} (${movie.year}, ${esc(movie.language)})`;
    const reason = explain === true && data.reasons?.[id];
    const badge = movie.stars
      ? `<span class="my-score">${icon('star',true)} ${movie.stars}/5</span>`
      : score(movie);
    return `<div class="tile"><button class="movie" data-open="${id}"
      aria-label="${esc(movie.title)}, ${movie.year}, ${esc(movie.language)}${movie.minutes ? ', ' + duration(movie.minutes) : ''}${movie.stars ? ', rated ' + movie.stars + ' out of 5' : ''}"
      ${note || reason ? `aria-description="${esc([note,reason?.[1]].filter(Boolean).join('. '))}"` : ''}>
      <span class="cover">
        <span class="fallback">${esc(movie.title)}</span>
        ${artwork(movie.poster, 'poster')}
        ${badge}
        ${watched ? `<span class="watched-badge">${icon('watched')}Watched</span>` : ''}
      </span>
      <span class="movie-title">${esc(movie.title)}</span>
      ${data.ott && !similar ? platformBadges(data.ott,id,esc) : ''}
      <span class="movie-meta">${movie.year} · ${esc(movie.language)}${movie.minutes ? ' · ' + duration(movie.minutes) : ''}</span>
      ${note ? `<span class="feed-note ${feed.icon}">${icon(feed.icon)}${esc(note)}</span>` : ''}
      ${reason?.[0] ? `<span class="reason" title="${esc(reason[1])}">${icon('spark')}<span>${esc(reason[0])}</span></span>` : ''}
      ${inLists && entry && !similar ? `<span class="list-date">${watched ? 'Marked' : 'Saved'} ${esc(stamp.format(entry.added))}</span>` : ''}
    </button>
    ${watched || similar ? '' : `<button class="bookmark" data-list="${saved ? '' : 'watchlist'}" data-id="${id}"
      aria-label="${action} · ${label}" aria-pressed="${saved}" title="${action}">
      ${icon('watchlist',saved)}</button>`}
    ${view === 'watchlist' && !similar ? `<button class="move-seen" data-list="watched" data-id="${id}"
      aria-label="Mark watched · ${label}">${icon('watched')}Mark watched</button>` : ''}
    </div>`;
  }

  function slide(index) {
    const movie = movies[hero[index]];
    const blurb = movie.id === 693134
      ? 'Paul Atreides joins Chani and the Fremen on a path of revenge, torn between the love of his life and the fate of the universe.'
      : movie.overview;
    const titleClass = movie.title.length > 30 ? 'long-title' : movie.title.length > 18 ? 'medium-title' : '';
    return `<div class="scene ${movie.stars ? 'personal' : ''}">
      <div class="photo">${artwork(movie.backdrop || movie.poster, 'backdrop', true)}</div>
      <div class="story">
        <div class="eyebrow">${movie.stars ? 'Your top rating · ' + movie.stars + '/5' : 'In the spotlight'}</div>
        <h1 class="${titleClass}">${esc(movie.title)}</h1>
        ${metadata(movie)}
        <p class="synopsis">${esc(blurb)}</p>
        <div class="cta">
          <button class="primary" data-rate="${movie.id}">${icon('star', !!movie.stars)}${movie.stars ? 'Edit rating' : 'Rate movie'}</button>
          <button class="secondary" data-open="${movie.id}">${icon('info')}More info</button>
        </div>
      </div>
    </div>`;
  }

  function arrow(direction, action, label) {
    return `<button class="circle" data-${action}="${direction === 'left' ? -1 : 1}"
      aria-label="${label}">${icon(direction)}</button>`;
  }

  function spotlight() {
    if (!hero.length) return '';
    const controls = hero.length > 1 ? `<div class="carousel">
      <div class="steps">${hero.map((id, i) => `<button aria-label="Show ${esc(movies[id].title)}"
        data-slide="${i}" aria-pressed="${i === 0}"></button>`).join('')}</div>
      ${arrow('left','change','Previous spotlight')}${arrow('right','change','Next spotlight')}
    </div>` : '';
    return `<section class="hero" aria-label="Spotlight">
      <div class="current" aria-live="polite">${slide(0)}</div>${controls}</section>`;
  }

  function movieFinder() {
    const a = data.ask;
    const active = view === 'ask';
    return `<section class="ask-box" aria-labelledby="ask-title">
      <div class="ask-header"><h2 id="ask-title">${icon('spark')}AI Movie Finder</h2>
        ${active ? `<button data-view="home" class="ask-reset" aria-label="Back to home">${icon('left')}Home</button>` : ''}
      </div>
      <div class="ask-field">
        <textarea rows="2" aria-label="Describe a movie in English" maxlength="300" enterkeyhint="search"
          placeholder="Try a Tamil action comedy like Jailer with a powerful hero…">${esc(a.query)}</textarea>
        <button class="primary" data-ask>${icon('search')}Find movies</button>
      </div>
      <div class="ask-examples" role="group" aria-label="Example requests">
        ${Object.entries(a.examples).map(([title,text])=>`<button data-example="${esc(text)}"
          title="${esc(text)}">${esc(title)}</button>`).join('')}
      </div>
      <p class="ask-hint" aria-live="polite">Describe the story in English. Add a language, year or time limit.</p>
    </section>`;
  }

  function askResults() {
    const a = data.ask;
    return `<section class="ask-results">
      <div class="ask-summary" role="status">
        <h1>${data.items.length ? 'Your matches' : 'Refine your request'}</h1>
        ${a.mode ? `<span class="ask-mode">${icon('spark')}${esc(a.mode)}</span>` : ''}
      </div>
      ${a.filters.length ? `<div class="ask-filters" aria-label="Applied filters">
        ${a.filters.map(filter=>`<span>${esc(filter)}</span>`).join('')}</div>` : ''}
      ${a.message ? `<p class="ask-message" role="status">${esc(a.message)}</p>` : ''}
      ${a.warning ? `<p class="ask-warning" role="alert">${esc(a.warning)} <button data-retry>Try again</button></p>` : ''}
      ${data.items.length ? `<p class="ask-note">Story and mood matches are estimates. Check age ratings before family viewing.</p>
        <div class="grid">${data.items.map(id=>movieCard(id,true)).join('')}</div>` : ''}
    </section>`;
  }

  function moodPicker() {
    const f = data.finder;
    const options = (key, label, choices) => `<span class="select-wrap">
      <select data-finder="${key}" aria-label="${label}">${['',...Object.keys(choices).filter(Boolean)].map(value =>
        `<option value="${esc(value)}" ${f[key] === value ? 'selected' : ''}>${esc(choices[value])}</option>`).join('')}</select>
      ${icon('down')}</span>`;
    const format = [f.language && data.languages[f.language], f.minutes && f.lengths[f.minutes]]
      .filter(Boolean).join(' · ');
    return `<section class="mood-picker" aria-labelledby="mood-heading">
      <div class="mood-head">
        <h2 id="mood-heading">What’s your mood?</h2>
        <div class="mood-options">
          ${options('language','Original language',{...data.languages,'':'Any language'})}
          ${options('minutes','Maximum runtime',f.lengths)}
        </div>
        <button class="primary surprise" data-surprise ${f.pool.length ? '' : 'disabled'}>
          ${icon('shuffle')}Surprise me</button>
      </div>
      <div class="mood-grid" role="group" aria-label="Choose a mood">
        ${Object.entries(f.moods).map(([key,name]) => `<button data-mood="${key}" aria-pressed="${f.mood===key}">
          ${icon(key)}<span>${esc(name)}</span></button>`).join('')}
      </div>
      ${f.active ? `<div class="mood-summary">
        <div role="status"><h2>${esc(f.title)}</h2>
          ${f.description ? `<p>${esc(f.description)}</p>` : ''}
          ${format ? `<p>${esc(format)}</p>` : ''}</div>
        <button class="reset-mood" data-reset-mood>Reset</button>
      </div>` : ''}
      ${f.active && f.pool.length ? `<div class="grid">${f.pool.map(id=>movieCard(id,data.personalized)).join('')}</div>` : ''}
      ${f.active && !f.pool.length && !data.errors.length
        ? '<p class="mood-empty" role="status">No unrated matches here. Try a longer runtime, a different language or another mood.</p>' : ''}
    </section>`;
  }

  function shortcuts() {
    return `<div class="discover-links" role="group" aria-label="Movie collections">
      <button data-platforms="discover" class="ott-link" aria-label="My OTT platforms">${icon('screen')}
        <span>My platforms</span>${icon('right')}</button>
      ${Object.entries(sections).map(([name,feed])=>`<button data-collection="${esc(name)}"
        class="${feed.icon}" aria-label="${esc(name)}">${icon(feed.icon)}
        <span>${esc(feed.short)}</span>${icon('right')}</button>`).join('')}
      <button data-releases class="rl-link" aria-label="Upcoming movies">${icon('release')}
        <span>Upcoming</span><span>Release calendar</span>${icon('right')}</button>
    </div>`;
  }

  function shelf(row) {
    const feed = sections[row.collection];
    const link = ['rated','watchlist'].includes(row.collection) ? `data-view="${row.collection}"` : `data-collection="${esc(row.collection)}"`;
    return `<section class="shelf${feed ? ' feed-shelf '+feed.icon : ''}" aria-label="${esc(row.title)}">
      <div class="section-title">
        <h2>${feed ? icon(feed.icon) : ''}${esc(row.title)}</h2>
        ${row.collection ? `<button class="see-all" aria-label="View all ${esc(row.title)}" ${link}>View all ${icon('right')}</button>` : ''}
        <div class="shelf-controls">
          ${arrow('left','scroll','Scroll ' + row.title + ' left')}
          ${arrow('right','scroll','Scroll ' + row.title + ' right')}
        </div>
      </div>
      <div class="rail">${row.items.map(id => movieCard(id, data.personalized && (feed ? feed.icon === 'gem' : !['rated','watchlist'].includes(row.collection)),false,feed)).join('')}</div>
    </section>`;
  }

  function filter(key, label, options, names) {
    return `<label>${label}<span class="select-wrap"><select data-key="${key}" aria-label="${label}">
      ${options.map(value => `<option value="${esc(value)}" ${filters[key] === value ? 'selected' : ''}>
        ${esc(names?.[value] || value || 'All years')}</option>`).join('')}
    </select>${icon('down')}</span></label>`;
  }

  const platformMemory=root.platformMemory ||= platformStore();
  const streaming=view==='streaming'?streamingView({root,data,store:platformMemory,movieCard,esc,icon,send}):null;
  if(!streaming) delete root.ottDraft;
  if(root.nextAction?.kind!=='streaming') delete root.ottPending;
  const planner=view==='upcoming'?releasePlanner({root,data,movies,languages,icon,artwork,esc,send}):null;
  if(!planner) delete root.releaseDay;
  if(root.nextAction?.kind!=='upcoming') delete root.pendingRelease;

  function results() {
    if(planner) return planner.html();
    const title = view === 'search' ? `Results for “${esc(data.query)}”` : inLists ? 'My lists'
      : section ? esc(filters.collection) : labels[view];
    const controls = inLists ? `<div class="list-switch" role="group" aria-label="Movie lists">
      <button data-view="watchlist" aria-pressed="${view==='watchlist'}">${icon('watchlist')}Watchlist <span>${data.watchCount}</span></button>
      <button data-view="watched" aria-pressed="${view==='watched'}">${icon('watched')}Watched <span>${data.watchedCount}</span></button>
    </div>
    <p class="list-intro">${view==='watched'
      ? 'Newest first. Open a film to rate it or mark it unwatched. Watched films stay out of new picks.'
      : 'Tap a bookmark to save a film. Choose <strong>Mark watched</strong> to move it to your history.'}</p>
    <p class="list-privacy">${listWarning ? esc(listWarning) : 'Saved in this browser. Anyone using this browser profile can see these lists.'}</p>`
      : view === 'explore' ? `<div class="filters${section ? ' feed-filters' : ''}">
      ${filter('collection','Collection', data.collections)}
      ${filters.collection === 'Featured' ? '' : filter('language','Original language', Object.keys(languages), languages)}
      ${section ? '' : filter('year','Release year', data.years) + filter('sort','Sort by', data.sorts)}
    </div>` : '';
    const empty = {
      rated: 'Open a movie, choose your stars and save your rating to see it here.',
      watchlist: 'Your watchlist is empty. Tap the bookmark on a poster to save your first movie.',
      watched: 'No movies marked yet. Open a movie and tap Mark watched to start your history.',
      search: 'No matches on this page. Search films released since 2000. You can include a year, like Jailer (2023).',
      explore: section ? 'No unseen films in this selection. Try another language or collection.'
        : 'No movies here yet. Try another year or language.'
    };
    const recover = view === 'search'
      ? `<button class="primary" data-search-again>${icon('search')}Search again</button>`
      : view === 'explore'
      ? `<button class="primary" data-collection="${esc(filters.collection)}">Reset filters</button>`
      : inLists ? '<button class="primary" data-view="explore">Explore movies</button>'
      : '<button class="primary" data-view="home">Back to home</button>';
    const pages = data.pages > 1 || data.page > 1 ? `<div class="pages">
      <button class="secondary" data-page="-1" ${data.page === 1 ? 'disabled' : ''}>${icon('left')} Previous</button>
      <span>Page ${data.page}</span>
      <button class="secondary" data-page="1" ${data.page >= data.pages ? 'disabled' : ''}>Next ${icon('right')}</button>
    </div>` : '';
    if(streaming) return streaming.html(pages);
    return `<section class="results">
      ${view==='rated' || inLists ? `<div class="taste-entry"><h1>${title}</h1>
        <button data-view="taste" aria-label="Open taste dashboard">${icon('taste')}My taste ${icon('right')}</button></div>` :
        view==='explore'?`<div class="ott-row rl-links"><h1>${title}</h1>
          <button class="ott-entry rl-entry" data-releases>${icon('release')}Upcoming movies ${icon('right')}</button>
          <button class="ott-entry" data-platforms="discover">${icon('screen')}My OTT platforms ${icon('right')}</button></div>`:`<h1>${title}</h1>`}
      ${view === 'search' ? `<button class="ask-transfer" data-example="${esc(data.query)}">${icon('spark')}Try this in AI Movie Finder</button>` : ''}
      ${section ? `<p class="feed-intro ${section.icon}">${icon(section.icon)}<span>${esc(section.description)}
        ${section.icon === 'gem' && data.personalized ? 'Sorted for your taste.' : ''}</span></p>` : ''}
      ${view === 'rated' ? `<div class="rating-tools">
        <p class="hint">${warning ? 'Select a movie to edit your rating.' :
          'Ratings are saved in this browser. Anyone using this browser profile can see them.'}</p>
        ${data.ratedCount || (warning && !saved.unavailable)
          ? '<button class="secondary" data-clear>Clear all ratings</button>' : ''}
        </div>` : ''}
      ${controls}
      ${view==='watchlist' && data.watchCount?`<button class="ott-entry" data-platforms="watchlist">${icon('screen')}Check my platforms ${icon('right')}</button>`:''}
      ${data.items.length ? `<div class="grid">${data.items.map(id => movieCard(id, data.personalized, false, section)).join('')}</div>` :
        data.errors.length ? '' : `<div class="empty">${empty[view]}${recover}</div>`}
      ${pages}</section>`;
  }

  const errors = data.errors.length ? `<div class="error" role="alert">
    ${data.errors.map(esc).join('<br>')}<button class="secondary" data-retry>Try again</button></div>` : '';
  const lastPosition = root.dataset.position;
  const position = [view, data.schedule?.params.month, data.pair?.code, data.ott?.params.source, data.ott?.params.ids.join(','), data.page, data.query, data.ask?.query, ...Object.values(filters)].join('|');
  // Only replace the open dialog on a detail response. Keep the user's place,
  // carousel position and focus target intact, even if they closed it mid-load.
  const keepPage = data.detail && position === lastPosition && root.querySelector('.pending');
  if (view !== 'taste') delete root.tasteSelection;
  if (view !== 'match') delete root.pairUI;
  const pairing = view === 'match' ? movieMatch({root,data,rows:saved.rows,languages,movies,movieCard,icon,esc,send}) : null;
  const dashboard = view === 'taste' ? tasteDashboard({data, movies, movieCard, artwork, icon, esc, root, warning, listWarning}) : null;
  if(view!=='wrapped') delete root.wrapIndex;
  const recap=view==='wrapped'&&data.wrapped?wrappedStory({data,root,movies,artwork,icon,esc,logo,send,languageName}):null;
  root.classList.toggle('wr-active',!!recap);
  root.dataset.position = position;
  if (!keepPage) root.innerHTML = `
    <header>
      <button class="brand" data-view="home" aria-label="Double Feature home">${logo}Double Feature</button>
      <nav aria-label="Main">${nav}</nav>
      <form role="search">
        <button type="submit" aria-label="Search movies">${icon('search')}</button>
        <input type="search" aria-label="Search all movies" placeholder="Search movies..." maxlength="150" enterkeyhint="search"
          autocomplete="off" value="${view === 'search' ? esc(data.query) : ''}">
        <kbd>/</kbd>
      </form>
    </header>
    <main>
      ${warning || listWarning ? `<div class="storage-warning" role="alert">${esc([...new Set([warning,listWarning].filter(Boolean))].join(' '))}</div>` : ''}
      ${view === 'home' ? spotlight() : ''}
      ${(view==='home'&&!data.finder.active)||view==='taste'?wrappedInvite(data,icon):''}
      ${view === 'home' && !data.finder.active ? `<div class="mt-together">${matchBanner(icon)}${nightBanner({hero, movies, artwork, icon})}</div>` : ''}
      ${data.ask && (view === 'ask' || (view === 'home' && !data.finder.active)) ? movieFinder() : ''}
      ${view === 'home' ? moodPicker() : ''}
      ${view === 'home' && !data.finder.active ? shortcuts() : ''}
      ${errors}
      ${view === 'home' && !data.finder.active && !data.shelves.length && !data.errors.length
        ? '<div class="empty">No featured movies are available right now.<button class="primary" data-view="explore">Explore movies</button></div>' : ''}
      ${view === 'home' ? (data.shelves.length ? `<div class="shelves">${data.shelves.map(shelf).join('')}</div>` : '')
        : recap ? recap.html() : view === 'ask' ? askResults() : dashboard ? dashboard.html() : pairing ? pairing.html() : results()}
    </main>
    <section class="night-stage" aria-label="Group Movie Night" hidden></section>
    <footer>
      <section class="about" aria-labelledby="about-title">
        <h2 id="about-title">${logo}About Double Feature</h2>
        <p>Double Feature helps you find your next movie. Explore films released since 2000 from India, Japan, Hollywood and beyond.</p>
        <p>Describe a story in AI Movie Finder or browse trending films, hidden gems and new releases. Rate movies to get picks based on the genres, actors and directors you enjoy.</p>
        <p>Open Upcoming movies to check cinema and digital dates for India, Japan or the US. Use the release calendar to save a date to your own calendar.</p>
        <p>Playing with friends? Start Group Movie Night on Home and pass one phone around to choose a film together.</p>
        <p>Use Movie Taste Match to compare genres and languages with a friend. Send an invite, then share the result back. Anyone with a link can see the choices in it.</p>
        <p>Open a movie to see Where to Watch in India. Listings come from JustWatch via TMDB. Some services require a subscription, rental or purchase.</p>
        <p>Open My OTT platforms in Explore to check Indian subscriptions for new picks or your watchlist. Your selected platforms are saved in this browser.</p>
        <p>My taste shows your favorite genres, original languages and release decades using the ratings and watched history in this browser.</p>
        <p>Double Feature Wrapped turns this browser’s ratings and watched films into an all-time recap. Save a shareable card with your movie personality and totals.</p>
        <p class="about-note">It’s free to use, with no sign-in required. ${warning || listWarning ? 'Changes may only last in this tab.' : 'Your ratings, watchlist and watched history are saved in this browser.'}</p>
      </section>
      <p class="developer-credit"><span>Developed by <strong>Sahil Mahajan</strong></span></p>
      <div class="attribution">
        <img alt="TMDB" loading="lazy" src="https://upload.wikimedia.org/wikipedia/commons/8/89/Tmdb.new.logo.svg">
        <span>Double Feature 3.0 · This product uses the TMDB API but is not endorsed or certified by TMDB.</span>
      </div>
    </footer>
    <dialog aria-labelledby="film-title"></dialog>
    <div class="pending" role="status" hidden></div>
    ${data.notice ? `<div class="toast" role="status">${(root.listChange ? listWarning : warning) ? 'Changes apply to this tab only' : icon('check') + esc(data.notice)}</div>` : ''}
  `;
  if (position !== lastPosition) root.scrollIntoView({block:'start',behavior:'instant'});
  if(recap) recap.bind();
  if (root.listChange && !keepPage) {
    const {id, anchor, left} = root.listChange;
    // Keep the poster row at its scroll position when toggling a bookmark.
    const tile = root.querySelector(`[data-open="${anchor}"]`)?.closest('.tile');
    const rail = tile?.closest('.rail');
    if (rail && position === lastPosition) rail.scrollLeft = left;
    const target = root.querySelector(`.bookmark[data-id="${id}"]`) || tile?.querySelector('button');
    target?.focus({preventScroll:true});
    delete root.listChange;
  }
  if (!keepPage && root.pickerFocus) {
    const picker = root.querySelector('.mood-picker');
    if (picker) {
      (data.finder.active ? root : picker).scrollIntoView({block:'start',behavior:'instant'});
      (picker.querySelector(root.pickerFocus) || picker.querySelector('[data-mood]'))?.focus({preventScroll:true});
    }
    delete root.pickerFocus;
  }

  const search = root.querySelector('input');
  const prompt = root.querySelector('.ask-field textarea');
  function ask(text) {
    if (!text.trim()) {
      root.querySelector('.ask-hint').textContent = 'Type a movie idea or tap an example to start.';
      prompt.focus();
      return;
    }
    if (root.hasAttribute('aria-busy')) return;
    if (prompt) {
      prompt.value = text;
      prompt.blur();
      root.querySelector('.ask-hint').textContent = 'Comparing plots and checking filters. The first search may take a few seconds.';
      root.querySelector('[data-ask]').disabled = true;
    }
    send({kind:'ask',query:text});
  }
  if (prompt) {
    prompt.onkeydown = e => {
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        ask(prompt.value);
      }
    };
  }
  const dialog = root.querySelector('dialog');
  let slideIndex = Math.max(0, hero.indexOf(Number(root.querySelector('.cta [data-open]')?.dataset.open)));
  const searchSize = new ResizeObserver(() => {
    search.placeholder = search.clientWidth < 112 ? 'Search' : 'Search movies...';
  });
  searchSize.observe(search);
  const pending = root.querySelector('.pending');
  let pendingTimer;

  function updateFinder(key, value) {
    // Send all three choices together so quick changes never drop an earlier filter.
    const {mood,language,minutes} = root.pendingFinder || data.finder;
    if (key === 'mood' && value === mood) value = '';
    const settings = key === 'reset' ? {mood:'',language:'',minutes:''}
      : {mood,language,minutes,[key]:value};
    send({kind:'finder',key,value,settings});
  }

  function send(action) {
    if (action.kind === 'finder') {
      root.pendingFinder = action.settings;
      root.querySelectorAll('[data-mood]').forEach(b =>
        b.setAttribute('aria-pressed',String(b.dataset.mood === action.settings.mood)));
      root.querySelectorAll('[data-finder]').forEach(s => s.value = action.settings[s.dataset.finder]);
    } else {
      delete root.pendingFinder;
      delete root.pickAfterFilter;
    }
    if (root.hasAttribute('aria-busy')) {
      // A viewer can dismiss a loading film and immediately start another action.
      if (root.dataset.loadingFilm || ['search','navigate','filter','finder','streaming','upcoming'].includes(action.kind)) {
        root.nextAction = action;
      }
      return;
    }
    if (['details','back','retryDetails','surprise'].includes(action.kind)) root.dataset.loadingFilm = '1';
    if (action.kind === 'finder') {
      root.pickerFocus = action.key === 'mood' && action.value ? `[data-mood="${action.value}"]`
        : action.key === 'reset' || action.key === 'mood' ? '[data-mood]' : `[data-finder="${action.key}"]`;
    }
    root.setAttribute('aria-busy','true');
    pendingTimer = setTimeout(() => {
      if (dialog.open || !root.hasAttribute('aria-busy')) return;
      pending.textContent = action.kind === 'rate' ? 'Updating your picks…'
        : action.kind === 'search' ? 'Searching movies…'
        : action.kind === 'ask' ? 'Finding movies for you…'
        : action.kind === 'match' ? 'Finding movies for both of you…'
        : ['upcoming','moreDates','retryDates'].includes(action.kind) ? 'Checking regional release dates…'
        : action.kind === 'streaming' || (view==='streaming' && ['page','retry'].includes(action.kind)) ? 'Checking India subscriptions…'
        : action.kind === 'finder' ? 'Finding matches…' : 'Loading movies…';
      pending.hidden = false;
    }, 450);
    setTriggerValue('action',action);
  }
  pending.hidden = true;
  root.removeAttribute('aria-busy');
  delete root.dataset.loadingFilm;
  function syncHistory(event) {
    if (event.type === 'storage' && event.key !== null && ![library.key,lists.key].includes(event.key)) return;
    if (root.movieNight || dialog.open || root.hasAttribute('aria-busy') || document.hidden) return;
    const action = changes(library.read(),lists.read());
    if (action) send(action);
  }
  window.addEventListener('storage', syncHistory);
  window.addEventListener('pageshow', syncHistory);
  document.addEventListener('visibilitychange', syncHistory);
  dialog.onclose = syncHistory;
  root.querySelector('form').onsubmit = e => {
    e.preventDefault();
    if (!search.value.trim() && view !== 'search') return search.focus();
    send({kind:'search', query:search.value});
  };
  root.onchange = e => {
    if (planner && e.target.dataset.releaseFilter) planner.modify(e.target.dataset.releaseFilter,e.target.value);
    else if (streaming && e.target.dataset.ottFilter) streaming.modify(e.target.dataset.ottFilter,e.target.value);
    else if (e.target.dataset.finder) updateFinder(e.target.dataset.finder,e.target.value);
    else if (e.target.matches('select[data-key]')) send({kind:'filter', key:e.target.dataset.key, value:e.target.value});
  };
  function ratingPanel(movie) {
    return `<div class="rate-panel"><div class="rating-label">Your rating <output></output></div>
        <p class="hint">1–2 stars for fewer like this, 3 for neutral, 4–5 for more.
          <span class="save-hint">${warning ? esc(warning) : 'Ratings save in this browser.'}</span></p>
        <div class="stars" role="group" aria-label="Your rating">
          ${[1,2,3,4,5].map(n=>`<button type="button" data-stars="${n}" aria-label="${n} ${n===1?'star':'stars'}">
            ${icon('star',true)}</button>`).join('')}
        </div>
        <button class="primary save" data-save>Save rating</button>
        ${movie.stars ? '<button class="remove" data-remove>Remove rating</button>' : ''}
      </div>`;
  }
  function creditsLink(movie) {
    return `<a class="tmdb" href="https://www.themoviedb.org/movie/${movie.id}" target="_blank" rel="noopener noreferrer">
        Movie details on TMDB ${icon('external')}</a>`;
  }

  const closeButton = `<button class="circle close" data-close aria-label="Close details">${icon('close')}</button>`;
  function confirmClear() {
    dialog.className = 'confirm-clear';
    dialog.innerHTML = `<h2 id="film-title">Clear all ratings?</h2>
      <p>This will delete your Double Feature ratings in this browser and reset your picks. You can’t undo this.</p>
      <div><button class="secondary" data-close>Cancel</button>
      <button class="primary" data-confirm-clear>Yes, clear all</button></div>`;
    dialog.showModal();
    dialog.querySelector('[data-close]').focus({preventScroll:true});
  }
  function quickRate(id) {
    const movie = movies[id];
    dialog.dataset.id = id;
    dialog.className = '';
    dialog.innerHTML = `${closeButton}
      <div class="film-top">
        <div class="thumbnail">${artwork(movie.poster, 'poster', true)}</div>
        <div><h2 id="film-title">${esc(movie.title)}</h2>${metadata(movie)}</div>
      </div>${listControls(movie)}${ratingPanel(movie)}${creditsLink(movie)}`;
    markStars(movie.stars);
    dialog.showModal();
    dialog.scrollTop = 0;
    dialog.querySelector('[data-stars]').focus({preventScroll:true});
  }

  function personCard(person) {
    const initials = person.name.trim().split(/\s+/).slice(0,2).map(word=>word[0]).join('');
    return `<div class="person">
      <div class="avatar" aria-hidden="true">${esc(initials)}${artwork(person.photo,'portrait')}</div>
      <strong>${esc(person.name)}</strong>
      ${person.role ? `<span>${esc(person.role)}</span>` : ''}
    </div>`;
  }

  function filmRow(title, kind, content) {
    if (!content) return '';
    return `<section class="film-row ${kind}" aria-label="${title}">
      <div class="section-title"><h3>${title}</h3><div class="shelf-controls">
        ${arrow('left','scroll','Scroll '+title+' left')}${arrow('right','scroll','Scroll '+title+' right')}
      </div></div>
      <div class="rail" tabindex="0">${content}</div>
    </section>`;
  }

  function requestFilm(action) {
    const movie = movies[action.id || dialog.dataset.id];
    dialog.className = 'details';
    dialog.dataset.id = movie.id;
    dialog.innerHTML = `<div class="film-tools">${closeButton}</div>
      <div class="film-banner">
        ${artwork(movie.backdrop || movie.poster, 'backdrop', true)}
        <div class="film-heading"><h2 id="film-title">${esc(movie.title)}</h2>${metadata(planner?{...movie,year:''}:movie)}</div>
      </div>
      <div class="loading-film" role="status">Loading movie details…</div>`;
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    dialog.querySelector('[data-close]').focus({preventScroll:true});
    send(action);
  }

  function requestSurprise() {
    dialog.className = 'details';
    dialog.innerHTML = `<div class="film-tools">${closeButton}</div>
      <div class="surprise-loading" role="status">${icon('shuffle')}<h2 id="film-title">Picking a movie…</h2></div>`;
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    dialog.querySelector('[data-close]').focus({preventScroll:true});
    send({kind:'surprise'});
  }

  function trailerLinks(videos) {
    if (!videos?.length) return '';
    const [video, ...more] = videos;
    const language = video.language ? video.language+' ' : '';
    return `<div class="video-links">
      <a class="primary trailer" href="${esc(video.url)}" target="_blank"
      rel="noopener noreferrer" aria-label="Watch ${esc(language)}trailer on ${esc(video.site)} in a new tab">
      ${icon('play',true)} Watch trailer ${icon('external')}</a>
      ${more.length ? `<details>
        <summary aria-label="More trailers" title="More trailers">${icon('down')}</summary>
        <div class="alternates">
          ${more.map(item=>`<a href="${esc(item.url)}" target="_blank" rel="noopener noreferrer">
            <span>${esc([item.language,item.site].filter(Boolean).join(' · '))} ${icon('external')}</span>
            ${esc(item.name)}</a>`).join('')}
        </div></details>` : ''}
      </div>`;
  }

  function showDetails(info) {
    const movie = movies[info.id];
    const reason = data.reasons?.[info.id];
    const directors = info.directors?.length ? `<p class="director">Directed by
      <strong>${esc(info.directors.join(', '))}</strong></p>` : '';
    dialog.dataset.id = info.id;
    dialog.className = 'details';
    dialog.innerHTML = `<div class="film-tools">
        ${info.canBack ? `<button class="circle" data-back aria-label="Previous movie">${icon('left')}</button>` : ''}
        ${closeButton}
      </div>
      <div class="film-banner">
        ${artwork(movie.backdrop || movie.poster, 'backdrop', true)}
        <div class="film-heading">
          ${movie.genres.length && info.runtime ? `<div class="eyebrow">${esc(movie.genres.slice(0,3).join(' · '))}</div>` : ''}
          <h2 id="film-title">${esc(movie.title)}</h2>
          ${metadata(planner?{...movie,year:''}:movie, info.runtime)}
        </div>
        ${trailerLinks(info.trailers)}
      </div>
      <div class="film-body">
        ${info.surprise ? `<div class="surprise-bar">
          <span>${icon('spark')}Your surprise</span>
          ${info.another ? `<button class="secondary" data-surprise>${icon('shuffle')}Pick another</button>`
            : '<span>Only match</span>'}
        </div>` : ''}
        ${planner ? planner.detail(movie) : listControls(movie)+watchPanel(movie,info.watch,esc,icon,{retry:!info.error})}
        ${directors}
        ${reason ? `<div class="why">${icon('spark')}<div><strong>Why this pick?</strong>
          ${esc(reason[1])}</div></div>` : ''}
        ${movie.overview ? `<p class="overview">${esc(movie.overview)}</p>` : ''}
        ${info.error ? `<div class="detail-error" role="alert">${esc(info.error)}
          <button class="secondary" data-retry-details>Try again</button></div>` : ''}
        ${planner ? '' : ratingPanel(movie)}
        ${filmRow('Cast', 'cast', info.cast?.map(personCard).join(''))}
        ${filmRow('Similar movies', 'similar', info.related?.map(id => movieCard(id,false,true)).join(''))}
        ${creditsLink(movie)}
      </div>`;
    if(!planner) markStars(movie.stars);
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    dialog.querySelector('[data-close]').focus({preventScroll:true});
  }

  function markStars(n) {
    dialog.dataset.value = n;
    dialog.querySelector('output').textContent = n ? `${n}/5` : '';
    dialog.querySelector('[data-save]').disabled = !n;
    dialog.querySelectorAll('[data-stars]').forEach(b => {
      b.classList.toggle('lit', Number(b.dataset.stars) <= n);
      b.setAttribute('aria-pressed',String(Number(b.dataset.stars) === n));
    });
  }

  function changeSpotlight(index) {
    slideIndex = (index + hero.length) % hero.length;
    root.querySelector('.current').innerHTML = slide(slideIndex);
    root.querySelectorAll('[data-slide]').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===slideIndex)));
  }

  const scene = root.querySelector('.current');
  if (scene && hero.length > 1) {
    let start;
    scene.ontouchstart = e => { start = e.touches.length === 1 ? e.touches[0] : null; };
    scene.ontouchend = e => {
      if (!start) return;
      const dx = e.changedTouches[0].clientX - start.clientX;
      const dy = e.changedTouches[0].clientY - start.clientY;
      if (Math.abs(dx) > 50 && Math.abs(dx) > 1.5 * Math.abs(dy)) {
        changeSpotlight(slideIndex + (dx < 0 ? 1 : -1));
      }
      start = null;
    };
  }

  const night = mountNight({root, data, languages, esc, icon, artwork, send,
    onExit: () => syncHistory({type:'nightEnd'})});
  root.onclick = e => {
    if (root.movieNight) return;
    const variants = dialog.querySelector('.video-links details[open]');
    if (variants && !e.target.closest('summary')) variants.open = false;
    if (e.target === dialog) {
      const box = dialog.getBoundingClientRect();
      if (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom) dialog.close();
      return;
    }
    const b = e.target.closest('button');
    if (!b || b.disabled) return;
    const d = b.dataset;
    if (recap && d.wr && !root.hasAttribute('aria-busy')) recap.change(b);
    else if ('startNight' in d && !root.hasAttribute('aria-busy')) night();
    else if ('releases' in d) send({kind:'upcoming',params:{}});
    else if (planner && d.plan && !root.hasAttribute('aria-busy')) {
      if (d.plan==='export' && dialog.open) dialog.close();
      planner.change(b);
    }
    else if (d.platforms) send({kind:'streaming',params:{source:d.platforms,
      ids:platformMemory.read().ids.filter(id=>data.platformIds.includes(id))}});
    else if (streaming && d.ott && !root.hasAttribute('aria-busy')) streaming.change(b);
    else if (pairing && d.pair && !root.hasAttribute('aria-busy')) pairing.change(b);
    else if (dashboard && d.taste && !root.hasAttribute('aria-busy')) {
      root.querySelectorAll('.taste-body img[data-src]').forEach(img => images?.unobserve(img));
      dashboard.change(b);
      root.querySelectorAll('.taste-body img[data-src]').forEach(img => images ? images.observe(img) : loadImage(img));
    }
    else if ('ask' in d) ask(prompt.value);
    else if (d.example) ask(d.example);
    else if ('searchAgain' in d) {
      root.scrollIntoView({block:'start',behavior:'instant'});
      search.focus();
      search.select();
    } else if (d.view) {
      if (view === d.view && (view === 'taste' || (view === 'home' && !data.finder.active))) root.scrollIntoView({block:'start'});
      else send({kind:'navigate',view:d.view});
    } else if (d.mood) updateFinder('mood',d.mood);
    else if ('resetMood' in d) updateFinder('reset');
    else if (d.collection) send({kind:'navigate',view:'explore',collection:d.collection});
    else if (d.page) send({kind:'page',step:Number(d.page)});
    else if ('retry' in d) send({kind:'retry'});
    else if (d.change) changeSpotlight(slideIndex + Number(d.change));
    else if ('slide' in d) changeSpotlight(Number(d.slide));
    else if (d.scroll) {
      const rail = b.closest('.shelf, .film-row').querySelector('.rail');
      rail.scrollBy({left:Number(d.scroll)*rail.clientWidth,behavior:'smooth'});
    } else if ('close' in d) dialog.close();
    else if ('surprise' in d && root.pendingFinder) root.pickAfterFilter = true;
    else if (root.hasAttribute('aria-busy') && !root.dataset.loadingFilm) return;
    else if ('surprise' in d) requestSurprise();
    else if ('list' in d) {
      const id = Number(d.id);
      const tile = b.closest('.tile');
      const removing = inLists && view !== d.list;
      const anchor = removing ? tile?.nextElementSibling || tile?.previousElementSibling : tile;
      root.listChange = {id, anchor:anchor?.querySelector('[data-open]')?.dataset.open,
        left:tile?.closest('.rail')?.scrollLeft || 0};
      const status = lists.change(movies[id],d.list,Date.now(),entries.get(id)?.list || '');
      if (dialog.open) dialog.close();
      send({kind:'lists',id,status,lists:lists.read().rows});
    }
    else if ('clear' in d) confirmClear();
    else if ('confirmClear' in d) {
      library.clear();
      dialog.close();
      send({kind:'clear'});
    }
    else if (d.rate) quickRate(Number(d.rate));
    else if (d.open) requestFilm({kind:'details',id:Number(d.open),fromDetail:dialog.contains(b)});
    else if ('back' in d) requestFilm({kind:'back'});
    else if ('retryDetails' in d) requestFilm({kind:'retryDetails'});
    else if (d.stars) markStars(Number(d.stars));
    else if ('save' in d || 'remove' in d) {
      const id = Number(dialog.dataset.id);
      const stars = 'remove' in d ? 0 : Number(dialog.dataset.value);
      // Save before awaiting the server. The viewer may close the tab immediately.
      library.change(movies[id], stars);
      dialog.close();
      send({kind:'rate',id,stars});
    }
  };
  delete root.pendingFinder;
  if (root.nextAction) {
    const next = root.nextAction;
    delete root.nextAction;
    send(next);
  } else if (root.pickAfterFilter) {
    delete root.pickAfterFilter;
    if (view === 'home' && data.finder.pool.length) requestSurprise();
  } else if (data.detail && (!keepPage || (dialog.open && dialog.classList.contains('details')))) {
    showDetails(data.detail);
  }
  function shortcut(e) {
    if (root.movieNight) return;
    if (dialog.open || e.ctrlKey || e.metaKey || e.altKey || e.composedPath()[0].matches?.('select, input, textarea')) return;
    if (recap) return recap.key(e);
    if (e.key === '/') {
      e.preventDefault();
      search.focus();
      search.select();
    }
  }
  document.addEventListener('keydown',shortcut);
  const observer = new ResizeObserver(entries => entries.forEach(({target})=>syncControls(target)));
  function syncControls(rail) {
    const controls = rail.parentElement.querySelector('.shelf-controls');
    const limit = rail.scrollWidth - rail.clientWidth;
    controls.hidden = limit < 2;
    controls.firstElementChild.disabled = rail.scrollLeft < 2;
    controls.lastElementChild.disabled = rail.scrollLeft >= limit - 2;
  }
  root.querySelectorAll('.rail').forEach(rail => {
    observer.observe(rail);
    rail.onscroll = () => syncControls(rail);
  });
  function onMissingImage(e) {
    if (e.target.matches?.('img')) e.target.hidden = true;
  }
  root.addEventListener('error',onMissingImage,true);
  // Native lazy loading can fetch entire horizontal shelves before the first swipe.
  // Keep the title or initials visible until the corresponding picture is ready.
  function loadImage(img) {
    img.onload = () => img.classList.add('loaded');
    img.src = img.dataset.src;
    img.removeAttribute('data-src');
  }
  const images = typeof IntersectionObserver === 'undefined' ? null :
    new IntersectionObserver(entries => {
      for (const {target, isIntersecting} of entries) {
        if (!isIntersecting) continue;
        images.unobserve(target);
        loadImage(target);
      }
    }, {rootMargin:'180px 0px', scrollMargin:'0px 100px'});
  root.querySelectorAll('img[data-src]').forEach(img => {
    if (images) images.observe(img);
    else loadImage(img);
  });
  // A delayed callback from an older render must not dismiss a new rating.
  const toast = root.querySelector('.toast');
  const timer = toast ? setTimeout(()=>toast.remove(), 3400) : null;
  return () => {
    window.removeEventListener('storage', syncHistory);
    window.removeEventListener('pageshow', syncHistory);
    document.removeEventListener('visibilitychange', syncHistory);
    dialog.onclose = null;
    document.removeEventListener('keydown',shortcut);
    root.removeEventListener('error',onMissingImage,true);
    observer.disconnect();
    images?.disconnect();
    searchSize.disconnect();
    clearTimeout(timer);
    clearTimeout(pendingTimer);
  };
}
