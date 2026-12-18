# ruff: noqa: E501
"""Single-file responsive SPA for the MeshWeaver Control Center."""

DASHBOARD_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MeshWeaver Control Center</title>
<style>
:root{color-scheme:dark;--bg:#090e1c;--panel:#121b30;--panel2:#0e1526;--line:#24324d;--muted:#8fa0bd;--text:#eef3ff;--cyan:#5cd6e8;--blue:#7ea3ff;--green:#6ae3a7;--amber:#f6c86e;--red:#ff8496}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 12% 0,#17284b 0,transparent 46%),var(--bg);color:var(--text);font:14px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
button,input,select,textarea{font:inherit}button{cursor:pointer}
.layout{min-height:100vh;display:grid;grid-template-columns:245px 1fr}
.side{padding:22px 14px;border-right:1px solid var(--line);background:#0b1121ee;display:flex;flex-direction:column;gap:14px}
.brand{font-weight:800;letter-spacing:.08em;font-size:17px;padding:0 10px}.brand span{color:var(--cyan)}
.nav{display:grid;gap:4px;overflow-y:auto}
.nav a{color:var(--muted);text-decoration:none;padding:9px 12px;border-radius:9px;font-size:13px;display:flex;align-items:center;justify-content:space-between;transition:.15s}
.nav a.active,.nav a:hover{background:#1a2844;color:var(--text)}
.nav .submit-link{background:#123b4c;color:#aef5ff;font-weight:650;margin:4px 0}
.nav .submit-link.active,.nav .submit-link:hover{background:#175068}
.side-note{margin-top:auto;padding:10px;border-radius:10px;background:#0e172a;border:1px solid var(--line);color:var(--muted);font-size:11.5px}
main{padding:28px clamp(16px,3vw,44px);max-width:1520px;width:100%;margin:0 auto}
.top{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:22px;flex-wrap:wrap}
.eyebrow{color:var(--cyan);font-size:11px;font-weight:700;letter-spacing:.16em;text-transform:uppercase}
h1{font-size:clamp(24px,3.2vw,34px);line-height:1.15;margin:6px 0}
.sub{color:var(--muted);margin:0}
.status-bar{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.badge{border:1px solid var(--line);background:var(--panel);padding:8px 13px;border-radius:10px;color:var(--muted);font-size:12.5px;white-space:nowrap}
.badge b{color:var(--green)}.badge.warn b{color:var(--amber)}.badge.err b{color:var(--red)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:12px;margin-bottom:16px}
.card,.panel{background:linear-gradient(155deg,#152038,#10182b);border:1px solid var(--line);border-radius:14px;padding:18px;box-shadow:0 10px 28px #02061735}
.stat-label{color:var(--muted);font-size:12px}.stat{font-size:26px;font-weight:750;margin-top:6px}.stat-sub{color:var(--muted);font-size:11.5px;margin-top:4px}
.split{display:grid;grid-template-columns:1.1fr .9fr;gap:16px;margin-top:16px}
.split-even{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:16px}
.panel h2{font-size:16px;margin:0 0 14px}
.section-title{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:14px;flex-wrap:wrap}
.section-title h2{margin:0}
.muted{color:var(--muted)}
.table-wrap{overflow-x:auto}
.table{width:100%;border-collapse:collapse}
.table th,.table td{text-align:left;padding:9px 8px;border-bottom:1px solid #22304b;font-size:12.5px;vertical-align:top}
.table th{color:var(--muted);font-weight:600;white-space:nowrap}
.table tr:last-child td{border-bottom:0}
.table tr.clickable:hover{background:#18243f;cursor:pointer}
.pill{display:inline-flex;padding:2px 8px;border-radius:20px;font-size:11px;font-weight:700;background:#202d45;color:var(--muted);white-space:nowrap}
.pill.active,.pill.completed,.pill.ok{background:#123d32;color:var(--green)}
.pill.running,.pill.scheduled{background:#1a3159;color:var(--blue)}
.pill.pending,.pill.inactive,.pill.retrying,.pill.warn{background:#3d3217;color:var(--amber)}
.pill.failed,.pill.cancelled,.pill.expired,.pill.err{background:#472231;color:var(--red)}
.link{color:var(--cyan);text-decoration:none;cursor:pointer}.link:hover{text-decoration:underline}
.empty{padding:18px 8px;color:var(--muted);text-align:center}
.form-grid{display:grid;grid-template-columns:1fr 1fr;gap:13px}.field{display:grid;gap:6px}.field.full{grid-column:1/-1}
label{color:#c9d5ea;font-size:12.5px;font-weight:650}
input,select,textarea{width:100%;padding:9px 11px;border-radius:8px;border:1px solid #314261;background:#0b1324;color:var(--text);outline:none}
input:focus,select:focus,textarea:focus{border-color:var(--cyan);box-shadow:0 0 0 2px #5cd6e822}
textarea{min-height:98px;resize:vertical;font:12.5px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace}
.help{font-size:11.5px;color:var(--muted)}
.actions{display:flex;align-items:center;gap:12px;margin-top:15px;flex-wrap:wrap}
.primary{border:0;border-radius:9px;background:linear-gradient(120deg,#29bdd2,#587ff4);color:#061322;font-weight:800;padding:10px 16px}
.secondary{border:1px solid #334565;border-radius:8px;background:#142038;color:var(--text);padding:7px 12px;font-size:12px}
.danger{border:1px solid #6b2e3d;border-radius:8px;background:#3a1c26;color:#ffb4c0;padding:6px 11px;font-size:12px}
.primary:disabled{opacity:.55;cursor:wait}
.notice{padding:11px 14px;border-radius:9px;margin:12px 0;display:none}
.notice.error{display:block;background:#3c1f2c;color:#ffb8c2}.notice.ok{display:block;background:#133830;color:#a5f2d1}
.details{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:10px}
.detail-box{padding:12px;border-radius:9px;background:var(--panel2);border:1px solid var(--line)}
.detail-box small{display:block;color:var(--muted);margin-bottom:4px;font-size:11.5px}
.result{white-space:pre-wrap;overflow-wrap:anywhere;font:12.5px/1.45 ui-monospace,Consolas,monospace;background:#091120;padding:12px;border-radius:9px;border:1px solid var(--line);max-height:360px;overflow:auto}
.login{max-width:460px;margin:10vh auto}.hidden{display:none!important}
.toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:12px}
.toolbar input,.toolbar select{width:auto;min-width:180px}
.timeline{display:grid;gap:8px;margin-top:10px}
.tl-item{display:flex;justify-content:space-between;gap:12px;padding:9px 12px;border-radius:8px;background:#0b1324;border:1px solid #1e2b45;font-size:12.5px}
.chart-box{width:100%;height:190px;background:#091120;border:1px solid var(--line);border-radius:10px;padding:10px}
.topo-svg{width:100%;height:420px;background:#091120;border:1px solid var(--line);border-radius:12px;display:block}
@media(max-width:960px){.layout{grid-template-columns:1fr}.side{border-right:0;border-bottom:1px solid var(--line)}.nav{grid-template-columns:repeat(auto-fill,minmax(130px,1fr))}.split,.split-even,.form-grid{grid-template-columns:1fr}}
</style>
</head>
<body>
<section id="login" class="login panel">
  <div class="eyebrow">MeshWeaver / Secure Control Center</div>
  <h1>Connect to Node</h1>
  <p class="sub">Enter the loopback dashboard access token configured by the node operator.</p>
  <form id="login-form" style="margin-top:18px">
    <div class="field"><label for="token">Dashboard access token</label><input id="token" type="password" autocomplete="current-password" required></div>
    <div id="login-error" class="notice error"></div>
    <button class="primary" style="margin-top:14px">Connect to MeshWeaver</button>
  </form>
</section>

<div id="app" class="layout hidden">
  <aside class="side">
    <div class="brand">MESH<span>WEAVER</span></div>
    <nav class="nav" id="main-nav">
      <a href="#overview" data-section="overview" class="active">Overview</a>
      <a href="#submit" data-section="submit" class="submit-link">＋ Submit Task</a>
      <a href="#topology" data-section="topology">Network Topology</a>
      <a href="#nodes" data-section="nodes">Nodes</a>
      <a href="#node-details" data-section="node-details">Node Details</a>
      <a href="#tasks" data-section="tasks">Tasks</a>
      <a href="#scheduler" data-section="scheduler">Scheduler</a>
      <a href="#monitoring" data-section="monitoring">Resource Monitoring</a>
      <a href="#events" data-section="events">Network Events</a>
      <a href="#fault-tolerance" data-section="fault-tolerance">Fault Tolerance</a>
      <a href="#security" data-section="security">Security</a>
      <a href="#logs" data-section="logs">Logs</a>
      <a href="#configuration" data-section="configuration">Configuration</a>
      <a href="#system" data-section="system">System Information</a>
    </nav>
    <div class="side-note">Live decentralized state. Predefined validated workloads only; browser input is never executed as Python.</div>
  </aside>

  <main>
    <header class="top">
      <div>
        <div class="eyebrow" id="page-eyebrow">Distributed Execution</div>
        <h1 id="page-title">Overview</h1>
        <p class="sub" id="page-subtitle">Real-time decentralized task broker telemetry and control.</p>
      </div>
      <div class="status-bar">
        <div class="badge" id="ws-badge">● <b>Live</b> · <span id="ws-mode">Connecting…</span></div>
        <div class="badge">Node <b id="node-id">—</b></div>
      </div>
    </header>

    <!-- 1. OVERVIEW -->
    <section id="sec-overview" class="section">
      <div class="grid" id="overview-cards"></div>
      <div class="split">
        <div class="panel"><div class="section-title"><h2>Recent Tasks</h2><a class="link" href="#tasks" data-section="tasks">View all →</a></div><div id="ov-tasks"></div></div>
        <div class="panel"><div class="section-title"><h2>Discovered Peers</h2><a class="link" href="#nodes" data-section="nodes">Manage →</a></div><div id="ov-peers"></div></div>
      </div>
      <div class="panel" style="margin-top:16px"><div class="section-title"><h2>Recent Network & Task Events</h2><a class="link" href="#events" data-section="events">Full feed →</a></div><div id="ov-events"></div></div>
    </section>

    <!-- 2. NETWORK TOPOLOGY -->
    <section id="sec-topology" class="section hidden">
      <div class="panel">
        <div class="section-title"><div><h2>Live Mesh Network Topology</h2><span class="help">Generated dynamically from PeerRegistry, DHT routing table, and bootstrap links. Click a node to inspect.</span></div><span class="pill active" id="topo-summary">0 nodes</span></div>
        <svg id="topo-svg" class="topo-svg" viewBox="0 0 900 420"></svg>
      </div>
    </section>

    <!-- 3. NODES -->
    <section id="sec-nodes" class="section hidden">
      <div class="panel">
        <div class="section-title"><h2>Cluster Nodes</h2><span class="muted" id="nodes-count"></span></div>
        <div class="toolbar"><input id="nodes-search" placeholder="Search node ID or host…"><select id="nodes-filter"><option value="all">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></select></div>
        <div class="table-wrap" id="nodes-table"></div>
      </div>
    </section>

    <!-- 4. NODE DETAILS -->
    <section id="sec-node-details" class="section hidden">
      <div class="panel">
        <div class="section-title"><div><a class="link" href="#nodes" data-section="nodes">← All nodes</a><h2 id="nd-title" style="margin-top:6px">Node Details</h2></div><select id="nd-select" style="width:auto;min-width:220px"></select></div>
        <div class="details" id="nd-fields"></div>
        <h2 style="margin-top:18px">Capabilities & Routing</h2>
        <pre class="result" id="nd-extra"></pre>
      </div>
    </section>

    <!-- 5. TASKS -->
    <section id="sec-tasks" class="section hidden">
      <div class="panel">
        <div class="section-title"><h2>Distributed Tasks</h2><a class="link" href="#submit" data-section="submit">＋ Submit new task</a></div>
        <div class="toolbar"><input id="tasks-search" placeholder="Filter by task ID, name, worker…"><select id="tasks-filter"><option value="all">All statuses</option><option value="PENDING">PENDING</option><option value="RUNNING">RUNNING</option><option value="COMPLETED">COMPLETED</option><option value="FAILED">FAILED</option><option value="CANCELLED">CANCELLED</option><option value="EXPIRED">EXPIRED</option></select></div>
        <div class="table-wrap" id="tasks-table"></div>
      </div>
    </section>

    <!-- 5B. TASK DETAILS -->
    <section id="sec-task-detail" class="section hidden">
      <div class="panel">
        <div class="section-title"><div><a class="link" href="#tasks" id="back-link">← Task history</a><h2 id="detail-title" style="margin:6px 0 0">Task details</h2></div><div style="display:flex;gap:10px;align-items:center"><button id="cancel-task-btn" class="danger hidden" type="button">Cancel task</button><span id="detail-status" class="pill">Loading</span></div></div>
        <div id="detail-error" class="notice error"></div>
        <div class="details" id="detail-fields"></div>
        <h2 style="margin-top:18px">Lifecycle History</h2>
        <div class="timeline" id="detail-lifecycle"></div>
        <h2 style="margin-top:18px">Arguments</h2>
        <pre class="result" id="detail-args"></pre>
        <h2 style="margin-top:18px">Execution Result</h2>
        <pre class="result" id="detail-result"></pre>
      </div>
    </section>

    <!-- 6. SUBMIT TASK -->
    <section id="sec-submit" class="section hidden">
      <div class="panel">
        <div class="section-title"><div><div class="eyebrow">Real Distributed Job</div><h2 style="margin-top:4px">Submit Task</h2></div><span class="pill active">Authenticated</span></div>
        <p class="muted" style="margin-top:-6px">Submits directly into this node's TaskExecutor queue and resource-aware distributed scheduler.</p>
        <div id="submit-notice" class="notice"></div>
        <form id="task-form">
          <div class="form-grid">
            <div class="field"><label for="task-name">Task name (optional)</label><input id="task-name" placeholder="e.g. edge-matrix-check"></div>
            <div class="field"><label for="task-timeout">Execution timeout (seconds, optional)</label><input id="task-timeout" type="number" min="1" max="300" step="0.5" placeholder="Default (30s)"></div>
            <div class="field"><label for="workload">Demonstration workload</label><select id="workload" required></select><span id="workload-help" class="help"></span></div>
            <div class="field"><label for="worker">Execution worker</label><select id="worker"><option value="">Automatic scheduler selection</option></select><span class="help">Select a specific active worker or let the weighted scheduler choose.</span></div>
            <div class="field full"><label for="args">Positional arguments · JSON array</label><textarea id="args" spellcheck="false">[]</textarea></div>
            <div class="field full"><label for="kwargs">Keyword arguments · JSON object</label><textarea id="kwargs" spellcheck="false">{}</textarea><span class="help">Arguments are strictly validated against the selected workload contract before queueing.</span></div>
          </div>
          <div class="actions"><button id="submit-button" class="primary">Submit to MeshWeaver</button><span class="help">Submitting node: <b id="submit-node">—</b></span></div>
        </form>
      </div>
    </section>

    <!-- 7. SCHEDULER -->
    <section id="sec-scheduler" class="section hidden">
      <div class="panel">
        <div class="section-title"><h2>Worker Scoring & Eligibility</h2><span class="help" id="sched-formula">Lower score = higher priority</span></div>
        <div class="table-wrap" id="sched-workers"></div>
      </div>
      <div class="panel" style="margin-top:16px">
        <div class="section-title"><h2>Scheduler Decision History</h2><span class="muted">Recorded from actual task dispatches</span></div>
        <div class="table-wrap" id="sched-decisions"></div>
      </div>
    </section>

    <!-- 8. RESOURCE MONITORING -->
    <section id="sec-monitoring" class="section hidden">
      <div class="split-even">
        <div class="panel"><div class="section-title"><h2>Local CPU Utilization (%)</h2><span class="muted" id="mon-cpu-now">—</span></div><svg id="chart-cpu" class="chart-box" viewBox="0 0 460 160"></svg></div>
        <div class="panel"><div class="section-title"><h2>Local RAM Utilization (%)</h2><span class="muted" id="mon-ram-now">—</span></div><svg id="chart-ram" class="chart-box" viewBox="0 0 460 160"></svg></div>
        <div class="panel"><div class="section-title"><h2>Active & Completed Tasks</h2><span class="muted" id="mon-tasks-now">—</span></div><svg id="chart-tasks" class="chart-box" viewBox="0 0 460 160"></svg></div>
        <div class="panel"><div class="section-title"><h2>Active Peers & Heartbeat RTT</h2><span class="muted" id="mon-peers-now">—</span></div><svg id="chart-peers" class="chart-box" viewBox="0 0 460 160"></svg></div>
      </div>
    </section>

    <!-- 9. NETWORK EVENTS -->
    <section id="sec-events" class="section hidden">
      <div class="panel">
        <div class="section-title"><h2>Network & Runtime Events</h2></div>
        <div class="toolbar"><input id="events-search" placeholder="Search events…"><select id="events-cat"><option value="">All categories</option><option value="discovery">discovery</option><option value="dht">dht</option><option value="gossip">gossip</option><option value="heartbeat">heartbeat</option><option value="task">task</option><option value="scheduler">scheduler</option><option value="execution">execution</option><option value="reliability">reliability</option><option value="security">security</option></select></div>
        <div class="table-wrap" id="events-table"></div>
      </div>
    </section>

    <!-- 10. FAULT TOLERANCE -->
    <section id="sec-fault-tolerance" class="section hidden">
      <div class="grid" id="ft-cards"></div>
      <div class="panel"><div class="section-title"><h2>Task Recovery & Reassignment History</h2></div><div class="table-wrap" id="ft-table"></div></div>
    </section>

    <!-- 11. SECURITY -->
    <section id="sec-security" class="section hidden">
      <div class="grid" id="sec-cards"></div>
      <div class="split-even">
        <div class="panel"><h2>Identity, TLS & Trust Boundary</h2><div class="details" id="sec-details"></div></div>
        <div class="panel"><h2>Security Audit Events</h2><div class="table-wrap" id="sec-events"></div></div>
      </div>
    </section>

    <!-- 12. LOGS -->
    <section id="sec-logs" class="section hidden">
      <div class="panel">
        <div class="section-title"><h2>Runtime Logs</h2></div>
        <div class="toolbar"><input id="logs-search" placeholder="Search logs…"><select id="logs-level"><option value="">All levels</option><option value="INFO">INFO</option><option value="WARNING">WARNING</option><option value="ERROR">ERROR</option></select></div>
        <pre class="result" id="logs-output" style="max-height:520px"></pre>
      </div>
    </section>

    <!-- 13. CONFIGURATION -->
    <section id="sec-configuration" class="section hidden">
      <div class="panel">
        <div class="section-title"><h2>Active Node Configuration</h2><span class="pill active">Secrets Redacted</span></div>
        <pre class="result" id="config-output"></pre>
      </div>
    </section>

    <!-- 14. SYSTEM INFORMATION -->
    <section id="sec-system" class="section hidden">
      <div class="panel">
        <h2>System & Runtime Information</h2>
        <div class="details" id="sys-details"></div>
      </div>
    </section>
  </main>
</div>

<script>
let token='', state=null, currentSection='overview', currentTaskDetail=null, selectedNodeId=null, ws=null, pollTimer=null;
const $=id=>document.getElementById(id);
function esc(v){return String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function pill(s){const r=String(s||'pending').toLowerCase();const c=['active','inactive','pending','running','completed','failed','cancelled','expired','retrying','scheduled','ok','warn','err'].includes(r)?r:'unknown';return '<span class="pill '+c+'">'+esc(s)+'</span>'}
function setNotice(id,msg,type){const n=$(id);n.className='notice '+type;n.textContent=msg}
function clearNotice(id){const n=$(id);n.className='notice';n.textContent=''}

async function api(path,options={}){
  const r=await fetch(path,{...options,headers:{'Authorization':'Bearer '+token,'Content-Type':'application/json',...(options.headers||{})}});
  const d=await r.json().catch(()=>({error:'Invalid response from dashboard'}));
  if(!r.ok)throw new Error(d.error||('Request failed ('+r.status+')'));
  return d;
}

function navigate(section){
  if(section!=='task-detail') currentTaskDetail=null;
  currentSection=section;
  document.querySelectorAll('.section').forEach(el=>el.classList.add('hidden'));
  const target=$('sec-'+section);
  if(target) target.classList.remove('hidden');
  document.querySelectorAll('#main-nav a').forEach(a=>a.classList.toggle('active',a.dataset.section===section));
  const titles={
    overview:['Overview','Real-time decentralized task broker telemetry and control.'],
    submit:['Submit Task','Submit a validated workload through the distributed scheduler.'],
    topology:['Network Topology','Live peer-to-peer mesh and DHT connections.'],
    nodes:['Nodes','Searchable registry of active and inactive cluster participants.'],
    'node-details':['Node Details','Detailed runtime, endpoint, and resource telemetry for one node.'],
    tasks:['Tasks','Distributed task queue, assignments, retries, and execution results.'],
    'task-detail':['Task Details','Live lifecycle history and execution output.'],
    scheduler:['Scheduler','Transparent weighted worker scoring and assignment decisions.'],
    monitoring:['Resource Monitoring','Live CPU, RAM, task throughput, and heartbeat RTT trends.'],
    events:['Network Events','Real-time categorized activity across discovery, gossip, and execution.'],
    'fault-tolerance':['Fault Tolerance','Heartbeat failure detection and orphaned task reassignment.'],
    security:['Security','Mutual TLS status, HMAC peer trust, and security audit telemetry.'],
    logs:['Logs','Searchable runtime log and event stream.'],
    configuration:['Configuration','Sanitized active node profile and network settings.'],
    system:['System Information','Host platform, Python environment, and MeshWeaver runtime metadata.']
  };
  const [t,sub]=titles[section]||['Control Center',''];
  $('page-title').textContent=t;$('page-subtitle').textContent=sub;
  if(section!=='task-detail') history.replaceState(null,'','/#'+section);
  if(state) renderCurrentSection();
}

function renderCards(el,items){
  $(el).innerHTML=items.map(([l,v,s])=>'<div class="card"><div class="stat-label">'+esc(l)+'</div><div class="stat">'+esc(v)+'</div>'+(s?'<div class="stat-sub">'+esc(s)+'</div>':'')+'</div>').join('');
}

function renderSparkline(svgId,values,color,maxVal=100){
  const svg=$(svgId);if(!svg)return;
  const clean=values.filter(v=>typeof v==='number'&&Number.isFinite(v));
  if(clean.length<2){svg.innerHTML='<text x="230" y="84" text-anchor="middle" fill="#8fa0bd" font-size="12">Collecting live samples…</text>';return}
  const hi=Math.max(maxVal,...clean,1);
  const pts=clean.map((v,i)=>[12+(i/(clean.length-1))*436, 144-(v/hi)*124]);
  const line=pts.map((p,i)=>(i===0?'M':'L')+p[0].toFixed(1)+','+p[1].toFixed(1)).join(' ');
  const area=line+` L${pts[pts.length-1][0].toFixed(1)},146 L${pts[0][0].toFixed(1)},146 Z`;
  svg.innerHTML=`<line x1="12" y1="146" x2="448" y2="146" stroke="#24324d"/><path d="${area}" fill="${color}22"/><path d="${line}" fill="none" stroke="${color}" stroke-width="2.5"/><text x="14" y="18" fill="#8fa0bd" font-size="11">max ${hi.toFixed(1)}</text><text x="446" y="18" text-anchor="end" fill="${color}" font-size="11">now ${clean[clean.length-1].toFixed(1)}</text>`;
}

function renderTopology(){
  if(!state||!state.topology)return;
  const nodes=state.topology.nodes||[], edges=state.topology.edges||[];
  $('topo-summary').textContent=nodes.length+' nodes · '+edges.length+' links';
  const svg=$('topo-svg'), w=900, h=420, cx=w/2, cy=h/2, r=Math.min(155,Math.max(95,nodes.length*15));
  const pos={};
  const remotes=nodes.filter(n=>!n.is_local);
  const local=nodes.find(n=>n.is_local);
  if(local) pos[local.node_id]=[cx,cy];
  remotes.forEach((n,i)=>{
    const a=(2*Math.PI*i)/Math.max(1,remotes.length)-Math.PI/2;
    pos[n.node_id]=[cx+r*Math.cos(a)*1.45, cy+r*Math.sin(a)];
  });
  let out='';
  edges.forEach(e=>{
    const a=pos[e.source], b=pos[e.target];
    if(!a||!b)return;
    const stroke=e.active?'#3b78b8':'#4f3444';
    const dash=e.kind==='dht'?'stroke-dasharray="4 4"':'';
    out+=`<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${stroke}" stroke-width="1.7" ${dash} opacity="0.75"/>`;
  });
  nodes.forEach(n=>{
    const p=pos[n.node_id]||[cx,cy];
    const fill=n.is_local?'#194c66':(n.status==='active'?'#153f34':'#472231');
    const stroke=n.is_local?'#5cd6e8':(n.status==='active'?'#6ae3a7':'#ff8496');
    out+=`<g class="topo-node" data-node="${esc(n.node_id)}" style="cursor:pointer"><circle cx="${p[0]}" cy="${p[1]}" r="${n.is_local?26:20}" fill="${fill}" stroke="${stroke}" stroke-width="2.5"/><text x="${p[0]}" y="${p[1]+4}" text-anchor="middle" fill="#eef3ff" font-size="11" font-weight="700">${esc(n.node_id.slice(0,11))}</text><text x="${p[0]}" y="${p[1]+34}" text-anchor="middle" fill="#8fa0bd" font-size="10">${esc(n.cpu_percent==null?n.status:Number(n.cpu_percent).toFixed(1)+'% CPU')}</text></g>`;
  });
  svg.innerHTML=out;
}

function renderState(data){
  state=data;
  $('node-id').textContent=data.node_id;
  $('submit-node').textContent=data.node_id;

  // Populate submit form selectors cleanly
  const wSel=$('worker'), prevW=wSel.value;
  wSel.replaceChildren(new Option('Automatic scheduler selection',''));
  (data.eligible_workers||[]).forEach(p=>wSel.add(new Option(p.node_id+' (CPU '+Number(p.cpu_percent).toFixed(1)+'%)',p.node_id)));
  if((data.eligible_workers||[]).some(p=>p.node_id===prevW)) wSel.value=prevW;

  const wlSel=$('workload'), prevWl=wlSel.value;
  let wlChanged=false;
  if(wlSel.options.length!==data.workloads.length){
    wlSel.replaceChildren(...data.workloads.map(w=>new Option(w.label,w.name)));
    wlChanged=true;
  }
  if(data.workloads.some(w=>w.name===prevWl)) wlSel.value=prevWl;
  if(wlChanged) updateWorkload();

  // Populate node detail selector
  const allNodes=data.all_nodes||[];
  const ndSel=$('nd-select'), prevNd=selectedNodeId||ndSel.value||data.node_id;
  ndSel.replaceChildren(...allNodes.map(n=>new Option(n.node_id+(n.is_local?' (Local)':''),n.node_id)));
  if(allNodes.some(n=>n.node_id===prevNd)){ndSel.value=prevNd;selectedNodeId=prevNd;}else if(allNodes[0]){selectedNodeId=allNodes[0].node_id;}

  renderCurrentSection();
}

function renderCurrentSection(){
  if(!state)return;
  const s=state.stats||{}, m=state.overview_metrics||{};
  if(currentSection==='overview'){
    renderCards('overview-cards',[
      ['Discovered Nodes',m.known_nodes??0,(m.online_nodes??0)+' online · '+(m.offline_nodes??0)+' offline'],
      ['Eligible Workers',(state.eligible_workers||[]).length,'Fresh telemetry & active'],
      ['Total Tasks',s.total??0,(s.pending??0)+' pending · '+(s.running??0)+' running'],
      ['Completed / Failed',(s.completed??0)+' / '+(s.failed??0),'Retries: '+(m.retried_tasks??0)],
      ['Local CPU / RAM',(m.cpu_percent==null?'N/A':m.cpu_percent.toFixed(1)+'%'),(m.ram_percent==null?'N/A':m.ram_percent.toFixed(1)+'% RAM')],
      ['Avg Latency / Rate',(m.avg_execution_latency_s==null?'—':m.avg_execution_latency_s.toFixed(4)+'s'),(m.throughput_tasks_per_min??0)+' tasks/min']
    ]);
    const tRows=(state.tasks||[]).slice(0,8).map(t=>`<tr class="clickable" data-task="${esc(t.task_id)}"><td><span class="link">${esc(t.task_id.slice(0,8))}…</span></td><td>${esc(t.name||t.task_type)}</td><td>${pill(t.status)}</td><td>${esc(t.worker_id||'—')}</td><td>${esc(t.retry_count)}</td></tr>`).join('');
    $('ov-tasks').innerHTML=tRows?'<div class="table-wrap"><table class="table"><thead><tr><th>Task</th><th>Workload</th><th>Status</th><th>Worker</th><th>Retries</th></tr></thead><tbody>'+tRows+'</tbody></table></div>':'<div class="empty">No tasks submitted yet.</div>';
    const pRows=(state.peers||[]).slice(0,8).map(p=>`<tr class="clickable" data-node="${esc(p.node_id)}"><td><span class="link">${esc(p.node_id)}</span></td><td>${pill(p.status)}</td><td>${esc(p.cpu_percent==null?'—':Number(p.cpu_percent).toFixed(1)+'%')}</td><td>${p.eligible?pill('active'):pill('inactive')}</td></tr>`).join('');
    $('ov-peers').innerHTML=pRows?'<div class="table-wrap"><table class="table"><thead><tr><th>Node</th><th>Status</th><th>CPU</th><th>Eligible</th></tr></thead><tbody>'+pRows+'</tbody></table></div>':'<div class="empty">Waiting for discovered peers…</div>';
    const eRows=(state.events||[]).slice(0,6).map(e=>`<div class="tl-item"><span><b>[${esc(e.category)}]</b> ${esc(e.message)}</span><span class="muted">${new Date(e.timestamp).toLocaleTimeString()}</span></div>`).join('');
    $('ov-events').innerHTML=eRows||'<div class="empty">No events recorded yet.</div>';
  }
  else if(currentSection==='topology'){ renderTopology(); }
  else if(currentSection==='nodes'){
    const q=$('nodes-search').value.trim().toLowerCase(), flt=$('nodes-filter').value;
    const rows=(state.all_nodes||[]).filter(n=>(flt==='all'||n.status===flt)&&(!q||n.node_id.toLowerCase().includes(q)||String(n.endpoint||'').toLowerCase().includes(q)));
    $('nodes-count').textContent=rows.length+' shown';
    $('nodes-table').innerHTML=rows.length?'<table class="table"><thead><tr><th>Node ID</th><th>Endpoint</th><th>Status</th><th>CPU</th><th>RAM</th><th>Active</th><th>Last Heartbeat</th><th>Resource TS</th></tr></thead><tbody>'+rows.map(n=>`<tr class="clickable" data-node="${esc(n.node_id)}"><td><span class="link">${esc(n.node_id)}</span>${n.is_local?' <span class="pill ok">LOCAL</span>':''}</td><td>${esc(n.endpoint)}</td><td>${pill(n.status)}</td><td>${esc(n.cpu_percent==null?'N/A':Number(n.cpu_percent).toFixed(1)+'%')}</td><td>${esc(n.ram_percent==null?'N/A':Number(n.ram_percent).toFixed(1)+'%')}</td><td>${esc(n.active_tasks??0)}</td><td>${esc(n.last_heartbeat_age||'—')}</td><td>${esc(n.resource_timestamp||'—')}</td></tr>`).join('')+'</tbody></table>':'<div class="empty">No matching nodes.</div>';
  }
  else if(currentSection==='node-details'){
    const n=(state.all_nodes||[]).find(x=>x.node_id===selectedNodeId)||(state.all_nodes||[])[0];
    if(n){
      $('nd-title').textContent=n.node_id+(n.is_local?' (Local Node)':'');
      const f=[['Node ID',n.node_id],['Status',n.status],['UDP Endpoint',n.endpoint],['TCP Port',n.tcp_port??'N/A'],['CPU %',n.cpu_percent??'N/A'],['RAM %',n.ram_percent??'N/A'],['Available RAM (MB)',n.ram_available_mb??'N/A'],['Active Tasks',n.active_tasks??0],['Last Heartbeat',n.last_heartbeat_age||'—']];
      $('nd-fields').innerHTML=f.map(([k,v])=>`<div class="detail-box"><small>${esc(k)}</small><b>${esc(v)}</b></div>`).join('');
      $('nd-extra').textContent=JSON.stringify(n,null,2);
    }
  }
  else if(currentSection==='tasks'){
    const q=$('tasks-search').value.trim().toLowerCase(), flt=$('tasks-filter').value;
    const rows=(state.tasks||[]).filter(t=>(flt==='all'||t.status===flt)&&(!q||t.task_id.toLowerCase().includes(q)||String(t.name||'').toLowerCase().includes(q)||t.task_type.toLowerCase().includes(q)||String(t.worker_id||'').toLowerCase().includes(q)));
    $('tasks-table').innerHTML=rows.length?'<table class="table"><thead><tr><th>Task ID</th><th>Name / Type</th><th>Status</th><th>Worker</th><th>Retries</th><th>Duration</th><th>Created</th></tr></thead><tbody>'+rows.map(t=>`<tr class="clickable" data-task="${esc(t.task_id)}"><td><span class="link">${esc(t.task_id.slice(0,12))}…</span></td><td>${esc(t.name?t.name+' ('+t.task_type+')':t.task_type)}</td><td>${pill(t.status)}</td><td>${esc(t.worker_id||'—')}</td><td>${esc(t.retry_count)}</td><td>${esc(t.execution_duration_seconds==null?'—':Number(t.execution_duration_seconds).toFixed(4)+'s')}</td><td>${new Date(t.created_at).toLocaleTimeString()}</td></tr>`).join('')+'</tbody></table>':'<div class="empty">No matching tasks.</div>';
  }
  else if(currentSection==='scheduler'){
    const scores=state.scheduler?.worker_scores||[];
    $('sched-workers').innerHTML=scores.length?'<table class="table"><thead><tr><th>Worker</th><th>Eligible</th><th>Total Score</th><th>CPU</th><th>Queue</th><th>Mem</th><th>Freshness</th><th>RTT (ms)</th><th>Reason</th></tr></thead><tbody>'+scores.map(w=>`<tr><td>${esc(w.node_id)}</td><td>${w.eligible?pill('active'):pill('failed')}</td><td><b>${esc(w.total_score??'—')}</b></td><td>${esc(w.cpu_percent??'—')}% (${esc(w.cpu_load_component)})</td><td>${esc(w.active_tasks+w.local_assigned_tasks)} (${esc(w.queue_load_component)})</td><td>${esc(w.memory_pressure_component)}</td><td>${esc(w.freshness_penalty_component)}</td><td>${esc(w.rtt_ms??'—')}</td><td>${esc(w.rejection_reason||'Eligible')}</td></tr>`).join('')+'</tbody></table>':'<div class="empty">No remote peers evaluated yet.</div>';
    const decs=state.scheduler?.decisions||[];
    $('sched-decisions').innerHTML=decs.length?'<table class="table"><thead><tr><th>Time</th><th>Task</th><th>Selected Worker</th><th>Score</th><th>Reason</th><th>Candidates</th></tr></thead><tbody>'+decs.map(d=>`<tr><td>${new Date(d.timestamp).toLocaleTimeString()}</td><td><a class="link" data-task="${esc(d.task_id)}">${esc(d.task_id.slice(0,10))}…</a></td><td>${esc(d.selected_worker_id)}</td><td>${esc(d.selected_score??'—')}</td><td>${esc(d.reason)}</td><td>${esc(d.eligible_count)}/${esc(d.candidate_count)}</td></tr>`).join('')+'</tbody></table>':'<div class="empty">No scheduling decisions recorded yet.</div>';
  }
  else if(currentSection==='monitoring'){
    const hist=state.metrics_history||[];
    const last=hist[hist.length-1]||{};
    $('mon-cpu-now').textContent=last.cpu_percent==null?'N/A':last.cpu_percent.toFixed(1)+'%';
    $('mon-ram-now').textContent=last.ram_percent==null?'N/A':last.ram_percent.toFixed(1)+'%';
    $('mon-tasks-now').textContent=`${last.completed_tasks??0} done · ${last.running_tasks??0} running`;
    $('mon-peers-now').textContent=`${last.active_peers??0} active · RTT ${last.avg_heartbeat_rtt_s==null?'—':(last.avg_heartbeat_rtt_s*1000).toFixed(1)+'ms'}`;
    renderSparkline('chart-cpu',hist.map(x=>x.cpu_percent),'#5cd6e8',100);
    renderSparkline('chart-ram',hist.map(x=>x.ram_percent),'#7ea3ff',100);
    renderSparkline('chart-tasks',hist.map(x=>x.completed_tasks),'#6ae3a7',10);
    renderSparkline('chart-peers',hist.map(x=>x.active_peers),'#f6c86e',10);
  }
  else if(currentSection==='events'){
    const q=$('events-search').value.trim().toLowerCase(), cat=$('events-cat').value;
    const rows=(state.events||[]).filter(e=>(!cat||e.category===cat)&&(!q||e.message.toLowerCase().includes(q)));
    $('events-table').innerHTML=rows.length?'<table class="table"><thead><tr><th>Time</th><th>Category</th><th>Level</th><th>Message</th></tr></thead><tbody>'+rows.map(e=>`<tr><td>${new Date(e.timestamp).toLocaleTimeString()}</td><td><span class="pill">${esc(e.category)}</span></td><td>${pill(e.level==='WARNING'?'warn':(e.level==='ERROR'?'err':'ok'))}</td><td>${esc(e.message)}</td></tr>`).join('')+'</tbody></table>':'<div class="empty">No matching events.</div>';
  }
  else if(currentSection==='fault-tolerance'){
    const ft=state.fault_tolerance||{};
    renderCards('ft-cards',[
      ['Heartbeat Interval',(ft.heartbeat_interval_seconds??'—')+'s','PING/PONG checks'],
      ['Heartbeat Timeout',(ft.heartbeat_timeout_seconds??'—')+'s','Marks unresponsive peers INACTIVE'],
      ['Result Timeout',(ft.task_result_timeout_seconds??'—')+'s','Triggers orphan task requeue'],
      ['Reassignments',(ft.recovery_history||[]).length,'Recorded recovery events']
    ]);
    const rows=ft.recovery_history||[];
    $('ft-table').innerHTML=rows.length?'<table class="table"><thead><tr><th>Time</th><th>Task ID</th><th>Failed Worker</th><th>Attempt</th><th>Reason</th><th>Outcome</th></tr></thead><tbody>'+rows.map(r=>`<tr><td>${new Date(r.timestamp).toLocaleTimeString()}</td><td><a class="link" data-task="${esc(r.task_id)}">${esc(r.task_id.slice(0,12))}…</a></td><td>${esc(r.failed_worker_id)}</td><td>${esc(r.attempt)}</td><td>${esc(r.reason)}</td><td>${pill(r.outcome==='REQUEUED'?'retrying':'failed')}</td></tr>`).join('')+'</tbody></table>':'<div class="empty">No worker failures or task reassignments observed yet.</div>';
  }
  else if(currentSection==='security'){
    const sec=state.security||{};
    renderCards('sec-cards',[
      ['Mutual TLS',sec.tls_enabled?'ENABLED':'DISABLED',sec.tls_subject||'TCP transport'],
      ['Signatures Verified',sec.signatures_verified??0,'HMAC-SHA256 valid'],
      ['Rejected Requests',sec.total_rejected??0,'Unsigned/Replay/Unauthorized'],
      ['Trusted HMAC Peers',sec.trusted_hmac_peer_count??0,'Allowlisted: '+(sec.trusted_serialized_peer_count??0)]
    ]);
    const det=[['Node Identity',state.node_id],['TLS Enabled',String(Boolean(sec.tls_enabled))],['Cert Subject',sec.tls_subject||'N/A'],['Cert Issuer',sec.tls_issuer||'N/A'],['Cert Valid Until',sec.tls_not_after||'N/A'],['Replay Guard Entries',sec.replay_guard_entries??0]];
    $('sec-details').innerHTML=det.map(([k,v])=>`<div class="detail-box"><small>${esc(k)}</small><b>${esc(v)}</b></div>`).join('');
    const sEv=sec.recent_events||[];
    $('sec-events').innerHTML=sEv.length?'<table class="table"><thead><tr><th>Time</th><th>Kind</th><th>Detail</th></tr></thead><tbody>'+sEv.map(e=>`<tr><td>${new Date(e.timestamp).toLocaleTimeString()}</td><td>${pill(e.kind==='signature_verified'?'active':'failed')}</td><td>${esc(e.detail)}</td></tr>`).join('')+'</tbody></table>':'<div class="empty">No security events recorded yet.</div>';
  }
  else if(currentSection==='logs'){
    const q=$('logs-search').value.trim().toLowerCase(), lvl=$('logs-level').value;
    const rows=(state.events||[]).filter(e=>(!lvl||e.level===lvl)&&(!q||e.message.toLowerCase().includes(q)||e.category.toLowerCase().includes(q)));
    $('logs-output').textContent=rows.map(e=>`${e.timestamp} [${e.level}] (${e.category}) ${e.message}`).join('\n')||'No matching logs.';
  }
  else if(currentSection==='configuration'){
    $('config-output').textContent=JSON.stringify(state.config||{},null,2);
  }
  else if(currentSection==='system'){
    const sys=state.system||{};
    const items=[['Node ID',state.node_id],['Role',sys.role||'worker'],['Profile',sys.profile||'development'],['MeshWeaver Version',sys.version||'0.1.0'],['Python Version',sys.python_version||'—'],['Platform',sys.platform||'—'],['Hostname',sys.hostname||'—'],['Uptime',sys.uptime_seconds==null?'—':sys.uptime_seconds+'s'],['UDP Endpoint',sys.udp_endpoint||'—'],['TCP Endpoint',sys.tcp_endpoint||'—'],['Dashboard URL',sys.dashboard_url||'—']];
    $('sys-details').innerHTML=items.map(([k,v])=>`<div class="detail-box"><small>${esc(k)}</small><b>${esc(v)}</b></div>`).join('');
  }
}

function updateWorkload(){
  if(!state)return;
  const w=state.workloads.find(x=>x.name===$('workload').value);
  if(!w)return;
  $('workload-help').textContent=w.description;
  $('args').value=JSON.stringify(w.example_args,null,2);
  $('kwargs').value=JSON.stringify(w.example_kwargs,null,2);
}

async function openTask(id){
  currentTaskDetail=id;
  navigate('task-detail');
  history.pushState(null,'','/tasks/'+encodeURIComponent(id));
  await loadDetail(id);
}

async function loadDetail(id){
  try{
    const d=await api('/api/tasks/'+encodeURIComponent(id));
    clearNotice('detail-error');
    $('detail-title').textContent=(d.name?d.name+' · ':'')+d.task_id;
    $('detail-status').className='pill '+d.status.toLowerCase();
    $('detail-status').textContent=d.status;
    $('cancel-task-btn').classList.toggle('hidden',!['PENDING','RUNNING'].includes(d.status));
    const fields=[
      ['Task type',d.task_type],
      ['Submitting node',d.submitting_node],
      ['Remote worker',d.worker_id||'Awaiting scheduler'],
      ['Created',new Date(d.created_at).toLocaleString()],
      ['Execution duration',d.execution_duration_seconds==null?'—':Number(d.execution_duration_seconds).toFixed(6)+' s'],
      ['Attempts / Retries',`${d.attempts} / ${d.retry_count}`]
    ];
    $('detail-fields').innerHTML=fields.map(([k,v])=>`<div class="detail-box"><small>${esc(k)}</small><b>${esc(v)}</b></div>`).join('');
    const life=(d.lifecycle_history||[]).map(item=>`<div class="tl-item"><span><b>${esc(item.stage)}</b> · ${esc(item.detail)}</span><span class="muted">${new Date(item.timestamp).toLocaleTimeString()}</span></div>`).join('');
    $('detail-lifecycle').innerHTML=life||'<div class="empty">No lifecycle events recorded.</div>';
    $('detail-args').textContent=JSON.stringify({args:d.args,kwargs:d.kwargs},null,2);
    $('detail-result').textContent=d.error?'Error: '+d.error:d.result===null?'No result returned yet.':JSON.stringify(d.result,null,2);
  }catch(err){setNotice('detail-error',err.message,'error')}
}

async function refresh(){
  if(!token)return;
  try{
    const data=await api('/api/state');
    renderState(data);
    if(currentTaskDetail) await loadDetail(currentTaskDetail);
  }catch(err){
    if(err.message.includes('Unauthorized')){
      token='';if(ws){ws.close();ws=null;}clearInterval(pollTimer);
      $('app').classList.add('hidden');$('login').classList.remove('hidden');
      setNotice('login-error',err.message,'error');
    }
  }
}

function connectWebSocket(){
  if(!token)return;
  const proto=location.protocol==='https:'?'wss':'ws';
  try{
    ws=new WebSocket(`${proto}://${location.host}/ws?token=${encodeURIComponent(token)}`);
    ws.onopen=()=>{$('ws-mode').textContent='WebSocket Connected';$('ws-badge').className='badge'};
    ws.onmessage=ev=>{
      try{
        const msg=JSON.parse(ev.data);
        if(msg.type==='state'&&msg.data){renderState(msg.data);if(currentTaskDetail)loadDetail(currentTaskDetail);}
      }catch(_){}
    };
    ws.onclose=()=>{
      $('ws-mode').textContent='Polling fallback (reconnecting…)';
      $('ws-badge').className='badge warn';
      if(token) setTimeout(connectWebSocket,2500);
    };
  }catch(_){$('ws-mode').textContent='HTTP Polling'}
}

$('login-form').addEventListener('submit',async e=>{
  e.preventDefault();token=$('token').value;
  try{
    await api('/api/state');
    $('login').classList.add('hidden');$('app').classList.remove('hidden');
    await refresh();connectWebSocket();
    pollTimer=setInterval(refresh,1500);
    const match=location.pathname.match(/^\/tasks\/([^/]+)$/);
    const hash=location.hash.replace(/^#/,'');
    if(match){await openTask(decodeURIComponent(match[1]))}
    else if(hash&&$('sec-'+hash)){navigate(hash)}
    else{navigate('overview')}
  }catch(err){token='';setNotice('login-error',err.message,'error')}
});

$('workload').addEventListener('change',updateWorkload);
$('nd-select').addEventListener('change',e=>{selectedNodeId=e.target.value;renderCurrentSection()});
['nodes-search','nodes-filter','tasks-search','tasks-filter','events-search','events-cat','logs-search','logs-level'].forEach(id=>{
  $(id).addEventListener('input',renderCurrentSection);
  $(id).addEventListener('change',renderCurrentSection);
});

$('task-form').addEventListener('submit',async e=>{
  e.preventDefault();clearNotice('submit-notice');
  const btn=$('submit-button');btn.disabled=true;btn.textContent='Validating and submitting…';
  try{
    const args=JSON.parse($('args').value), kwargs=JSON.parse($('kwargs').value);
    if(!Array.isArray(args)||kwargs===null||Array.isArray(kwargs)||typeof kwargs!=='object')
      throw new Error('Arguments must be a JSON array and keyword arguments a JSON object.');
    const rawTimeout=$('task-timeout').value.trim();
    const payload={
      workload:$('workload').value,args,kwargs,
      worker_id:$('worker').value||null,
      name:$('task-name').value.trim()||null,
      timeout_seconds:rawTimeout?Number(rawTimeout):null
    };
    const task=await api('/api/tasks',{method:'POST',body:JSON.stringify(payload)});
    setNotice('submit-notice','Task '+task.task_id+' accepted by '+task.submitting_node+'. Monitoring live execution…','ok');
    await refresh();await openTask(task.task_id);
  }catch(err){setNotice('submit-notice',err.message,'error')}
  finally{btn.disabled=false;btn.textContent='Submit to MeshWeaver'}
});

$('cancel-task-btn').addEventListener('click',async ()=>{
  if(!currentTaskDetail)return;
  try{await api('/api/tasks/'+encodeURIComponent(currentTaskDetail)+'/cancel',{method:'POST',body:'{}'});await refresh()}
  catch(err){setNotice('detail-error',err.message,'error')}
});

document.addEventListener('click',e=>{
  const secLink=e.target.closest('[data-section]');
  if(secLink){e.preventDefault();navigate(secLink.dataset.section);return}
  const taskEl=e.target.closest('[data-task]');
  if(taskEl){e.preventDefault();openTask(decodeURIComponent(taskEl.dataset.task));return}
  const nodeEl=e.target.closest('[data-node]');
  if(nodeEl){e.preventDefault();selectedNodeId=decodeURIComponent(nodeEl.dataset.node);navigate('node-details')}
});

$('back-link').addEventListener('click',e=>{e.preventDefault();navigate('tasks')});
window.addEventListener('popstate',()=>{
  const m=location.pathname.match(/^\/tasks\/([^/]+)$/);
  if(m){openTask(decodeURIComponent(m[1]))}else{navigate((location.hash||'#overview').slice(1))}
});
</script>
</body></html>"""
