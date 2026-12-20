// Only pre-filtered Indian offers reach the browser. The TMDB watch page hosts
// provider links. Do not invent playback links from a service name.
function watchPanel(movie, watch, esc, icon, {compact=false, retry=false}={}) {
  const id=movie.id;
  if (!Number.isSafeInteger(id) || id<1) return '';
  const valid=Array.isArray(watch?.groups);
  const groups=valid ? watch.groups : [];
  const match=/^https:\/\/www\.themoviedb\.org\/movie\/(\d+)(?:-[\w%.-]+)?\/watch\?locale=IN$/.exec(watch?.link || '');
  const url=match && match[1]===String(id) ? match[0] : `https://www.themoviedb.org/movie/${id}/watch?locale=IN`;
  const screen=`<svg class="icon watch-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><rect x="2" y="4" width="20" height="14" rx="3"/>
    <path d="M8 21h8M10 8v6l5-3z" stroke-linejoin="round"/></svg>`;
  function provider({name,logo}) {
    const image=typeof logo==='string' && /^\/[\w-]+\.(png|jpe?g|webp)$/i.test(logo)
      ? `<img src="https://image.tmdb.org/t/p/w92${logo}" alt="" loading="lazy" width="24" height="24">` : '';
    return `<li>${image}<span>${esc(name)}</span></li>`;
  }
  const rows=groups.map(group=>`<div class="watch-row">
    <span class="watch-label">${esc(group.label)}</span>
    <ul aria-label="${esc(group.label)}">${group.offers.map(provider).join('')}</ul></div>`).join('');
  const search='https://www.justwatch.com/in/search?q='+encodeURIComponent(movie.title);
  const note=!valid ? 'India listings couldn’t load. Try the links below or check again later.'
    : !groups.length ? 'JustWatch has no listings for this movie in India right now.'
    : watch.partial ? 'Some listings couldn’t load. Check TMDB for more options.'
    : 'Availability and audio languages can change.';
  const content=`<div class="watch-panel">
    <div class="watch-top"><h3>${screen}Where to Watch</h3><span>India</span></div>
    ${rows}
    <div class="watch-note">${note} ${valid && groups.length?'Data by JustWatch.':''}
      ${!valid && retry ? '<button data-retry-details>Retry listings</button>' : ''}</div>
    <div class="watch-links"><a class="watch-more" href="${esc(search)}" target="_blank"
      rel="noopener noreferrer">Search JustWatch ${icon('external')}</a>
      <a class="watch-more" href="${esc(url)}" target="_blank" rel="noopener noreferrer">Check on TMDB ${icon('external')}</a>
    </div></div>`;
  if (!compact) return `<section class="watch-block" aria-label="Where to Watch in India">${content}</section>`;
  return `<details class="watch-block watch-compact">
    <summary aria-label="Where to Watch · ${esc(movie.title)} (${esc(movie.year)})">${screen}Where to Watch ${icon('down')}</summary>
    ${content}</details>`;
}
