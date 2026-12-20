const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');
const source = readFileSync(join(__dirname, '../outputs/ui/night.js'), 'utf8');
const {newNight, mountNight, receiveNight, resetVotes, lockBallot, outcome, decideTie, nightMessage} = runInNewContext(
  source + '\n({newNight, mountNight, receiveNight, resetVotes, lockBallot, outcome, decideTie, nightMessage})',
  {clearTimeout,setTimeout});

function group(size=2) {
  const game=newNight(size);
  game.films=[1,2,3,4,5].map(id=>({id,title:'Film & #'+id,language:'Tamil',year:2023}));
  resetVotes(game);
  return game;
}
function lock(game,votes) {
  game.step='confirm';
  game.ballot=votes;
  assert.equal(lockBallot(game),true);
}
test('preference menus stay local and only the final selection requests a shortlist',()=>{
  const stage={scrollIntoView(){},querySelector(){return null;}};
  const root={querySelector:()=>stage,classList:{add(){}}};
  const calls=[];
  const start=mountNight({root,data:{nightGenres:{28:'Action'},finder:{moods:{}}},
    languages:{ta:'Tamil'},icon:()=>'',esc:String,send:v=>calls.push(v)});
  const tap=night=>stage.onclick({stopPropagation(){},target:{closest:()=>({dataset:{night}})}});
  start();
  tap('setup');
  for (let i=0;i<3;i++) {
    for(const [choice,value] of [['language','ta'],['genre','28']]) {
      let isolated=false;
      stage.onchange({target:{dataset:{choice},value},stopPropagation(){isolated=true;}});
      assert.ok(isolated);
    }
    assert.equal(calls.length,0);
    tap('next');
  }
  clearTimeout(root.nightTimeout);
  assert.equal(calls.length,1);
  assert.equal(calls[0].kind,'night');
  assert.ok(calls[0].players.every(p=>p.language==='ta' && p.genre===28));
});
test('intermediate renders and stale replies do not interrupt a pending shortlist',()=>{
  const game=group();
  Object.assign(game,{step:'loading',roundId:2});
  assert.equal(receiveNight(game,null),false);
  assert.equal(receiveNight(game,{roundId:1,error:'late reply'}),false);
  assert.equal(game.step,'loading');
  assert.equal(receiveNight(game,{roundId:2,films:game.films}),true);
  assert.equal(game.step,'preview');
  assert.equal(receiveNight(game,{roundId:2,error:'duplicate reply'}),false);
  Object.assign(game,{step:'loading',roundId:3});
  assert.equal(receiveNight(game,{roundId:3,error:'try again'}),true);
  assert.equal(game.step,'error');
});
test('a locked vote is discarded and cannot be counted twice',()=>{
  const game=group();
  lock(game,[1,0,-1,1,0]);
  assert.equal(game.step,'pass');
  assert.equal(game.ballot.length,0);
  assert.equal(lockBallot(game),false);
  assert.equal(game.player,1);
  assert.equal(game.totals[0].likes,1);
  assert.equal(game.totals[2].dislikes,1);
});
test('malformed and unfinished ballots have no effect',()=>{
  const game=group();
  game.step='confirm';
  for(const ballot of [[],[1,1],[1,1,0,0,2],[true,1,0,-1,0]]) {
    game.ballot=ballot;
    assert.equal(lockBallot(game),false);
  }
  assert.equal(game.player,0);
  assert.equal(game.totals[0].likes,0);
});
test('likes lead and fewer dislikes settle an equal number of likes',()=>{
  const game=group(3);
  lock(game,[1,1,1,0,0]);
  lock(game,[-1,0,1,1,0]);
  lock(game,[1,0,0,0,-1]);
  assert.equal(game.step,'results');
  assert.deepEqual([...outcome(game).leaders],[2]);
  assert.equal(outcome(game).order[1].i,0);
});
test('Surprise Me draws only from tied leaders and cannot reroll',()=>{
  for (const [random,expected] of [[0,1],[0.999,3]]) {
    const game=group();
    lock(game,[0,1,0,0,0]);
    lock(game,[0,0,-1,1,0]);
    decideTie(game,()=>random);
    assert.equal(game.winner,expected);
    decideTie(game,()=>1-random);
    assert.equal(game.winner,expected);
  }
});
test('no likes means no winner even with eight players',()=>{
  const game=group(8);
  for(let i=0;i<8;i++) lock(game,[0,-1,0,0,0]);
  decideTie(game);
  assert.equal(outcome(game).leaders.length,0);
  assert.equal(game.winner,null);
  assert.equal(game.totals[1].dislikes,8);
  resetVotes(game);
  assert.ok(game.totals.every(v=>v.likes+v.dislikes===0));
  assert.equal(game.player,0);
});
test('WhatsApp draft supports winner index zero and excludes ballots and preferences',()=>{
  const game=group();
  game.films[0].title='ஜெயிலர் & friends #1';
  game.films[0].privateVote='secret';
  const one=nightMessage(game.films,0);
  const all=nightMessage(game.films,null);
  assert.equal((all.match(/themoviedb.org/g)||[]).length,5);
  assert.equal((one.match(/themoviedb.org/g)||[]).length,1);
  assert.ok(one.includes(game.films[0].title));
  assert.ok(!all.includes('secret'));
  assert.match(one,/double-feature-sahil\.streamlit\.app/);
});
