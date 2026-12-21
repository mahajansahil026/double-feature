const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');
const js = name=>readFileSync(join(__dirname, '../outputs/ui/'+name+'.js'),'utf8');
const library=runInNewContext(js('ratings')+'\nratingLibrary');
const story=runInNewContext(js('wrapped')+'\nwrappedStory');
test('old ratings stay undated, new and edited ratings use actual save time',()=>{
  const legacy={id:1,title:'Old',lang:'ta',date:'2022-11-04',stars:4};
  let value=JSON.stringify([legacy]);
  const db={getItem:()=>value,setItem:(_,v)=>{value=v}};
  const user=library(()=>db);
  assert.equal(user.read().rows[0].ratedAt,undefined);
  user.change({...legacy,id:2,votes:216},5,1000);
  const reopened=library(()=>db);
  assert.equal(reopened.read().rows[0].ratedAt,undefined);
  assert.equal(reopened.read().rows[1].ratedAt,1000);
  assert.equal(reopened.read().rows[1].votes,216);
  reopened.change(legacy,5,2000);
  assert.equal(reopened.read().rows.at(-1).ratedAt,2000);
  assert.equal(reopened.read().rows.at(-1).date,'2022-11-04');
  assert.equal(reopened.differs(reopened.read(),'2:5,1:5'),false);
});
function sample(total=2){
  const s={total,from:'taste',rated:2,watched:1,five:1,average:'4.5',favorites:2,languageCount:1,
    languages:[['Tamil',2]],genres:[['Action',2]],top:[1],gems:[1],covers:[1],picks:[],
    badge:'Global Explorer',why:'sample'};
  const page={querySelector:()=>null},root={querySelector:()=>page,scrollIntoView(){}};
  const requests=[];
  const obj=story({root,data:{wrapped:s},movies:{1:{title:'<script>',stars:5}},logo:'',
    icon:()=>'',send:req=>requests.push(req),artwork:()=>'',languageName:(_,s)=>s,
    esc:s=>String(s).replaceAll('<','&lt;')});
  obj.bind();
  return {obj,root,page,requests,go:(wr,index)=>obj.change({dataset:{wr,index}})};
}
test('all nine pages render, escape titles and keep the card free of movie names',()=>{
  const {obj,go,requests}=sample();
  for(let i=0;i<9;i++){
    go('page',i);
    assert.ok(obj.html().includes('0'+(i+1)+' / 09'));
    assert.ok(!obj.html().includes('<script>'));
  }
  assert.doesNotMatch(obj.html(),/lt;script/);
  go('card');
  assert.equal(JSON.stringify(requests),'[{"kind":"wrappedCard"}]');
  go('restart');
  assert.match(obj.html(),/01 \/ 09/);
});
test('keyboard, swipes, bounds and close destination',()=>{
  const {root,obj,page,go,requests}=sample();
  go('prev');go('page',12);
  assert.match(obj.html(),/01 \/ 09/);
  obj.key({key:'ArrowRight',preventDefault(){}});
  assert.equal(root.wrapIndex,1);
  function swipe(x,y){
    page.ontouchstart({touches:[{clientX:100,clientY:100}]});
    page.ontouchend({changedTouches:[{clientX:x,clientY:y}]});
  }
  swipe(0,260);assert.equal(root.wrapIndex,1);
  swipe(0,100);assert.equal(root.wrapIndex,2);
  swipe(200,110);assert.equal(root.wrapIndex,1);
  obj.key({key:'Escape'});
  assert.equal(requests[0].view,'taste');
});
test('new viewers see guidance and no invented totals or download',()=>{
  const {obj,go}=sample(0);
  go('next');
  assert.match(obj.html(),/Your story starts here/);
  assert.doesNotMatch(obj.html(),/Preview|Replay|09 ·/);
});
