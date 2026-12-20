'use strict';
const $ = s => document.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const read = (k,d) => { try {return JSON.parse(localStorage.getItem(k)) ?? d} catch {return d} };
const save = (k,v) => { try {localStorage.setItem(k,JSON.stringify(v));return true} catch {return false} };
const names = ['学生','上班族','家长','自由职业者','个体户','企业主','公务员和事业单位人员','老年人','租房和购房者','车主','农民','投资者'];
const paths = {
 play:'M6 4v16l13-8z', expand:'M4 10V4h6m4 0h6v6M4 14v6h6m4 0h6v-6',
 home:'M5 3h12a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM19 8h2v10a3 3 0 0 1-3 3M7 7.5h8M7 12h3v4H7zM13.5 12H15m-1.5 4H15',
 grid:'M5 3h3q2 0 2 2v3q0 2-2 2H5q-2 0-2-2V5q0-2 2-2Zm11 0h3q2 0 2 2v3q0 2-2 2h-3q-2 0-2-2V5q0-2 2-2ZM5 14h3q2 0 2 2v3q0 2-2 2H5q-2 0-2-2v-3q0-2 2-2Zm11 0h3q2 0 2 2v3q0 2-2 2h-3q-2 0-2-2v-3q0-2 2-2Z',
 building:'M2 9 12 3l10 6zm3 3v6m5-6v6m4-6v6m5-6v6M3 21h18',
 shield:'M12 2 4 5v6c0 5 3 8 8 11 5-3 8-6 8-11V5zM9 11l2 2 4-4',
 people:'M5 20v-2a6 5 0 0 1 12 0v2m-9-13a3 3 0 1 0 6 0 3 3 0 1 0-6 0M18 5a3 3 0 0 1 0 5.5M19 14q3 1 3 5M4 14q-2 1-2 5',
 chip:'M7 5h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM9 9h6v6H9ZM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3M19 9h3m-3 6h3',
 chart:'M3 15l6-6 4 4 8-9M15 4h6v6M5 19v2m5-6v6m5-4v4m5-8v8',
 paper:'M5 5a2 2 0 0 1 2-2h8l4 4v12a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2zM14 3v5h5M9 12h6m-6 4h4',
 film:'M3 10h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM3 10 2 6l18-4 1 4-18 4m4-5 3 3m3-4 3 3',
 bridge:'M2 17Q12 5 22 17M3 12l3-4h12l3 4M9 8V5h6v3M2 21q3-3 6 0 4-3 8 0 3-3 6 0',
 history:'M3 11a9 9 0 1 1 2 7M3 5v6h5M12 7v5l3 2',
 type:'M2 19 8 5l6 14M4 15h8m2 4 4-9 4 9m-6-3h4',
 prefs:'M4 7h5m5 0h6M9 7a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0ZM4 17h9m5 0h2m-7 0a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0Z',
 clock:'M2 12h4l3-7 5 15 3-8h5',
 user:'M8 7a4 4 0 1 0 8 0 4 4 0 1 0-8 0M4 21v-1a8 6 0 0 1 16 0v1',
 search:'M3 10a7 7 0 1 0 14 0 7 7 0 1 0-14 0M15 15l6 6',
 rank:'M4 20V10M12 20V4M20 20V14',
 pin:'M6 3h12v18l-6-4-6 4z',
 down:'M6 9l6 6 6-6', back:'M20 12H4m7-7-7 7 7 7',next:'M9 5l7 7-7 7',
 moon:'M21 14a9 9 0 0 1-11-11A9 9 0 1 0 21 14z',
 sun:'M7 12a5 5 0 1 0 10 0 5 5 0 1 0-10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1 1m14 14 1 1M4 20l1-1M19 5l1-1',
 arrow:'M5 19 19 5M6 5h13v13', close:'M6 6l12 12M18 6 6 18',check:'M4 12l5 5L20 6'
};
function icon(name,filled=false){return '<svg width="20" height="20" viewBox="0 0 24 24" fill="'+(filled?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[name]+'"/></svg>'}
const hash = () => new URLSearchParams(location.hash.slice(1));
const url = (page, extra={}) => '#'+new URLSearchParams({page, ...extra});
const short = d => d.slice(5).replace('-','月')+'日';
const label = slot => slot==='noon'?'午间':'晚间';
const today = () => new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai'}).format(new Date());
const demo = window.DEMO;
const snapshot = window.SNAPSHOT;
const offline = demo || snapshot;
let titlesOnly=read('dailyhot-titles-only',false);
const dataRoot = document.documentElement.dataset.root || 'data/';
const favKey = demo ? 'dailyhot-demo-saved':snapshot?'dailyhot-snapshot-saved':'dailyhot-readlater';
const profileKey=demo?'dailyhot-demo-profile':'dailyhot-profile-v1';
const watchKey=demo?'dailyhot-demo-follow':snapshot?'dailyhot-offline-follow':'dailyhot-follow';
let prefs=Brief.profile(read(profileKey,null),names,read('dailyhot-audience',[]));
let following=recordList(watchKey), saved=read(favKey,[]);
let notices=[],archiveUnavailable=false,noticeUnavailable=false;
let fontLevel = read('dailyhot-font-level', null);
if(![0,1,2].includes(fontLevel)) fontLevel = read('dailyhot-large',false)?1:0;
let day, index, current, archive, statusInfo, page, query, channel, revision=0;
const searchHistKey = 'dailyhot-search-history';
const SEARCH_HIST_MAX = 10;
const DEFAULT_KEYWORDS = ['教育','就业','科技','交通','财经'];

function saveSearchTerm(term){
 term=(term||'').trim(); if(!term) return;
 const list=read(searchHistKey,[]);
 const next=[term, ...list.filter(x=>x!==term)].slice(0,SEARCH_HIST_MAX);
 save(searchHistKey,next);
}
function clearSearchHist(){ save(searchHistKey,[]); }
const storage = new Map();
let corrections = [];
const boardOnly=e=>!e.reading_source&&['抖音','微博','知乎','B站','百度'].includes(e.sources?.[0]?.platform);
const noise=s=>/^(?:来源|稿源|发布时间|责任编辑|编辑|记者|作者)\s*[:：][^。！？\n]{0,75}。?$|datalist\s*\[|(?:document|window|location)\s*\.|<script\b|\{\{[^}]+\}\}|\b(?:var|let|const)\s+[\w$]+\s*=|htmlVideoCode|playerParas/i.test(s||'');
function readable(e){
 for(const correction of corrections){
  if(e.id!==correction.id||!e.sources?.some(s=>s.url===correction.source))continue;
  if(e.summary===correction.before){
   e.summary=correction.after;
   e.reviewed=true;
  }
  for(const step of e.history||[]){
   if(step.source===correction.source&&step.summary===correction.before)step.summary=correction.after;
  }
 }
 for(const key of ['deck','deskDeck'])if(noise(e[key]))e[key]='';
 if(noise(e.excerpt))e.excerpt='';
 if(noise(e.summary)){
  e.summary='';
  e.audience=[];
  e.impact='';
 }
 if(noise(e.update))e.update='';
 if(noise(e.impact)){e.impact='';e.audience=[];}
 if(boardOnly(e)){e.impact='';e.audience=[]}
 for(const step of e.history||[])if(noise(step.summary))step.summary='';
 return e;
}

const stateKey=()=>location.pathname+location.search+location.hash;
function remember(){try{sessionStorage.setItem('pos:'+stateKey(),String(scrollY))}catch{}}
function positions(){try{return Number(sessionStorage.getItem('pos:'+stateKey()))||0}catch{return 0}}
function recentIndex(data){
 if(!data.editions?.length||!data.editions.every(r=>r.date))return data;
 const cutoff=new Date(Date.parse(data.editions[0].date+'T00:00:00Z')-4*86400000).toISOString().slice(0,10);
 const editions=data.editions.filter(r=>r.date>=cutoff);
 return {...data,editions,days:[...new Set(editions.map(r=>r.date))]};
}
async function json(file){
 if(demo)return demo[file];
 if(!storage.has(file)) {
  let data;
  if(snapshot){
   if(!Object.hasOwn(snapshot,file))throw Error('归档中没有此数据');
   data=snapshot[file];
  }else{
   const response=await fetch(dataRoot+file,{cache:'no-store'});
   if(!response.ok)throw Error('数据暂不可用');
   data=await response.json();
  }
  if(file==='index.json')corrections=await json('corrections.json').catch(()=>[])||[];
  if(file==='archive.json'||file.startsWith('archive/'))data.forEach(readable);
  else if(data?.events)data.events.forEach(readable);
  if(file==='index.json')data=recentIndex(data);
  const family=file.split('/')[0];
  if(family==='archive'||family==='editions'){
   const stale=[...storage.keys()].filter(key=>key.startsWith(family+'/')&&key!==file);
   while(stale.length>=(family==='archive'?1:3))storage.delete(stale.shift());
  }
  storage.set(file,data);
 }
 return storage.get(file);
}
const indicator='<span class="indicator" aria-hidden="true"></span>';
function nav(){
 const tabs=[['home','简报'],['grid','分类'],['clock','我的跟进'],['user','我的']];
 return tabs.map(([key,name])=>{
  const active=key===page || (key==='grid'&&page==='rank') || (key==='home'&&page==='search') || (key==='user'&&['recent','pin'].includes(page));
  const link=key==='grid'?(sessionRead('view-grid').includes('issue='+current.key)?sessionRead('view-grid'):issuePath('grid')):key==='home'?issuePath('home'):issuePath(key);
  return '<a '+(active?'aria-current="page" ':'')+'href="'+link+'">'+(active?indicator:'')+icon(key)+'<span>'+name+'</span></a>';
 }).join('');
}
const FONT_LABELS=['A+','A++','A'];
const FONT_TIPS=['标准字号','较大字号','特大字号'];
function syncSize(){
 document.documentElement.classList.toggle('large',fontLevel===1);
 document.documentElement.classList.toggle('xlarge',fontLevel===2);
 document.querySelectorAll('[data-act="size"]').forEach(button=>{
  button.innerHTML=sizeLabel();
  button.classList.toggle('extra-large',fontLevel===2);
  button.setAttribute('aria-label',FONT_TIPS[fontLevel]+'，切换到'+FONT_TIPS[(fontLevel+1)%3]);
 });
}
function navigate(target,replaceEntry=false,restore=false){
 remember();
 if(replaceEntry){
  history.replaceState(history.state,'',target);
 }else{
  history.pushState({fromReader:true,fromPage:page},'',target);
  if(!restore){try{sessionStorage.removeItem('pos:'+stateKey())}catch{}}
 }
 return render();
}
function empty(text){return '<p class="empty">'+esc(text)+'</p>'}
function src(s){
 const name=esc(s.platform || s.name || '');
 return /^https?:\/\//i.test(s.url)?'<a class="source" target="_blank" rel="noopener noreferrer" href="'+esc(s.url)+'">'+name+icon('arrow')+'</a>':name;
}
function publicationTime(source, compact=false){
 const raw=String(source.published??'').trim();
 if(!raw)return compact?'':'<span>原文发布时间未提供</span>';
 const value=compact&&raw.startsWith(day.date+' ')?raw.slice(11,16):raw;
 return '<span>'+(compact?'':'原文发布 ')+esc(value)+'</span>';
}
function detailLink(e){
 if(e.notice)return latestLink(e);
 const archived=!day.events.some(item=>item.id===e.id)||(page==='search'&&query.get('archive')==='1');
 return url('detail',{id:e.id,issue:current.key,...(archived?{archive:1}:{})});
}
function topStories(){
 const rows=new Map(day.events.map(e=>[e.id,e]));
 return day.top.map(id=>rows.get(id)).filter(e=>e&&!boardOnly(e));
}
const issuePath=(mode='home',extra={})=>url(mode,{...(query.get('issue')||mode!=='home'?{issue:current.key}:{}),...extra});
function art(name,cls='scene'){
 return '<img class="'+cls+'" src="'+artPath(name)+'" alt="" decoding="async">';
}
function artPath(name){return window.V4_ART?.[name]||'assets/v4/'+name+'.webp'}
function versionLink(ref, cls=''){
 return '<a class="'+cls+'" href="'+url('home',{issue:ref.key})+'"'+(ref.key===current.key?' aria-current="date"':'')+' title="'+short(ref.date)+' '+label(ref.slot)+'版">'+label(ref.slot)+'</a>';
}
function sideIssues(){
 const links=(index.days||[]).map(date=>{
  const issues=index.editions.filter(ref=>ref.date===date);
  return '<div class="recent-date"><span>'+esc(editionDate(date))+'</span>'+
   ['noon','evening'].map(slot=>{
    const ref=issues.find(item=>item.slot===slot);
    return ref?versionLink(ref):'<span></span>';
   }).join('')+'</div>';
 });
 return '<div class="recent"><div class="recent-head"><h2>近期简报</h2><button data-act="issues">全部'+icon('next')+'</button></div>'+links.join('')+'</div>';
}
function editionDate(date){
 const [,m,d]=String(date).split('-');
 return m&&d?Number(m)+' 月 '+Number(d)+' 日':'';
}
function switchLinks(entries,cls=''){
 return '<div class="switch '+cls+'">'+entries.map(([name,link,active])=>'<a href="'+link+'"'+(active?' aria-current="true"':'')+'>'+(active&&cls==='topics'?indicator:'')+name+'</a>').join('')+'</div>';
}
function sizeLabel(){return fontLevel===2?'<span class="type-xl">A</span>':FONT_LABELS[fontLevel]}
function themeLabel(){
 const dark=document.documentElement.dataset.theme==='dark';
 return [dark?'夜间':'日间',dark?'日间':'夜间'];
}
// The horizon on the masthead is repeated in the landscape at the foot of the rail.
function horizon(){
 return `<svg class="horizon" viewBox="0 0 240 164" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
 <defs>
  <linearGradient id="sky" x2="0" y2="1">
   <stop stop-color="var(--rail)"/><stop offset=".53" stop-color="var(--skyline)"/><stop offset="1" stop-color="var(--water)"/>
  </linearGradient>
  <linearGradient id="hills" x2=".15" y2="1">
   <stop stop-color="var(--ridge)"/><stop offset="1" stop-color="var(--water)"/>
  </linearGradient>
  <linearGradient id="lake" x2="0" y2="1">
   <stop stop-color="var(--skyline)"/><stop offset=".76" stop-color="var(--water)"/>
  </linearGradient>
 </defs>
 <path fill="url(#sky)" d="M0 0h240v164H0z"/>
 <g class="sunlight">
  <circle cx="154" cy="67" r="25" fill="#fff9dd" opacity=".4"/><circle cx="154" cy="67" r="19" fill="#fffbed"/>
  <path d="M43 47q4-1 7 3 2-6 7-6m9 15q4-1 7 3 2-6 7-6m-2-20q3 0 5 2 1-4 5-4" stroke="var(--ridge)" fill="none" stroke-width="1.5" stroke-linecap="round"/>
 </g>
 <g class="starlight" fill="#fff0cd">
  <path d="M160 47a20 20 0 1 0 14 30 18 18 0 0 1-14-30"/>
  <path d="m51 50 1 4 4 1-4 1-1 4-1-4-4-1 4-1zm147-23 1 3 3 1-3 1-1 3-1-3-3-1 3-1z"/>
  <circle cx="111" cy="35" r="1.2"/><circle cx="81" cy="74" r="1"/><circle cx="209" cy="56" r="1.3"/><circle cx="79" cy="27" r="1"/>
 </g>
 <path d="M0 76 28 82 54 70 105 93 130 81 149 89 180 72 194 78 223 61 240 66V120H0Z" fill="url(#hills)" opacity=".4"/>
 <path d="M0 74 29 87 46 83 75 96 86 94 119 103 147 96 173 98 206 82 214 84 240 72v50H0Z" fill="url(#hills)" opacity=".82"/>
 <path d="M0 89 30 94 78 111 118 114 170 109 192 98 217 94 240 85v36H0Z" fill="var(--ridge)"/>
 <path d="M0 111h240v53H0z" fill="url(#lake)"/>
 <path d="M137 114h34m-21 3h13m-26 4h31m-21 3h13m-11 4h18m-29 6h23m-13 5h8m-5 6h12" stroke="#fff2cb" stroke-width="1.5" stroke-linecap="round"/>
 <path d="M0 100q45 15 91 17l-53 3 29 5-67 7zm240-7-36 15-22 6 58 3Z" fill="var(--shore)"/>
 <g fill="var(--shore)"><path d="m0 70 8 32 4-14 4 16 7-28 6 30 4-9 3 11 5-18 5 22-46-5zm240 0-6 24-4-12-7 19-5-9-5 15 27-4z"/>
 <path d="M75 140q21 2 40-1l-6 5H80z"/><path fill="#fff9e9" d="m94 109-1 29H77z"/><path fill="#ffa563" d="m97 115 1 23h13z"/>
 </g>
 <path stroke="var(--shore)" d="M95 106v35"/><path d="m81 147 24 0m-21 4h9m-1 4h8" stroke="#fff" opacity=".65"/>
 <path d="M0 144 26 147 48 157 86 164H0zm240-19-20 5-29 16-32 8-20 10h101z" fill="var(--shore)"/>
 </svg>`;
}
function themeIcon(){
 return '<span class="theme-icon">'+icon('sun')+icon('moon')+'</span>';
}
function shell(){
 const [theme,nextTheme]=themeLabel();
 const brand='<div class="brand"><svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="currentColor"/><path d="M8 15a8 8 0 1 1 16 0H8Z M6 17h20v3H6zm0 5h13v3H6z" fill="var(--paper)"/></svg><span>每日热点</span></div>';
 const edition=day.date&&['home','grid','rank'].includes(page)?'<button class="compact-issue" data-act="issues" aria-haspopup="dialog" aria-label="切换简报">'+art(day.slot)+'<span>'+esc(day.date.slice(5).split('-').map(Number).join('/'))+' '+(day.slot==='noon'?'午报':'晚报')+'</span>'+icon('down')+'</button>':'';
 const back=page==='search'?'<button class="top-back" data-act="back">'+icon('back')+(history.state?.fromPage && history.state.fromPage!=='home'?'返回':'返回简报')+'</button>':'';
 $('#app').dataset.edition=day.slot||'noon';
 $('#app').innerHTML='<aside><div class="rail-body">'+brand+'<nav>'+nav()+'</nav>'+sideIssues()+'</div>'+horizon()+'</aside>'+
 '<div class="stage" data-page="'+esc(page)+'"><header class="toolbar">'+(back||brand)+edition+'<div class="tools glass">'+(page==='search'?'':'<a aria-label="搜索本期" href="'+issuePath('search')+'">'+icon('search')+'</a>')+'<button data-act="size"></button><button data-act="theme" aria-label="当前'+theme+'，切换到'+nextTheme+'">'+themeIcon()+'</button></div></header><main id="content"></main></div><nav class="bottom glass" aria-label="主要栏目">'+nav()+'</nav>';
}
function preferences(){
 const selected=Brief.labels(prefs);
 return settingsRow('阅读偏好',esc(selected.length?selected[0]+(selected.length>1?' +'+(selected.length-1):''):'选择关注点'),'prefs','prefs');
}
function showPrefs(){
 const chips=(list,kind,selected)=>'<div class="choice-group">'+list.map(t=>'<label><input type="checkbox" name="'+kind+'" value="'+esc(t)+'" '+(selected.includes(t)?'checked':'')+'><span>'+icon('check')+esc(t)+'</span></label>').join('')+'</div>';
 $('#choices').innerHTML='<div class="profile-fields"><label>常住城市<input type="text" id="city" autocomplete="off" maxlength="16" placeholder="选填，如杭州" value="'+esc(prefs.city)+'"></label>'+
 '<label>关注关键词<input type="text" id="keyword" autocomplete="off" maxlength="24" placeholder="如火车票、会计" value="'+esc(prefs.keyword)+'"></label></div>'+
   '<h3>最近在忙什么？<small>合计最多 3 项</small></h3>'+chips(Brief.topics.filter(t=>!Brief.interests.includes(t)),'topic',prefs.topics)+
   '<h3>闲下来想看什么？</h3>'+chips(Brief.interests,'topic',prefs.topics)+
 '<details><summary>身份参考'+(prefs.people.length?' · 已选 '+prefs.people.length:' · 可选')+'</summary>'+chips(names,'role',prefs.people)+'</details>';
 $('#prefs-message').textContent='';
 $('#prefs').showModal();
}
function acceptPrefs(){
 const selected=kind=>Array.from(document.querySelectorAll('#choices [name='+kind+']:checked'),c=>c.value);
 if(selected('topic').length>3){$('#prefs-message').textContent='请保留最想看的 3 项。';return}
 const next=Brief.profile({city:$('#city').value,keyword:$('#keyword').value,topics:selected('topic'),people:selected('role')},names);
 if(!save(profileKey,next)){$('#prefs-message').textContent='无法保存阅读偏好。';return}
 prefs=next;
 $('#prefs').close();
 if(page==='home'){
  const view=query.get('view')==='mine'?'mine':'';
  navigate(issuePath('home',view?{view}:{}),true).then(()=>{window.scrollTo(0,0);$('[data-act=prefs]')?.focus({preventScroll:true})});
 }else{
  $('#content').innerHTML=panel();
  $('[data-act=prefs]')?.focus({preventScroll:true});
 }
 localNotice(Brief.labels(prefs).length?'已按偏好调整首页':'已恢复公共简报');
}
function homeTabs(view, count, matched){
 const entries=[[matched?'为我选 '+count:count===10?'今日十条':'精选 '+count,issuePath(),view===''||view==='original'],
  ['上次以后',issuePath('home',{view:'since'}),view==='since'||view==='diff'],
  ['<span class="related-name"><span>与我</span>相关</span>',issuePath('home',{view:'mine'}),view==='mine']];
 const densityControl='<div class="switch density" data-mode="'+(titlesOnly?'titles':'summary')+'" aria-label="阅读方式">'+[false,true].map(value=>'<button data-density="'+(value?'titles':'summary')+'" aria-pressed="'+(titlesOnly===value)+'">'+(value?'标题':'摘要')+'</button>').join('')+'</div>';
 return '<div class="home-tabs">'+switchLinks(entries,'topics')+'<div class="home-controls"><button class="tune" data-act="prefs" aria-label="调整阅读偏好" title="调整阅读偏好">'+icon('prefs')+'<span>定制简报</span></button>'+ (view==='since'?'':densityControl)+'</div></div>';
}
function stories(){
 const seen=new Set();
 return day.events.filter(e=>{
  if(boardOnly(e)||!(e.story||e.reading_source||e.facts?.length))return false;
  const id=e.reading_key||e.id;
  if(seen.has(id))return false;
  seen.add(id);return true;
 });
}
function selection(){
 const top=topStories();
 const latest=current.key===index.editions[0]?.key;
 const readings=stories();
 const result=Brief.select(top,readings,latest?notices.filter(e=>!isFollowed(e.id)?.done):[],prefs,
  latest?unreadChanges().map(x=>x.e).filter(e=>e.notice||day.events.some(item=>item.id===e.id)):[]);
 if(demo||!Brief.labels(prefs).length){
  result.picked=top;
  result.reasons.clear();
 }
 return result;
}
function home(){
 const requested=query.get('view');
 const view=['mine','since','original'].includes(requested)?requested:requested==='diff'&&day.has_noon?'diff':'';
 const {picked,reasons,related}=selection();
 const top=topStories();
 const isLatest=current.key===index.editions[0].key;
 const note=!isLatest||day.date!==today()?'<p class="issue-status">正在阅读 '+esc(editionDate(day.date))+' '+label(day.slot)+'版'+(!isLatest?' · <a href="'+url('home')+'">查看最新一期</a>':'')+'</p>':'';
 const diffRows=(Array.isArray(day.diff_top)?day.diff_top.map(id=>day.events.find(e=>e.id===id)).filter(Boolean):top).filter(e=>['new','updated'].includes(e.change));
 const rows=view==='diff'?diffRows:view==='mine'?related.map(o=>o.e):view==='original'?top:view==='since'?[]:picked;
 const hero=rows.length>0 && view==='';
 const column=hero&&rows.length>=7&&!titlesOnly;
 const items=rows.map((e,i)=>{
  const reason=view==='mine'?related[i].reason:view==='diff'?(e.change==='new'?'新收录':'有进展'):view===''?reasons.get(e.id):'';
  return newsRow(e,i+1,{lead:hero&&i===0,summary:!titlesOnly,news:true,reason});
 });
 const groups=column?'<div class="front-grid"><div class="first-group">'+items[0]+'<div class="news-sheet supporting">'+items.slice(1,3).join('')+'</div></div><div class="news-sheet second-group">'+items.slice(3).join('')+'</div></div>':
  items.length?'<div class="news-sheet simple-feed'+(hero?' first-group':'')+'">'+items.join('')+'</div>':view==='mine'?'<div class="quiet news-sheet">'+art('reading')+'<div><h2>'+(Brief.labels(prefs).length?'暂时没有符合偏好的事项':'选几件最近关心的事')+'</h2><p>可以按关键词和主题筛选简报。也可以在分类里浏览更多内容。</p><a href="'+issuePath('grid')+'">浏览分类'+icon('next')+'</a></div></div>':empty(view==='diff'?'午间版之后暂无新的要闻。':'本期暂无可读要闻。');
 const heading='<div class="issue-heading">'+art(day.slot)+'<h1>'+label(day.slot)+'简报</h1><time datetime="'+esc(day.date)+'">'+esc(editionDate(day.date))+'</time><span>'+esc(day.updated_at.slice(11,16))+' 更新</span></div>';
 const extra=view==='mine'?'<div class="profile-recap"><button data-act="prefs">'+icon('prefs')+esc(Brief.labels(prefs).join(' · ')||'设置城市和兴趣')+'</button></div>':
  view==='since'||view==='diff'?'<div class="view-guide"><span>'+(view==='diff'?'同日收录对照':'最近读过和关注的事 · 跨期对照')+'</span>'+
  (day.slot==='evening'&&day.has_noon?'<a href="'+issuePath('home',{view:view==='diff'?'since':'diff'})+'">'+(view==='diff'?'按上次阅读':'午后变化')+icon('next')+'</a>':'')+'</div>':
  view==='original'?'<div class="view-guide"><span>本期原始排序</span><a href="'+issuePath()+'">回到推荐顺序</a></div>':'';
 const tail=rows.length?'<div class="brief-end"><a href="'+issuePath('grid')+'">本期全部 '+stories().length+' 条'+icon('next')+'</a><a href="'+issuePath('grid',{view:'notices'})+'">办事指南'+icon('next')+'</a></div>':'';
 return '<div class="briefing '+(titlesOnly?'titles':'summaries')+'">'+heading+note+homeTabs(view,picked.length,related.length)+extra+
  (view==='since'?(changesHTML()+issueProgress()||empty('暂无关注事项有新进展。')):groups)+tail+'</div>';
}
// Respect editorial spaces first. On unspaced Chinese titles prefer word boundaries
// without inserting visible characters into links, search keys or copied headlines.
const titleWords=typeof Intl.Segmenter==='function'?new Intl.Segmenter('zh-CN',{granularity:'word'}):null;
function headline(title,phraseLimit=13){
 const value=String(title||'');
 if(!titleWords||value.length<12)return esc(value);
 if(/\s/.test(value)&&value.split(/\s+/).every(part=>part.length<=phraseLimit))return esc(value);
 return Array.from(titleWords.segment(value),({index,segment,isWordLike})=>{
  const afterName=/(?:局|部|办公室|委员会|大学|政府|银行)$/.test(value.slice(0,index))&&/^[向为将在对从与赴]/.test(segment);
  const breakHere=index>=4 && isWordLike && (segment.length>1||afterName) && !/[“《（「]/.test(value[index-1]);
  return (breakHere?'<wbr>':'')+esc(segment);
 }).join('');
}
function semanticLines(e, shortForm){
 if(!e.leadLines)return headline(e.title,shortForm?12:13);
 return e.leadLines.map((t,i)=>'<span class="lead-line '+(i===1?'last-line':'')+'">'+headline(t)+'</span>').join(' ');
}
function heroArt(name,e){
 return '<span class="lead-art">'+Scenes.render(name,e)+'</span>';
}
function licensedImage(e){
 const media=e.licensed_media;
 if(!media?.license||!media.credit||!media.alt||!/^assets\/news\/[\w/-]+\.(webp|png|jpe?g)$/i.test(media.path||''))return null;
 return { ...media, url:window.V4_MEDIA?.[media.path]||media.path };
}
function readingFigure(e){
 const photoURL=pressPhoto(e);
 if(photoURL)return '<figure class="reading-figure press-photo"><img data-reading-photo src="'+esc(photoURL)+'" alt="'+esc(e.title)+'的公报随附照片" loading="lazy" decoding="async" referrerpolicy="no-referrer">'+
  '<figcaption>公报随附照片 · 香港特区政府新闻处</figcaption></figure>';
 const photo=licensedImage(e);
 if(!photo)return '<figure class="reading-figure">'+heroArt(Scenes.choose(e),e)+'<figcaption>示意图</figcaption></figure>';
 const safe=url=>/^https:\/\//i.test(url||'');
 const credit=safe(photo.credit_url)?'<a href="'+esc(photo.credit_url)+'" target="_blank" rel="noopener noreferrer">'+esc(photo.credit)+'</a>':esc(photo.credit);
 const license=safe(photo.license_url)?'<a href="'+esc(photo.license_url)+'" target="_blank" rel="noopener noreferrer">'+esc(photo.license)+'</a>':esc(photo.license);
 return '<figure class="reading-figure"><img src="'+esc(photo.url)+'" alt="'+esc(photo.alt)+'" loading="lazy" decoding="async"><figcaption>'+credit+' · '+license+'</figcaption></figure>';
}
function pressPhoto(e){
 const photo=e.reading_photos?.find(url=>/^https:\/\/gia\.info\.gov\.hk\/general\/\d{6}\/\d{2}\/P\d{13}_photo_\d+\.(?:jpe?g|png)$/i.test(url));
 return e.reading_credit&&photo?photo:'';
}
function readingCredit(e){
 if(!e.reading_credit)return '';
 return '<p class="original">正文与随附照片取自<a href="https://data.gov.hk/sc-data/dataset/hk-isd-gnmis-gnmis" target="_blank" rel="noopener noreferrer">香港开放数据平台「新闻公报」</a>，相关知识产权归香港特区政府及香港特区政府新闻处所有。<a href="https://data.gov.hk/en/terms-and-conditions" target="_blank" rel="noopener noreferrer">数据使用条款</a></p>';
}
function newsRow(e,i=0,{lead=false,summary=false,news=false,reason=''}={}){
 const s=e.reading_source||e.sources?.[0]||{}, link=detailLink(e), num=i?'<span class="num" aria-hidden="true">'+String(i).padStart(2,'0')+'</span>':'';
 // A few feeds have only a multi-paragraph abstract. Keep the card's first sentence.
 const tag=e.carried?'往期收录':reason;
 const mark=tag?'<span class="reason">'+esc(tag.length>7?'偏好匹配':tag)+'</span>':'';
 const task=e.notice?pendingTask(e,itemFor(e.id)):'';
 const deck=task||(e.notice?e.summary:'')||e.deck||(news?e.summary?.match(/^.*?[。！？]/)?.[0]:'')||e.summary;
 const title=lead?'':e.mobileTitle?'<span class="mobile-title">'+headline(e.mobileTitle)+'</span><span class="desktop-title">'+headline(e.title)+'</span>':headline(e.title);
 const isLead=lead? ' lead':'';
 const body='<div class="news-copy"><h3><a href="'+link+'">'+(lead?'<span class="mobile-title">'+semanticLines(e,true)+'</span><span class="desktop-title">'+semanticLines(e,false)+'</span>':title)+'</a></h3>'+
  (summary&&deck?'<p class="deck">'+mark+(e.deskDeck?'<span class="mobile-deck">'+esc(deck)+'</span><span class="desktop-deck">'+esc(e.deskDeck)+'</span>':esc(deck))+'</p>':'')+
  (!news?'<div class="by"><span>'+esc(e.category)+'</span>'+src(s)+(e.sources.length>1?'<span>等 '+e.sources.length+' 个来源</span>':publicationTime(s,true))+'</div>':'')+'</div>';
 const approved=lead?licensedImage(e):null;
 const press=lead?pressPhoto(e):'';
 const artwork=lead&&summary&&!approved?Scenes.choose(e):'';
 const extra=!summary?'':approved?'<img class="lead-art" alt="" src="'+esc(approved.url)+'">':press?'<img class="lead-art" data-press-lead alt="公报随附照片" src="'+esc(press)+'" referrerpolicy="no-referrer">':lead?heroArt(artwork,e):'';
 const source=lead?'<div class="lead-source">'+num+ (s.url?src(s):esc(s.platform||''))+publicationTime(s,true)+'</div>':'';
 return '<article class="news-row card-link'+isLead+(extra?' has-art':'')+(artwork?' illustrated':'')+'"'+(artwork?' data-art="'+esc(artwork)+'"':'')+' data-event="'+esc(e.id)+'" data-link="'+link+'">'+
  (lead?source:'')+num+body+extra+(lead&&summary?leadActions(e):'')+'<span class="row-arrow">'+icon('next')+'</span></article>';
}
function listing(list,summary=false){
 return list.length?'<div class="news-sheet">'+list.map(e=>newsRow(e,0,{summary})).join('')+'</div>':empty('没有找到相关内容');
}
function searchResults(term, inArchive=false){
 const text=(term||'').trim().toLowerCase();
 if(!text)return '';
 const rows=inArchive?[...archive,...notices]:[...day.events,...notices.filter(e=>!e.ended)];
 const tokens=text.split(/\s+/);
 const filtered=rows.filter(e=>{
  if(boardOnly(e))return false;
  const material=[e.title,e.original,e.category,e.update,e.summary,e.deck,e.excerpt,e.scope,...(e.briefing||[]),...(e.tasks||[]),...(e.history||[]).map(h=>h.update)].join(' ').toLowerCase();
  return tokens.every(token=>material.includes(token));
 });
 const n=Math.max(20,Number(query.get('n'))||20);
 let out='<h2 class="rubric">'+(inArchive?'近五天与指南共 ':'本期与指南共 ')+filtered.length+' 件</h2>';
 if(!filtered.length){
  out+=empty('没有找到相关内容。');
  if(!inArchive)out+='<a class="load" href="'+issuePath('search',{q:term,archive:1})+'">搜索近五天 '+icon('next')+'</a>';
  return out;
 }
 out+=listing(filtered.slice(0,n));
 if(filtered.length>n)out+='<a class="load" href="'+issuePath('search',{n:n+20,q:term,...(inArchive?{archive:1}:{})})+'">加载更多</a>';
 return out;
}
function searchPanelResults(term){
 if(term?.trim())return searchResults(term,query.get('archive')==='1');
 const recent=read(searchHistKey,[]);
 return recent.length?'<h2 class="rubric">最近搜索</h2><div class="filters recent-searches">'+recent.map(t=>'<button data-kw="'+esc(t)+'">'+esc(t)+'</button>').join('')+'<button data-act="clear-hist">清除</button></div>':'';
}
function renderSuggestBox(){
 const box=$('#suggest'); if(!box)return;
 const candidates=topStories();
 const terms=candidates.map(e=>e.title).slice(0,5);
 const options=terms.length?terms:DEFAULT_KEYWORDS;
 box.innerHTML='<h2 class="rubric">'+(terms.length?(query.get('archive')==='1'?'历史推荐':'本期推荐'):'试试这些词')+'</h2><div class="news-sheet">'+
  options.map(t=>'<button class="settings-row" data-kw="'+esc(t)+'"><span>'+esc(t)+'</span>'+icon('next')+'</button>').join('')+'</div>';
 box.hidden=false;
}
function hideSuggestBox(){const box=$('#suggest');if(box)box.hidden=true}
function applyEditorial(data,ref,editorial){
 const patch=editorial?.[ref.key];
 if(patch?.file!==ref.file)return data;
 const ids=new Set(data.events.map(e=>e.id));
 if(!patch.top.every(id=>ids.has(id)))return data;
 return {...data,top:patch.top,progress:patch.progress,events:data.events.map(e=>{
  const entry=patch.events[e.id];
  if(!entry||!e.sources?.some(s=>s.url===entry.source))return e;
  const {source,...fields}=entry;
  return {...e,...fields};
 })};
}
function heading(title,kind){
 return '<div class="page-heading">'+(kind?art(kind):'')+'<h1>'+title+'</h1></div>';
}
function settingsRow(title,value,act,symbol){
 return '<button class="settings-row" data-act="'+act+'"><span>'+icon(symbol)+title+'</span><span>'+value+icon('next')+'</span></button>';
}
function openLink(title,path,value='',symbol=''){
 return '<a class="settings-row" href="'+path+'"><span>'+(symbol?icon(symbol):'')+title+'</span><span>'+value+icon('next')+'</span></a>';
}
function recentPath(entry){
 const params={id:entry.id,date:entry.date};
 if(entry.onlineArchive)params.archive=1;
 if(entry.issue)params.issue=entry.issue;
 return url('detail',params);
}
function userPanel(){
 const recents=recordList(getRecentKey());
 const last=recents[0];
 return heading('我的阅读','reading')+(last?'<h2 class="rubric">继续阅读</h2><div class="news-sheet resume">'+openLink(esc(last.title),recentPath(last),esc(editionDate(last.date)))+'</div>':'')+
 '<div class="library"><section><h2 class="rubric">阅读记录</h2><div class="news-sheet">'+openLink('我的跟进',issuePath('clock'),following.length+' 件','clock')+openLink('稍后读',issuePath('pin'),saved.length+' 篇','pin')+openLink('最近看过',issuePath('recent'),recents.length+' 篇','history')+'</div></section>'+
 '<section><h2 class="rubric">阅读设置</h2><div class="news-sheet">'+preferences()+settingsRow('字号',sizeLabel(),'font-menu','type')+
 '<button class="settings-row" data-act="theme"><span>'+themeIcon()+'外观</span><span><span class="theme-name">'+themeLabel()[0]+'</span>'+icon('next')+'</span></button></div></section></div>';
}
function issueProgress(){
 const curated=day.progress||[];
 const known=new Set(curated.map(e=>e.id));
 const rows=[...curated,...archive.filter(e=>!known.has(e.id)&&hasProgress(e)&&progressDate(e)===day.date).map(e=>({...e,steps:eventSteps(e)}))]
  .filter(e=>e.steps.length>1).sort((a,b)=>String(b.steps.at(-1).date).localeCompare(String(a.steps.at(-1).date)));
 return rows.length?'<section class="issue-progress"><h2 class="rubric">本期有进展</h2>'+rows.map(e=>{
  return '<section class="progress news-sheet"><h2><a href="'+detailLink(e)+'">'+headline(e.title)+icon('next')+'</a></h2>'+timelineMarkup(e.steps,e.title)+'</section>';
  }).join('')+'</section>':'';
}
const categorySymbols={'全部':'grid','时政大事':'building','军事':'shield','社会热点':'people','科技与AI':'chip','财经':'chart','国家政策':'paper','娱乐':'film','体育':'rank','浙江本地':'bridge'};
const platformRanks=[
 ['抖音','https://www.douyin.com/hot'],['微博','https://s.weibo.com/top/summary'],
 ['知乎','https://www.zhihu.com/hot'],['B站','https://www.bilibili.com/v/popular/rank/all'],
 ['百度','https://top.baidu.com/board?tab=realtime']
];
function categoryPanel(){
 const ranks=page==='rank',guides=!ranks&&query.get('view')==='notices';
 const views=switchLinks([['分类浏览',issuePath('grid'),!guides&&!ranks],['办事通知',issuePath('grid',{view:'notices'}),guides],['平台热榜',issuePath('rank'),ranks]],'category-tabs');
 const head=heading('分类','city')+'<div class="category-nav">'+views;
 if(ranks){
  const selected=platformRanks.some(([name])=>name===query.get('cat'))?query.get('cat'):platformRanks[0][0];
  const original=platformRanks.find(([name])=>name===selected)[1];
  const entries=(day.boards?.[selected]||[]).filter(s=>/^https?:\/\//i.test(s.url||''));
  const menu=platformRanks.map(([name])=>'<a '+(name===selected?'aria-current="true" ':'')+'href="'+issuePath('rank',{cat:name})+'">'+esc(name)+'</a>').join('');
  const stamp=entries[0]?.captured_at||day.updated_at;
  const title=selected+' · '+entries.length+' 条'+(entries.length&&stamp?' · 收录 '+stamp.slice(11,16):'');
  const readingByUrl=new Map(day.events.filter(e=>e.reading_source).flatMap(e=>e.sources.map(s=>[s.url,e])));
  const list=entries.length?'<div class="news-sheet">'+entries.map((row,i)=>{
   const story=readingByUrl.get(row.url);
   return '<div class="board-row"><span class="num">'+(row.rank||i+1)+'</span><a href="'+esc(story?detailLink(story):row.url)+'"'+(story?'':' target="_blank" rel="noopener noreferrer"')+'>'+esc(row.title)+icon(story?'next':'arrow')+'</a></div>';
  }).join('')+'</div>':empty('本期暂未获取 '+selected+' 热榜。');
  return head+'<div class="filters platforms">'+menu+'</div></div><section id="category-results"><h2 class="rubric">'+esc(title)+'</h2>'+list+'<a class="load" href="'+original+'" target="_blank" rel="noopener noreferrer">查看平台实时榜单 '+icon('arrow')+'</a></section>';
 }
 const service=day.events.filter(e=>!e.story&&!e.hot_topic&&!e.reading_source);
 const rows=guides?[...service,...notices.filter(e=>!e.ended&&!service.some(r=>r.sources[0].url===e.sources[0].url))]:stories();
 const topics=guides?['全部',...new Set(rows.map(item=>item.category))]:Object.keys(categorySymbols);
 const selected=topics.includes(query.get('cat'))?query.get('cat'):'全部';
 const tabs=topics.map(name=>'<a '+(selected===name?'aria-current="true" ':'')+'href="'+issuePath('grid',{cat:name,...(guides?{view:'notices'}:{})})+'">'+(guides?'':icon(categorySymbols[name]))+esc(name)+'</a>');
 const top=topStories();
 const matched=new Set(top.map(e=>e.reading_key).filter(Boolean));
 const ordered=guides?rows:[...top,...rows.filter(e=>!day.top.includes(e.id)&&!matched.has(e.reading_key))];
 const filtered=ordered.filter(e=>selected==='全部'||selected===e.category);
 const limit=Math.max(10,Math.min(filtered.length,Number.parseInt(query.get('n'),10)||10));
 const content=filtered.length?listing(filtered.slice(0,limit),guides):'<section class="news-sheet category-empty">'+empty('本期暂无该分类的文章。')+'</section>';
 const more=filtered.length>limit?'<a class="load" data-append href="'+issuePath('grid',{cat:selected,n:limit+10,...(guides?{view:'notices'}:{})})+'">加载更多 '+icon('down')+'</a>':'';
 return head+'<div class="filters sections">'+tabs.join('')+'</div></div><div id="category-results"><h2 class="rubric">'+esc(selected)+' · '+filtered.length+' 件事</h2>'+content+more+'</div>';
}
function searchPanel(){
 const term=query.get('q')||'';
 const all=query.get('archive')==='1';
 return heading('搜索','search')+
 '<div class="search-wrap">'+icon('search')+'<input type="search" id="search" placeholder="搜标题或关键词" aria-label="搜索关键词" aria-controls="suggest" value="'+esc(term)+'"></div>'+
 switchLinks([['本期',issuePath('search',term?{q:term}:{}),!all],['近五天',issuePath('search',{archive:1,...(term?{q:term}:{})}),all]])+
 '<div id="suggest" class="suggest-box" hidden></div><div id="search-results">'+searchPanelResults(term)+'</div>';
}
function panel(){
 switch(page){
 case 'home':return home();
 case 'detail':return detail(channel);
 case 'grid':case 'rank':return categoryPanel();
 case 'search':return searchPanel();
 case 'clock':return heading('我的跟进')+followPanel();
 case 'user':return userPanel();
 case 'recent':{
  const entries=read(getRecentKey(),[]);
  const enabled=read('dailyhot-record-enabled',true);
  return heading('最近看过','reading')+'<div class="news-sheet">'+
   '<button class="settings-row" data-act="record" aria-pressed="'+enabled+'"><span>记录阅读</span><span>'+(enabled?'已开启':'已关闭')+'</span></button>'+
   (entries.length?'<button class="settings-row" data-act="clear-recent">清除阅读记录</button>':'')+'</div>'+
   (entries.length?'<div class="news-sheet spaced">'+entries.map(r=>openLink(esc(r.title),recentPath(r),esc(editionDate(r.date)))).join('')+'</div>':empty('暂无阅读记录。'));
 }
 case 'pin':return heading('稍后读','reading')+(saved.length?'<div class="news-sheet">'+saved.map(r=>'<div class="saved-row">'+openLink(esc(r.title),url('detail',{id:r.id,date:r.date,saved:1,issue:r.issue||current.key}),esc(editionDate(r.date)))+'<button data-remove="'+esc(r.id)+'" data-date="'+esc(r.date)+'">移除</button></div>').join('')+'</div>':empty('打开一篇文章，点“稍后读”即可保存。'));
 default:return home();
 }
}
function timelineMarkup(steps,title){
 return '<ol class="event-timeline">'+steps.slice().reverse().map(h=>'<li><time datetime="'+esc(h.date)+'">'+esc(editionDate(h.date))+'</time>'+(h.title&&h.title!==title?'<h3>'+headline(h.title)+'</h3>':'')+'<p>'+esc(h.update||h.summary||h.title)+'</p>'+src({platform:h.platform||'当期来源',url:h.source})+'</li>').join('')+'</ol>';
}
function eventSteps(event){
 const history=(event.history||[]).filter(h=>/^https?:\/\//i.test(h.source||'')&&(h.summary||h.update));
 const rows=history.slice(0,1);
 for(const h of history.slice(1)){
  if(h.update?.trim()&&!rows.some(r=>r.update===h.update||(r.summary||'').includes(h.update))) rows.push(h);
 }
 return rows;
}
function hasProgress(e){return eventSteps(e).length>1}
function progressDate(e){return eventSteps(e).at(-1)?.date||''}
let documentView = null;
const canReadHere = e=> !offline && document.documentElement.dataset.static!=='true' && ['localhost','127.0.0.1'].includes(location.hostname) &&
 ['央视网','新华网','中国政府网','中国军网'].includes(e?.sources?.[0]?.platform);
async function readArticle(e,run){
 if(!canReadHere(e))return;
 if(!day.events.some(row=>row.id===e.id&&row.sources[0].url===e.sources[0].url))return;
 const holder=$('#article-copy');
 if(!holder||holder.hasAttribute('aria-busy'))return;
 const status=holder.querySelector('.read-status')||document.createElement('p');
 status.className='read-status';
 status.setAttribute('role','status');
 status.textContent='正在读取原文…';
 holder.append(status);
 holder.setAttribute('aria-busy','true');
 try{
  const response=await fetch('/api/read?'+new URLSearchParams({issue:current.key,id:e.id}),{signal:AbortSignal.timeout(9000)});
  if(!response.ok)return;
  const doc=await response.json();
  if(run!==revision||doc?.url!==e.sources[0].url||!Array.isArray(doc.blocks)||
    !doc.blocks.some(b=>b?.kind==='text'&&typeof b.text==='string'&&b.text.trim()&&!noise(b.text)))return;
  documentView=doc;
  const content=$('#article-copy');
  if(content){
   const titleFocused=document.activeElement===content.querySelector('h1');
   content.innerHTML=articleCopy(e,doc);
   if(titleFocused)content.querySelector('h1')?.focus({preventScroll:true});
   const offset=positions();
   if(offset&&scrollY===0)window.scrollTo(0,offset);
  }
 }catch{
  // The edition remains readable on older servers and when the source times out.
 }finally{
  holder.removeAttribute('aria-busy');
  if(run===revision&&status.isConnected){
   status.textContent='正文暂时未能载入，可直接打开官网。';
   const retry=document.createElement('button');
   retry.type='button';
   retry.textContent='重新读取';
   retry.onclick=()=>readArticle(e,run);
   status.append(retry);
  }
 }
}

function originalLink(source,video=false,story=''){
 if(!/^https?:\/\//i.test(source.url||''))return '';
 return '<a class="read-at-source" href="'+esc(source.url)+'" target="_blank" rel="noopener noreferrer">'+
  (video?icon('play')+'原站看视频':story?'查看来源':'打开官网')+icon('arrow')+'</a>';
}
function reportHTML(doc,source){
 let n=0;
 return doc.blocks.map(b=>{
  if(b.kind==='image'){
   if(!/^https:\/\/[\w.-]+\.(?:cctvpic\.com|cctv\.com|news\.cn|xinhuanet\.com|81\.cn|gov\.cn)\//i.test(b.src))return '';
   n++;
   const alt=b.alt||source.platform+'报道配图 '+n;
   return '<figure class="article-photo"><button type="button" data-act="zoom" aria-label="放大图片，'+esc(alt)+'"><img loading="lazy" decoding="async" referrerpolicy="no-referrer" src="'+esc(b.src)+'" alt="'+esc(alt)+'">'+
    '<span>'+icon('expand')+'</span></button>'+(b.alt?'<figcaption>'+esc(b.alt)+'</figcaption>':'')+'</figure>';
  }
  if(!b.text||noise(b.text))return '';
  return b.kind==='heading'?'<h2>'+esc(b.text)+'</h2>':'<p>'+esc(b.text)+'</p>';
 }).join('');
}
function articleCopy(e,doc){
 const s=e.reading_source||e.sources?.[0]||{},title=doc?.title||e.title;
 const date=String(s.published||'').slice(0,16);
 const meta='<div class="detail-meta"><div class="by"><span>'+esc(e.category)+'</span><span>'+esc(s.platform)+(doc?'原文':'')+'</span>'+(date?'<time>'+esc(date)+'</time>':'')+'</div>'+originalLink(s,doc?.video,e.story||e.hot_topic)+'</div>';
 const opening=meta+'<h1 tabindex="-1">'+headline(title)+'</h1>';
 if(e.hot_topic){
  if(!e.reading_source||!e.briefing?.length)return opening+'<p class="read-status">这条话题暂未整理出可靠的正文，可在原平台查看讨论。</p>';
  return opening+readingFigure(e)+'<div class="article-prose story-body">'+e.briefing.map(t=>'<p>'+esc(t)+'</p>').join('')+'</div>'+readingCredit(e);
 }
 if(e.story&&e.briefing?.length){
  const paragraphs=['screen','football'].includes(e.story)?e.briefing.slice(0,-1):e.briefing;
  const credit=e.story==='screen'?'<p class="original">作品背景节选自<a href="'+esc(s.url)+'" target="_blank" rel="noopener noreferrer">中文维基百科条目</a>，已转为简体，按 <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a> 共享。</p>':
   e.story==='football'?'<p class="original">比赛数据来自 <a href="https://www.openligadb.de/en/license" target="_blank" rel="noopener noreferrer">OpenLigaDB（ODbL 1.0）</a>。</p>':readingCredit(e);
  return opening+readingFigure(e)+'<div class="article-prose story-body">'+paragraphs.map(t=>'<p>'+esc(t)+'</p>').join('')+'</div>'+credit;
 }
 if(e.facts?.length){
  const rows=e.facts.map(row=>'<div><dt>'+esc(row.label)+'</dt><dd>'+esc(row.text)+'</dd></div>').join('');
  return opening+readingFigure(e)+(e.summary?'<p class="reading-intro">'+esc(e.summary)+'</p>':'')+
   '<div class="article-prose brief-copy"><h2>原文关键信息</h2><dl class="article-facts">'+rows+'</dl></div>';
 }
 if(doc){
  const intro=e.readingNote||(e.ai&&e.deck&&e.deck!==e.summary?e.deck:'');
  const short=doc.blocks.filter(b=>b.kind==='text').map(b=>b.text).join('').length<160;
  const note=intro&&!short?'<div class="quick-take"><strong>'+(e.readingNote?'速读':'AI 摘要')+'</strong><p>'+esc(intro)+'</p></div>':'';
  return opening+note+'<div class="article-prose">'+reportHTML(doc,s)+'</div>';
 }
 const licensed=licensedImage(e);
 const illustration=licensed?'<figure><img src="'+esc(licensed.url)+'" alt="'+esc(licensed.alt)+'" data-licensed-image loading="lazy"><figcaption>'+esc(licensed.credit+' · '+licensed.license)+'</figcaption></figure>':
  e.art?'<figure>'+heroArt(Scenes.choose(e),e)+'</figure>':'';
 const evidence=e.briefing?.length?e.briefing:[];
 const extract=(e.excerpt||'').trim();
 const abstract=e.summary||e.deck||'';
 const extra=extract&&!noise(extract)&&extract!==abstract&&extract!==e.deck;
 const lines=evidence.length?evidence:[abstract].filter(Boolean);
 const onDemand=canReadHere(e)&&day.events.some(row=>row.id===e.id&&row.sources[0].url===s.url);
 const unavailable=!onDemand&&!lines.length&&!extra?'<p class="read-status">本页仅收录标题，请点「打开官网」查看报道。</p>':'';
 const label=e.id.startsWith('public-')?'公告概览':evidence.length?'报道梳理':e.ai?'AI 摘要':e.reviewed?'编辑整理':'来源摘录';
 const attribution=s.platform.startsWith('香港')?'<p class="original">数据来源为香港政府资料一线通，相关知识产权归香港特区政府及'+esc(s.platform)+'所有。</p>':'';
 return opening+unavailable+(boardOnly(e)?'<p class="notice">平台内容，可能含个人观点或未经核实的说法。</p>':'')+
  (lines.length?'<div class="article-prose brief-copy"><h2>'+label+'</h2>'+lines.map(t=>'<p>'+esc(t)+'</p>').join('')+'</div>':'')+
  attribution+illustration+(!evidence.length&&extra?'<h2>来源节选</h2><p>'+esc(extract)+'</p>':'')+
  (e.original&&e.original!==e.title?'<p class="original">原标题　'+esc(e.original)+'</p>':'');
}
function editionGuide(e){
 const rows=selection().picked;
 if(rows.length<2)return '';
 const idx=rows.findIndex(x=>x.id===e.id && x.sources[0]?.url===e.sources[0]?.url);
 const links=rows.map((r,i)=>{
  const label='<span class="num">'+String(i+1).padStart(2,'0')+'</span><span>'+headline(r.title)+'</span>';
  return i===idx?'<li aria-current="true">'+label+'</li>':'<li><a data-next-story href="'+detailLink(r)+'">'+label+'</a></li>';
 });
 const next=rows[idx+1];
 const forward=next?'<a class="read-next news-sheet" data-next-story href="'+detailLink(next)+'"><span>'+(idx<0?'本期必读':'下一条')+'</span><strong>'+esc(next.title)+'</strong>'+icon('next')+'</a>':
 '<a class="read-next news-sheet" href="'+url('home',{issue:current.key})+'">返回本期简报'+icon('next')+'</a>';
 return '<nav class="edition-guide news-sheet" aria-label="本期必读"><div>'+art('noon')+'<strong>'+label(day.slot)+'简报</strong><span>'+esc(editionDate(day.date))+'</span></div><ol>'+links.join('')+'</ol></nav>'+forward;
}
function detail(e){
 if(!e)return '<section class="news-sheet category-empty">'+empty('这条内容已不在简报中。')+'<a href="'+url('home')+'">看最新简报'+icon('next')+'</a></section>';
 const steps=day.progress?.find(r=>r.id===e.id)?.steps||eventSteps(e);
 const fav=saved.some(x=>x.id===e.id&&x.date===day.date);
 const guide=editionGuide(e);
 const canTrack=!boardOnly(e)&&(e.notice||!!latestOf(e.id));
 const open='<div id="article-copy">'+(e.notice?noticeHTML(e):articleCopy(e,documentView))+'</div>';
 const related=e.hot_topic&&e.reading_source?e.sources:e.sources.slice(1);
 const relatedLinks=related.length&&!boardOnly(e)?'<h2>'+(e.hot_topic?'原平台讨论':'其他报道')+'</h2>'+related.map(s=>
  '<div class="by">'+src(s)+(e.hot_topic?'':publicationTime(s))+'</div>').join(''):'';
 return '<div class="reading"><div class="detail-bar"><button data-act="back">'+icon('back')+'返回</button>'+(canTrack?trackButton(e):'')+'<button id="fav" data-act="fav" aria-pressed="'+fav+'">'+icon('pin',fav)+(fav?'已保存':'稍后读')+'</button></div>'+
 '<div class="reading-layout"><article class="detail news-sheet">'+laterNews(e)+open+
 (e.impact?'<h2>与你相关</h2><p>'+esc(e.impact)+'</p>':'')+
 (steps.length>1?'<h2>后续进展</h2>'+timelineMarkup(steps,e.title):'')+
 relatedLinks+'</article>'+guide+'</div></div>';
}
function zoomPhoto(trigger){
 const photos=Array.from(document.querySelectorAll('[data-act=zoom] img'));
 let position=photos.indexOf(trigger.querySelector('img'));
 if(position<0)return;
 const modal=document.createElement('dialog');
 modal.className='photo-viewer';
 modal.setAttribute('aria-label','查看报道配图');
 modal.innerHTML='<img alt="" referrerpolicy="no-referrer"><div><button aria-label="上一张">'+icon('back')+'</button><span aria-live="polite"></span><button aria-label="下一张">'+icon('next')+'</button><button aria-label="关闭大图">'+icon('close')+'</button></div>';
 const [prev,next,close]=modal.querySelectorAll('button');
 function display(delta){
  position+=delta;
  const picture=modal.querySelector('img');
  picture.src=photos[position].src;
  picture.alt=photos[position].alt;
  modal.querySelector('span').textContent=(position+1)+' / '+photos.length;
  prev.disabled=position===0;next.disabled=position===photos.length-1;
 }
 document.body.append(modal);
 prev.onclick=()=>display(-1);
 next.onclick=()=>display(1);
 close.onclick=()=>modal.close();
 modal.onclick=evt=>{if(evt.target===modal)modal.close()};
 modal.onkeydown=evt=>{
  if(evt.key==='ArrowLeft'&&!prev.disabled)display(-1);
  if(evt.key==='ArrowRight'&&!next.disabled)display(1);
 };
 modal.onclose=()=>modal.remove();
 display(0);
 modal.showModal();
}

const legacy=e=>({id:e.id,title:e.title,original:e.title,category:e.category,last_seen:e.date,
 summary:e.summary||'',excerpt:e.content||e.desc||'',sources:[{platform:e.bestName||'收藏记录',url:e.bestUrl||''}],history:[]});

function setupSearchBox(){
 const input=$('#search');
 if(!input)return;
 const box=$('#suggest'), results=$('#search-results');
 let selected=-1;
 function showSuggestions(){
  selected=-1;
  if(!input.value.trim())renderSuggestBox();
 }
 function update(){
  const term=input.value;
  selected=-1;
  if(term.trim())query.set('q',term);
  else query.delete('q');
  query.delete('n');
  history.replaceState(history.state,'','#'+query);
  results.innerHTML=searchPanelResults(term);
  if(term.trim())hideSuggestBox();
  else showSuggestions();
 }
 input.addEventListener('focus',showSuggestions);
 input.addEventListener('click',()=>{if(box.hidden)showSuggestions()});
 input.addEventListener('input',event=>{if(!event.isComposing)update()});
 input.addEventListener('compositionend',update);
 input.addEventListener('keydown',event=>{
  if(event.isComposing)return;
  const options=box.hidden?[]:[...box.querySelectorAll('button')];
  if((event.key==='ArrowDown'||event.key==='ArrowUp')&&options.length){
   event.preventDefault();
   const step=event.key==='ArrowDown'?1:-1;
   selected=selected<0?(step===1?0:options.length-1):(selected+step+options.length)%options.length;
   options.forEach((item,i)=>item.classList.toggle('focused',i===selected));
   options[selected].scrollIntoView({block:'nearest'});
  }else if(event.key==='Enter'){
   if(options[selected])options[selected].click();
   else saveSearchTerm(input.value);
   hideSuggestBox();
  }else if(event.key==='Escape'){
   hideSuggestBox();selected=-1;
  }
 });
}
async function render(){
 $('#toast')?.remove();
 const run=++revision;
 try{
  const q=hash();
  const old=new URLSearchParams(location.search);
  if(!q.get('page')){
   const name=location.pathname.split('/').pop();
   q.set('page',old.get('q')?'search':({'category.html':'grid','detail.html':'detail','archive.html':'clock'}[name]||'home'));
   old.forEach((v,k)=>q.set(k,v));
  }
  let mode=q.get('page');
  if(mode==='clock'&&q.get('view')==='all'){mode='search';q.set('page',mode);q.set('archive','1')}
  const id=q.get('id');
  if(!offline&&(mode==='clock'||mode==='home'||mode==='grid'))storage.delete('index.json');
  index=await json('index.json').catch(error=>{
   if(mode!=='search')throw error;
   return {editions:[]};
  });
  if(!index.editions.length&&mode==='search'){
   if(run!==revision)return;
   current={key:''}; day={events:[],boards:{}}; page=mode; query=q; archive=[];
   showPage();
   return;
  }
  const ref=index.editions.find(r=>r.key===q.get('issue'))||index.editions.find(r=>r.date===(q.get('date')||q.get('day')))||index.editions[0];
  if(!ref)throw Error();
  if(!offline&&(mode==='clock'||mode==='home'||mode==='grid'||(mode==='detail'&&id?.startsWith('notice-'))))storage.delete('notices.json');
  const [raw,editorial,noticeData]=await Promise.all([json(ref.file),json('editorial.json').catch(()=>null),json('notices.json').catch(()=>null)]);
  const date=today();
  const matters=Array.isArray(noticeData)?noticeData.map(n=>Brief.asNotice(n,date)).filter(Boolean):[];
  const data=applyEditorial(raw,ref,editorial);
  if(!ref.updated_at)ref.updated_at=raw.updated_at;
  let rows=[],item,failed=false;
  const needArchive=mode==='clock'||q.get('archive')==='1'||(mode==='detail'&&!id?.startsWith('notice-')&&(ref.key!==index.editions[0].key||q.get('saved')||!data.events.some(e=>e.id===id)))
   ||(mode==='home'&&(following.length||recordList(getRecentKey()).length||q.get('view')==='since'));
  if(index.archive&&needArchive)rows=await json(index.archive).catch(()=>{failed=true;return []});
  if(mode==='detail'){
   item=matters.find(e=>e.id===id);
   if(!item&&!q.get('saved')&&!q.get('archive'))item=data.events.find(e=>e.id===id||e.article_ids?.includes(id));
   if(!item){
    if(q.get('saved')){
     const r=saved.find(s=>s.id===id&&s.date===q.get('date'));
     if(r&&!r.event?.notice)item=readable(r.event||legacy(r));
    }else item=rows.find(e=>e.id===id);
    if(!item&&id&&!demo&&/^(p-|s-|item-)/.test(id)){
     const rec=(await json('legacy.json').catch(()=>({})))[q.get('date')+'|'+id];
     if(rec)item=legacy(rec);
    }
   }
  }
  if(run!==revision)return;
  notices=matters;
  noticeUnavailable=!demo&&!Array.isArray(noticeData);
  archiveUnavailable=failed;
  current=ref;day=data;page=mode;query=q;archive=rows;channel=item;documentView=null;
  showPage();
  if(page==='detail'&&item)readArticle(item,run);
  document.title=(page==='detail'&&item?item.title:$('.stage h1')?.textContent||'简报')+' · 每日热点';
 }catch(err){
  if(run!==revision)return;
  console.warn('无法打开简报',err.name);
  $('#app').innerHTML='<main class="unavailable"><h1>每日热点</h1><p>暂时无法打开简报。</p><button data-act="retry">重试</button> <a href="#page=search">搜索指南</a></main>';
 }
}
function sessionRead(k){try{return sessionStorage.getItem(k)||''}catch{return ''}}
function sessionWrite(k,v){try{sessionStorage.setItem(k,v)}catch{}}
const getRecentKey=()=>offline?'dailyhot-offline-recent':'dailyhot-recent';
function recordVisit(){
 if(page!=='detail'||!channel)return;
 markOpened(channel);
 if(!read('dailyhot-record-enabled',true)||query.get('saved'))return;
 const key=getRecentKey(), previous=recordList(key);
 const prior=previous.find(x=>x.id===channel.id);
 const version=Brief.version(channel);
 const next=prior?.version>version?prior:{id:channel.id,version,title:channel.title,date:day.date,slot:day.slot,issue:current.key,onlineArchive:query.get('archive')==='1'};
 save(key,[next,...previous.filter(row=>row.id!==next.id)].slice(0,20));
}
function showPage(){
 shell();
 $('#content').innerHTML=panel();
 syncSize();
 if(page==='grid'||page==='rank')sessionWrite('view-'+page,location.hash);
 if(page==='grid'&&query.get('view')!=='notices')sessionWrite('view-categories',location.hash);
 setupSearchBox();
 recordVisit();
 if(page==='search'&&!query.get('q'))renderSuggestBox();
 window.scrollTo(0,positions());
 const restore=history.state?.focusEvent;
 if(restore && ['home','grid','rank','clock','search','pin','recent'].includes(page)){
  const anchor=$('[data-event="'+CSS.escape(restore)+'"] h3 a');
  anchor?.focus({preventScroll:true});
 }else if(page==='detail'&&history.state?.fromReader){
  $('#content h1')?.setAttribute('tabindex','-1');
  $('#content h1')?.focus({preventScroll:true});
 }
}
function closePicker(){
 const dialog=$('#picker');
 if(dialog?.open)dialog.close();
}
let pickerTrigger;
function showPicker(type, trigger){
 const dialog=$('#picker');
 if(!dialog.open)pickerTrigger=trigger;
 dialog.className=type==='issues'?'issue-dialog':'font-dialog';
 let body;
 if(type==='issues'){
  const refs=index.editions;
  body='<div class="dialog-heading"><h2 id="picker-title">选择简报</h2><button data-act="close-picker">取消</button></div><div class="issue-options">'+refs.map(ref=>
  '<a href="'+url('home',{issue:ref.key})+'"'+(ref.key===current.key?' aria-current="date"':'')+'>'+art(ref.slot==='noon'?'noon':'evening')+
  '<span><strong>'+esc(editionDate(ref.date))+' · '+label(ref.slot)+'版</strong>'+(ref.updated_at?'<small>'+esc(ref.updated_at.slice(-5))+' 更新</small>':'')+'</span>'+(ref.key===current.key?'<span class="selected-tick">'+icon('check')+'</span>':'')+'</a>').join('')+
  '</div>';
 }else{
  body='<div class="dialog-heading"><h2 id="picker-title">阅读字号</h2><button data-act="close-picker">完成</button></div>'+
  '<div class="switch font-options">'+FONT_LABELS.map((t,i)=>'<button data-level="'+i+'" aria-pressed="'+(i===fontLevel)+'" aria-label="'+FONT_TIPS[i]+'">'+t+'</button>').join('')+'</div><p class="font-preview">今天有哪些新变化？</p>';
 }
 dialog.innerHTML='<div class="picker-handle" aria-hidden="true"></div>'+body;
 if(!dialog.open)dialog.showModal();
}
function setFont(level){
 fontLevel=level;
 save('dailyhot-font-level',level);
 syncSize();
 const setting=$('[data-act="font-menu"]');
 if(setting)setting.lastElementChild.innerHTML=sizeLabel()+icon('next');
}
function localNotice(message,undo){
 $('#toast')?.remove();
 const node=document.createElement('div');
 node.id='toast';node.className='toast glass';
 const announcement=document.createElement('span');
 announcement.setAttribute('role','status');announcement.textContent=message;node.append(announcement);
 if(undo){
  const button=document.createElement('button');
  button.textContent='撤销';button.onclick=()=>{node.remove();undo()};node.append(button);
 }
 document.body.append(node);
 const dismiss=()=>node.remove();
 const timer=setTimeout(dismiss,undo?3500:2800);
 if(undo){
  node.onfocusin=()=>clearTimeout(timer);
  node.onfocusout=dismiss;
 }
}
function removeSaved(btn){
 const ix=saved.findIndex(e=>e.id===btn.dataset.remove&&e.date===btn.dataset.date);
 if(ix<0)return;
 const old=saved[ix],next=saved.filter((_,i)=>i!==ix);
 if(!save(favKey,next))return localNotice('无法移除，请检查浏览器空间');
 saved=next;$('#content').innerHTML=panel();
 $('#content h1')?.setAttribute('tabindex','-1');$('#content h1')?.focus({preventScroll:true});
 localNotice('已移除',()=>{
  const list=read(favKey,[]);
  if(list.some(r=>r.id===old.id && r.date===old.date))return;
  list.splice(ix,0,old);
  if(!save(favKey,list))return localNotice('无法恢复，请检查浏览器空间');
  saved=list;
  if(page==='pin'||page==='user')$('#content').innerHTML=panel();
  localNotice('已恢复');
 });
}
function chooseDensity(value){
 const anchor=[...document.querySelectorAll('.news-row[data-event]')].find(row=>row.getBoundingClientRect().bottom>($('header')?.offsetHeight||0)+52);
 const offset=anchor?.getBoundingClientRect().top;
 titlesOnly=value;
 save('dailyhot-titles-only',value);
 const fresh=document.createElement('template');
 fresh.innerHTML=panel();
 const briefing=$('.briefing'), tabs=$('.home-tabs');
 const density=tabs.querySelector('.density');
 briefing.className=fresh.content.querySelector('.briefing').className;
 while(tabs.nextElementSibling)tabs.nextElementSibling.remove();
 const after=[...fresh.content.querySelector('.briefing').children];
 briefing.append(...after.slice(after.findIndex(node=>node.classList.contains('home-tabs'))+1));
 density.dataset.mode=value?'titles':'summary';
 density.querySelectorAll('button').forEach(button=>{
  button.setAttribute('aria-pressed',String(button.dataset.density===density.dataset.mode));
 });
 const replacement=anchor&&$('[data-event="'+CSS.escape(anchor.dataset.event)+'"]');
 if(scrollY>60&&replacement)window.scrollBy(0,replacement.getBoundingClientRect().top-offset);
 $('[data-density="'+(value?'titles':'summary')+'"]')?.focus({preventScroll:true});
}
let toneTimer,themeTransition;
function toggleTheme(){
 // Keep the current DOM, including search selection, decoded photos and scroll position.
 const root=document.documentElement;
 const apply=()=>{
  const next=root.dataset.theme==='dark'?'light':'dark';
  root.dataset.theme=next;
  try{localStorage.setItem('dailyhot-theme',next)}catch{}
  const [theme,nextTheme]=themeLabel();
  $('header [data-act=theme]')?.setAttribute('aria-label','当前'+theme+'，切换到'+nextTheme);
  const setting=$('.theme-name');
  if(setting)setting.textContent=theme;
 };
 themeTransition?.skipTransition();
 root.classList.remove('show-live-page');
 if(!matchMedia('(prefers-reduced-motion: no-preference)').matches)return apply();
 if(!document.startViewTransition){
  root.classList.add('change-tone');
  clearTimeout(toneTimer);
  toneTimer=setTimeout(()=>root.classList.remove('change-tone'),300);
  return apply();
 }
 // Capture only the outgoing palette. The new page stays live under the mask
 // so readers can tap again, open an article or scroll during the reveal.
 const transition=document.startViewTransition(()=>{
  root.classList.add('show-live-page');
  apply();
 });
 themeTransition=transition;
 transition.finished.finally(()=>{
  if(themeTransition!==transition)return;
  root.classList.remove('show-live-page');
  themeTransition=null;
 });
}
// Only the selection travels between tabs. Leave the labels and news at rest.
function indicatorMove(link,event){
 if(!event.detail || !matchMedia('(prefers-reduced-motion: no-preference)').matches)return;
 const group=link.closest('aside nav')?'aside nav':link.closest('.bottom')?'.bottom':link.closest('.topics')?'.topics':null;
 if(!group)return;
 const selector=group+' [aria-current]';
 const from=$(selector);
 if(!from||from===link)return;
 const dx=from.offsetLeft-link.offsetLeft,dy=from.offsetTop-link.offsetTop;
 return ()=>{
  const current=$(selector);
  const indicator=current?.querySelector('.indicator');
  if(!indicator||current.getAttribute('href')!==link.getAttribute('href'))return;
  indicator.animate?.([{transform:'translate('+dx+'px,'+dy+'px)'},{transform:'none'}],
   {duration:200,easing:getComputedStyle(current).getPropertyValue('--ease').trim()});
 };
}
function markReturn(id){
 if(id)history.replaceState({...history.state,focusEvent:id},'');
}
document.addEventListener('click',event=>{
 const target=event.target;
 const modified=event.ctrlKey||event.metaKey||event.shiftKey||event.altKey;
 if(target===$('#picker')){
  const rect=target.getBoundingClientRect();
  if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)closePicker();
  return;
 }
 const suggestion=target.closest('[data-kw]');
 if(suggestion){
  const next=new URLSearchParams(query);
  const term=suggestion.dataset.kw;
  next.set('q',term);next.delete('n');
  saveSearchTerm(term);
  navigate('#'+next,true);
  return;
 }
 const a=target.closest('a[href^="#"]');
 if(a&&!modified){
  event.preventDefault();
  if(window.getSelection()?.isCollapsed===false&&a.closest('.card-link'))return;
  const href=a.getAttribute('href');
  if(a.hasAttribute('data-next-story')){
   navigate(href,true);
   window.scrollTo(0,0);
   return;
  }
  if(a.hasAttribute('data-append')){
   const oldCount=document.querySelectorAll('#category-results article').length;
   const previousScroll=scrollY;
   history.replaceState(history.state,'',href);
   query=hash();sessionWrite('view-grid',href);sessionWrite('view-categories',href);
   const holder=document.createElement('div');holder.innerHTML=categoryPanel();
   $('#category-results').replaceWith(holder.querySelector('#category-results'));
   window.scrollTo(0,previousScroll);
   document.querySelectorAll('#category-results article h3 a')[oldCount]?.focus({preventScroll:true});
   return;
  }
  markReturn(a.closest('.card-link')?.dataset.event);
  closePicker();
  const next=new URLSearchParams(href.slice(1)).get('page');
  const move=indicatorMove(a,event);
  navigate(href,page==='search'&&next==='search',next==='grid'||next==='rank').then(move);
  return;
 }
 const row=target.closest('article.card-link');
 if(row&&!modified&&!target.closest('a,button,summary,input,label')&&window.getSelection()?.isCollapsed!==false){
  markReturn(row.dataset.event);navigate(row.dataset.link);return;
 }
 const btn=target.closest('button');
 if(!btn)return;
 if(btn.dataset.density){chooseDensity(btn.dataset.density==='titles');return;}
 if(btn.dataset.level!==undefined){setFont(Number(btn.dataset.level));showPicker('font',pickerTrigger);$('#picker [aria-pressed=true]')?.focus();return;}
 if(btn.dataset.remove){removeSaved(btn);return;}
 if(btn.matches('[data-archive-id],[data-unfollow],[data-drop-task],[data-restore-task],[data-seen],[data-compare]')){manageFollow(btn);return}
 if(btn.dataset.act==='follow'||btn.dataset.act==='todo'){
  const eventId=btn.closest('[data-event]')?.dataset.event;
  const story=eventId?day.events.find(item=>item.id===eventId)||latestOf(eventId):channel;
  if(story)btn.dataset.act==='follow'?updateFollow(story):addTodo(story);
  return;
 }
 switch(btn.dataset.act){
 case 'zoom':zoomPhoto(btn);break;
 case 'theme':toggleTheme();break;
 case 'retry':refresh();break;
 case 'issues': showPicker('issues',btn);break;
 case 'font-menu':showPicker('font',btn);break;
 case 'close-picker':closePicker();break;
 case 'clear-hist':
  clearSearchHist();$('#search-results').innerHTML=searchPanelResults(query.get('q')||'');break;
 case 'size':setFont((fontLevel+1)%3);break;
 case 'prefs':showPrefs();break;
 case 'close-prefs':$('#prefs').close();break;
 case 'clear':
  $('#choices').querySelectorAll('input').forEach(c=>{if(c.type==='checkbox')c.checked=false;else c.value=''});
  $('#prefs-message').textContent='保存后恢复公共简报。';
  break;
 case 'accept':acceptPrefs();break;
 case 'back':
  remember();
  if(history.state?.fromReader)history.back();
  else navigate(issuePath('home',{...(current.key?{issue:current.key}:{})}),true);
  break;
 case 'record':{
  const on=read('dailyhot-record-enabled',true);
  if(!save('dailyhot-record-enabled',!on))return localNotice('无法保存阅读设置');
  btn.setAttribute('aria-pressed',!on);
  btn.lastElementChild.textContent=on?'已关闭':'已开启';
  break;
 }
 case 'clear-recent':
  if(!save(getRecentKey(),[]))return localNotice('无法清除阅读记录');
  $('#content').innerHTML=panel();localNotice('已清除阅读记录');break;
 case 'fav':{
  const found=saved.some(x=>x.id===channel.id&&x.date===day.date);
  const next=found?saved.filter(x=>x.id!==channel.id||x.date!==day.date):[{id:channel.id,date:day.date,issue:current.key,title:channel.title,event:channel},...saved];
  if(!save(favKey,next))return localNotice('保存失败，请检查浏览器空间');
  saved=next;btn.setAttribute('aria-pressed',!found);
  btn.innerHTML=icon('pin',!found)+(!found?'已保存':'稍后读');break;
 }
 }
});
$('#prefs form').addEventListener('submit',event=>{event.preventDefault();acceptPrefs()});
document.addEventListener('change',event=>{
 const input=event.target;
 if(input.matches('[data-task]'))toggleTask(input);
 if(input.matches('#choices [name=topic]')){
  const over=document.querySelectorAll('#choices [name=topic]:checked').length>3;
  if(over)input.checked=false;
  $('#prefs-message').textContent=over?'最多可以选 3 项。先取消一项再添加。':'';
 }
});
$('#picker').addEventListener('close',()=>{if(pickerTrigger?.isConnected)pickerTrigger.focus({preventScroll:true})});
$('#picker').addEventListener('pointerdown',event=>{
 if(!event.target.closest('.picker-handle')||event.pointerType==='mouse')return;
 const start=event.clientY;
 const handle=event.target;
 handle.setPointerCapture(event.pointerId);
 handle.addEventListener('pointerup',up=>{if(up.clientY-start>52)closePicker()},{once:true});
});
document.addEventListener('error',event=>{
 if(event.target.matches?.('[data-reading-photo]')&&channel){
  event.target.closest('figure').outerHTML='<figure class="reading-figure">'+heroArt(Scenes.choose(channel),channel)+'<figcaption>示意图</figcaption></figure>';
  return;
 }
 if(event.target.matches?.('[data-press-lead]')){
  const row=event.target.closest('[data-event]');
  const story=day.events.find(e=>e.id===row?.dataset.event);
  if(story){event.target.outerHTML=heroArt(Scenes.choose(story),story);return}
 }
 if(event.target.matches?.('.article-photo img'))event.target.closest('figure')?.remove();
 if(event.target.matches?.('[data-licensed-image]'))event.target.closest('figure')?.remove();
 if(event.target.matches?.('.lead-art img,img.lead-art')){
  const row=event.target.closest('.lead');
  row?.classList.remove('has-art');
  (event.target.closest('.lead-art')||event.target).remove();
 }
},true);

history.scrollRestoration='manual';
window.addEventListener('popstate',()=>{closePicker();$('.photo-viewer')?.close();render()});
window.addEventListener('pagehide',remember);
window.addEventListener('storage',event=>{
 if(event.key===watchKey){following=recordList(watchKey);$('#toast')?.remove()}
 else if(event.key===profileKey)prefs=Brief.profile(read(profileKey,null),names);
 else return;
 if($('#prefs').open||$('#picker').open||!current)return;
 if(['home','clock','user','grid'].includes(page)){remember();render()}
 if(page==='detail'&&channel){
  const follow=$('[data-act=follow]');
  if(follow)follow.outerHTML=trackButton(channel);
  if(channel.notice)refreshTasks(channel);
 }
});
async function refresh(){
 if(!demo){
  storage.clear();
  statusInfo=await json('status.json').catch(()=>null);
 }
 await render();
}
if(!offline&&location.protocol!=='file:')setInterval(async()=>{
 if(document.hidden||page!=='home'||$('#prefs').open||$('#picker').open||!current)return;
 try{
  storage.delete('index.json');
  const next=await json('index.json');
  storage.delete('status.json');
  const status=await json('status.json').catch(()=>null);
  if((next.editions[0]?.file!==index.editions[0]?.file || status?.at!==statusInfo?.at || status?.ok!==statusInfo?.ok) && page==='home'&&!$('#prefs').open&&!$('#picker').open){
   remember();refresh();
  }
 }catch{}
},60000);
document.addEventListener('visibilitychange',()=>{
 if(!offline&&location.protocol!=='file:'&&!document.hidden&&current&&page==='home'&&!$('#prefs').open&&!$('#picker').open){remember();refresh()}
});
if(location.protocol==='file:'&&!offline){
 $('#app').innerHTML='<main class="unavailable"><h1>每日热点</h1><p>请双击项目里的 start.bat 启动每日热点。</p><a href="http://127.0.0.1:8765/">打开本机简报</a></main>';
}else refresh();
