// Test the production component helper with an isolated, in-memory storage adapter.
const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');
const source = readFileSync(join(__dirname, '../outputs/ui/ratings.js'), 'utf8');
const library = runInNewContext(source + '\nratingLibrary');

function memory() {
  const values = new Map();
  return {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key)
  };
}
const film = {id: 1, title: 'படம்', date: '2023-01-01', lang: 'ta',
  genreIds: [28], countries: ['IN'], overview: 'A story', privateField: 'omit'};
const other = {...film, id: 2, title: '映画', lang: 'ja'};

test('reopening keeps the stars, Unicode and allowed card fields only', () => {
  const store = memory();
  library(() => store).change(film, 5);
  const reopened = library(() => store);
  assert.equal(reopened.differs(reopened.read(), '1:5'), false);
  assert.equal(reopened.read().rows[0].title, film.title);
  assert.equal(reopened.read().rows[0].privateField, undefined);
  assert.equal(library(memory).read().rows.length, 0);
});

test('separate tabs update the latest list, including order and edits', () => {
  const store = memory(), a = library(() => store), b = library(() => store);
  a.change(film, 5);
  b.change(other, 4);
  a.change(film, 2);
  assert.equal(b.differs(b.read(), '2:4,1:2'), false);
  b.change(film, 0);
  assert.equal(a.differs(a.read(), '2:4'), false);
  a.change(other, 0);
  assert.equal(store.getItem(a.key), null);
});

test('clear affects only this app and no page load writes old ratings', () => {
  const store = memory(), a = library(() => store), b = library(() => store);
  store.setItem('unrelated', 'keep');
  a.change(film, 4);
  b.clear();
  assert.equal(a.differs(a.read(), '1:4'), true);
  assert.equal(a.read().rows.length, 0);
  assert.equal(store.getItem('unrelated'), 'keep');
});

test('blocked storage reports session-only behavior and never forces a reset', () => {
  const a = library(() => { throw new Error('blocked'); });
  assert.match(a.read().warning, /unavailable/);
  a.change(film, 3);
  assert.equal(a.read().rows.length, 1);
  assert.equal(a.differs(a.read(), '1:5'), false);
  a.clear();
  assert.match(a.read().warning, /blocked deletion/);
});

test('quota error preserves old data and warns about unsaved ratings', () => {
  const store = memory(), a = library(() => store);
  a.change(film, 4);
  const original = store.getItem(a.key);
  store.setItem = () => { throw {name:'QuotaExceededError'}; };
  a.change(other, 2);
  assert.match(a.read().warning, /full/);
  assert.equal(a.read().rows.length, 2);
  assert.equal(store.getItem(a.key), original);
  a.clear();
  assert.equal(store.getItem(a.key), null);
});

test('a reset from another tab supersedes a failed write', () => {
  const store = memory(), a = library(() => store), b = library(() => store);
  a.change(film, 4);
  const put = store.setItem;
  store.setItem = () => { throw {name:'QuotaExceededError'}; };
  a.change(other, 2);
  b.clear();
  store.setItem = put;
  a.change(other, 5);
  assert.equal(b.differs(b.read(), '2:5'), false);
});

test('damaged or oversized snapshots neither crash nor silently replace data', () => {
  const store = memory(), a = library(() => store);
  for (const raw of ['{', 'null', '{}', '[false,1,null]', 'x'.repeat(2000001)]) {
    store.setItem(a.key, raw);
    assert.match(a.read().warning, /could not be read/);
    assert.equal(store.getItem(a.key), raw);
  }
  store.setItem(a.key, JSON.stringify([null, {...film, stars:4}, {...film, stars:5}]));
  assert.equal(a.read().rows.length, 1);
  assert.equal(a.read().rows[0].stars, 5);
  assert.match(a.read().warning, /reset/);
});
