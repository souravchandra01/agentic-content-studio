const API_BASE = ""; // change if your FastAPI server runs elsewhere

const STAGES = [
  {key:'planner', label:'Plan'},
  {key:'research', label:'Research'},
  {key:'script', label:'Script'},
  {key:'script_approval', label:'Script Review', checkpoint:true},
  {key:'scenes', label:'Scenes'},    
  {key:'metadata', label:'Metadata'},
  {key:'thumbnail', label:'Thumbnail'},
  {key:'images', label:'Visuals'},
  {key:'audios', label:'Narration'},
  {key:'video', label:'Assemble'},  
  {key:'final_approval', label:'Final Review', checkpoint:true},
  {key:'upload', label:'Publish', manual:true},
];

// maps each node to whatever node(s) start immediately after it completes,
// used to optimistically mark the next stage 'active' since stream_mode="updates"
// only reports completions, never "started"
const NEXT_STAGES = {
  planner: ['research'],
  research: ['script'],
  scenes: ['images', 'thumbnail', 'metadata'],
  images: ['audios'],
  audios: ['video'],
};
const NODE_ALIAS = { regenerate_thumbnail: 'thumbnail', regenerate_metadata: 'metadata' };
const state = { threadId:null, es:null, orientation:'landscape', gotInterrupt:false };

document.querySelectorAll('.orientation-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.orientation-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    state.orientation = btn.dataset.value;
  });
});

const rail = document.getElementById('rail');
const nodeEls = {};

function buildRail(){
  STAGES.forEach((s,i)=>{
    const node = document.createElement('div');
    node.className = 'node';
    node.id = 'node-' + s.key;
    node.innerHTML = `
      <div class="stem">
        <div class="dotwrap"><div class="core"></div></div>
        ${i < STAGES.length-1 ? '<div class="line"></div>' : ''}
      </div>
      <div class="meta">
        <div class="label">${s.label}</div>
        <div class="state">pending</div>
      </div>`;
    rail.appendChild(node);
    nodeEls[s.key] = node;
  });
}
buildRail();

function setStage(key, status, text){
  const el = nodeEls[key];
  if(!el) return;
  el.classList.remove('active','waiting','done');
  if(status) el.classList.add(status);
  el.querySelector('.state').textContent = text || status || 'pending';
}
function resetRail(){
  STAGES.forEach(s => setStage(s.key, null, 'pending'));
}

function log(msg, cls){
  const term = document.getElementById('terminal');
  if(term.querySelector('.empty')) term.innerHTML = '';
  const ts = new Date().toLocaleTimeString('en-US', {hour12:false});
  const line = document.createElement('div');
  line.className = 'line';
  line.innerHTML = `<span class="ts">${ts}</span>  <span class="tag ${cls||''}">${msg}</span>`;
  term.appendChild(line);
  term.scrollTop = term.scrollHeight;
}

function setThreadBadge(mode){
  const badge = document.getElementById('threadBadge');
  const text = document.getElementById('threadBadgeText');
  badge.classList.remove('live','done');
  if(mode === 'live'){ badge.classList.add('live'); text.textContent = state.threadId.slice(0,8) + '… running'; }
  else if(mode === 'done'){ badge.classList.add('done'); text.textContent = state.threadId.slice(0,8) + '… ended'; }
  else { text.textContent = 'no active run'; }
}

function showOnly(panelId){
  ['scriptReviewPanel','finalReviewPanel','outputPanel'].forEach(id=>{
    document.getElementById(id).classList.toggle('hidden', id !== panelId);
  });
}

// ---------- generate ----------
document.getElementById('generateBtn').addEventListener('click', async () => {
  const topic = document.getElementById('topicInput').value.trim();
  const duration = parseInt(document.getElementById('durationInput').value, 10);
  const statusEl = document.getElementById('consoleStatus');
  if(!topic){ statusEl.textContent = 'Enter a topic first.'; statusEl.className='status-line error'; return; }

  resetRail();
  setStage('planner', 'active', 'running');
  showOnly(null);
  document.getElementById('logPanel').classList.remove('hidden');
  document.getElementById('terminal').innerHTML = '';
  document.getElementById('generateBtn').disabled = true;
  statusEl.textContent = 'Starting run…'; statusEl.className='status-line';

  try{
    const res = await fetch(`${API_BASE}/generate`, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({topic, duration, orientation: state.orientation})
    });
    const data = await res.json();
    state.threadId = data.thread_id;
    setThreadBadge('live');
    document.getElementById('resetBtn').classList.remove('hidden');
    log(`run started — ${state.threadId}`);
    openStream(state.threadId);
  }catch(err){
    statusEl.textContent = 'Could not reach the API. Is the server running?';
    statusEl.className = 'status-line error';
    document.getElementById('generateBtn').disabled = false;
  }
});

function openStream(threadId){
  if(state.es) state.es.close();
  state.gotInterrupt = false;
  state.es = new EventSource(`${API_BASE}/stream/${threadId}`);
  state.es.onmessage = (ev) => {
    let data;
    try{ data = JSON.parse(ev.data); } catch(e){ return; }
    handleChunk(data);
  };
  state.es.onerror = () => { state.es.close(); };
}
function handleVideoProgress(p){
  const wrap = document.getElementById('videoProgress');
  const fill = document.getElementById('videoProgressFill');
  const label = document.getElementById('videoProgressLabel');
  wrap.classList.remove('hidden');
  fill.classList.remove('indeterminate');

  if(p.phase === 'scenes'){
      const pct = Math.round((p.current / p.total) * 100);
      fill.style.width = pct + '%';
      label.textContent = `Building scenes — ${p.current}/${p.total}`;
  } else if(p.phase === 'rendering'){
      if(typeof p.current === 'number'){
          fill.classList.remove('indeterminate');
          fill.style.width = p.current + '%';
          label.textContent = `Rendering final video — ${p.current}%`;
      } else {
          fill.classList.add('indeterminate');
          label.textContent = 'Rendering final video…';
      }
  
  } else if(p.phase === 'done'){
      fill.classList.remove('indeterminate');
      fill.style.width = '100%';
      label.textContent = 'Video rendered';
      setTimeout(() => wrap.classList.add('hidden'), 1500);
  }
}
function handleChunk(data){
  if(data.custom && data.custom.video_progress){
    handleVideoProgress(data.custom.video_progress);
    return;
  }
  if(data.event === 'done'){
    log('stream closed', 'done');
    state.es.close();
    if(!state.gotInterrupt){
      setStage('final_approval', 'done', 'complete');
      showOutput();
    }
    return;
  }
  if(data.__interrupt__){
    state.gotInterrupt = true;
    const info = data.__interrupt__;
    if(info.step === 'script_approval'){
      setStage('script_approval', 'waiting', 'awaiting input');
      log('awaiting script approval');
      document.getElementById('scriptText').textContent = info.script || '';
      document.getElementById('scriptReviewPanel').classList.remove('hidden');
      document.getElementById('finalReviewPanel').classList.add('hidden');
    } else if(info.step === 'final_approval'){
      setStage('final_approval', 'waiting', 'awaiting input');
      setStage('thumbnail', 'done', 'complete');
      setStage('metadata', 'done', 'complete');
      setStage('video', 'done', 'complete');
      log('awaiting final approval');
      populateFinalReview(info);
      document.getElementById('scriptReviewPanel').classList.add('hidden');
      document.getElementById('finalReviewPanel').classList.remove('hidden');
    }
    return;
  }
  let nodeKey = Object.keys(data)[0];
  if(NODE_ALIAS[nodeKey]) nodeKey = NODE_ALIAS[nodeKey];
  if(nodeEls[nodeKey]){
    setStage(nodeKey, 'done', 'complete');
    log(`${nodeKey} — complete`, 'done');
    if(NEXT_STAGES[nodeKey]){
      NEXT_STAGES[nodeKey].forEach(next => setStage(next, 'active', 'running'));
    }
  }
}

function populateFinalReview(info){
  const bust = Date.now();
  document.getElementById('finalVideo').src = `${API_BASE}/video/${state.threadId}?t=${bust}`;
  document.getElementById('finalThumb').src = `${API_BASE}/thumbnail/${state.threadId}?t=${bust}`;
  document.getElementById('metaTitle').value = info.title || '';
  document.getElementById('metaDesc').value = info.description || '';
  document.getElementById('metaTags').value = (info.tags || []).join(', ');
}

// ---------- script review actions ----------
async function resumeScript(decision){
  const statusEl = document.getElementById('scriptStatus');
  statusEl.textContent = 'Processing…'; statusEl.className='status-line';
  document.getElementById('scriptReviewPanel').classList.add('hidden');
  if(decision === 'approved'){
    setStage('script_approval', 'done', 'complete');
    setStage('scenes', 'active', 'running');
  } else if(decision === 'regenerate'){
    setStage('script_approval', 'active', 'processing');
    setStage('script', 'active', 'running');
  } else {
    setStage('script_approval', 'active', 'processing');
  }
  try{
    await fetch(`${API_BASE}/script-approval/${state.threadId}`, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({decision})
    });
    statusEl.textContent = '';
    openStream(state.threadId);
  }catch(e){
    statusEl.textContent = 'Request failed.'; statusEl.className='status-line error';
  }
}
document.getElementById('scriptApproveBtn').addEventListener('click', ()=>resumeScript('approved'));
document.getElementById('scriptRegenBtn').addEventListener('click', ()=>resumeScript('regenerate'));
document.getElementById('scriptEndBtn').addEventListener('click', ()=>resumeScript('end'));

// ---------- final review actions ----------
async function resumeFinal(decision){
  const statusEl = document.getElementById('finalStatus');
  statusEl.textContent = 'Processing…'; statusEl.className='status-line';
  setStage('final_approval', 'active', 'processing');
  if(decision === 'regenerate'){
    setStage('scenes', 'active', 'running');
  }
  try{
    await fetch(`${API_BASE}/final-approval/${state.threadId}`, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({decision})
    });
    statusEl.textContent = '';
    openStream(state.threadId);
  }catch(e){
    statusEl.textContent = 'Request failed.'; statusEl.className='status-line error';
  }
}
document.getElementById('finalApproveBtn').addEventListener('click', ()=>resumeFinal('approved'));
document.getElementById('finalRegenBtn').addEventListener('click', ()=>resumeFinal('regenerate'));
document.getElementById('finalEndBtn').addEventListener('click', ()=>resumeFinal('end'));

async function regenPiece(endpoint, label){
  const statusEl = document.getElementById('finalStatus');
  statusEl.textContent = `Regenerating ${label}…`; statusEl.className='status-line';
  if(endpoint === 'regenerate_thumbnail') setStage('thumbnail', 'active', 'running');
  if(endpoint === 'regenerate_metadata') setStage('metadata', 'active', 'running');
  try{
    await fetch(`${API_BASE}/${endpoint}/${state.threadId}`, {method:'POST'});
    statusEl.textContent = '';
    openStream(state.threadId);
  }catch(e){
    statusEl.textContent = 'Request failed.'; statusEl.className='status-line error';
  }
}
document.getElementById('regenThumbBtn').addEventListener('click', ()=>regenPiece('regenerate_thumbnail','thumbnail'));
document.getElementById('regenMetaBtn').addEventListener('click', ()=>regenPiece('regenerate_metadata','metadata'));

document.getElementById('saveMetaBtn').addEventListener('click', async () => {
  const title = document.getElementById('metaTitle').value.trim();
  const description = document.getElementById('metaDesc').value.trim();
  const tags = document.getElementById('metaTags').value.split(',').map(t=>t.trim()).filter(Boolean);
  const statusEl = document.getElementById('finalStatus');
  try{
    const res = await fetch(`${API_BASE}/metadata/${state.threadId}`, {
      method:'PUT', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({title, description, tags})
    });
    await res.json();
    statusEl.textContent = 'Metadata saved.'; statusEl.className='status-line success';
  }catch(e){
    statusEl.textContent = 'Could not save metadata.'; statusEl.className='status-line error';
  }
});

function showOutput(){
  setThreadBadge('done');
  document.getElementById('outVideo').src = `${API_BASE}/video/${state.threadId}`;
  document.getElementById('outThumb').src = `${API_BASE}/thumbnail/${state.threadId}`;
  showOnly('outputPanel');
  loadHistory();
}

document.getElementById('uploadBtn').addEventListener('click', async () => {
  const statusEl = document.getElementById('outputStatus');
  statusEl.textContent = 'Uploading…'; statusEl.className = 'status-line';
  setStage('upload', 'active', 'uploading');
  try{
    const res = await fetch(`${API_BASE}/upload/${state.threadId}`, {method:'POST'});
    const data = await res.json();
    setStage('upload', 'done', 'published');
    statusEl.innerHTML = `Published — <a href="${data.youtube_url}" target="_blank">${data.youtube_url}</a>`;
    statusEl.className = 'status-line success';
  }catch(e){
    statusEl.textContent = 'Upload failed.'; statusEl.className = 'status-line error';
  }
});

document.getElementById('downloadBtn').addEventListener('click', () => {
  window.open(`${API_BASE}/download/${state.threadId}`, '_blank');
});

document.getElementById('resetBtn').addEventListener('click', () => {
  if(state.es) state.es.close();
  state.threadId = null;
  resetRail();
  setThreadBadge(null);
  showOnly(null);
  document.getElementById('videoProgress').classList.add('hidden');
  document.getElementById('videoProgressFill').classList.remove('indeterminate');
  document.getElementById('videoProgressFill').style.width = '0%';
  document.getElementById('logPanel').classList.add('hidden');
  document.getElementById('generateBtn').disabled = false;
  document.getElementById('resetBtn').classList.add('hidden');
  document.getElementById('consoleStatus').textContent = '';
  document.getElementById('topicInput').value = '';
  document.querySelectorAll('.orientation-btn').forEach(b => b.classList.remove('active'));
  document.querySelector('.orientation-btn[data-value="landscape"]').classList.add('active');
  state.orientation = 'landscape';
});

// ---------- history ----------
async function loadHistory(){
  const listEl = document.getElementById('historyList');
  try{
    const res = await fetch(`${API_BASE}/history`);
    const runs = await res.json();
    if(!runs.length){
      listEl.innerHTML = '<div class="line empty">no runs yet</div>';
      return;
    }
    listEl.innerHTML = '';
    runs.forEach(run => {
      const utcString = run.created_at.replace(' ', 'T') + 'Z';
      const item = document.createElement('div');
      item.className = 'history-item';
      item.innerHTML = `
        <img src="${API_BASE}/thumbnail/${run.thread_id}" onerror="this.style.visibility='hidden'">
        <div class="meta">
          <div class="h-title">${run.title || run.topic || 'Untitled'}</div>
          <div class="h-date">${new Date(utcString).toLocaleString()}</div>
          <span class="h-status ${run.status}">${run.status}</span>
        </div>
        <button class="h-delete" title="Delete run">✕</button>
      `;
      item.querySelector('.meta').addEventListener('click', () => viewHistoryItem(run.thread_id));
      item.querySelector('img').addEventListener('click', () => viewHistoryItem(run.thread_id));
      item.querySelector('.h-delete').addEventListener('click', (e) => {
        e.stopPropagation();
        deleteHistoryItem(run.thread_id);
      });
      listEl.appendChild(item);
    });
  }catch(e){
    listEl.innerHTML = '<div class="line empty">could not load history</div>';
  }
}

async function viewHistoryItem(thread_id){
  try{
    const res = await fetch(`${API_BASE}/history/${thread_id}`);
    if(!res.ok) return;
    const run = await res.json();
    if(state.es) state.es.close();
    state.threadId = thread_id;
    setThreadBadge('done');
    document.getElementById('outVideo').src = `${API_BASE}/video/${thread_id}`;
    document.getElementById('outThumb').src = `${API_BASE}/thumbnail/${thread_id}`;
    document.getElementById('resetBtn').classList.remove('hidden');
    showOnly('outputPanel');
    document.getElementById('outputPanel').scrollIntoView({behavior:'smooth', block:'start'});
  }catch(e){
    // ignore
  }
}

async function deleteHistoryItem(thread_id){
  if(!confirm('Delete this run and its files? This cannot be undone.')) return;
  try{
    await fetch(`${API_BASE}/history/${thread_id}`, {method:'DELETE'});
    loadHistory();
  }catch(e){
    alert('Could not delete this run.');
  }
}

loadHistory();