// Only the preferences and the IDs to omit leave this tab. No ballot storage.
function nightBanner({hero, movies, artwork, icon}) {
  const covers = hero.map(id=>movies[id]?.poster).filter(Boolean).slice(0,3);
  return `<section class="night-invite" aria-labelledby="group-night-heading">
    <div class="night-fan" aria-hidden="true">${covers.length
      ? covers.map(src=>`<span>${artwork(src,'poster',true)}</span>`).join('') : icon('family')}</div>
    <div><h2 id="group-night-heading">Group Movie Night</h2>
      <p>2–8 friends · One phone · Pick a film together</p></div>
    <button class="primary" data-start-night>Start movie night ${icon('right')}</button>
  </section>`;
}

function newNight(size=3) {
  return {size, step:'setup', player:0, prefs:[], films:[], omit:[], ballot:[], totals:[]};
}

// Streamlit can redraw the old page while the server is fetching this round.
function receiveNight(game, result) {
  if (game.step!=='loading' || !result || result.roundId!==game.roundId) return false;
  if (result.error || !result.films?.length) {
    game.error=result.error || 'Couldn’t load the shortlist. Try again.';
    game.step='error';
  } else {
    game.films=result.films;
    game.partial=result.partial;
    resetVotes(game);
    game.step='preview';
  }
  return true;
}

function resetVotes(game) {
  game.player=0;
  game.ballot=[];
  game.winner=null;
  game.totals=game.films.map(()=>({likes:0,dislikes:0}));
}

function lockBallot(game) {
  if (game.step!=='confirm' || game.player>=game.size || !game.films.length ||
      game.ballot.length!==game.films.length || !game.ballot.every(v=>[-1,0,1].includes(v))) return false;
  game.ballot.forEach((v,i)=>{
    if (v===1) game.totals[i].likes++;
    if (v===-1) game.totals[i].dislikes++;
  });
  game.ballot=[];
  game.player++;
  game.step=game.player===game.size ? 'results' : 'pass';
  return true;
}

function outcome(game) {
  const order=game.totals.map((v,i)=>({...v,i})).sort((a,b)=>b.likes-a.likes || a.dislikes-b.dislikes);
  const leaders=order.filter(v=>v.likes>0 && v.likes===order[0].likes && v.dislikes===order[0].dislikes);
  return {order, leaders:leaders.map(v=>v.i)};
}

function decideTie(game, random=Math.random) {
  const {leaders}=outcome(game);
  if (game.step==='results' && game.winner==null && leaders.length>1)
    game.winner=leaders[Math.floor(random()*leaders.length)];
}

function nightMessage(films, winner) {
  const text=winner==null ? 'Our Group Movie Night shortlist' : 'Our Group Movie Night winner';
  const picks=winner==null ? films : [films[winner]];
  return [text,...picks.map(m=>`${m.title} (${m.year}, ${m.language})\nhttps://www.themoviedb.org/movie/${m.id}`),
    'Pick a movie with Double Feature\nhttps://double-feature-sahil.streamlit.app/'].join('\n\n');
}

function mountNight({root,data,languages,esc,icon,artwork,send,onExit}) {
  const stage=root.querySelector('.night-stage');
  const start=root.querySelector('[data-start-night]');
  let game=root.movieNight;
  const btn=(action,label,style='secondary',attrs='')=>
    `<button type="button" class="${style}" data-night="${action}" ${attrs}>${label}</button>`;
  const small=text=>`<div class="ng-kicker">${text}</div>`;
  const title=text=>`<h1 tabindex="-1">${text}</h1>`;
  const hint=text=>`<p class="ng-hint">${text}</p>`;
  const footer=(action,label,back='')=>`<div class="ng-actions">${back ? btn(back,'Back','ng-text') : ''}
    ${btn(action,label+' '+icon('right'),'primary')}</div>`;
  const options=(name,label,values,empty,selected)=>`<label>${label}
    <select data-choice="${name}"><option value="">${empty}</option>${Object.entries(values)
      .filter(([id])=>id).map(([id,name])=>`<option value="${esc(id)}" ${String(selected)===id?'selected':''}>${esc(name)}</option>`).join('')}
    </select></label>`;
  const poster=m=>`<span class="ng-poster"><span>${esc(m.title)}</span>${artwork(m.poster,'poster',true)}</span>`;
  const meta=m=>[m.year,m.language,...m.genres.slice(0,3)].map(esc).join(' · ');
  const fit=m=>m.match==null ? '' : `<span class="ng-fit">${m.match}% fit</span>`;
  const share=(winner=null)=>{
    const label=winner==null?'Share shortlist':'Share winner';
    const url='https://wa.me/?text='+encodeURIComponent(nightMessage(game.films,winner));
    return `<a class="ng-share" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${label} on WhatsApp ${icon('external')}</a>`;
  };
  function setup() {
    return `${small('One phone · 2–8 players')}${title('Who’s watching?')}
      ${hint('Choose a group size. Everyone picks their preferences, then votes on the same shortlist.')}
      <div class="ng-size" role="group" aria-label="Number of players">${[2,3,4,5,6,7,8].map(n=>
        btn('size',n,'ng-number',`data-num="${n}" aria-label="${n} players" aria-pressed="${game.size===n}"`)).join('')}</div>
      <div class="ng-steps">${[['family','Take turns','Choose a language, genre and mood.'],
        ['love','Vote privately','Like, skip or dislike each movie.'],
        ['star','Reveal the winner','Break a tie with Surprise Me.']].map(([key,label,desc])=>
        `<div>${icon(key)}<div><strong>${label}</strong><p>${desc}</p></div></div>`).join('')}</div>
      ${hint('Votes stay in this tab. Reloading ends the game. Your personal ratings and lists stay separate.')}
      ${footer('setup','Choose preferences')}`;
  }
  function choices() {
    const p=game.prefs[game.player];
    return `${small(`Player ${game.player+1} of ${game.size}`)}${title('What do you feel like?')}
      ${hint('Pick your favorites or stay open. We’ll balance everyone’s choices.')}
      <div class="ng-fields">${options('language','Original language',languages,'Any language',p.language)}
      ${options('genre','Genre',data.nightGenres,'Any genre',p.genre)}</div>
      <div class="ng-label">Mood</div>
      <div class="ng-moods" role="group" aria-label="Mood">${[['','Any mood'],...Object.entries(data.finder.moods)]
        .map(([id,name])=>btn('mood',icon(id||'spark')+esc(name),'ng-option',
        `data-mood-id="${id}" aria-pressed="${p.mood===id}"`)).join('')}</div>
      ${footer('next',game.player+1===game.size?'Build shortlist':`Next · Player ${game.player+2}`,'prev')}`;
  }
  function row(index,votes,showWatch=true) {
    const m=game.films[index];
    return `<div class="ng-row">${poster(m)}<div><strong>${esc(m.title)}</strong><p>${meta(m)}</p>
      ${votes?`<p class="ng-tally">${votes.likes} like${votes.likes===1?'':'s'} · ${votes.dislikes} dislike${votes.dislikes===1?'':'s'} · ${game.size-votes.likes-votes.dislikes} skipped</p>`:''}</div>${fit(m)}
      ${showWatch ? watchPanel(m,m.watch,esc,icon,{compact:true}) : ''}</div>`;
  }
  function preview() {
    return `${small(`${game.size} players · ${game.films.length} films`)}${title('Your shortlist')}
      ${hint(game.films[0].match==null ? 'Everyone’s open, so we picked a mix from the catalog.' :
        'Fit averages how many choices each player matched. Open choices don’t count. Only votes decide the winner.')}
      ${game.partial?`<div role="status">${hint('Some films couldn’t load. Play with these or retry before voting.')}
        ${btn('retry','Retry missing films','ng-text')}</div>`:''}
      <div class="ng-rows">${game.films.map((_,i)=>row(i)).join('')}</div>
      ${footer('begin','Start voting','edit')}
      <div class="ng-links">${btn('remix',icon('shuffle')+' New lineup','ng-text')}${share()}</div>`;
  }
  function ballot() {
    const i=game.ballot.length, m=game.films[i];
    return `<div class="ng-meta">${small(`Player ${game.player+1} of ${game.size}`)}
      <span>Film ${i+1} of ${game.films.length}</span></div>
      <div class="ng-track">${game.films.map((_,n)=>`<i class="${n<=i?'filled':''}"></i>`).join('')}</div>
      <div class="ng-swipe" data-swipe>${poster(m)}
        <div>${title(esc(m.title))}<p>${meta(m)}</p>
        <p class="ng-summary">${esc(m.overview || 'No synopsis available.')}</p></div></div>
      <div class="ng-votes">${btn('no',icon('close')+' Dislike','ng-no')}
        ${btn('skip','Skip','ng-skip')}${btn('yes',icon('love')+' Like','ng-yes')}</div>
      <div class="ng-help">${hint('Swipe left to dislike or right to like.')}
        ${i?btn('undo','Undo','ng-text'):''}</div>`;
  }
  function results() {
    const {leaders,order}=outcome(game);
    const winner=game.winner ?? (leaders.length===1?leaders[0]:null);
    const m=winner==null ? null : game.films[winner];
    const tied=!m && leaders.length>1;
    return `${small(game.winner!=null?'Tie broken · Surprise Me':m?'Tonight’s winner':'Votes are in')}
      ${m?`<div class="ng-winner">${poster(m)}<div>${title(esc(m.title))}<p>${meta(m)}</p>
         <strong>${game.totals[winner].likes} of ${game.size} liked this ${fit(m)}</strong>
         <a class="ng-text" href="https://www.themoviedb.org/movie/${m.id}" target="_blank" rel="noopener noreferrer">Movie details ${icon('external')}</a>
         </div></div>${watchPanel(m,m.watch,esc,icon)}<div class="ng-links">${share(winner)}${share()}</div>` :
        tied ? `${title('It’s a tie!')}${hint(`Surprise Me picks randomly from the ${leaders.length} tied films.`)}
          ${btn('tie',icon('shuffle')+' Surprise Me','primary ng-tie')}` :
        `${title('No likes this round')}${hint('No winner yet. Try a fresh lineup or change the preferences.')}`}
      <h2>Group votes</h2>${hint('Most likes wins. Fewer dislikes break a tie.')}
      <div class="ng-rows">${order.map(v=>`<div class="${winner===v.i || (tied && leaders.includes(v.i))?'ng-lead':''}">${row(v.i,v,winner!==v.i)}</div>`).join('')}</div>
      <div class="ng-actions">${btn('end','Finish','ng-text')}${btn('remix',icon('shuffle')+' New lineup','primary')}</div>
      <div class="ng-links">${btn('edit','Change preferences','ng-text')}${!m?share():''}</div>`;
  }
  function screen() {
    if (game.exiting) return `${title('End movie night?')}${hint('This will clear this group’s choices and votes.')}
      <div class="ng-actions">${btn('cancel','Keep playing')}${btn('end','End game','primary')}</div>`;
    switch(game.step) {
      case 'setup': return setup();
      case 'choices': return choices();
      case 'loading': return `${title('Building your shortlist…')}${hint('Balancing everyone’s choices.') }`;
      case 'error': return `${title('Let’s try again')}<p role="alert">${esc(game.error)}</p>
        ${footer('retry','Try again','edit')}${btn('restart','Restart round','ng-text')}`;
      case 'preview': return preview();
      case 'vote': return ballot();
      case 'confirm': return `${small(`Player ${game.player+1} of ${game.size}`)}${title('Lock in your votes?')}
        ${hint('Once locked, your votes can’t be changed. The next player won’t see them.')}
        ${footer('lock',game.player+1===game.size?'Lock & reveal':'Lock votes','undo')}`;
      case 'pass': return `${small('Votes locked')}${title(`Pass to Player ${game.player+1}`)}
        ${hint('Keep your screen to yourself while voting.')}
        ${footer('begin',`I’m Player ${game.player+1}`)}`;
      case 'results': return results();
    }
  }
  function draw() {
    clearTimeout(root.nightTimeout);
    if (game.step==='loading') {
      root.nightTimeout=setTimeout(()=>{
        if (!stage.isConnected || root.movieNight!==game || game.step!=='loading') return;
        game.step='error';
        game.error='The movie service took too long. Try again.';
        root.removeAttribute('aria-busy');
        draw();
      },Math.max(0,game.deadline-Date.now()));
    }
    root.classList.add('in-night');
    stage.hidden=false;
    stage.innerHTML=`<div class="ng-header"><strong>${icon('family')} Group Movie Night</strong>
      ${game.exiting || game.step==='loading'?'':btn('exit',icon('close')+' Exit','ng-text')}</div>
      <div class="ng-panel ng-${game.step}">${screen()}</div>`;
    stage.scrollIntoView({block:'start',behavior:'instant'});
    stage.querySelector('h1')?.focus({preventScroll:true});
  }
  function exit() {
    delete root.movieNight;
    game=null;
    root.classList.remove('in-night');
    stage.hidden=true;
    stage.innerHTML='';
    start?.scrollIntoView({block:'center',behavior:'instant'});
    start?.focus({preventScroll:true});
    onExit();
  }
  function build() {
    game.step='loading';
    game.roundId=Date.now();
    game.deadline=game.roundId+22000;
    draw();
    send({kind:'night',roundId:game.roundId,players:game.prefs.map(p=>({...p})),omit:game.omit.slice()});
  }
  function vote(value) {
    if (game?.step!=='vote' || game.exiting || game.ballot.length>=game.films.length) return;
    game.ballot.push(value);
    if (game.ballot.length===game.films.length) game.step='confirm';
    draw();
  }
  function select(b,key) {
    for(const button of stage.querySelectorAll('[data-night="'+key+'"]'))
      button.setAttribute('aria-pressed',String(button===b));
  }
  stage.onchange=e=>{
    // The main catalog also listens for select changes. Keep these turns local.
    e.stopPropagation();
    const key=e.target.dataset.choice;
    if (game?.step==='choices' && (key==='language' || key==='genre'))
      game.prefs[game.player][key]=key==='genre'?Number(e.target.value):e.target.value;
  };
  stage.onclick=e=>{
    e.stopPropagation();
    const b=e.target.closest('button[data-night]');
    if (!b || !game || game.step==='loading') return;
    switch(b.dataset.night) {
      case 'exit':
        if (game.step==='setup' || game.step==='results') return exit();
        game.exiting=true; break;
      case 'cancel': game.exiting=false; break;
      case 'end': return exit();
      case 'size': game.size=Number(b.dataset.num); return select(b,'size');
      case 'setup':
        game.prefs=Array.from({length:game.size},(_,i)=>game.prefs[i]||{language:'',genre:0,mood:''});
        game.player=0; game.step='choices'; break;
      case 'prev':
        if (game.player===0) game.step='setup';
        else game.player--;
        break;
      case 'mood':
        game.prefs[game.player].mood=b.dataset.moodId;
        return select(b,'mood');
      case 'next':
        if (game.player+1===game.size) return build();
        game.player++; break;
      case 'retry': return build();
      case 'restart': game.omit=[]; return build();
      case 'remix':
        game.omit=[...new Set([...game.omit,...game.films.map(m=>m.id)])].slice(-40);
        return build();
      case 'edit': game.player=0; game.step='choices'; game.omit=[]; break;
      case 'begin': game.step='vote'; break;
      case 'no': return vote(-1);
      case 'skip': return vote(0);
      case 'yes': return vote(1);
      case 'undo': game.ballot.pop(); game.step='vote'; break;
      case 'lock': lockBallot(game); break;
      case 'tie': decideTie(game); break;
      default: return;
    }
    draw();
  };
  let pointer;
  stage.onpointerdown=e=>{
    const area=e.target.closest('[data-swipe]');
    if (!area || !e.isPrimary || e.button!==0) return;
    area.setPointerCapture(e.pointerId);
    pointer={id:e.pointerId,x:e.clientX,y:e.clientY,area};
  };
  stage.onpointermove=e=>{
    if (pointer?.id!==e.pointerId) return;
    const dx=Math.max(-90,Math.min(90,e.clientX-pointer.x));
    pointer.area.style.transform=`translateX(${dx/3}px) rotate(${dx/24}deg)`;
  };
  stage.onpointercancel=stage.onpointerup=e=>{
    if (pointer?.id!==e.pointerId) return;
    const {x,y,area}=pointer;
    pointer=null;
    area.style.transform='';
    const dx=e.clientX-x;
    if (e.type==='pointerup' && area.isConnected && Math.abs(dx)>54 && Math.abs(dx)>1.5*Math.abs(e.clientY-y))
      vote(dx>0?1:-1);
  };
  if (game) {
    receiveNight(game,data.nightResult);
    draw();
  }
  return ()=>{
    root.movieNight=game=newNight();
    draw();
  };
}
