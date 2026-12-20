const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const code = fs.readFileSync(path.join(__dirname, '../outputs/ui/taste.js'), 'utf8');
const {tasteProfile, tasteSlice, tasteDashboard} = vm.runInNewContext(
  code + '\n({tasteProfile,tasteSlice,tasteDashboard})'
);

const movies = {
  1: {id:1, stars:5, title:'Jailer', language:'Tamil', lang:'ta', year:'2023', genres:['Action','Comedy','Action']},
  2: {id:2, stars:4, title:'Spirited Away', language:'Japanese', lang:'ja', year:'2001', genres:['Animation']},
  3: {id:3, stars:2, title:'Test', language:'Tamil', lang:'ta', year:'2010', genres:['Comedy']},
  4: {id:4, stars:0, title:'Unrated', language:'Tamil', lang:'ta', year:'2020', genres:[]}
};
const profile = () => tasteProfile(movies, [1,2,3], [4,1]);
const ids = rows => Array.from(rows,m=>m.id);
const bins = groups => Array.from(groups,g=>[g.label,ids(g.films)]);

function render(items, tasteWatched=[], films=movies, extras={}) {
  const root = {querySelector:()=>container};
  const container = {querySelector:()=>null};
  const dash = tasteDashboard({
    data:{items,tasteWatched,languages:{ta:'Tamil',ja:'Japanese'},...extras},
    movies:films, root, movieCard:id=>'[movie '+id+']', artwork:()=>'', icon:()=>'',
    esc:text=>String(text).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;')
  });
  return {
    html:dash.html(),
    change(dataset) {dash.change({dataset});return container.innerHTML;}
  };
}

test('empty profiles offer a way to start without invented statistics',()=>{
  assert.equal(tasteProfile({},[],[]).average,'—');
  const {html}=render([]);
  assert.match(html,/Rate your favorites/);
  assert.doesNotMatch(html,/NaN|Infinity|Taste breakdown|data-example/);
  assert.match(render([],[],movies,{watchCount:1}).html,/Open my watchlist/);
});

test('duplicate, absent and unrated IDs do not skew the average or favorite count',()=>{
  const p=tasteProfile(movies,[1,1,2,3,4,99],[4,1,1,99]);
  assert.equal(p.average,'3.7');
  assert.deepEqual(ids(p.sets.favorites),[1,2]);
  assert.deepEqual(ids(p.sets.rated),[1,2,3]);
  assert.deepEqual(ids(p.sets.watched),[4,1]);
  assert.equal(p.defaultScope,'favorites');
});

test('unrated history is distinct from low ratings and works without favorites',()=>{
  const p=tasteProfile(movies,[],[4]);
  assert.equal(p.defaultScope,'watched');
  assert.equal(p.average,'—');
  assert.match(render([],[4]).html,/Rate watched films/);
  assert.equal(tasteProfile(movies,[3],[4]).defaultScope,'rated');
  assert.deepEqual(ids(tasteSlice(profile(),{scope:'watched',stars:0}).films),[4]);
  assert.deepEqual(ids(tasteSlice(profile(),{scope:'watched',stars:5}).films),[1]);
});

test('each genre counts once per film, languages use the original, decades use release years',()=>{
  const {groups}=tasteSlice(profile(),{scope:'rated'});
  assert.deepEqual(bins(groups.genre),[['Comedy',[1,3]],['Action',[1]],['Animation',[2]]]);
  assert.deepEqual(bins(groups.language),[['Tamil',[1,3]],['Japanese',[2]]]);
  assert.deepEqual(bins(groups.decade),[['2000s',[2]],['2010s',[3]],['2020s',[1]]]);
});

test('a chart selection and a star selection can be combined or cleared',()=>{
  const d=render([1,2,3],[4,1]);
  assert.match(d.html,/Tamil movies like &quot;Jailer \(2023\)&quot;/);
  assert.match(d.change({taste:'scope',scope:'rated'}),/All rated <span>\(3\)/);
  const tamil=d.change({taste:'group',key:'language',index:'0'});
  assert.match(tamil,/Tamil · All rated <span>\(2\)/);
  assert.match(tamil,/\[movie 1\]\[movie 3\]/);
  assert.match(d.change({taste:'stars',stars:'2'}),/Tamil · All rated <span>\(1\)/);
  assert.match(d.change({taste:'clear'}),/\[movie 1\]\[movie 2\]\[movie 3\]/);
  assert.match(d.change({taste:'scope',scope:'watched'}),/\[movie 4\]\[movie 1\]/);
});

test('removed favorites or missing filters fall back to remaining films',()=>{
  const state=tasteSlice(tasteProfile(movies,[3],[4]),{
    scope:'favorites',key:'language',label:'Japanese',stars:4,page:4
  });
  assert.equal(state.scope,'rated');
  assert.equal(state.stars,null);
  assert.equal(state.page,1);
  assert.deepEqual(ids(state.shown),[3]);
});

test('large libraries count every film and render at most twelve per page',()=>{
  const films=Array.from({length:2000},(_,id)=>({...movies[1],id,language:'L'+(id%7)}));
  const all=films.map(f=>f.id);
  const p=tasteProfile(films,all,[]);
  assert.equal(tasteSlice(p).groups.genre[0].films.length,2000);
  assert.equal(tasteSlice(p).shown.length,12);
  assert.deepEqual(ids(tasteSlice(p,{page:999}).shown),all.slice(-8));
  const d=render(all,[],films);
  assert.match(d.html,/Show all 7/);
  assert.match(d.change({taste:'expand',key:'language'}),/L6 · 285 films/);
  assert.match(d.change({taste:'next'}),/2 \/ 167/);
  assert.match(d.change({taste:'prev'}),/1 \/ 167/);
});

test('missing metadata stays visible and cannot produce invalid chart values',()=>{
  const {html}=render([1],[],{1:{id:1,title:'A',stars:1}});
  assert.match(html,/No genre information/);
  assert.match(html,/Unknown · 1 film/);
  assert.doesNotMatch(html,/NaN|undefined|Infinity/);
});

test('text in movie labels is escaped and unsuitable titles skip the Finder shortcut',()=>{
  const film={...movies[1],title:'A <film> & us',language:'<lang>'};
  const {html}=render([1],[],{1:film});
  assert.match(html,/A &lt;film> &amp; us/);
  assert.doesNotMatch(html,/<film>|<lang>/);
  const quoted={...film,title:'An "example"'};
  assert.doesNotMatch(render([1],[],{1:quoted}).html,/data-example/);
  assert.match(render([1,2],[],{1:quoted,2:movies[2]}).html,/More like Spirited Away/);
});
