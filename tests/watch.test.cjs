const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');
const source = readFileSync(join(__dirname, '../outputs/ui/watch.js'), 'utf8');
const panel = runInNewContext(source + '\nwatchPanel');
const film = {id:42,title:'A & B #2',year:2020};
const link = 'https://www.themoviedb.org/movie/42-a-b/watch?locale=IN';
const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;');
const html = (data,options) => panel(film,data,esc,()=>'',options);

test('India listing includes attribution, source URL and title search',()=>{
  const ui=html({link,groups:[{label:'Rent',offers:[{name:'TV & Movies',logo:'/good.png'}]}]});
  assert.ok(ui.includes(link));
  assert.ok(ui.includes('https://www.justwatch.com/in/search?q=A%20%26%20B%20%232'));
  assert.ok(ui.includes('Data by JustWatch'));
  assert.ok(ui.includes('TV &amp; Movies'));
  assert.ok(ui.includes('https://image.tmdb.org/t/p/w92/good.png'));
  assert.ok(ui.includes('Where to Watch in India'));
  assert.ok(ui.includes('aria-label="Rent"'));
});
test('missing listings and lookup failures have different recovery text',()=>{
  const none=html({groups:[]},{retry:true});
  assert.ok(none.includes('no listings'));
  assert.ok(!none.includes('Retry listings'));
  const offline=html(null,{retry:true});
  assert.ok(offline.includes('couldn’t load'));
  assert.ok(offline.includes('Retry listings'));
  assert.ok(!offline.includes('no listings'));
  assert.ok(!html(null,{compact:true}).includes('Retry listings'));
});
test('bad links, malformed logos and markup cannot become page content',()=>{
  for(const bad of [link.replace('42','54'),link.replace('IN','US'),'javascript:bad','https://bad.example']) {
    const out=html({link:bad,groups:[{label:'Buy',offers:[{name:'<span>TV',logo:'/x" onload="x.jpg'}]}]});
    assert.ok(!out.includes(bad));
    assert.ok(!out.includes('onload='));
    assert.ok(!out.includes('<span>TV'));
    assert.ok(out.includes('https://www.themoviedb.org/movie/42/watch?locale=IN'));
  }
});
test('shortlist panels identify the film and do not affect the winner layout',()=>{
  const compact=html({groups:[]},{compact:true});
  assert.ok(compact.includes('Where to Watch · A &amp; B #2 (2020)'));
  assert.ok(compact.includes('<details'));
  assert.ok(!html({groups:[]}).includes('<details'));
});
