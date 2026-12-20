const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const code=fs.readFileSync(path.join(__dirname,'../outputs/ui/releases.js'),'utf8');
const {releaseDay,releasePlanner}=vm.runInNewContext(
  code+'\n({releaseDay,releasePlanner})');
const movie={id:7,title:'Romeo & Juliet',language:'Tamil',genres:['Drama']};
const event={id:7,date:'2028-02-29',format:'Cinema'};
const clean=v=>JSON.parse(JSON.stringify(v));
function planner(overrides={},root={}) {
  const actions=[];
  const schedule={params:{market:'IN',format:'all',language:'ta',month:'2028-02'},
    regions:{IN:'India',JP:'Japan',US:'United States'},today:'2028-02-28',start:'2028-02-28',
    end:'2028-02-29',months:['2028-02','2028-03'],events:[event],...overrides};
  const instance=releasePlanner({root,data:{schedule},movies:{7:movie},languages:{ta:'Tamil',en:'English'},
    icon:()=>'',artwork:()=>'',esc:s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;'),
    send:a=>actions.push(clean(a))});
  return {...instance,actions};
}
test('calendar dates remain civil dates over leap days and New Year',()=>{
  assert.equal(releaseDay('2028-02-28',1).toISOString(),'2028-02-29T00:00:00.000Z');
  assert.equal(releaseDay('2028-12-31',1).toISOString(),'2029-01-01T00:00:00.000Z');
});
test('calendar labels, weekday alignment, disabled dates and export',()=>{
  const p=planner(),view=p.html();
  assert.match(view,/Tuesday, 29 February 2028, 1 release/);
  assert.match(view,/<i><\/i><button data-plan="day" data-day="2028-02-01" disabled/);
  assert.match(view,/data-day="2028-02-28" disabled aria-current="date"/);
  assert.match(view,/aria-label="Previous month" disabled/);
  assert.match(view,/Romeo &amp; Juliet/);
  assert.match(view,/data-plan="export" data-event="7" data-date="2028-02-29"/);
  const details=p.detail(movie);
  assert.match(details,/Release dates in India/);
  assert.match(details,/data-plan="export"/);
  p.change({dataset:{plan:'export',event:'7',date:event.date,format:'Cinema'}});
  assert.deepEqual(p.actions,[{kind:'exportDate',...event}]);
  assert.doesNotMatch(view+details,/data-rate|data-list|data-watch|data-star/);
});
test('rapid filter changes are merged and changing month keeps language and region',()=>{
  const p=planner();
  p.modify('market','JP');
  p.modify('language','ja');
  p.modify('format','digital');
  p.change({dataset:{plan:'next'}});
  assert.deepEqual(p.actions.at(-1),{kind:'upcoming',params:{market:'JP',language:'ja',format:'digital',month:'2028-03'}});
});
test('next 30 days spans two years and opens a calendar without dropping language',()=>{
  const p=planner({params:{market:'IN',language:'ta',month:'',format:'all'},
    start:'2027-12-24',end:'2028-01-22',months:['2027-12','2028-01'],events:[]});
  assert.match(p.html(),/24 Dec 2027 – 22 Jan 2028/);
  assert.doesNotMatch(p.html(),/class="rl-calendar"/);
  p.change({dataset:{plan:'month'}});
  assert.equal(p.actions[0].params.month,'2027-12');
  assert.equal(p.actions[0].params.language,'ta');
});
test('empty, partial and unavailable responses offer distinct recovery actions',()=>{
  const empty=planner({events:[]});
  assert.match(empty.html(),/No matching releases/);
  empty.change({dataset:{plan:'reset'}});
  assert.deepEqual(empty.actions[0].params,{market:'IN',month:'2028-02'});
  const partial=planner({failed:true,next:2,skipped:1});
  assert.match(partial.html(),/Retry loading dates/);
  assert.match(partial.html(),/Dates unavailable for 1 film\./);
  partial.change({dataset:{plan:'more'}});
  partial.change({dataset:{plan:'retry'}});
  assert.deepEqual(partial.actions,[{kind:'moreDates'},{kind:'retryDates'}]);
});
test('choosing a day only filters the loaded events and clearing it restores the agenda',()=>{
  const buttons=['2028-02-28','2028-02-29'].map(day=>({dataset:{day,stamp:day},
    setAttribute(k,v){this[k]=v;}}));
  const heading={focus(){},scrollIntoView(){},querySelector(){return this;}};
  const root={querySelectorAll:()=>buttons,querySelector:()=>heading};
  const p=planner({events:[{...event,date:'2028-02-28'},event]},root);
  p.change({dataset:{plan:'day',day:event.date}});
  assert.equal(buttons[0].hidden,true);
  assert.equal(buttons[1].hidden,false);
  assert.equal(buttons[1]['aria-pressed'],'true');
  assert.equal(heading.textContent,'1 release on 29 Feb');
  p.change({dataset:{plan:'all'}});
  assert.ok(buttons.every(b=>!b.hidden));
  assert.equal(root.releaseDay,undefined);
  assert.equal(p.actions.length,0);
});
