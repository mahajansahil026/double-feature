// A manually advanced story. Never run a timer while someone is reading a page.
function wrappedInvite(data,icon) {
  const active=data.ratedCount||data.watchedCount;
  return `<button class="wr-invite" data-view="wrapped" aria-label="Open Double Feature Wrapped">
    <span class="wr-flash" aria-hidden="true">✳</span>
    <span><strong>Double Feature <i>Wrapped</i></strong>
    <small>${active?'Your all-time movie recap is ready.':'Rate a movie to start your personal recap.'}</small></span>
    <span class="wr-go">${active?'Play recap':'See how'} ${icon('right')}</span>
  </button>`;
}

function wrappedStory({data,root,movies,artwork,icon,esc,logo,send,languageName}) {
  const s=data.wrapped;
  const list=ids=>ids.map(id=>movies[id]).filter(Boolean);
  const count=(n,word,plural=word+'s')=>`${n} ${n===1?word:plural}`;
  const slides=['Your journey','Five stars','Top genres','Languages','Your favorites','Movie personality',
    'Hidden favorites','Next up','Your recap card'];
  const colors=['violet','gold','pink','teal','violet','pink','teal','gold','violet'];
  const last=slides.length-1;
  const exit=s.from==='taste'?'taste':'home';
  if(!s.total) root.wrapIndex=0;
  const current=()=>Number.isInteger(root.wrapIndex)&&root.wrapIndex>=0&&root.wrapIndex<=last?root.wrapIndex:0;
  const hint=`<button class="secondary" data-view="explore">Explore movies ${icon('right')}</button>`;
  const next=()=>`<button class="wr-main" data-wr="card">${icon('release')} Preview &amp; save card</button>`;
  const sparks='<span class="wr-flare" aria-hidden="true">✳</span>';
  const waves='<div class="wr-orbit" aria-hidden="true"></div>';
  const formatName=label=>languageName(label.toLowerCase(),label);
  function art(m) {
    return `<span class="wr-poster"><span>${esc(m.title)}</span>${artwork(m.poster,'poster',true)}</span>`;
  }
  function posterRow(ids) {
    const films=list(ids);
    return `<div class="wr-posters" style="--n:${films.length}">${films.map((m,i)=>`<button data-open="${m.id}" aria-label="Open ${esc(m.title)}">
      ${art(m)}<span class="wr-name">${esc(m.title)}</span>
      <small>${m.stars?`${icon('star',true)} ${m.stars}/5`:esc(m.language)}</small></button>`).join('')}</div>`;
  }
  function bars(groups,language=false) {
    return `<div class="wr-bars">${groups.map(([label,num],i)=>`<div style="--delay:${i*110}ms">
      <span>${esc(language?formatName(label):label)}</span><b>${num}</b>
      <div><i style="width:${100*num/groups[0][1]}%"></i></div></div>`).join('')}</div>`;
  }
  function stage(i) {
    if(!s.total) return `<div class="wr-center">${sparks}<h1>Your story starts here</h1>
      <p>Rate a film or mark one as watched. Come back to see your personal recap in this browser.</p>${hint}</div>`;
    const number=n=>`<b class="wr-number">${n}</b>`;
    const first=s.genres[0]?.[0];
    switch(i){
      case 0: return `<div class="wr-duo"><div><h1>${number(s.total)} ${s.total===1?'film':'films'},<br>one story.</h1>
        <p>${s.rated} rated · ${s.watched} marked watched<br>${s.average?'Average rating '+s.average+' / 5':'Your first rating is ahead of you.'}</p>
        <small>All time in this browser. Each film counts once.</small></div>
        <div class="wr-fan" aria-hidden="true">${list(s.covers).map(art).join('')}</div></div>`;
      case 1: return `<div class="wr-center"><div class="wr-stars" aria-hidden="true">${icon('star',true).repeat(5)}</div>
        <h1>${number(s.five)} ${s.five===1?'five-star film':'five-star films'}</h1>
        <p>${s.favorites?`You gave four or five stars to ${s.favorites} of the ${count(s.rated,'film')} you rated.`:
        'Give a movie four or five stars to add it to your favorites.'}</p></div>`;
      case 2: return `<div class="wr-duo"><div><h1>${first?esc(first)+(s.joint?' shares the lead.':' leads the way.'):'Your genre era awaits.'}</h1>
        <p>${first?'Most frequent genres among your four- and five-star films. Each film can have several genres.':'Genres appear here when you rate a movie with genre details four or five stars.'}</p></div>
        ${first?bars(s.genres):sparks}</div>`;
      case 3: return `<div class="wr-duo"><div><h1>${number(s.languageCount)} original ${s.languageCount===1?'language':'languages'}</h1>
        <p>Across your rated and watched films. Each film counts once.</p></div>${bars(s.languages,true)}</div>`;
      case 4: return `<div class="wr-center wr-gallery"><h1>${s.top.length===5?'Your top five':s.top.length?'Your favorites':'Your favorites await'}</h1>
        ${s.top.length?`${posterRow(s.top)}<p>Highest ratings first. Your latest rating breaks a tie.</p>`:`<p>Four- and five-star movies will appear here.</p>${hint}`}</div>`;
      case 5: return `<div class="wr-center">${sparks}<h1>${esc(s.badge)}</h1><p>${esc(s.why)}</p>
        <small>A playful badge based on your favorites.</small></div>`;
      case 6: return `<div class="wr-center wr-gallery"><h1>${s.gems.length?'Your hidden favorites':'Still hunting for gems?'}</h1>
        ${s.gems.length?posterRow(s.gems):''}
        <p>${s.gems.length?'You gave these films at least four stars. Each had 1–500 TMDB votes when saved.':
        'No favorites with 1–500 recorded TMDB votes yet. Some older ratings have no vote count.'}</p>
        ${s.gems.length?'':`<button class="secondary" data-collection="Hidden Gems">Explore Hidden Gems ${icon('right')}</button>`}</div>`;
      case 7: return `<div class="wr-center wr-gallery"><h1>${s.picks.length?'Next on your screen':'What’s next?'}</h1>
        ${s.picks.length?posterRow(s.picks):''}
        <p>${s.picks.length?(s.favorites?'Based on your ratings. Tap a poster to see why.':'From the home collection. Save a favorite to personalize these picks.'):'Try a new genre or language in Explore.'}</p>
        ${s.picks.length?'':hint}</div>`;
      case 8: return `<div class="wr-duo"><div><h1>Take your recap with you.</h1>
        <p>Save a portrait card for WhatsApp or Instagram. It shows your badge and counts, with no movie titles.</p>
        ${next()}</div>
        <div class="wr-sample"><strong>${logo}Double Feature</strong>
          <div class="wr-ray">✳</div><small>WRAPPED &nbsp; / &nbsp; ALL TIME</small>
          <b>${esc(s.badge)}</b>
          <div>${s.rated} rated · ${s.five} five-star<br>${count(s.languageCount,'language')} · ${count(s.favorites,'favorite')}</div></div></div>`;
    }
  }
  function body() {
    const i=current();
    return `<div class="wr-scene wr-${colors[i]}">${waves}
      <div class="wr-top"><strong>${logo} Double Feature <i>Wrapped</i></strong>
        <button data-view="${exit}" aria-label="Close Wrapped">${icon('close')}</button></div>
      ${s.total?`<div class="wr-progress" role="group" aria-label="Recap pages">${slides.map((name,j)=>`<button
        data-wr="page" data-index="${j}" aria-label="${j+1}. ${name}" ${i===j?'aria-current="step"':''} class="${j<=i?'done':''}"></button>`).join('')}</div>`:''}
      <div class="wr-stage" aria-live="polite" aria-atomic="true">
        <div class="wr-eyebrow">${s.total?`0${i+1} / 09 &nbsp; · &nbsp; ${slides[i]}`:'All-time recap'}</div>${stage(i)}</div>
      <div class="wr-controls">
        <button aria-label="Previous recap page" data-wr="prev" ${i===0?'disabled':''}>${icon('left')}</button>
        <span>${s.total?(i===0?'Swipe or use the arrows':'All-time recap'):'Double Feature'}</span>
        ${s.total?`<button class="wr-main" data-wr="${i===last?'restart':'next'}">${i===last?'Replay':'Next'}${icon('right')}</button>`:
          `<button class="wr-main" data-view="${exit}">Back</button>`}</div>
    </div>`;
  }
  function move(index,focus) {
    if(!s.total||index===current()||!Number.isInteger(index)||index<0||index>last) return;
    root.wrapIndex=index;
    const page=root.querySelector('.wr-page');
    page.innerHTML=body();
    page.scrollTop=0;
    root.scrollIntoView({block:'start',behavior:'instant'});
    const target=page.querySelector(focus||'h1');
    if(target) {
      if(!focus) target.tabIndex=-1;
      target.focus({preventScroll:true});
    }
  }
  function change(b) {
    const mode=b.dataset.wr;
    if(mode==='card') send({kind:'wrappedCard'});
    if(mode==='restart') move(0);
    if(mode==='next') move(current()+1,current()<last-1?'[data-wr="next"]':null);
    if(mode==='prev') move(current()-1,current()>1?'[data-wr="prev"]':null);
    if(mode==='page') move(Number(b.dataset.index),'[aria-current="step"]');
  }
  function bind() {
    const page=root.querySelector('.wr-page');
    let start=null;
    page.ontouchstart=e=>{start=e.touches.length===1?e.touches[0]:null;};
    page.ontouchcancel=()=>{start=null;};
    page.ontouchend=e=>{
      if(!start||!e.changedTouches.length) return;
      const dx=e.changedTouches[0].clientX-start.clientX;
      const dy=e.changedTouches[0].clientY-start.clientY;
      start=null;
      if(Math.abs(dx)>54&&Math.abs(dx)>Math.abs(dy)*1.6) move(current()+(dx<0?1:-1));
    };
  }
  function key(e) {
    if(e.key==='Escape') send({kind:'navigate',view:exit});
    if(['ArrowLeft','ArrowRight'].includes(e.key)){
      e.preventDefault();
      move(current()+(e.key==='ArrowLeft'?-1:1));
    }
  }
  return {html:()=>`<section class="wr-page" aria-label="Double Feature Wrapped">${body()}</section>`,change,bind,key};
}
