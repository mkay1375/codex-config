'use strict';
const $ = (s, root = document) => root.querySelector(s);
let data, active, project = '', tab = 'finding', pending = null, dirty = false;
const questionBuffers = new Map();
let editorIssue=null, editorVersion=null;
const groupSuggestions = new Map();
let profileId = null, profileRevision = null, profileDirty = false, profileSaving = false;
const collections = () => data.collections || data.projects.map(p => ({...p,name:p.id,groups:['Critical','High','Medium','Low'],group_label:'Severity'}));
const collectionFor = item => collections().find(c => c.id === item?.project);
const collectionName = id => collections().find(c => c.id === id)?.name || id || 'All collections';
const exportName = () => data.export.split(/[\\/]/).pop();
const jobKey = () => `review-desk-job:${location.origin}:${data.export}:${data.token}`;
const badgeClass = value => ['Critical','High','Medium','Low'].includes(value) ? value.toLowerCase() : '';
function groupOptions(profile, selected='') {
  const groups = [...new Set([...(profile?.groups || []), ...(selected ? [selected] : [])])];
  return '<option value="">No group</option>' + groups.map(group => `<option value="${esc(group)}">${esc(group)}</option>`).join('');
}
function drawGroupFilter() {
  const previous = $('#severity').value;
  const profiles = project ? collections().filter(c => c.id===project) : collections();
  const groups = [...new Set(profiles.flatMap(c => c.groups || []))];
  const label = profiles.length===1 ? profiles[0].group_label || 'Group' : 'group';
  $('#severity').innerHTML = `<option value="">Every ${esc(label.toLowerCase())}</option>` + groups.map(group => `<option value="${esc(group)}">${esc(group)}</option>`).join('');
  $('#severity').value = groups.includes(previous) ? previous : '';
  $('#severity').hidden = !groups.length;
}
function updateExportNames() {
  document.querySelectorAll('.export-name').forEach(el => el.textContent=exportName());
  $('#download-selected').download=exportName();
}

const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const reviewStatus = i => i.review.approved && !i.review.stale ? 'selected' : i.review.draft ? 'draft' : 'unreviewed';
function notice(message, error = false) { const n = $('#notice'); if(!error){n.hidden=true;n.textContent='';return;} n.textContent = message; n.hidden = !message; n.setAttribute('role', error ? 'alert' : 'status'); }
async function api(url, body) {
  const response = await fetch(url, body ? {method:'POST', headers:{'Content-Type':'application/json','X-Review-Token':data.token},body:JSON.stringify(body)} : {});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Request failed. Reload and retry.');
  return result;
}
// Deliberately small Markdown renderer: escape all raw HTML, never render remote resources.
function inline(text) {
  const fragments = [];
  let value = esc(text).replace(/`([^`]+)`/g, (_, code) => { fragments.push(`<code>${code}</code>`); return `\u0000${fragments.length - 1}\u0000`; });
  value = value.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  // Source paths remain visible rather than becoming unsupported file:// browser links.
  return value.replace(/\u0000(\d+)\u0000/g, (_, n) => fragments[Number(n)]);
}
function markdown(text) {
  const lines = text.split('\n'), output = []; let para = [], code = null, fence = null, list = false;
  const flush = () => { if (para.length) { output.push(`<p>${inline(para.join(' '))}</p>`); para = []; } if (list) { output.push('</ul>'); list = false; } };
  for (const line of lines) {
    const marker=line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
    if(marker && code===null){flush();fence=marker[1];code=[];continue;}
    if(marker && code!==null && marker[1][0]===fence[0] && marker[1].length>=fence.length && !marker[2].trim()){output.push(`<pre><code>${esc(code.join('\n'))}</code></pre>`);code=null;fence=null;continue;}
    if (code !== null) {code.push(line); continue;}
    if (/^<!-- (?:Managed by (?:issue-review|review-desk)\.|(?:issue|review)-desk:end )/.test(line)) continue;
    if (!line.trim()) {flush(); continue;}
    if (/^#{1,6}\s/.test(line)) {flush(); const level=Math.min(line.match(/^#+/)[0].length,6);output.push(`<h${level}>${inline(line.replace(/^#+\s/, ''))}</h${level}>`); continue;}
    if (/^\s*(?:[-*]|\d+\.)\s/.test(line)) { if (para.length) flush(); if (!list) {output.push('<ul>');list = true;} output.push(`<li>${inline(line.replace(/^\s*(?:[-*]|\d+\.)\s/, ''))}</li>`); continue; }
    if (list || (/^Solution:/.test(line) && para.length && /^Problem:/.test(para[0]))) flush(); para.push(line);
  }
  flush(); if (code !== null) output.push(`<pre><code>${esc(code.join('\n'))}</code></pre>`);
  return output.join('');
}
function chatDirection(text) { return /[\u0600-\u06ff]/.test(text)?'rtl':'ltr'; }
function current() {return data.issues.find(i => i.id === active);}
function localFeedback(selector, message, error=false) { const el=$(selector);el.textContent=message;el.hidden=!message;el.classList.toggle('error',error);el.setAttribute('role',error?'alert':'status');if(message)el.scrollIntoView({block:'nearest'}); }
function mayLeave() {return !dirty || window.confirm('You have unsaved draft edits. Discard those edits?');}
function drawNav() {
  const selected = data.issues.filter(i => reviewStatus(i) === 'selected').length;
  $('#total-selected').textContent = selected;
  $('#all-progress').textContent = `${selected} of ${data.issues.length} items selected`;
  $('#projects').innerHTML = [{id:'',name:'All collections',count:data.issues.length},...collections()].map(p => `<button class="project ${project===p.id?'active':''}" data-project="${esc(p.id)}" ${project===p.id?'aria-current="page"':''}><span>${esc(p.name || p.id)}</span><span>${p.count}</span></button>`).join('');
  $('#projects').querySelectorAll('button').forEach(b => b.onclick = () => {
    const nextProject=b.dataset.project;
    const next=nextProject && current()?.project!==nextProject ? data.issues.find(i=>i.project===nextProject) : current();
    if(next?.id!==active && !mayLeave())return;
    project=nextProject;
    if(next && next.id!==active){dirty=false;active=next.id;tab='finding';history.replaceState(null,'',`#${encodeURIComponent(active)}`);drawDetail();}
    drawNav();drawGroupFilter();drawList();
  });
  $('#open-profile').disabled=!collections().length;
  updateExportNames();
}
function drawList() {
  const query = $('#search').value.trim().toLowerCase(), severity = $('#severity').value, status = $('#status').value;
  const filtered = data.issues.filter(i => (!project || i.project === project) && (!severity || i.severity === severity) && (!status || (status==='processed' ? i.review.processed : status==='unprocessed' ? !i.review.processed : reviewStatus(i) === status)) && (!query || `${i.id} ${i.title} ${i.area || ''} ${i.body}`.toLowerCase().includes(query)));
  $('#project-title').textContent = collectionName(project); $('#list-count').textContent = `${filtered.length} items`;
  $('#findings').innerHTML = filtered.length ? filtered.map(i => `<button class="finding ${active===i.id?'active':''}" data-id="${esc(i.id)}" ${active===i.id?'aria-current="true"':''}><span class="finding-top">${i.severity?`<span class="badge ${badgeClass(i.severity)}">${esc(i.severity)}</span>`:''}<span class="finding-id">${esc(i.id)}</span><span class="review-indicator">${[reviewStatus(i)==='selected'?'✓ Selected':reviewStatus(i)==='draft'?'Draft':'', i.review.processed?'Processed':''].filter(Boolean).join(' · ')}</span></span><span class="finding-title" dir="auto">${esc(i.title)}</span><span class="finding-area">${esc(i.area || collectionName(i.project))}</span></button>`).join('') : '<p class="empty">No items match. Try another filter.</p>';
  $('#findings').querySelectorAll('button').forEach(b => b.onclick = () => {if (!mayLeave()) return; dirty = false; active = b.dataset.id; tab = 'finding'; history.replaceState(null,'',`#${encodeURIComponent(active)}`); drawList(); drawDetail();});
}
function reviewQueue() {return [...document.querySelectorAll('#findings [data-id]')].map(button=>button.dataset.id);}
function advanceProcessed(ident, queue) {
  if(active!==ident || dirty)return false;
  const index=queue.indexOf(ident);
  const ordered=index<0?queue:[...queue.slice(index+1),...queue.slice(0,index)];
  const next=ordered.find(id=>id!==ident && !data.issues.find(issue=>issue.id===id)?.review.processed);
  if(!next)return false;
  active=next;tab='finding';history.replaceState(null,'',`#${encodeURIComponent(active)}`);
  drawNav();drawList();drawDetail();$('#detail').scrollTop=0;
  $(`#findings [data-id="${CSS.escape(active)}"]`)?.scrollIntoView({block:'nearest'});
  return true;
}
function setTab(value) {
  tab = value;
  document.querySelectorAll('[data-tab]').forEach(b => {b.setAttribute('aria-selected', b.dataset.tab===tab); b.tabIndex = b.dataset.tab===tab ? 0 : -1;});
  document.querySelectorAll('[data-panel]').forEach(p => p.hidden = p.dataset.panel!==tab);
}
function drawDetail() {
  const i = current(); if (!i) {$('#detail').innerHTML='<div class="empty"><h1>Bring something to review</h1><p>Ask Codex to use <code>$review-desk</code> and share your items or their location. Codex will ask about your input, prepare it, and open your workspace.</p></div>';return;}
  const profile=collectionFor(i);
  if(!dirty || editorIssue!==active){editorIssue=active;editorVersion=i.review.version;}
  const unsavedSeverity = dirty && editorIssue===active && $('#selection-severity') ? $('#selection-severity').value : null;
  const unsaved = dirty && $('#draft-text') ? $('#draft-text').value : null;
  $('#detail').replaceChildren($('#detail-template').content.cloneNode(true));
  $('.severity-badge').textContent = i.severity || ''; $('.severity-badge').hidden=!i.severity;
  if(badgeClass(i.severity))$('.severity-badge').classList.add(badgeClass(i.severity));
  $('.review-goal').textContent=profile?.goal || 'Discuss it, prepare a short draft, or add it as it is.';
  const grouping=!!profile?.groups?.length;
  $('.decision-severity').hidden=!grouping;$('.selection-severity').hidden=!grouping;
  document.querySelectorAll('.suggest-group').forEach(button=>{button.hidden=!grouping;button.onclick=()=>startJob('group');});
  const savedGroup=i.review.selected_severity ?? i.severity ?? '';
  const selectedGroup=grouping ? (unsavedSeverity!==null?unsavedSeverity:savedGroup) : '';
  const groupingChanged=selectedGroup!==savedGroup;
  for(const id of ['finding-severity','selection-severity']){
    $(`#${id}`).innerHTML=groupOptions(profile,selectedGroup);$(`#${id}`).value=selectedGroup;
    $(`label[for="${id}"]`).textContent=`${profile?.group_label || 'Group'} in selected file`;
  }
  $('.draft-guidance').textContent='Drafts follow this collection’s summary instructions in Review setup. Edit freely before adding.';
  $('#toggle-processed').textContent=i.review.processed?'✓ Processed':'Mark processed';
  $('#toggle-processed').setAttribute('aria-pressed',String(i.review.processed));
  $('#toggle-processed').onclick=async()=>{const queue=reviewQueue();const button=$('#toggle-processed');button.disabled=true;try{const result=await api('/api/processed',{id:i.id,processed:!i.review.processed});i.review.processed=result.processed;data.issues.find(issue=>issue.id===i.id).review.processed=result.processed;if(result.processed && advanceProcessed(i.id,queue))return;button.textContent=result.processed?'✓ Processed':'Mark processed';button.setAttribute('aria-pressed',String(result.processed));drawList();drawNav();notice(`${i.id} marked ${result.processed?'processed':'not processed'}.`);}catch(e){notice(e.message,true);}finally{button.disabled=false;}};
  $('.issue-id').textContent = i.id; $('.area').textContent = collectionName(i.project); $('.issue-title').textContent = i.title;$('.issue-title').dir='auto';
  const source=i.evidence_path ? `${i.evidence_path}${i.evidence_line?`:${i.evidence_line}`:''}` : i.source || i.report || '';
  $('.evidence').hidden=!source;
  $('.source-link').textContent = i.evidence_label || source; $('.source-link').onclick = async () => {try {await navigator.clipboard.writeText(source);localFeedback('#finding-feedback','Source location copied.');}catch {localFeedback('#finding-feedback',`Source: ${source}`,true);}};
  $('.report-name').textContent = i.evidence_path ? i.report || '' : '';
  $('.report-body').innerHTML = markdown(i.body);$('.report-body').dir='auto';
  $('#finding-severity').onchange=()=>{$('#selection-severity').value=$('#finding-severity').value;$('#selection-severity').dispatchEvent(new Event('change'));};
  $('#add-finding').textContent=reviewStatus(i)==='selected'?'Update selected':'Add to selected';
  $('#add-finding').onclick=()=>saveReview(true,$('#draft-text').value.trim()?$('#draft-text').value:i.body,$('#finding-severity').value);
  $('#copy-finding').onclick=async()=>{try{await navigator.clipboard.writeText(`### ${i.id} — ${i.title}\n\n${i.body}`);localFeedback('#finding-feedback','Item copied as Markdown.');}catch{localFeedback('#finding-feedback','Could not copy. Allow clipboard access and retry.',true);}};

  $('.chat-count').textContent = i.review.messages.length ? `(${i.review.messages.length})` : '';
  $('.draft-dot').textContent = reviewStatus(i)==='selected' ? '✓' : i.review.draft ? '•' : '';
  $('.messages').innerHTML = i.review.messages.length ? i.review.messages.map((m, index) => `<div class="message ${m.role}" dir="${chatDirection(m.content)}"><div class="message-header"><div class="message-label">${m.role==='user'?'You':'Codex'}</div>${m.role==='assistant'?`<button type="button" class="copy-response" data-copy-message="${index}" aria-label="Copy response ${index + 1} as Markdown">Copy Markdown</button>`:''}</div><div class="prose" dir="${chatDirection(m.content)}">${markdown(m.content)}</div></div>`).join('') : '<p class="help">No discussion yet. Start with a question above or write your own.</p>';
  document.querySelectorAll('[data-copy-message]').forEach(button => {
    button.onclick = async () => {
      try {
        await navigator.clipboard.writeText(i.review.messages[Number(button.dataset.copyMessage)].content);
        button.textContent = 'Copied';
        notice('Response copied as Markdown.');
        setTimeout(() => {button.textContent = 'Copy Markdown';}, 2000);
      } catch {
        notice('Could not copy the response. Allow clipboard access in your browser and try again.', true);
      }
    };
  });
  $('#selection-severity').value=selectedGroup;
  $('#finding-severity').value=$('#selection-severity').value;
  $('#selection-severity').onchange=()=>{$('#finding-severity').value=$('#selection-severity').value;dirty=true;$('.draft-status').textContent='Unsaved group change';$('#approve').disabled=false;$('#approve').textContent='Approve & add to selected';};
  $('#draft-text').value = unsaved !== null ? unsaved : i.review.draft;
  $('#draft-text').oninput = () => {localFeedback('#review-feedback','');dirty = true; $('.draft-status').textContent = 'Unsaved edits'; $('#approve').textContent = 'Approve & add to selected'; $('#approve').disabled = false;};
  $('.stale-warning').hidden = !i.review.stale;
  $('.draft-status').textContent = dirty ? 'Unsaved edits' : groupingChanged ? 'Grouping changed; approve to update the selected file' : reviewStatus(i)==='selected' ? '✓ Approved and saved to selected file' : i.review.draft ? 'Draft saved · awaiting your approval' : 'No draft yet';
  $('#approve').textContent = reviewStatus(i)==='selected' && !dirty && !groupingChanged ? '✓ Selected' : 'Approve & add to selected';
  $('#approve').disabled = reviewStatus(i)==='selected' && !dirty && !groupingChanged; $('#remove').hidden = reviewStatus(i)!=='selected';
  document.querySelectorAll('[data-tab]').forEach(b => {
    b.onclick = () => setTab(b.dataset.tab);
    b.onkeydown = e => {if (!['ArrowLeft','ArrowRight','Home','End'].includes(e.key)) return; e.preventDefault(); const tabs = ['finding','discuss','draft'];const index = e.key==='Home'?0:e.key==='End'?2:(tabs.indexOf(tab)+(e.key==='ArrowRight'?1:2))%3;setTab(tabs[index]); $(`[data-tab="${tabs[index]}"]`).focus();};
  });
  document.querySelectorAll('.generate-draft').forEach(b => b.onclick = () => startJob('draft'));
  document.querySelectorAll('[data-question]').forEach(b => b.onclick = () => {$('#question').value = b.dataset.question; $('#question').focus();});
  $('#question').value=questionBuffers.get(i.id)||'';
  $('#question').oninput=()=>questionBuffers.set(i.id,$('#question').value);
  $('#ask-form').onsubmit = e => {e.preventDefault(); startJob('ask', $('#question').value);};
  $('#save-draft').onclick = () => saveReview(false);
  $('#approve').onclick = () => saveReview(true);
  $('#remove').onclick = () => saveReview(false);
  drawGroupSuggestion();updateExportNames();setTab(tab); updateBusy();
}
function updateBusy() {
  if (!current()) return;
  const isHere = pending && pending.id === active;
  $('.job-status').hidden = !isHere;
  if (isHere) $('.job-label').textContent = pending.kind==='draft' ? 'Codex is preparing a draft. You can browse other items.' : pending.kind==='group' ? 'Codex is considering a group for this item…' : 'Codex is reading this item and your question…';
  document.querySelectorAll('.generate-draft, .suggest-group, #ask-button').forEach(b => b.disabled = !!pending || !data.codex);
}
async function saveReview(approved, initialDraft=null, initialSeverity=null) {
  if(initialDraft!==null)$('#draft-text').value=initialDraft;
  if(initialSeverity!==null)$('#selection-severity').value=initialSeverity;
  const queue=reviewQueue();
  const feedback=tab==='finding'?'#finding-feedback':'#review-feedback';
  const i = current(); const buttons = [...document.querySelectorAll('#save-draft,#approve,#remove,#add-finding')]; buttons.forEach(b => b.disabled=true);
  const submittedDraft=$('#draft-text').value, submittedSeverity=$('#selection-severity').value;
  localFeedback(feedback,'Saving…');
  try {
    const review = await api('/api/review',{id:i.id,draft:submittedDraft,approved,version:editorVersion,severity:submittedSeverity});
    i.review = review;
    data.issues.find(issue=>issue.id===i.id).review=review;
    if(active===i.id){editorVersion=review.version;dirty=$('#draft-text').value!==submittedDraft || $('#selection-severity').value!==submittedSeverity;drawDetail();}
    if(approved && review.processed && advanceProcessed(i.id,queue))return;
    drawNav();drawList();
    if(active===i.id)localFeedback(feedback,approved?`Approved and added to ${exportName()}.`:'Draft saved; this item is not selected.');
    notice(approved ? `${i.id} approved and saved to ${exportName()}.` : `${i.id} saved as a draft. It is not in the selected file.`);
  } catch(e) {if(active===i.id)localFeedback(feedback,e.message,true);notice(e.message,true); buttons.forEach(b => b.disabled=false);}
}
async function startJob(kind, question='') {
  if (kind==='draft' && !mayLeave()) return;
  const i = current(), submittedDraft=$('#draft-text').value, submittedGroup=$('#selection-severity').value;
  if (kind==='draft') setTab('draft');
  try {
    const result = await api('/api/ask',{id:i.id,kind,question,version:i.review.version});
    if(kind==='draft' && active===i.id && $('#draft-text').value===submittedDraft && $('#selection-severity').value===submittedGroup)dirty=false;
    pending = {id:i.id,kind,job:result.job}; localStorage.setItem(jobKey(), JSON.stringify(pending));
    if (kind==='ask') {i.review.messages.push({role:'user',content:question}); if((questionBuffers.get(i.id)||'')===question){questionBuffers.delete(i.id);if(active===i.id)$('#question').value='';}}
    notice(''); drawDetail(); poll();
  } catch(e) {notice(e.message,true);}
}
async function refreshIssue(id) {
  const previousProfile=collectionFor(current());
  const latest = await api('/api/issues');
  const latestProfile=latest.collections?.find(profile=>profile.id===current()?.project);
  const setupChanged=previousProfile?.revision!==latestProfile?.revision;
  data = latest; drawNav(); drawGroupFilter();drawList();
  if (active===id && (!dirty || setupChanged)) drawDetail(); else updateBusy();
}
async function poll() {
  if (!pending) return;
  try {
    const job = await api(`/api/jobs/${pending.job}`);
    if (job.status==='done' || job.status==='error') {
      const finished = pending; pending = null;localStorage.removeItem(jobKey());
      if(job.status==='done' && finished.kind==='group')groupSuggestions.set(finished.id,job.group ?? job.result?.group ?? '');
      await refreshIssue(finished.id);if(active===finished.id)drawGroupSuggestion();
      notice(job.status==='error' ? job.error : `${finished.id}: ${finished.kind==='draft'?'Draft ready for your review.':finished.kind==='group'?'Group suggestion ready.':'Codex answered in the discussion tab.'}`,job.status==='error');
      return;
    }
    updateBusy(); setTimeout(poll,1800);
  } catch(e) {pending=null;localStorage.removeItem(jobKey());updateBusy();notice(`${e.message} If the server restarted, retry your request.`,true);}
}
let selectionRevision=null, selectionDirty=false;
function selectedMode(preview) {
  $('#selected-editor').hidden=preview;$('#selected-preview').hidden=!preview;
  $('#selected-edit-tab').setAttribute('aria-pressed',String(!preview));
  $('#selected-preview-tab').setAttribute('aria-pressed',String(preview));
  if(preview)$('#selected-preview').innerHTML=markdown($('#selected-editor').value);
}
async function loadSelection() {
  const doc=await api('/api/selection');selectionRevision=doc.revision;
  $('#selected-editor').value=doc.content;selectionDirty=false;
  $('#selected-save-status').textContent='Saved file content';
  if(!$('#selected-preview').hidden)selectedMode(true);
}
$('#open-selected').onclick=async()=>{
  $('#selected-dialog').showModal();$('#save-selected').disabled=true;
  try{await loadSelection();localFeedback('#selected-feedback','');}
  catch(e){localFeedback('#selected-feedback',e.message,true);}
  finally{$('#save-selected').disabled=selectionRevision===null;}
};
function closeSelection() {
  if(selectionDirty&&!confirm('Discard unsaved selected-file edits?'))return;
  selectionDirty=false;$('#selected-dialog').close();
}
$('#close-selected').onclick=closeSelection;
$('#selected-dialog').addEventListener('cancel',e=>{e.preventDefault();closeSelection();});
$('#selected-editor').oninput=()=>{selectionDirty=true;$('#selected-save-status').textContent='Unsaved file edits';localFeedback('#selected-feedback','');};
$('#selected-edit-tab').onclick=()=>selectedMode(false);
$('#selected-preview-tab').onclick=()=>selectedMode(true);
$('#reload-selected').onclick=async()=>{
  if(selectionDirty&&!confirm('Discard edits and reload the saved selected file?'))return;
  try{await loadSelection();localFeedback('#selected-feedback','File reloaded.');}catch(e){localFeedback('#selected-feedback',e.message,true);}
};
$('#save-selected').onclick=async()=>{
  $('#save-selected').disabled=true;
  try{
    const submitted=$('#selected-editor').value;
    const doc=await api('/api/selection',{content:submitted,revision:selectionRevision});
    selectionRevision=doc.revision;selectionDirty=$('#selected-editor').value!==submitted;
    if(!selectionDirty)$('#selected-editor').value=doc.content;
    if(!$('#selected-preview').hidden)selectedMode(true);
    $('#selected-save-status').textContent=selectionDirty?'Unsaved edits kept in editor':`Saved to ${exportName()}`;
    await refreshIssue(active);localFeedback('#selected-feedback','Selected file saved. Item selections are in sync.');
  }catch(e){localFeedback('#selected-feedback',e.message,true);}
  finally{$('#save-selected').disabled=false;}
};
function drawGroupSuggestion() {
  const el=$('#group-suggestion');if(!el || !current())return;
  const group=groupSuggestions.get(active), profile=collectionFor(current());
  el.hidden=!profile?.groups?.length || group===undefined || (group && !profile.groups.includes(group));
  if(el.hidden)return;
  $('p',el).textContent=`Suggested ${profile?.group_label?.toLowerCase() || 'group'}: ${group || 'No group'}`;
  $('#apply-group').onclick=()=>{
    $('#selection-severity').value=group;$('#selection-severity').dispatchEvent(new Event('change'));
    groupSuggestions.delete(active);el.hidden=true;
  };
}
const profileFields=['goal','group-label','groups','summary','grouping'];
function profilePayload() {
  return {id:profileId,revision:profileRevision,goal:$('#profile-goal').value,group_label:$('#profile-group-label').value,
    groups:$('#profile-groups').value.split('\n').map(s=>s.trim()).filter(Boolean),summary_prompt:$('#profile-summary').value,grouping_prompt:$('#profile-grouping').value};
}
function showProfile(id) {
  const profile=collections().find(c=>c.id===id);if(!profile)return;
  profileId=id;profileRevision=profile.revision;profileDirty=false;
  $('#profile-collection').value=id;$('#profile-goal').value=profile.goal || '';
  $('#profile-group-label').value=profile.group_label || '';
  $('#profile-groups').value=(profile.groups || []).join('\n');
  $('#profile-summary').value=profile.summary_prompt || '';
  $('#profile-grouping').value=profile.grouping_prompt || '';
  localFeedback('#profile-feedback','');
}
$('#open-profile').onclick=()=>{
  $('#profile-collection').innerHTML=collections().map(c=>`<option value="${esc(c.id)}">${esc(c.name || c.id)}</option>`).join('');
  showProfile(project || current()?.project || collections()[0]?.id);$('#profile-dialog').showModal();
};
function closeProfile() {
  if(profileSaving)return;
  if(profileDirty&&!confirm('Discard unsaved review setup changes?'))return;
  profileDirty=false;$('#profile-dialog').close();
}
$('#close-profile').onclick=closeProfile;
$('#profile-dialog').addEventListener('cancel',e=>{e.preventDefault();closeProfile();});
$('#profile-collection').onchange=()=>{
  const next=$('#profile-collection').value;
  if(profileSaving){$('#profile-collection').value=profileId;return;}
  if(profileDirty&&!confirm('Discard changes and switch collections?')){$('#profile-collection').value=profileId;return;}
  showProfile(next);
};
profileFields.forEach(field=>$(`#profile-${field}`).oninput=()=>{profileDirty=true;localFeedback('#profile-feedback','');});
$('#profile-form').onsubmit=async e=>{
  e.preventDefault();if(profileSaving)return;profileSaving=true;const submitted=profilePayload(), snapshot=JSON.stringify(submitted);$('#save-profile').disabled=true;$('#profile-collection').disabled=true;$('#close-profile').disabled=true;
  try{
    const saved=await api('/api/profile',submitted);
    await refreshIssue(active);
    const newerEdits=JSON.stringify(profilePayload())!==snapshot;
    profileRevision=saved.revision;profileDirty=newerEdits;
    localFeedback('#profile-feedback',newerEdits?'Setup saved; newer edits are still in the form.':'Review setup saved.');
  }catch(error){localFeedback('#profile-feedback',error.message,true);}
  finally{profileSaving=false;$('#save-profile').disabled=false;$('#profile-collection').disabled=false;$('#close-profile').disabled=false;}
};
const theme = localStorage.getItem('review-desk-theme') || localStorage.getItem('issue-desk-theme') || 'system'; $('#theme').value=theme;
function applyTheme(value) {if(value==='system') delete document.documentElement.dataset.theme;else document.documentElement.dataset.theme=value;localStorage.setItem('review-desk-theme',value);}
applyTheme(theme); $('#theme').onchange=e=>applyTheme(e.target.value);
['search','severity','status'].forEach(id => $(`#${id}`).addEventListener(id==='search'?'input':'change',drawList));
window.addEventListener('beforeunload',e=>{if(dirty || selectionDirty || profileDirty || [...questionBuffers.values()].some(value=>value.trim())){e.preventDefault();e.returnValue='';}});
(async () => {
  try {
    data=await api('/api/issues');active=data.issues.some(i=>i.id===decodeURIComponent(location.hash.slice(1)))?decodeURIComponent(location.hash.slice(1)):data.issues[0]?.id;
    $('#connection').textContent=data.codex?'Local workspace · Codex connected':'Local workspace · Codex unavailable';
    if(!data.codex)notice('Install the Codex CLI and sign in with `codex login` to use discussions, drafts, and group suggestions.',true);
    drawNav();drawGroupFilter();drawList();drawDetail();
    try{pending=JSON.parse(localStorage.getItem(jobKey()));}catch{pending=null;}
    if(pending){updateBusy();poll();}
  } catch(e){$('#detail').textContent='Unable to load this workspace. Check the local server and reload.';notice(e.message,true);}
})();
