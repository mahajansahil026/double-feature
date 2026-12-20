const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const code = fs.readFileSync(path.join(__dirname,'../outputs/ui/match.js'),'utf8');
const location = {hostname:'embed.example', origin:'https://embed.example'};
const {matchCode, matchFromFavorites, matchLink, movieMatch} = vm.runInNewContext(
  code + '\n({matchCode,matchFromFavorites,matchLink,movieMatch})',{window:{location}}
);
const genres={28:'Action',35:'Comedy',18:'Drama',14:'Fantasy',53:'Thriller',27:'Horror'};
const languages={'':'All languages',ta:'Tamil',ja:'Japanese',en:'English',hi:'Hindi'};
const favorites=[
  {id:92301,title:'Secret movie',stars:4,genres:[28,28,35],lang:'ta'},
  {id:92902,title:'Secret 2',stars:5,genres:[35],lang:'ja'},
  {id:2,title:'Unrelated',stars:3,genres:[18],lang:'en'}
];
const first={genres:[28,35],languages:['ta']};
const second={genres:[28],languages:['ta','ja']};

function render(people=[],pairData={}) {
  let outgoing, markup;
  const root={scrollIntoView(){},querySelector(){return {
    set outerHTML(value){markup=value;},focus(){}
  };}};
  const data={pair:{genres,code:people.length?matchCode(people):'',people,...pairData},items:[]};
  const view=movieMatch({root,data,rows:favorites,languages,movies:{},movieCard:()=>'',icon:()=>'',
    esc:s=>String(s),send:action=>{outgoing=action;}});
  markup=view.html();
  return {root,html:()=>markup, sent:()=>outgoing,
    click:(pair,kind,choice)=>view.change({dataset:{pair,kind,choice}})};
}

test('favorite suggestions ignore lower ratings, duplicate tags and unknown metadata',()=>{
  const rows=[...favorites,{stars:5,genres:['18',7000],lang:'zz'}, {stars:5,genres:{},lang:'constructor'}];
  const picks=matchFromFavorites(rows,genres,languages);
  assert.deepEqual(Array.from(picks.genres),[35,28]);
  assert.deepEqual(Array.from(picks.languages),['ta','ja']);
  assert.equal(matchCode([picks]),'1g35-28lta-ja');
});

test('invite and result links use the public host and contain only selected fields',()=>{
  const person={...first,name:'Private name',rating:5,watched:[56789]};
  assert.equal(matchLink(matchCode([person]),location),'https://double-feature-sahil.streamlit.app/?match=1g28-35lta');
  assert.equal(matchCode([person,second]),'1g28-35lta_g28lta-ja');
  assert.equal(matchCode([{genres:[28],languages:[]}]),'1g28');
});

test('creating a link is explicit, editable and does not send anything automatically',()=>{
  const v=render();
  assert.match(v.html(),/data-pair="create" disabled/);
  assert.doesNotMatch(v.html(),/wa\.me|Secret movie|aria-pressed="true"/);
  v.click('favorites');
  v.click('toggle','languages','ja');
  v.click('create');
  assert.match(v.html(),/wa\.me/);
  assert.match(v.html(),/match=1g35-28lta"/);
  assert.doesNotMatch(v.html(),/92301|92902|Secret|Japanese|Unrelated/);
  v.click('edit');
  v.click('clear');
  assert.match(v.html(),/data-pair="create" disabled/);
  assert.equal(v.sent(),undefined);
});

test('the chooser enforces five genres and three languages and supports deselection',()=>{
  const v=render();
  for (const id of Object.keys(genres)) v.click('toggle','genres',id);
  for (const lang of ['ta','en','ja','hi']) v.click('toggle','languages',lang);
  assert.equal(v.root.pairUI.draft.genres.length,5);
  assert.equal(v.root.pairUI.draft.languages.length,3);
  v.click('toggle','languages','ja');
  assert.equal(v.root.pairUI.draft.languages.length,2);
});

test('second player starts with no selections and leaves the first player unchanged',()=>{
  const v=render();
  v.click('toggle','genres','28');
  v.click('create');
  v.click('local');
  assert.doesNotMatch(v.html(),/Use my favorites|aria-pressed="true"/);
  v.click('toggle','genres','35');
  v.click('toggle','languages','ja');
  v.click('compare');
  assert.deepEqual({...v.sent()},{kind:'match',code:'1g28_g35lja'});
});

test('a guest compares only selected choices, including when they skip languages',()=>{
  const v=render([first]);
  assert.match(v.html(),/Your friend picked/);
  v.click('toggle','genres','18');
  v.click('compare');
  assert.deepEqual({...v.sent()},{kind:'match',code:'1g28-35lta_g18'});
});

test('shared results include the overlap score and still work when movie feeds fail',()=>{
  const view=render([first,second],{score:67,scores:{genres:67,languages:67},
    shared:{genres:[28],languages:['ta']},partial:true});
  const html=view.html();
  assert.match(html,/67%/);
  assert.match(html,/Try again/);
  assert.doesNotMatch(html,/Surprise us|Secret|92902/);
  const share=new URL(html.match(/href="(https:\/\/wa\.me[^"]+)"/)[1]);
  assert.match(share.searchParams.get('text'),/67%[\s\S]+https:\/\/double-feature-sahil\.streamlit\.app\/\?match=1g28-35lta_g28lta-ja$/);
  view.click('retry');
  assert.equal(view.sent().code,matchCode([first,second]));
});
