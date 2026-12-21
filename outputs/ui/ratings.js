// Independent versioned keys. Only viewer actions write to storage.
// Injecting the storage provider lets the failure paths run in offline tests.
function ratingLibrary(getStore = () => window.localStorage, mode = 'ratings') {
  const lists = mode === 'lists';
  const key = lists ? 'double-feature:lists:v1' : 'double-feature:ratings:v1';
  const blocked = 'Browser storage is unavailable. Changes will last only in this tab.';
  const full = 'Browser storage is full. Recent changes will last only in this tab.';
  const damaged = lists ? 'Some saved movies could not be read. Changes to lists will last only in this tab.'
    : 'Some saved ratings could not be read. Clear all ratings to reset storage.';
  let temporary = null;
  let lastStoredValue;

  function read() {
    if (temporary && temporary.warning !== full) return temporary;
    let raw;
    try {
      raw = getStore().getItem(key);
    } catch {
      return temporary || {rows: [], warning: blocked, unavailable: true};
    }
    // Never replay a failed write over newer changes or a reset in another tab.
    if (temporary && raw === lastStoredValue) return temporary;
    temporary = null;
    lastStoredValue = raw;
    if (raw === null) return {rows: []};
    try {
      if (raw.length > 2000000) throw new Error('oversized');
      const list = JSON.parse(raw);
      if (!Array.isArray(list) || list.length > 2000) throw new Error('invalid');
      const valid = new Map();
      for (const row of list) {
        if (!Number.isInteger(row?.id) || row.id < 1 || row.id > 2147483647 ||
            (lists ? !['watchlist','watched'].includes(row.list) || !Number.isSafeInteger(row.added) ||
              row.added < 1 || row.added > 8640000000000000 :
              !Number.isInteger(row.stars) || row.stars < 1 || row.stars > 5) ||
            typeof row.title !== 'string' || !row.title.trim() || row.title.length > 512 ||
            typeof row.lang !== 'string' || !/^[a-z]{2,3}$/.test(row.lang) ||
            typeof row.date !== 'string' || !/^20\d\d-\d\d-\d\d$/.test(row.date)) continue;
        valid.delete(row.id);
        const {id, stars, title, date, lang, genres, countries, poster, backdrop, score, overview} = row;
        const status = lists ? {list:row.list, added:row.added} : {stars};
        if (!lists && Number.isSafeInteger(row.ratedAt) && row.ratedAt > 0 && row.ratedAt <= 8640000000000000) status.ratedAt=row.ratedAt;
        if (Number.isSafeInteger(row.votes) && row.votes > 0) status.votes=row.votes;
        valid.set(id, {id, ...status, title, date, lang, genres, countries, poster, backdrop, score, overview});
      }
      return {rows: [...valid.values()], warning: valid.size === list.length ? '' : damaged};
    } catch {
      return {rows: [], warning: damaged};
    }
  }

  function change(movie, value, added = Date.now(), expected) {
    // Read again at tap time so a stale tab cannot overwrite a newer list.
    const saved = read();
    if (lists) {
      if (!['watchlist','watched',''].includes(value)) return 'invalid';
      const previous = saved.rows.find(row => row.id === movie.id);
      // A film may have moved to history while this dialog was open in another tab.
      if (expected !== undefined && expected !== (previous?.list || '')) return 'stale';
      if (!previous && value && saved.rows.length >= 2000) return 'limit';
    }
    const rows = saved.rows.filter(row => row.id !== movie.id);
    if (value) {
      const status = lists ? {list:value, added} : {stars:value,ratedAt:added};
      if (Number.isSafeInteger(movie.votes) && movie.votes>0) status.votes=movie.votes;
      rows.push({
        id: movie.id, ...status, title: movie.title.slice(0, 512),
        date: movie.date, lang: movie.lang, genres: movie.genreIds,
        countries: movie.countries, poster: movie.poster, backdrop: movie.backdrop,
        score: movie.score, overview: (movie.overview || '').slice(0, 1200)
      });
    }
    try {
      if (saved.warning && saved.warning !== full) {
        temporary = {...saved, rows, unavailable: true};
        return;
      }
      const raw = JSON.stringify(rows);
      if (rows.length > 2000 || raw.length > 2000000) {
        temporary = {rows, warning: full, unavailable: true};
        return;
      }
      if (rows.length) getStore().setItem(key, raw);
      else getStore().removeItem(key);
      temporary = null;
    } catch (err) {
      temporary = {rows, warning: err?.name === 'QuotaExceededError' ? full : blocked, unavailable: true};
    }
  }

  function clear() {
    try {
      getStore().removeItem(key);
      temporary = null;
    } catch {
      temporary = {rows: [], unavailable: true,
        warning: 'Cleared this tab only. The browser blocked deletion of any saved copy.'};
    }
  }

  function differs(snapshot, order) {
    return !snapshot.unavailable && snapshot.rows.map(r =>
      r.id + ':' + (lists ? r.list + ':' + r.added : r.stars)).join(',') !== order;
  }
  return {key, read, change, clear, differs};
}
