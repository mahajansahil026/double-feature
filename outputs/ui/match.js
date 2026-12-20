// Movie Taste Match. Only allowlisted choices make it into an invite.
function matchCode(people) {
  return '1'+people.map(p=>'g'+p.genres.join('-')+(p.languages.length?'l'+p.languages.join('-'):'')).join('_');
}

function matchFromFavorites(rows, genres, languages) {
  const counts={genres:new Map(),languages:new Map()};
  const bump=(m,id)=>m.set(id,(m.get(id)||0)+1);
  for (const row of rows) {
    if (row.stars!==4 && row.stars!==5) continue;
    for (const id of new Set(Array.isArray(row.genres)?row.genres:[]))
      if (Number.isInteger(id) && Object.hasOwn(genres,id)) bump(counts.genres,id);
    if (typeof row.lang==='string' && row.lang && Object.hasOwn(languages,row.lang)) bump(counts.languages,row.lang);
  }
  const top=(m,n)=>[...m.keys()].sort((a,b)=>m.get(b)-m.get(a)).slice(0,n);
  return {genres:top(counts.genres,5),languages:top(counts.languages,3)};
}

function matchLink(code, location) {
  const base=['localhost','127.0.0.1'].includes(location.hostname)
    ? location.origin+'/' : 'https://double-feature-sahil.streamlit.app/';
  return base+'?match='+encodeURIComponent(code);
}

function matchMark() {
  return `<svg viewBox="0 0 98 72" class="mt-mark" aria-hidden="true">
    <circle cx="35" cy="36" r="29" fill="#af90ff" fill-opacity=".24" stroke="#c9b5ff" stroke-width="2"/>
    <circle cx="63" cy="36" r="29" fill="#87ebcd" fill-opacity=".22" stroke="#87ebcd" stroke-width="2"/>
    <path d="M49 46 38 35C32 27 44 21 49 29 54 21 66 27 60 35Z" fill="#fff4d4"/></svg>`;
}

function matchBanner(icon) {
  return `<section class="mt-invite">${matchMark()}<div><h2>Movie Taste Match</h2>
    <p>2 friends · Compare tastes across phones</p></div>
    <button class="primary" data-view="match">Invite a friend ${icon('right')}</button></section>`;
}

function movieMatch({root, data, rows, languages, movies, movieCard, icon, esc, send}) {
  const info=data.pair, people=info.people;
  const options={genres:info.genres,languages};
  const initial=()=>({genres:[],languages:[]});
  const key=info.invalid?'invalid':info.code;
  if (root.pairUI?.key!==key) {
    root.pairUI={key, step:info.invalid?'invalid':people.length===2?'result':'choose',
      first:people[0],draft:initial()};
  }
  const ui=root.pairUI;
  const favorites=matchFromFavorites(rows,info.genres,languages);
  const fillable=!!favorites.genres.length;
  const labels=(p,k)=>p[k].map(id=>options[k][id]);
  const recap=p=>[...labels(p,'genres'),...labels(p,'languages')].map(esc).join(' · ');
  const reveal=p=>`<span>${esc(labels(p,'genres').join(', '))}</span><small>${esc(labels(p,'languages').join(', ')||'Any language')}</small>`;
  const title=(small,big,hint)=>`<div class="mt-head"><div><div class="mt-label">${icon('love')}${small}</div>
    <h1 tabindex="-1">${big}</h1><p>${hint}</p></div>${matchMark()}</div>`;
  const button=(action,text,style='secondary',extra='')=>
    `<button class="${style}" data-pair="${action}" ${extra}>${text}</button>`;
  const reset=()=>button('reset','Start a new match','mt-text');
  function choices(kind,heading,limit) {
    const selected=ui.draft[kind], isGenre=kind==='genres';
    const head=isGenre?[28,35,53,18,10749,878,16,12,27]:
      ['ta','hi','en','ja','te','ml','kn','ko'];
    const keys=Object.keys(options[kind]).filter(Boolean).map(v=>isGenre?Number(v):v);
    const values=[...head.filter(id=>keys.includes(id)),...keys.filter(id=>!head.includes(id))
      .sort((a,b)=>options[kind][a].localeCompare(options[kind][b],'en'))];
    return `<section class="mt-options" aria-label="${heading}">
      <div><h2>${heading}</h2><span>${selected.length} / ${limit}</span></div>
      <p>${isGenre?'Pick 1 to 5.':'Optional. Leave blank for any language.'}</p>
      <div class="mt-chips">${values.map(id=>{
        const picked=selected.includes(id);
        return `<button data-pair="toggle" data-kind="${kind}" data-choice="${id}" aria-pressed="${picked}"
          ${!picked && selected.length>=limit?'disabled':''}>${picked?icon('check'):''}${esc(options[kind][id])}</button>`;
      }).join('')}</div></section>`;
  }
  function composer() {
    const joining=!!ui.first;
    return title(joining?'Movie Taste Match':'For two friends',joining?'Pick your favorites':'Movie Taste Match',
      joining?'Choose your genres to see what you have in common.':'Choose what you love, then send one link to a friend. No sign-in needed.')+
      (joining?`<div class="mt-summary"><strong>${ui.local?'First player':'Your friend'} picked</strong>${reveal(ui.first)}</div>`:'')+
      `<div class="mt-tools">${fillable && !ui.local?button('favorites',icon('star',true)+'Use my favorites','mt-text'):''}
        ${button('clear','Clear choices','mt-text',ui.draft.genres.length||ui.draft.languages.length?'':'disabled')}</div>
      <div class="mt-editor">${choices('genres','Genres',5)}${choices('languages','Original languages',3)}</div>
      <div class="mt-submit"><div><strong>${joining?'Your choices':'Your invitation'}</strong>
        <p aria-live="polite">${recap(ui.draft)||'Choose at least one genre to continue.'}</p></div>
        ${button(joining?'compare':'create',(joining?'Compare tastes':'Create invite')+icon('right'),'primary',ui.draft.genres.length?'':'disabled')}</div>
      <p class="mt-note">${joining?'Only you see the result until you share it.':'You can review your link before sharing.'} Your ratings, watchlist and watched history stay out of the link.</p>
      ${joining?(ui.local?button('back','Back to invitation','mt-text'):reset()):''}`;
  }
  function sharing(code, result, message) {
    const url=matchLink(code,window.location);
    const whatsapp='https://wa.me/?text='+encodeURIComponent(message+'\n'+url);
    return `<div class="mt-share">
      <div class="mt-actions"><a class="mt-wa" href="${esc(whatsapp)}" target="_blank" rel="noopener noreferrer">
        ${icon('share')}${result?'Share result':'Invite'} on WhatsApp</a>
        ${button('copy',icon('copy')+'Copy link')}</div>
      <div class="mt-address"><a href="${esc(url)}" target="_blank" rel="noopener noreferrer" aria-label="Open ${result?'result':'invite'} link in new tab">${esc(url)}</a></div>
      <div class="mt-copy" role="status"></div>
      <p>Anyone with this link can see ${result?'both sets of choices and the match':'the choices above'}. Links can be forwarded.</p></div>`;
  }
  function invitation() {
    return title('Movie Taste Match','Your invite is ready','Send this link to a friend. They can compare their picks and share the result back.')+
      `<div class="mt-summary"><strong>Choices in this link</strong>${reveal(ui.first)}</div>`+
      sharing(matchCode([ui.first]),false,'How similar is our movie taste? Pick your genres on Double Feature and send me our match!')+
      `<div class="mt-actions">${button('edit','Edit choices','mt-text')}${button('local','Play on one phone','mt-text')}</div>`;
  }
  function result() {
    const both=recap(info.shared);
    const all=info.scores.languages!=null;
    const top=data.items.slice(0,3).map(id=>movies[id].title).join(' · ');
    const message=`Our Movie Taste Match is ${info.score}% on Double Feature!`+
      (both?'\nWe both like '+labels(info.shared,'genres').concat(labels(info.shared,'languages')).join(' · '):'')+
      (top?'\nMovie ideas: '+top:'');
    return `<div class="mt-card"><div class="mt-ring" style="--match:${info.score}%"><b>${info.score}%</b><span>match</span></div>
      <div class="mt-report"><div class="mt-label">${icon('love')}Movie Taste Match</div>
        <h1 tabindex="-1">${both?'What you both love':'Different tastes'}</h1>
        <p>${both||'No shared choices yet. Try a film that mixes your genres.'}</p>
        <div class="mt-stats"><span>Genres <b>${info.scores.genres}%</b></span>
        <span>Languages <b>${all?info.scores.languages+'%':'Open'}</b></span></div>
        ${button('share',icon('share')+'Share result','mt-text')}</div></div>
      <div class="mt-pair">${people.map((p,i)=>`<div class="mt-summary"><strong>Player ${i+1}</strong>${reveal(p)}</div>`).join('')}</div>
      <details class="mt-explain"><summary>How is this scored?</summary><p>We count shared choices twice and divide by the total choices from both players.
        ${all?'Genres count for 75% and original languages for 25%.':'Only genres count because at least one player left languages open.'}
        The score measures overlap between the choices above. It can’t predict how much you’ll enjoy a film.</p></details>
      <div class="mt-recs"><h2>Movies for two</h2>${data.items.length?button('surprise',icon('shuffle')+'Surprise us','primary'):''}</div>
      <p>${data.items.length?'Ranked for both sets of choices. Tap a poster for details and where to watch.':'No matching movies are available right now.'}</p>
      ${info.partial||!data.items.length?`<div class="mt-actions">${info.partial?'Some movies couldn’t load.':''}${button('retry','Try again','mt-text')}</div>`:''}
      <div class="grid">${data.items.map(id=>movieCard(id,true)).join('')}</div>
      ${sharing(info.code,true,message)}
      <div class="mt-actions">${button('second','Edit player 2','mt-text')}${reset()}</div>`;
  }
  function html() {
    const body=ui.step==='invalid'
      ? title('Movie Taste Match','This link looks incomplete','Ask your friend to resend the full link, or start a new match.')+reset()
      : ui.step==='result'?result():ui.step==='invite'?invitation():composer();
    return `<section class="mt-page">${body}</section>`;
  }
  async function copy() {
    const link=root.querySelector('.mt-address a');
    const status=root.querySelector('.mt-copy');
    try {
      await navigator.clipboard.writeText(link.href);
      status.textContent='Link copied';
    } catch {
      const selection=window.getSelection();
      selection?.selectAllChildren(link);
      status.textContent='Long-press the link or use your browser’s Copy command.';
    }
  }
  function change(b) {
    const {pair,kind,choice}=b.dataset;
    let step=ui.step;
    if (pair==='toggle') {
      const id=kind==='genres'?Number(choice):choice;
      const arr=ui.draft[kind];
      if (arr.includes(id)) arr.splice(arr.indexOf(id),1);
      else if (arr.length<(kind==='genres'?5:3)) arr.push(id);
    } else if (pair==='favorites') ui.draft={genres:[...favorites.genres],languages:[...favorites.languages]};
    else if (pair==='clear') ui.draft=initial();
    else if (pair==='create' && ui.draft.genres.length) {
      ui.first=ui.draft;
      step='invite';
    } else if (pair==='edit') {
      ui.draft=ui.first;
      ui.first=null;
      step='choose';
    } else if (pair==='local') {
      ui.local=true;
      ui.draft=initial();
      step='choose';
    } else if (pair==='back') {
      ui.local=false;
      step='invite';
    } else if (pair==='second') {
      ui.draft={genres:[...people[1].genres],languages:[...people[1].languages]};
      step='choose';
    } else if (pair==='copy') return copy();
    else if (pair==='share') {
      root.querySelector('.mt-share').scrollIntoView({block:'center'});
      root.querySelector('.mt-wa').focus({preventScroll:true});
      return;
    }
    else if (pair==='reset') {
      delete root.pairUI;
      return send({kind:'navigate',view:'match'});
    } else if (pair==='surprise') {
      const alternatives=data.items.filter(id=>id!==ui.last);
      const pool=alternatives.length?alternatives:data.items;
      ui.last=pool[Math.floor(Math.random()*pool.length)];
      root.querySelector(`.mt-page [data-open="${ui.last}"]`)?.click();
      return;
    } else if (pair==='retry' || (pair==='compare' && ui.draft.genres.length)) {
      const code=pair==='retry'?info.code:matchCode([ui.first,ui.draft]);
      delete root.pairUI;
      root.scrollIntoView({block:'start',behavior:'instant'});
      return send({kind:'match',code});
    } else return;
    const scroll=step!==ui.step;
    ui.step=step;
    const old=root.querySelector('.mt-page');
    old.outerHTML=html();
    if (scroll) {
      root.scrollIntoView({block:'start',behavior:'instant'});
      root.querySelector('.mt-head h1')?.focus({preventScroll:true});
    } else {
      const selector=pair==='toggle'?`[data-kind="${kind}"][data-choice="${choice}"]`:`[data-pair="${pair}"]`;
      root.querySelector(selector)?.focus({preventScroll:true});
    }
  }
  return {html,change};
}
