const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const code = fs.readFileSync(path.join(__dirname,'../outputs/ui/streaming.js'),'utf8');
const {platformStore, platformBadges, streamingView} = vm.runInNewContext(
  code+'\n({platformStore,platformBadges,streamingView})'
);
const services=[{id:8,name:'Netflix',logo:'/net.png'},{id:119,name:'Prime Video',logo:'/video.png'}];
const esc=s=>String(s).replaceAll('<','&lt;').replaceAll('& ','&amp; ');
const plain=v=>JSON.parse(JSON.stringify(v));
function memory() {
  const map=new Map([['double-feature:ratings:v1','[1]'],['double-feature:lists:v1','[2]']]);
  const storage=()=>({
    getItem:k=>map.get(k)??null,
    setItem:(k,v)=>map.set(k,v),
    removeItem:k=>map.delete(k)
  });
  return {map,storage};
}

test('confirmed providers survive reopening without affecting ratings or lists',()=>{
  const {map,storage}=memory();
  const store=platformStore(storage);
  store.save([8,119]);
  assert.deepEqual(plain(platformStore(storage).read().ids),[8,119]);
  assert.equal(map.get('double-feature:platforms:v1'),'[8,119]');
  store.save([]);
  assert.equal(map.size,2);
  assert.equal(map.get('double-feature:ratings:v1'),'[1]');
  assert.equal(map.get('double-feature:lists:v1'),'[2]');
});

test('blocked storage supports tab-only selections and forget',()=>{
  const store=platformStore(()=>{throw Error('unavailable');});
  assert.match(store.read().warning,/tab/);
  store.save([8]);
  assert.deepEqual(plain(store.read().ids),[8]);
  assert.match(store.read().warning,/tab/);
  store.save([]);
  assert.deepEqual(plain(store.read().ids),[]);
});

test('malformed or oversized browser values never become provider selections',()=>{
  const {map,storage}=memory();
  const key='double-feature:platforms:v1';
  for(const raw of ['bad','[0]','["8"]','[8,true]','[1.5]','{"id":8}','['+' '.repeat(600)+']']) {
    map.set(key,raw);
    const store=platformStore(storage);
    assert.deepEqual(plain(store.read().ids),[]);
    assert.ok(store.read().warning);
    assert.equal(map.get(key),raw);
  }
  map.set(key,'[8,8,119]');
  assert.deepEqual(plain(platformStore(storage).read().ids),[8,119]);
});

test('only matching services get a badge, with safe labels and image paths',()=>{
  const ott={services:[...services,{id:234,name:'<service>',logo:'https://untrusted.example/file'}],
             matches:{1:[8,234],2:[119]}};
  const html=platformBadges(ott,1,esc);
  assert.match(html,/Netflix/);
  assert.match(html,/&lt;service>/);
  assert.doesNotMatch(html,/Prime Video|<service>|untrusted/);
  assert.equal(platformBadges(ott,3,esc),'');
  assert.equal(platformBadges(null,1,esc),'');
});

function view(ids=[],source='discover') {
  const sent=[];
  const {storage}=memory();
  const store=platformStore(storage);
  store.save(ids);
  const root={querySelector:()=>({querySelector:()=>null})};
  const params={ids,source,sort:source==='watchlist'?'Recently saved':'For you',language:'',genre:0,year:0};
  const data={ott:{params,services,genres:{28:'Action'},missing:0,sorts:['For you'],listSorts:['Recently saved']},
    items:[],years:['','2023'],languages:{'':'All languages',ta:'Tamil'},errors:[],watchCount:0};
  const ui=streamingView({root,store,data,esc,icon:()=>'',movieCard:()=>'',send:action=>sent.push(plain(action))});
  return {click:(ott,provider)=>ui.change({dataset:{ott,provider}}),ui,store,sent,data};
}

test('edits are local until Apply and unsaved changes can be cancelled',()=>{
  const v=view([8]);
  v.click('edit');
  v.click('toggle','119');
  assert.deepEqual(plain(v.store.read().ids),[8]);
  v.click('cancel');
  assert.equal(v.sent.length,0);
  v.click('edit');
  v.click('clear');
  v.click('apply');
  assert.equal(v.sent.length,0);
  v.click('toggle','119');
  v.click('apply');
  assert.deepEqual(v.sent[0].params.ids,[119]);
  assert.deepEqual(plain(v.store.read().ids),[119]);
});

test('quick consecutive filter changes keep previous input and Reset preserves services',()=>{
  const v=view([8,119]);
  v.ui.modify('language','ta');
  v.ui.modify('genre','28');
  v.ui.modify('year','2023');
  assert.deepEqual(v.sent.at(-1).params,{source:'discover',sort:'For you',language:'ta',year:2023,genre:28,ids:[8,119]});
  v.click('reset');
  assert.deepEqual(v.sent.at(-1).params,{source:'discover',ids:[8,119]});
});

test('switching to watchlist chooses a valid order and forget clears only platforms',()=>{
  const v=view([8]);
  v.click('watchlist');
  assert.equal(v.sent[0].params.source,'watchlist');
  assert.equal(v.sent[0].params.sort,'Recently saved');
  v.click('edit');
  v.click('forget');
  assert.deepEqual(v.sent.at(-1).params.ids,[]);
  assert.deepEqual(plain(v.store.read().ids),[]);
});

test('empty and incomplete results are distinguished and retry is available',()=>{
  const v=view([8]);
  assert.match(v.ui.html(''),/No matching films/);
  v.data.ott.missing=3;
  const failed=streamingView({root:{},store:v.store,data:v.data,esc,icon:()=>'',send:()=>{}});
  assert.match(failed.html(''),/3 listings couldn’t be checked/);
  assert.match(failed.html(''),/Retry listings/);
  assert.match(view([8],'watchlist').ui.html(''),/Your watchlist is empty/);
  assert.match(view().ui.html(''),/data-ott="apply"[^>]*disabled/);
});
