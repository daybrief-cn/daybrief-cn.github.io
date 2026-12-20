'use strict';
// Explicit follows survive clearing passive history. The device never sends these choices.
function recordList(key){
 const data=read(key,[]);
 return Array.isArray(data)?data.filter(x=>typeof x?.id==='string'&&typeof x.title==='string'):[];
}
function latestOf(id){
 return notices.find(e=>e.id===id)||archive.find(e=>e.id===id)||day.events.find(e=>e.id===id);
}
// V5 stored a followed item and its checked steps in one record. Keep its
// storage key and treat old check marks as an explicit todo, without migrating.
function itemFor(id){return following.find(r=>r.id===id)}
function isFollowed(id){
 const row=itemFor(id);
 return row?.watch===false?undefined:row;
}
function hasTodo(row){return row?.todo??Boolean(row?.tasks?.length)}
function followEntry(e){
 return {id:e.id,title:e.title,version:Brief.version(e),date:e.last_seen||day.date,done:false,tasks:[]};
}
function replaceFollows(next){
 if(!save(watchKey,next)){localNotice('无法保存，请检查浏览器存储空间');return false}
 following=next;
 return true;
}
function putItem(id,row){
 const rest=following.filter(r=>r.id!==id);
 if(!row||(row.watch===false&&!hasTodo(row)))return replaceFollows(rest);
 const pos=following.findIndex(r=>r.id===id);
 rest.splice(pos<0?0:pos,0,row);
 return replaceFollows(rest);
}
function changeFor(row){
 const e=latestOf(row.id);
 return {e,row,diff:Brief.differences(e,row.version)};
}
function unreadChanges(){
 const seen=new Set();
 const records=following.filter(r=>r.watch!==false).concat(read('dailyhot-record-enabled',true)?recordList(getRecentKey()):[]);
 return records.filter(r=>{
  if(seen.has(r.id))return false;
  seen.add(r.id);
  return !r.done;
 }).map(changeFor).filter(x=>x.diff.length&&!x.e.ended)
   .sort((a,b)=>Brief.stamp(b.diff.at(-1)).localeCompare(Brief.stamp(a.diff.at(-1))));
}
function pendingTask(e,row){
 if(!e?.notice||e.ended||!hasTodo(row))return '';
 const retained=Brief.retainedTasks(e,row);
 return e.tasks.find(t=>!retained.includes(t))||'';
}
function canAdd(e){return e?.notice&&!e.ended&&e.tasks.length&&e.scope&&e.sources[0]?.url}
function trackButton(e){
 const enabled=!!isFollowed(e.id);
 return '<button data-act="follow" aria-pressed="'+enabled+'">'+icon(enabled?'check':'clock')+(enabled?'已关注':'关注此事')+'</button>';
}
function todoButton(e){
 if(!canAdd(e))return '';
 const added=hasTodo(itemFor(e.id));
 return '<button class="todo-action" data-act="todo" aria-pressed="'+added+'">'+(added?'移除待办':'加入待办')+'</button>';
}
function leadActions(e){
 if(boardOnly(e))return '';
 return '<div class="lead-actions">'+trackButton(e)+todoButton(e)+'</div>';
}
function refreshItem(id,focus){
 if(page==='clock'){
  const pastOpen=$('#past-tasks')?.open;
  const expanded=[...document.querySelectorAll('.following [data-compare][aria-expanded=true]')].map(b=>b.dataset.compare);
  $('#content').innerHTML=panel();
  if(pastOpen&&$('#past-tasks'))$('#past-tasks').open=true;
  for(const key of expanded){
   const btn=$('[data-compare="'+CSS.escape(key)+'"]');
   if(btn)manageFollow(btn);
  }
 }else if(page==='detail'&&channel?.id===id){
  const btn=$('[data-act=follow]');
  if(btn)btn.outerHTML=trackButton(channel);
  if(channel.notice)refreshTasks(channel);
 }else if(page==='home'){
  const row=$('.lead[data-event="'+CSS.escape(id)+'"]');
  const e=day.events.find(r=>r.id===id)||latestOf(id);
  const actions=row?.querySelector('.lead-actions');
  if(actions&&e){
   actions.outerHTML=leadActions(e);
   const deck=row.querySelector('.deck');
   if(deck&&e.notice)deck.lastChild.textContent=pendingTask(e,itemFor(id))||e.summary;
  }
 }
 if(focus)$(focus)?.focus({preventScroll:true});
}
function commitItem(id,next,message,focus){
 const previous=itemFor(id);
 if(!putItem(id,next))return false;
 refreshItem(id,focus);
 localNotice(message,()=>{
  if(putItem(id,previous))refreshItem(id,focus);
 });
 return true;
}
function updateFollow(e){
 const old=itemFor(e.id);
 if(isFollowed(e.id))return cancelWatch(old);
 const row={...old,...followEntry(e),watch:true,tasks:old?.tasks||[],taskVersion:old?.taskVersion??old?.version??Brief.version(e)};
 commitItem(e.id,row,'已加入「我的跟进」','[data-act=follow]');
}
function cancelWatch(row){
 commitItem(row.id,{...row,watch:false,done:false},'已取消关注','[data-act=follow]');
}
function markOpened(e){
 const row=isFollowed(e.id);
 if(!row||row.version>=Brief.version(e)||row.done)return;
 // Reading a new version never silently re-checks a changed instruction.
 putItem(e.id,{...row,taskVersion:row.taskVersion??row.version,title:e.title,version:Brief.version(e),date:e.last_seen||day.date});
}
function addTodo(e){
 if(!canAdd(e))return;
 const row=itemFor(e.id)||{...followEntry(e),watch:false};
 if(hasTodo(row))return removeTodo(row);
 commitItem(e.id,{...row,todo:true,tasks:[],taskVersion:Brief.version(e)},'已加入「我的待办」','[data-act=todo]');
}
function removeTodo(row){
 commitItem(row.id,{...row,todo:false,tasks:[]},'已移除待办','[data-act=todo]');
}
function noticeHTML(e){
 const last=e.versions.at(-1);
 const versions=e.versions.slice().reverse().map((v,i)=>
  '<li><time>'+esc(v.date)+'</time>'+src({platform:v.publisher,url:v.url})+
  (i?'<p>'+esc(v.summary)+'</p>'+(v.tasks.length?'<details><summary>当时的步骤</summary>'+v.tasks.map(t=>'<p>'+esc(t)+'</p>').join('')+'</details>':''):'<span class="current-source">当前版本</span>')+'</li>').join('');
 return '<div class="detail-meta"><div class="by"><span class="notelabel">'+(e.ended?'已结束':'办事通知')+'</span><span>'+esc(last.date)+' 发布</span></div>'+originalLink(e.sources[0])+'</div>'+
  '<h1 tabindex="-1">'+headline(e.title)+'</h1><p class="scope">'+icon('people')+esc(e.scope)+'</p>'+
  '<p>'+esc(e.summary)+'</p>'+(last.change?'<div class="status-strip"><strong>本次变化</strong><p>'+esc(last.change)+'</p>'+(last.same?'<p>'+esc(last.same)+'</p>':'')+'</div>':'')+'<div id="tasks">'+tasksHTML(e)+'</div>'+
  '<h2>通知与依据</h2><ol class="event-timeline notice-trail">'+versions+'</ol>'+
  '<p class="fineprint">根据公开通知整理。'+(e.until?'跟进至 '+esc(e.until)+'。':'')+'办理条件与时间以主管单位最新原文为准。</p>';
}
function tasksHTML(e){
 const row=itemFor(e.id);
 if(e.ended)return '<p class="status-strip">此事项的跟进期已结束，保留记录供回看。</p>';
 if(!canAdd(e))return '';
 const added=hasTodo(row),retained=Brief.retainedTasks(e,row);
 const checked=retained.length;
 const changed=added&&row.tasks?.length>checked;
 const next=pendingTask(e,row);
 return '<section class="task-list"><div class="task-count"><strong>'+(added?(next?'我的待办':'已勾完')+' · '+checked+' / '+e.tasks.length:'办理步骤')+'</strong>'+todoButton(e)+'</div>'+
 (added?'<progress max="'+e.tasks.length+'" value="'+checked+'" aria-label="已完成步骤"></progress>':'')+
 (changed?'<p class="recheck">通知中的步骤有调整，已保留 '+checked+' 步。请对照原文确认。</p>':'')+
 e.tasks.map((task,i)=>added?'<label><input type="checkbox" data-task="'+i+'" '+(retained.includes(task)?'checked':'')+
 '><span>'+(task===next?'<b>下一步</b>':'')+esc(task)+'</span></label>':'<p class="task-step"><b>'+(i+1)+'</b>'+esc(task)+'</p>').join('')+
 '<small>'+(added?'勾选只记录本机进度，办理结果请到官方平台核对。':'加入待办后可逐步勾选。只想看后续，点「关注此事」。')+'</small></section>';
}
function refreshTasks(e){
 const holder=$('#tasks');
 if(holder)holder.innerHTML=tasksHTML(e);
}
function toggleTask(input){
 const id=input.dataset.matter||channel?.id;
 const e=latestOf(id),row=itemFor(id);
 const task=e?.tasks?.[Number(input.dataset.task)];
 if(!task||!hasTodo(row)||e.ended){input.checked=!input.checked;return}
 const marked=new Set(Brief.retainedTasks(e,row));
 if(input.checked)marked.add(task);else marked.delete(task);
 const selector=page==='clock'?'[data-matter="'+CSS.escape(id)+'"]':'[data-task="'+input.dataset.task+'"]';
 const next={...row,todo:true,taskVersion:Brief.version(e),tasks:[...marked]};
 const message=!input.checked?'已恢复这一步':marked.size===e.tasks.length?'已勾完，请核对办理结果':'已勾选一步';
 if(!commitItem(id,next,message,selector))input.checked=!input.checked;
}
function comparison(e,row,diff){
 const prior=e.notice?e.versions[row.version-1]:e.history?.find(step=>Brief.stamp(step)===row.version);
 const before=prior?.summary||row.title;
 const when=h=>esc(h.date)+(h.slot?' '+label(h.slot):'');
 const link=h=>h?src({platform:h.publisher||h.platform||'查看出处',url:h.url||h.source}):'';
 const steps=diff.slice().reverse().map(h=>'<p><b>'+when(h)+'</b>'+esc(h.change||h.update)+' '+link(h)+'</p>'+
   (h.same?'<p>保持不变 · '+esc(h.same)+'</p>':'')).join('');
 return '<section class="comparison"><div><small>上次看到'+(prior?' · '+when(prior):'')+'</small><p>'+esc(before)+' '+link(prior)+'</p></div>'+
   '<div><small>这次新增</small>'+steps+'</div></section>';
}
function changesHTML(){
 const changes=unreadChanges();
 const content=changes.map(({row,e,diff})=>'<article class="news-sheet change-card"><div><strong>'+esc(e.notice?'通知更新':'报道进展')+' · '+diff.length+
  ' 项变化</strong><a href="'+latestLink(e)+'">查看详情'+icon('next')+'</a></div><h3><a href="'+latestLink(e)+'">'+headline(e.title)+'</a></h3>'+
  comparison(e,row,diff)+'</article>').join('');
 const warning=followWarning();
 const action='<a href="'+issuePath('clock')+'">我的跟进'+icon('next')+'</a>';
 return '<div class="change-list">'+warning+(changes.length?content+'<div class="view-guide"><span>打开详情后标记为已读</span>'+action+'</div>':
  '<div class="quiet news-sheet">'+art('reading')+'<div><h2>'+(warning?'部分内容暂时无法对照':'上次以后，暂无新变化')+'</h2>'+
  '<p>这里对照你关注或最近读过的版本。仅换标题或转载不会计入进展。</p>'+action+'</div></div>')+'</div>';
}
function followWarning(){
 return noticeUnavailable||archiveUnavailable?'<p class="hint">'+(noticeUnavailable?'部分通知暂时无法读取。':'')+(archiveUnavailable?'新闻档案暂时无法读取。':'')+'请稍后重新载入。</p>':'';
}
function latestLink(e){
 if(e.notice)return url('detail',{id:e.id});
 const ref=index.editions.find(r=>r.key===Brief.version(e))||index.editions[0];
 return url('detail',{id:e.id,archive:1,issue:ref?.key||''});
}
function followPanel(){
 const fresh=[],todos=[],waiting=[],finished=[];
 const removeWatch=id=>'<button data-unfollow="'+esc(id)+'">取消关注</button>';
 const removeTask=id=>'<button data-drop-task="'+esc(id)+'">移除待办</button>';
 const title=(row,e)=>e?'<a href="'+latestLink(e)+'">'+headline(e.title)+'</a>':headline(row.title);
 const entry=(row,e,action,prefix='')=>'<div class="follow-row"><div>'+prefix+title(row,e)+'</div><div class="follow-tools">'+action+'</div></div>';
 for(const row of following){
  const {e,diff}=changeFor(row);
  const id=esc(row.id),watch=row.watch!==false,todo=hasTodo(row);
  if(e?.ended||!e){
   finished.push(entry(row,e,(watch?removeWatch(row.id):'')+(todo?removeTask(row.id):''),'<small>'+(e?'已结束':'来源暂时不可用')+'</small>'));
   continue;
  }
  if(watch){
   if(row.done)finished.push(entry(row,e,'<button data-archive-id="'+id+'">恢复关注</button>'+removeWatch(row.id),'<small>已归档</small>'));
   else if(diff.length)fresh.push({row,e,diff});
   else waiting.push(entry(row,e,removeWatch(row.id)));
  }
  if(!todo)continue;
  const next=pendingTask(e,row);
  if(!next){
   const restore=e.tasks.length?'<button data-restore-task="'+id+'">恢复待办</button>':'';
   finished.push(entry(row,e,restore+removeTask(row.id),'<small>'+(restore?'已勾完':'当前无步骤')+'</small>'));
   continue;
  }
  const checked=Brief.retainedTasks(e,row).length;
  const changed=row.tasks?.length>checked;
  // Only use dates explicitly written in the next step as deadlines.
  const timed=next.match(/^((?:\d{4}\s*年\s*)?\d{1,2}\s*月\s*\d{1,2}\s*日\s*(?:\d{1,2}[:：]\d{2}\s*)?(?:前|起|截止))\s*(.+)$/);
  const when=timed?timed[1]:e.until?'跟进至 '+editionDate(e.until):'待办理';
  todos.push({until:e.until||'9999',body:'<div class="todo-row"><div class="todo-meta"><strong>'+esc(when)+
   '</strong><small>'+esc(e.sources[0].platform)+'</small></div><div><a class="todo-title" href="'+latestLink(e)+'">'+headline(e.title)+'</a>'+
   '<label><input type="checkbox" data-task="'+e.tasks.indexOf(next)+'" data-matter="'+id+'" aria-label="'+esc(next)+'"><span>'+esc(timed?timed[2]:next)+'</span></label>'+
   '<small>'+(changed?'步骤有调整，请核对原文 · ':'')+'已勾选 '+checked+' / '+e.tasks.length+'</small></div>'+
   '<div class="follow-tools"><a href="'+latestLink(e)+'">看通知</a>'+removeTask(row.id)+'</div></div>'});
 }
 const updated=fresh.sort((a,b)=>Brief.stamp(b.diff.at(-1)).localeCompare(Brief.stamp(a.diff.at(-1)))).map(({row,e,diff},i)=>{
  const h=diff.at(-1),id=esc(row.id);
  return '<article class="follow-update news-sheet"><div><div class="update-meta"><strong>有变化</strong><span>'+esc(h.publisher||e.sources?.[0]?.platform||'报道')+' · '+esc(h.date)+'</span></div>'+
   '<h2>'+title(row,e)+'</h2><p>'+esc(h.change||h.update)+'</p>'+(h.same?'<p class="unchanged">'+esc(h.same)+'</p>':'')+
   '<div class="follow-tools"><button data-compare="'+id+'" aria-expanded="false" aria-controls="compare-'+id+'">对照两版</button>'+
   '<button data-seen="'+id+'">知道了</button>'+removeWatch(row.id)+'</div></div>'+
   (i?'':Scenes.render(Scenes.choose(e),e))+'<div id="compare-'+id+'" hidden>'+comparison(e,row,diff)+'</div></article>';
 }).join('');
 const group=(name,rows)=>rows.length?'<section><h2 class="rubric">'+name+'</h2><div class="news-sheet">'+rows.join('')+'</div></section>':'';
 const emptyState='<section class="follow-empty news-sheet"><svg viewBox="0 0 164 88" aria-hidden="true"><circle cx="105" cy="29" r="26" fill="var(--selected)"/><path d="M0 62Q33 53 62 62T134 63L164 58" fill="none" stroke="var(--accent)" stroke-width="2"/><path d="M40 57H111L93 70H59Z" fill="var(--accent)"/><path d="M77 52L73 8 44 52Z" fill="var(--accent)"/><path d="M80 17V52H108Z" fill="var(--warm)"/><path d="M77 77h49m-61 7h26M13 32q6-3 11 3 0-6 8-7" fill="none" stroke="var(--muted)" stroke-width="2.2"/></svg><h2>还没有关注的事</h2><p>想看后续，点「关注此事」。需要办理的通知可以单独加入待办。</p>'+
   '<a href="'+issuePath()+'">去看简报</a><a href="'+issuePath('grid',{view:'notices'})+'">浏览办事通知'+icon('next')+'</a></section>';
 return '<div class="following">'+followWarning()+(following.length?'':emptyState)+updated+
  group('我的待办',todos.sort((a,b)=>a.until.localeCompare(b.until)).map(t=>t.body))+
  group('等待后续',waiting)+(finished.length?'<details id="past-tasks" class="completed"><summary>已完成与历史记录 · '+finished.length+'</summary><div class="news-sheet">'+finished.join('')+'</div></details>':'')+'</div>';
}
function manageFollow(btn){
 const {compare,archiveId,unfollow,dropTask,restoreTask,seen}=btn.dataset;
 const id=compare||archiveId||unfollow||dropTask||restoreTask||seen;
 const row=itemFor(id);
 if(!row)return;
 if(compare){
  const panel=document.getElementById('compare-'+id);
  panel.hidden=!panel.hidden;
  btn.setAttribute('aria-expanded',String(!panel.hidden));
  btn.textContent=panel.hidden?'对照两版':'收起对比';
 }else if(unfollow)cancelWatch(row);
 else if(dropTask)removeTodo(row);
 else if(archiveId)commitItem(id,{...row,done:false},'已恢复关注');
 else{
  const e=latestOf(id);
  if(!e)return;
  if(seen)commitItem(id,{...row,taskVersion:row.taskVersion??row.version,title:e.title,version:Brief.version(e),date:e.last_seen},'已标记为看过');
  if(restoreTask&&canAdd(e))commitItem(id,{...row,todo:true,tasks:e.tasks.slice(0,-1),taskVersion:Brief.version(e)},'已恢复最后一步');
 }
}
function noticeShelf(){
 const items=notices.filter(e=>!e.ended),ended=notices.filter(e=>e.ended);
 const links=rows=>'<div class="news-sheet">'+rows.map(e=>'<a class="matter-link" href="'+latestLink(e)+'">'+
  '<div><small>'+esc(e.sources[0].platform)+' · '+esc(e.category)+(hasTodo(itemFor(e.id))?' · 已加入待办':'')+'</small><h3>'+headline(e.title)+'</h3><small>'+esc(e.scope)+'</small></div>'+icon('next')+'</a>').join('')+'</div>';
 if(!notices.length)return empty(noticeUnavailable?'暂时无法读取通知，请稍后重试。':'暂无办事通知。');
 return '<section><h2 class="rubric">公开通知 · '+items.length+' 条</h2>'+(items.length?links(items):'')+
  (ended.length?'<details class="completed"><summary>已结束 · '+ended.length+'</summary>'+links(ended)+'</details>':'')+'</section>';
}
function laterNews(e){
 const latest=latestOf(e.id);
 if(e.notice||!latest)return '';
 const diff=Brief.differences(latest,Brief.version(e));
 if(!diff.length)return '';
 const last=diff.at(-1);
 return '<div class="status-strip"><strong>这篇报道有后续 · '+esc(last.date)+'</strong><p>'+esc(last.update)+
  '</p><a href="'+latestLink(latest)+'">查看最新报道'+icon('next')+'</a></div>';
}
