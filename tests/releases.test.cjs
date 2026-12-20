const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const code=fs.readFileSync(path.join(__dirname,'../outputs/ui/releases.js'),'utf8');
const {resolveObjectURL}=require('node:buffer');
const {releaseDay,releaseFile,releasePlanner,clearReleaseFiles}=vm.runInNewContext(
  code+'\n({releaseDay,releaseFile,releasePlanner,clearReleaseFiles})',{TextEncoder,URL,Blob});
const movie={id:7,title:'Romeo & Juliet',language:'Tamil',genres:['Drama']};
const event={id:7,date:'2028-02-29',format:'Cinema'};
const now=new Date('2028-02-20T12:45:30.123Z');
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
test('single all-day event uses exclusive end, UTC stamp and different digital UID',()=>{
  const file=releaseFile(movie,event,'IN','India',now);
  assert.ok(file.startsWith('BEGIN:VCALENDAR\r\nVERSION:2.0\r\n'));
  assert.ok(file.endsWith('END:VEVENT\r\nEND:VCALENDAR\r\n'));
  assert.ok(file.includes('DTSTAMP:20280220T124530Z\r\n'));
  assert.ok(file.includes('DTSTART;VALUE=DATE:20280229\r\nDTEND;VALUE=DATE:20280301\r\n'));
  assert.ok(file.includes('SUMMARY:Romeo & Juliet · Cinema (India)'));
  const uid=f=>f.match(/^UID:(.*)$/m)[1];
  assert.notEqual(uid(file),uid(releaseFile(movie,{...event,format:'Digital'},'IN','India',now)));
  assert.notEqual(uid(file),uid(releaseFile(movie,event,'JP','Japan',now)));
  assert.equal(uid(file),uid(releaseFile(movie,event,'IN','India')));
});
test('multilingual titles are escaped and folded without splitting characters or injecting events',()=>{
  const title='🎥 தமிழ் 映画 '.repeat(11)+'A,B;\\C\r\nBEGIN:VEVENT';
  const file=releaseFile({...movie,title},event,'IN','India',now);
  assert.equal(file.match(/^BEGIN:VEVENT/gm).length,1);
  for (const line of file.split('\r\n')) {
    assert.ok(Buffer.byteLength(line,'utf8')<=75);
    assert.equal(Buffer.from(line).toString(),line);
  }
  assert.ok(file.replaceAll('\r\n ','').includes('A\\,B\\;\\\\C\\nBEGIN:VEVENT'));
});
test('calendar labels, weekday alignment, disabled dates and local export',async()=>{
  const root={},p=planner({},root),view=p.html();
  assert.match(view,/Tuesday, 29 February 2028, 1 release/);
  assert.match(view,/<i><\/i><button data-plan="day" data-day="2028-02-01" disabled/);
  assert.match(view,/data-day="2028-02-28" disabled aria-current="date"/);
  assert.match(view,/aria-label="Previous month" disabled/);
  assert.match(view,/Romeo &amp; Juliet/);
  assert.match(view,/download="double-feature-7-IN-2028-02-29-cinema.ics"/);
  const uri=view.match(/href="(blob:[^"]+)"/)[1];
  const blob=resolveObjectURL(uri);
  assert.equal(blob.type,'text/calendar;charset=utf-8');
  assert.equal((await blob.text()).replace(/^DTSTAMP:.*$/m,''),
    releaseFile(movie,event,'IN','India').replace(/^DTSTAMP:.*$/m,''));
  const details=p.detail(movie);
  assert.match(details,/Release dates in India/);
  assert.ok(details.includes(uri));
  clearReleaseFiles(root);
  assert.equal(resolveObjectURL(uri),undefined);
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
