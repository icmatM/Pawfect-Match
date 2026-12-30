'use strict';
const $ = selector => document.querySelector(selector);
const main = $('#main'), popup = $('#popup');
const symbols = {
  heart:'M20.5 5.5a5.4 5.4 0 0 0-7.7 0l-.8.9-.8-.9a5.4 5.4 0 0 0-7.7 7.7L12 21l8.5-7.8a5.4 5.4 0 0 0 0-7.7Z',
  search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0ZM16 16l5 5',
  arrow:'M5 12h14m-6-6 6 6-6 6',
  Dog:'M6 12l-2 1q-3 0-2-4l2-5q2-3 6 1h4q4-4 6-1l2 5q1 4-2 4l-2-1M6 8v8q0 5 6 5t6-5V8M9 12h.2m5.6 0h.2m-4 4h2l-1 1z',
  Cat:'M4 11 3 3l6 4q3-1 6 0l6-4-1 8q4 10-8 10T4 11ZM8 13v1m8-1v1m-5 2h2l-1 1z',
  user:'M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM4 21v-2a8 6 0 0 1 16 0v2',
  close:'M6 6l12 12M18 6 6 18',
  all:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  out:'M10 3H4v18h6m-1-9h12m-5-5 5 5-5 5',
  plus:'M12 4v16M4 12h16',
  pin:'M12 22S4 15 4 10a8 8 0 0 1 16 0c0 5-8 12-8 12ZM15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z'
};
function icon(name) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${symbols[name]}"/></svg>`;
}
const esc = text => String(text).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const age = n => n < 12 ? n + (n === 1 ? ' month' : ' months') :
  Math.floor(n/12) + (n<24?' year':' years') + (n%12 ? ` ${n%12} mo` : '');
function portrait(i) {
  return `<div class="photo" style="--x:${i%3*50}%;--y:${Math.floor(i/3)*50}%"></div>`;
}
const button = (action, title, cls='', id='') =>
  `<button type="button" class="${cls}" data-do="${action}" data-id="${id}">${title}</button>`;
function options(list, value) {
  return list.map(s=>`<option ${s===value?'selected':''}>${esc(s)}</option>`).join('');
}
let state, tab='browse', kind='All pets', query='', group='Any age', resume=null, timer, waiting=false;
const staff = () => state.user?.role==='staff';
const pet = id => state.pets.find(p=>p.id===id);
const pending = id => state.applications.some(a=>a.pet_id===id && a.status==='Pending');

async function request(path='state', data) {
  const response = await fetch('/api/'+path, data ? {
    method:'POST',headers:{'Content-Type':'application/json','X-Pawfect':'1'},body:JSON.stringify(data)
  } : {});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  state = result;
}
function notify(message) {
  clearTimeout(timer);
  $('#toast').textContent=message;
  $('#toast').hidden=false;
  timer=setTimeout(()=>$('#toast').hidden=true,3200);
}
function show(html) {
  popup.innerHTML=`<button type="button" class="round close" aria-label="Close" data-do="close">${icon('close')}</button>${html}<div role="alert" id="error"></div>`;
  if(!popup.open) popup.showModal();
  popup.scrollTop=0;
}
// Choose a navigation model for the current session. The server also enforces each role.
function render() {
  const {user}=state;
  const tabs=staff() ? [['inbox','Applications'],['list','Pet listings']] :
    [['browse','Browse pets'],['saved','Saved'],['mine','My applications']];
  if(!tabs.some(t=>t[0]===tab)) tab=tabs[0][0];
  $('#nav').innerHTML=`<button class="brand" data-do="${tabs[0][0]}"><img src="/assets/paw.svg" alt="">Pawfect Match</button>
    <nav>${tabs.map(([id,name])=>button(id,name,id===tab?'active':'')).join('')}</nav>
    <div class="account">${user ? `<span>${icon('user')} ${esc(user.name)}</span>${button('logout','Sign out','outline')}` :
    button('login',icon('user')+'Sign in','solid')}</div>`;
  if(staff()) return dashboard();
  if(tab==='mine') {
    main.innerHTML=`<h1>My applications</h1><p>Follow your adoption requests here.</p>${requests()}`;
    return;
  }
  main.innerHTML=tab==='saved' ? '<h1>Saved pets</h1><p>Come back to the friends who caught your eye.</p>' :
    `<div class="hero"><h1>Find your new <em>best friend<svg viewBox="0 0 298 16" preserveAspectRatio="none" aria-hidden="true"><path d="M3 13 Q145 -6 295 10 Q161 3 60 13"/></svg></em></h1>
    <p>Meet cats and dogs looking for a loving home in Iligan City.</p></div>`;
  main.insertAdjacentHTML('beforeend',`<div class="filters">
    <div id="species"></div>
    <label class="find">${icon('search')}<input id="search" type="search" aria-label="Search by name or breed" placeholder="Search by name or breed" value="${esc(query)}"></label>
    <select id="age" aria-label="Filter by age">${options(['Any age','Under 1 year','1–6 years','7+ years'],group)}</select>
    </div><section id="results"></section>`);
  $('#search').oninput=e=>{query=e.target.value; cards()};
  $('#age').onchange=e=>{group=e.target.value; cards()};
  cards();
}
// Search within the small local catalog without sending a request per keystroke.
function cards() {
  $('#species').innerHTML=['All pets','Dog','Cat'].map(k=>
    button('filter',icon(k==='All pets'?'all':k)+(k==='All pets'?k:k+'s'),kind===k?'solid':'outline',k)).join('');
  const rows=state.pets.filter(p=>(tab!=='saved'||state.saved.includes(p.id)) &&
    (kind==='All pets'||p.species===kind) && (p.name+' '+p.breed).toLowerCase().includes(query.trim().toLowerCase()) &&
    (group==='Any age'|| (group==='Under 1 year'?p.months<12:group==='1–6 years'?p.months>=12&&p.months<84:p.months>=84)));
  $('#results').innerHTML=`<div class="count" aria-live="polite">${rows.length} ${tab==='saved'?'saved':'available'} ${rows.length===1?'pet':'pets'}</div>
    <div class="grid">${rows.map(p=>`<article class="card">
      <button class="view" data-do="detail" data-id="${p.id}">
        ${portrait(p.photo)}
        <span class="info"><b>${esc(p.name)}</b>${icon('arrow')}<small>${esc(p.breed)}</small>
        <span class="facts">${age(p.months)} <i></i> ${p.sex}</span></span>
      </button>
      <button class="round heart" aria-label="Save ${esc(p.name)}" aria-pressed="${state.saved.includes(p.id)}" data-do="save" data-id="${p.id}">${icon('heart')}</button>
    </article>`).join('')}</div>`;
  if(!rows.length) $('#results').insertAdjacentHTML('beforeend',empty(tab==='saved'&&!state.saved.length?
    'Tap the heart on a pet to save them here.':'No pets match these filters.',button('browse','Browse all pets','solid')));
}
const empty=(message,action='')=>`<div class="empty"><p>${message}</p>${action}</div>`;
function details(p) {
  const action=pending(p.id)?button('mine','View pending request','solid wide'):
    button('apply',`Apply to adopt ${esc(p.name)} ${icon('arrow')}`,'orange wide',p.id);
  show(`${portrait(p.photo)}<div class="pad"><span class="location">${icon('pin')} Iligan City</span>
    <h2 id="title">Meet ${esc(p.name)}</h2>
    <strong>${esc(p.breed)} · ${age(p.months)} · ${p.sex}</strong><p>${esc(p.bio)}</p>${action}</div>`);
}
function signIn(register=false) {
  show(`<form id="auth" class="pad" data-route="${register?'register':'login'}">
    <h2 id="title">${register?'Create account':'Welcome back'}</h2>
    <p>${register?'Create a local adopter profile.':'Sign in to Pawfect Match.'} Use fictional details for this demo.</p>
    ${register?'<label>Full name<input name="name" required minlength="2" maxlength="60" autocomplete="name"></label>':''}
    <label>Email<input type="email" name="email" autocomplete="email" maxlength="160" required></label>
    <label>Password<input name="password" type="password" minlength="8" maxlength="128" autocomplete="${register?'new':'current'}-password" placeholder="At least 8 characters" required></label>
    <button class="solid wide">${register?'Create account':'Sign in'}</button>
    ${button(register?'login':'register',register?'Sign in instead':'Create an adopter account','link wide')}
    ${register?'':`<div class="demo"><small>Open a classroom demo</small><div>${button('demo','Adopter','outline',0)}${button('demo','Shelter staff','outline',1)}</div></div>`}
  </form>`);
}
function application(p) {
  show(`<form class="pad" data-route="apply" data-id="${p.id}">
    <h2 id="title">Adopt ${esc(p.name)}</h2><p>Applying as ${esc(state.user.name)}. Use sample details only.</p>
    <label>Home type<select name="home">${options(['House','Apartment','Other'])}</select></label>
    <label>How will you care for ${esc(p.name)}?<textarea required name="message" minlength="10" maxlength="500" rows="4" placeholder="Describe your home and daily routine (10–500 characters)."></textarea></label>
    <button class="orange wide">Send application</button>
  </form>`);
}
function requests() {
  return state.applications.map(a=>`<article class="record">
    ${portrait(a.photo)}<div class="body"><h3>${esc(a.pet)} <span class="status ${a.status}">${a.status}</span></h3>
    <small>${staff()?esc(a.applicant)+' · '+esc(a.email)+' · ':''}${a.home} · ${a.created.slice(0,10)} UTC</small>
    <p>${esc(a.message)}</p></div><div class="actions">
    ${a.status!=='Pending'?'':staff()?button('Declined','Decline','outline',a.id)+button('Approved','Approve','solid',a.id):button('Withdrawn','Withdraw','outline',a.id)}
    </div></article>`).join('') || empty('No applications yet.',staff()?'':button('browse','Browse pets','solid'));
}
function dashboard() {
  const waitingCount=state.applications.filter(a=>a.status==='Pending').length;
  const count=s=>state.pets.filter(p=>p.status===s).length;
  main.innerHTML=`<h1>Shelter dashboard</h1><p>${waitingCount} pending request${waitingCount===1?'':'s'} · ${count('Available')} available pets · ${count('Adopted')} adopted</p>
    <div class="bar"><h2>${tab==='list'?'Pet listings':'Adoption applications'}</h2>${tab==='list'?button('edit',icon('plus')+'Add pet','solid'):button('inbox','Refresh','outline')}</div>`;
  main.insertAdjacentHTML('beforeend',tab==='inbox'?requests():state.pets.map(p=>`<article class="record">
    ${portrait(p.photo)}<div class="body"><h3>${esc(p.name)} <span class="status ${p.status}">${p.status}</span></h3>
    <small>${esc(p.breed)} · ${age(p.months)} · ${p.sex}</small></div>
    <div class="actions">${p.status==='Available'?button('edit','Edit','outline',p.id)+button('archive','Archive','outline',p.id):
    p.status==='Archived'?button('restore','Restore','solid',p.id):''}</div></article>`).join(''));
}
function editor(p={}) {
  show(`<form class="pad" data-route="pet" data-id="${p.id||''}">
    <h2 id="title">${p.id?'Edit':'Add'} pet</h2>
    <label>Name<input required name="name" maxlength="36" value="${esc(p.name||'')}"></label>
    <label>Breed<input required name="breed" maxlength="42" value="${esc(p.breed||'')}"></label>
    <div class="fields"><label>Species<select name="species">${options(['Dog','Cat'],p.species)}</select></label>
    <label>Sex<select name="sex">${options(['Female','Male'],p.sex)}</select></label>
    <label>Months<input type="number" name="months" required min="1" max="360" value="${p.months||''}"></label></div>
    <fieldset><legend>Choose a portrait</legend><div id="choices"></div></fieldset>
    <label>About<textarea required rows="3" name="bio" minlength="10" maxlength="500">${esc(p.bio||'')}</textarea></label>
    <button class="solid wide">Save listing</button></form>`);
  function choices() {
    const ids=$('[name=species]').value==='Dog'?[0,2,4,6,8]:[1,3,5,7];
    $('#choices').innerHTML=ids.map(i=>`<label><input aria-label="Portrait ${i+1}" type="radio" name="photo" value="${i}" ${i===(ids.includes(p.photo)?p.photo:ids[0])?'checked':''}>${portrait(i)}</label>`).join('');
  }
  $('[name=species]').onchange=choices;
  choices();
}
function resetFilters(){kind='All pets'; query=''; group='Any age'}
async function act(action,id) {
  if(['mine','saved','apply','save'].includes(action)&&!state.user){
    resume={action,id}; return signIn();
  }
  if(['browse','saved','mine','list','inbox'].includes(action)){
    await request();
    tab=action; resetFilters(); popup.close(); render(); window.scrollTo(0,0); return;
  }
  switch(action){
    case 'close': popup.close(); break;
    case 'filter': kind=id; cards(); break;
    case 'login': case 'register': signIn(action==='register'); break;
    case 'demo':
      await request('demo',{role:id?'staff':'adopter'});
      popup.close();
      return afterLogin();
    case 'logout':
      await request('logout',{}); tab='browse'; resetFilters(); render(); notify('Signed out.'); break;
    case 'save': {
      const save=!state.saved.includes(id);
      await request('favorite',{id,save}); render(); notify(save?'Pet saved.':'Removed from saved pets.'); break;
    }
    case 'detail': details(pet(id));break;
    case 'apply': application(pet(id));break;
    case 'edit': editor(pet(id));break;
    case 'archive': case 'restore':
      if(!confirm(`${action==='archive'?'Archive':'Restore'} this listing?`))return;
      await request(action,{id}); render(); notify('Listing updated.'); break;
    case 'Approved': case 'Declined': case 'Withdrawn': {
      const a=state.applications.find(row=>row.id===id);
      const message=action==='Approved'?`Approve ${a.applicant} for ${a.pet}? This marks the pet adopted and declines all other pending requests for this pet.`:
        `${action==='Declined'?'Decline':'Withdraw'} this application for ${a.pet}?`;
      if(!confirm(message))return;
      await request('decision',{id,status:action}); render(); notify('Application updated.');break;
    }
  }
}
async function submit(form) {
  const route=form.dataset.route, data=Object.fromEntries(new FormData(form));
  if(form.dataset.id)data.id=Number(form.dataset.id);
  if(route==='pet'){data.months=Number(data.months);data.photo=Number(data.photo)}
  await request(route,data);
  popup.close();
  if(route==='login'||route==='register'){
    return afterLogin();
  }else{
    tab=route==='apply'?'mine':'list'; render();window.scrollTo(0,0);
    notify(route==='apply'?'Application sent.':'Listing saved.');
  }
}
async function run(fn){
  if(waiting)return;
  waiting=true;
  try{await fn()}catch(e){
    const msg=e instanceof TypeError?'Cannot reach the app. Check the server and refresh.':e.message;
    if(popup.open)$('#error').textContent=msg;
    else if(!state)main.textContent=msg;
    else notify(msg);
  }finally{waiting=false}
}
document.addEventListener('click',e=>{
  const target=e.target.closest('[data-do]');
  if(!target)return;
  const {do:action,id}=target.dataset;
  if(!popup.open)resume=null;
  run(()=>act(action,action==='filter'?id:Number(id)));
});
document.addEventListener('submit',e=>{e.preventDefault();run(()=>submit(e.target))});
run(async()=>{await request();if(staff())tab='inbox';render()});

// Resume a guest’s original action, even if the pet changed while signing in.
async function afterLogin(){
    tab=staff()?'inbox':'browse'; render();
    if(resume&&!staff()){
      const next=resume;resume=null;
      if(['apply','save'].includes(next.action)&&!pet(next.id))return notify('This pet is no longer available.');
      if(next.action==='save'&&state.saved.includes(next.id))return;
      if(next.action==='apply'&&pending(next.id))return act('mine');
      return act(next.action,next.id);
    }
    resume=null;notify('Signed in.');
}
