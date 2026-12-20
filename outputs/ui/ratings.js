// One versioned key on this app's origin. Only viewer actions write to it.
// Injecting the storage provider lets the failure paths run in offline tests.
function ratingLibrary(getStore = () => window.localStorage) {
  const key = 'double-feature:ratings:v1';
  const blocked = 'Browser storage is unavailable. Changes will last only in this tab.';
  const full = 'Browser storage is full. Recent changes will last only in this tab.';
  const damaged = 'Some saved ratings could not be read. Clear all ratings to reset storage.';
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
            !Number.isInteger(row.stars) || row.stars < 1 || row.stars > 5 ||
            typeof row.title !== 'string' || !row.title.trim() || row.title.length > 512 ||
            typeof row.lang !== 'string' || !/^[a-z]{2,3}$/.test(row.lang) ||
            typeof row.date !== 'string' || !/^20\d\d-\d\d-\d\d$/.test(row.date)) continue;
        valid.delete(row.id);
        const {id, stars, title, date, lang, genres, countries, poster, backdrop, score, overview} = row;
        valid.set(id, {id, stars, title, date, lang, genres, countries, poster, backdrop, score, overview});
      }
      return {rows: [...valid.values()], warning: valid.size === list.length ? '' : damaged};
    } catch {
      return {rows: [], warning: damaged};
    }
  }

  function change(movie, stars) {
    // Read again at tap time so a stale tab cannot overwrite a newer list.
    const saved = read();
    const rows = saved.rows.filter(row => row.id !== movie.id);
    if (stars) {
      rows.push({
        id: movie.id, stars, title: movie.title.slice(0, 512),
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
    return !snapshot.unavailable && snapshot.rows.map(r => r.id + ':' + r.stars).join(',') !== order;
  }
  return {key, read, change, clear, differs};
}
