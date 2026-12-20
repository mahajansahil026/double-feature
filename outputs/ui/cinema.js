export default function render({data, parentElement, setTriggerValue}) {
  const root = parentElement.querySelector('#df');
  if (!root || !data) return;
  const {movies, hero, view, filters} = data;
  const library = root.ratingLibrary ||= ratingLibrary();
  const saved = library.read();
  const warning = saved.warning || (data.restoreWarning
    ? 'Some ratings could not be restored. You can reset them in My ratings.' : '');
  const restoring = !data.restoreWarning && library.differs(saved, data.ratingOrder);
  if (restoring && !data.detail) {
    // Do not flash a fresh viewer's recommendations or accept input while restoring.
    root.innerHTML = '<div class="restoring" role="status">Restoring your ratings…</div>';
    root.setAttribute('aria-busy', 'true');
    const task = setTimeout(() => setTriggerValue('action', {kind:'restore', ratings:saved.rows}), 0);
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
    check: 'm4 12 5 5L20 6'
  };
  const icon = (name, fill = false) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"
    fill="${fill ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="1.85"
    stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
  const logo = `<svg class="logo" viewBox="0 0 46 36" aria-hidden="true">
    <g transform="translate(10 3) skewX(-16)" fill="currentColor">
      <rect width="11" height="30" rx="2.6"/><rect x="14" width="21" height="30" rx="3"/>
      <path d="M20 8.6v12.8L30.6 15Z" fill="#0a0a0c"/>
    </g></svg>`;
  const labels = {home:'Home', explore:'Explore', rated:'My ratings'};
  const nav = Object.entries(labels).map(([key, label]) =>
    `<button data-view="${key}" ${key === view ? 'aria-current="page"' : ''}>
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
  function metadata(movie, minutes) {
    const runtime = minutes ? [Math.floor(minutes/60) ? Math.floor(minutes/60)+'h' : '',
      minutes%60 ? minutes%60+'m' : ''].filter(Boolean).join(' ') : '';
    const parts = [movie.year, movie.language, runtime || movie.genres.slice(0, 2).join(' / ')];
    return `<div class="meta">${score(movie)}${parts.filter(Boolean).map(t => `<span>${esc(t)}</span>`).join('')}</div>`;
  }

  function movieCard(id, explain = false) {
    const movie = movies[id];
    const reason = explain === true && data.reasons?.[id];
    const badge = movie.stars
      ? `<span class="my-score">${icon('star',true)} ${movie.stars}/5</span>`
      : score(movie);
    return `<button class="movie" data-open="${id}"
      aria-label="${esc(movie.title)}, ${movie.year}, ${esc(movie.language)}${movie.stars ? ', rated ' + movie.stars + ' out of 5' : ''}"
      ${reason ? `aria-description="${esc(reason[1])}"` : ''}>
      <span class="cover">
        <span class="fallback">${esc(movie.title)}</span>
        ${artwork(movie.poster, 'poster')}
        ${badge}
      </span>
      <span class="movie-title">${esc(movie.title)}</span>
      <span class="movie-meta">${movie.year} · ${esc(movie.language)}</span>
      ${reason?.[0] ? `<span class="reason" title="${esc(reason[1])}">${icon('spark')}<span>${esc(reason[0])}</span></span>` : ''}
    </button>`;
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

  function shelf(row) {
    const link = row.collection === 'rated' ? 'data-view="rated"' : `data-collection="${esc(row.collection)}"`;
    return `<section class="shelf">
      <div class="section-title">
        <h2>${esc(row.title)}</h2>
        ${row.collection ? `<button class="see-all" ${link}>View all ${icon('right')}</button>` : ''}
        <div class="shelf-controls">
          ${arrow('left','scroll','Scroll ' + row.title + ' left')}
          ${arrow('right','scroll','Scroll ' + row.title + ' right')}
        </div>
      </div>
      <div class="rail">${row.items.map(id => movieCard(id, data.personalized && row.collection !== 'rated')).join('')}</div>
    </section>`;
  }

  function filter(key, label, options, names) {
    return `<label>${label}<span class="select-wrap"><select data-key="${key}" aria-label="${label}">
      ${options.map(value => `<option value="${esc(value)}" ${filters[key] === value ? 'selected' : ''}>
        ${esc(names?.[value] || value || 'All years')}</option>`).join('')}
    </select>${icon('down')}</span></label>`;
  }

  function results() {
    const title = view === 'search' ? `Results for “${esc(data.query)}”` : labels[view];
    const controls = view === 'explore' ? `<div class="filters">
      ${filter('collection','Collection', data.collections)}
      ${filters.collection === 'Featured' ? '' : filter('language','Original language', Object.keys(data.languages), data.languages)}
      ${filter('year','Release year', data.years)}
      ${filter('sort','Sort by', data.sorts)}
    </div>` : '';
    const empty = {
      rated: 'Open a movie, choose your stars and save your rating to see it here.',
      search: 'No matches on this page. Search films released since 2000. You can include a year, like Jailer (2023).',
      explore: 'No movies here yet. Try another year or language.'
    };
    const recover = view === 'search'
      ? `<button class="primary" data-search-again>${icon('search')}Search again</button>`
      : view === 'explore'
      ? `<button class="primary" data-collection="${esc(filters.collection)}">Reset filters</button>`
      : '<button class="primary" data-view="home">Back to home</button>';
    const pages = data.pages > 1 || data.page > 1 ? `<div class="pages">
      <button class="secondary" data-page="-1" ${data.page === 1 ? 'disabled' : ''}>${icon('left')} Previous</button>
      <span>Page ${data.page}</span>
      <button class="secondary" data-page="1" ${data.page >= data.pages ? 'disabled' : ''}>Next ${icon('right')}</button>
    </div>` : '';
    return `<section class="results">
      <h1>${title}</h1>
      ${view === 'rated' ? `<div class="rating-tools">
        <p class="hint">${warning ? 'Select a movie to edit your rating.' :
          'Ratings are saved in this browser. Anyone using this browser profile can see them.'}</p>
        ${data.ratedCount || (warning && !saved.unavailable)
          ? '<button class="secondary" data-clear>Clear all ratings</button>' : ''}
        </div>` : ''}
      ${controls}
      ${data.items.length ? `<div class="grid">${data.items.map(id => movieCard(id, data.personalized)).join('')}</div>` :
        data.errors.length ? '' : `<div class="empty">${empty[view]}${recover}</div>`}
      ${pages}</section>`;
  }

  const errors = data.errors.length ? `<div class="error" role="alert">
    ${data.errors.map(esc).join('<br>')}<button class="secondary" data-retry>Try again</button></div>` : '';
  const lastPosition = root.dataset.position;
  const position = [view, data.page, data.query, ...Object.values(filters)].join('|');
  // Only replace the open dialog on a detail response. Keep the user's place,
  // carousel position and focus target intact, even if they closed it mid-load.
  const keepPage = data.detail && position === lastPosition && root.querySelector('.pending');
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
      ${warning ? `<div class="storage-warning" role="alert">${esc(warning)}</div>` : ''}
      ${view === 'home' ? spotlight() : ''}
      ${errors}
      ${view === 'home' && !data.shelves.length && !data.errors.length
        ? '<div class="empty">No featured movies are available right now.<button class="primary" data-view="explore">Explore movies</button></div>' : ''}
      ${view === 'home' ? `<div class="shelves">${data.shelves.map(shelf).join('')}</div>` : results()}
    </main>
    <footer>
      <section class="about" aria-labelledby="about-title">
        <h2 id="about-title">${logo}About Double Feature</h2>
        <p>Double Feature helps you find your next movie. Explore films released since 2000 from India, Japan, Hollywood and beyond.</p>
        <p>Rate the movies you’ve seen to get recommendations based on the genres, actors and directors you enjoy.</p>
        <p class="about-note">It’s free to use, with no sign-in required. ${warning ? 'Ratings may only last in this tab.' : 'Your ratings are saved in this browser.'}</p>
      </section>
      <p class="developer-credit"><span>Developed by <strong>Sahil Mahajan</strong></span></p>
      <div class="attribution">
        <img alt="TMDB" loading="lazy" src="https://upload.wikimedia.org/wikipedia/commons/8/89/Tmdb.new.logo.svg">
        <span>Double Feature 2.1 · This product uses the TMDB API but is not endorsed or certified by TMDB.</span>
      </div>
    </footer>
    <dialog aria-labelledby="film-title"></dialog>
    <div class="pending" role="status" hidden></div>
    ${data.notice ? `<div class="toast" role="status">${warning ? 'Changes apply to this tab only' : icon('check') + esc(data.notice)}</div>` : ''}
  `;
  if (position !== lastPosition) root.scrollIntoView({block:'start',behavior:'instant'});

  const search = root.querySelector('input');
  const dialog = root.querySelector('dialog');
  let slideIndex = Math.max(0, hero.indexOf(Number(root.querySelector('.cta [data-open]')?.dataset.open)));
  const searchSize = new ResizeObserver(() => {
    search.placeholder = search.clientWidth < 112 ? 'Search' : 'Search movies...';
  });
  searchSize.observe(search);
  const pending = root.querySelector('.pending');
  let pendingTimer;

  function send(action) {
    if (root.hasAttribute('aria-busy')) {
      // A viewer can dismiss a loading film and immediately start another action.
      if (root.dataset.loadingFilm || ['search','navigate','filter'].includes(action.kind)) {
        root.nextAction = action;
      }
      return;
    }
    if (['details','back','retryDetails'].includes(action.kind)) root.dataset.loadingFilm = '1';
    root.setAttribute('aria-busy','true');
    pendingTimer = setTimeout(() => {
      if (dialog.open || !root.hasAttribute('aria-busy')) return;
      pending.textContent = action.kind === 'rate' ? 'Updating your picks…'
        : action.kind === 'search' ? 'Searching movies…' : 'Loading movies…';
      pending.hidden = false;
    }, 450);
    setTriggerValue('action',action);
  }
  pending.hidden = true;
  root.removeAttribute('aria-busy');
  delete root.dataset.loadingFilm;
  function syncHistory(event) {
    if (event.type === 'storage' && event.key !== null && event.key !== library.key) return;
    if (dialog.open || root.hasAttribute('aria-busy') || document.hidden) return;
    const latest = library.read();
    if (!data.restoreWarning && library.differs(latest, data.ratingOrder)) {
      send({kind:'restore', ratings:latest.rows});
    }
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
    if (e.target.matches('select')) send({kind:'filter', key:e.target.dataset.key, value:e.target.value});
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
      </div>${ratingPanel(movie)}${creditsLink(movie)}`;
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
        <div class="film-heading"><h2 id="film-title">${esc(movie.title)}</h2>${metadata(movie)}</div>
      </div>
      <div class="loading-film" role="status">Loading movie details…</div>`;
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    dialog.querySelector('[data-close]').focus({preventScroll:true});
    send(action);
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
          ${metadata(movie, info.runtime)}
        </div>
        ${trailerLinks(info.trailers)}
      </div>
      <div class="film-body">
        ${directors}
        ${reason ? `<div class="why">${icon('spark')}<div><strong>Why this pick?</strong>
          ${esc(reason[1])}</div></div>` : ''}
        ${movie.overview ? `<p class="overview">${esc(movie.overview)}</p>` : ''}
        ${info.error ? `<div class="detail-error" role="alert">${esc(info.error)}
          <button class="secondary" data-retry-details>Try again</button></div>` : ''}
        ${ratingPanel(movie)}
        ${filmRow('Cast', 'cast', info.cast?.map(personCard).join(''))}
        ${filmRow('Similar movies', 'similar', info.related?.map(id => movieCard(id)).join(''))}
        ${creditsLink(movie)}
      </div>`;
    markStars(movie.stars);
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

  root.onclick = e => {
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
    if ('searchAgain' in d) {
      root.scrollIntoView({block:'start',behavior:'instant'});
      search.focus();
      search.select();
    } else if (d.view) {
      if (view === d.view && view === 'home') root.scrollIntoView({block:'start'});
      else send({kind:'navigate',view:d.view});
    } else if (d.collection) send({kind:'navigate',view:'explore',collection:d.collection});
    else if (d.page) send({kind:'page',step:Number(d.page)});
    else if ('retry' in d) send({kind:'retry'});
    else if (d.change) changeSpotlight(slideIndex + Number(d.change));
    else if ('slide' in d) changeSpotlight(Number(d.slide));
    else if (d.scroll) {
      const rail = b.closest('.shelf, .film-row').querySelector('.rail');
      rail.scrollBy({left:Number(d.scroll)*rail.clientWidth,behavior:'smooth'});
    } else if ('close' in d) dialog.close();
    else if (root.hasAttribute('aria-busy') && !root.dataset.loadingFilm) return;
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
  if (root.nextAction) {
    const next = root.nextAction;
    delete root.nextAction;
    send(next);
  } else if (data.detail && (!keepPage || (dialog.open && dialog.classList.contains('details')))) {
    showDetails(data.detail);
  }
  function shortcut(e) {
    if (dialog.open || e.ctrlKey || e.metaKey || e.altKey || e.composedPath()[0].matches?.('select, input')) return;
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
