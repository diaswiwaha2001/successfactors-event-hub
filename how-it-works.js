/* Presentation content contains no personal employee records or credentials. */
const briefingState = { tab: 'overview', flowStep: 0, playing: false, timer: null };
let briefingContext = {};
const briefingPublicApp = 'https://diaswiwaha2001.github.io/successfactors-event-hub/';
const briefingFlow = [
  ['users','Employee action','Transfer, promotion, manager change, name change, or time off.'],
  ['bell','Event subscription','SuccessFactors publishes a supported event to a configured subscriber.'],
  ['cloud','BTP event handler','An event receiver accepts the message and tracks its correlation ID.'],
  ['code','Business logic','Business rules validate, enrich, and decide what happens next.'],
  ['plug','OData API','A secure API call reads or updates approved business data.'],
  ['database','MDF extension','The intended custom object is updated and the result is monitored.']
];

function briefingLink(page, context) {
  return context.standalone ? briefingPublicApp+'#'+page : '#'+page;
}

function briefingStatus(label, kind='ready') {
  return `<span class="brief-status ${kind}">${icon(kind==='ready'?'checkCircle':kind==='pending'?'clock':'info')}${esc(label)}</span>`;
}

function briefingExecutive(context) {
  const privateCount = context.live && context.ready ? Number(context.employeeCount).toLocaleString() : '1,887';
  return `<section class="brief-hero"><div><div class="eyebrow">${icon('bolt')} PEOPLE EVENTS → BUSINESS OUTCOMES</div><h2>Every employee moment.<br><span>A connected next step.</span></h2><p>SuccessFactors Event Hub demonstrates how employee lifecycle changes can trigger visible, traceable business actions—while keeping extensibility outside the SuccessFactors core.</p><a class="btn btn-primary" href="${briefingLink(context.live?'employees':'dashboard',context)}">${context.live?'Explore employee profiles':'Open the interactive demo'} ${icon('arrowRight')}</a></div><div class="brief-hero-visual"><span class="brief-visual-label">THE BUSINESS STORY</span><div class="brief-visual-node">${icon('user')}<span>Employee moment</span></div><div class="brief-visual-connector"></div><div class="brief-visual-node accent">${icon('workflow')}<span>Intelligent next step</span></div><div class="brief-visual-connector"></div><div class="brief-visual-node">${icon('checkCircle')}<span>Visible business outcome</span></div></div></section>
    <div class="brief-mode-grid"><article class="card brief-mode-card"><span class="brief-card-label">PUBLIC DEMONSTRATION</span><div class="brief-mode-value">50 <small>employees</small> <span>·</span> 200 <small>seeded events</small></div><p>Fictional data. Event processing, retries, business-field edits, and MDF updates are simulated in the browser.</p>${briefingStatus('Available online','demo')}</article><article class="card brief-mode-card"><span class="brief-card-label">PRIVATE DATA CONNECTION</span><div class="brief-mode-value">${privateCount} <small>profile records</small></div><p>${context.live&&context.ready?'Loaded in this authenticated/private session.':'Previously validated in the private local environment.'} Real OAuth/OData reads through Python; no employee writes.</p>${briefingStatus(context.live&&context.ready?'Live in this private session':'Validated privately')}</article><article class="card brief-mode-card"><span class="brief-card-label">DEPLOYMENT & ACCESS</span><div class="brief-mode-value">${context.online?'Protected':'GitHub + Local'} <small>delivery</small></div><p>${context.online?'This workspace requires an approved GitHub identity.':'The public demo and HTML briefing are shareable on GitHub. Real employee data stays on the demo computer; it is not published online.'}</p>${briefingStatus(context.online?'Authenticated deployment':'Safe split deployment',context.online?'ready':'demo')}</article></div>
    <section class="card brief-business"><div class="brief-section-title"><span class="brief-number">01</span><div><h2>Why this matters to the business</h2><p>Expected benefits—not measured savings or production performance claims.</p></div></div><div class="brief-three-col">${[['activity','Visibility','One place to see what happened, whether it was processed, and what needs attention.'],['workflow','Extensibility','A side-by-side integration can add business rules and custom fields without modifying the HR core.'],['shield','Control','Correlation IDs, clear statuses, role boundaries, and secure API access make integrations easier to explain and govern.']].map(([symbol,title,text])=>`<article><div class="brief-feature-icon">${icon(symbol)}</div><h3>${title}</h3><p>${text}</p></article>`).join('')}</div></section>
    <section class="brief-talking-point"><span class="brief-card-label">ONE SENTENCE FOR YOUR FLL</span><blockquote>“We have an interactive event-integration demo and a verified, read-only SuccessFactors data connection. The next milestone is a securely hosted live workspace, followed by separately approved event subscriptions and MDF business logic.”</blockquote></section>`;
}

function briefingDemo(context) {
  return `<section class="card brief-section"><div class="brief-section-title"><span class="brief-number">02</span><div><h2>A three-minute demonstration</h2><p>A fictional employee transfer is the easiest story to follow.</p></div></div><div class="brief-walkthrough">${[
    ['0:00','Start with the Dashboard','Explain the four event KPIs, volume chart, event types, recent activity, and integration-health indicators.','dashboard'],
    ['0:30','Simulate an employee transfer','Choose a fictional employee and a business context. Publish a demo event; it appears immediately as Processing.','dashboard'],
    ['1:00','Trace the outcome','After roughly three seconds, the browser simulation marks the event Processed and updates the fictional employee’s assigned project.','events'],
    ['1:30','Inspect the employee extension','Show the profile, custom business fields, integration status, and event timeline. Clearly label MDF writeback as simulated.','employees'],
    ['2:00','Explain exceptions and the next milestone','Review a failed demo event, inspect its error/payload, and retry it. Finish by separating verified read-only data from planned live events.','how-it-works']
  ].map(([time,title,text,page],i)=>`<article class="brief-walk-step"><div class="brief-time">${time}</div><span class="brief-walk-index">${i+1}</span><div><h3>${title}</h3><p>${text}</p>${page!=='how-it-works'?`<a class="btn btn-quiet btn-small" href="${context.live?briefingPublicApp+'#'+page:briefingLink(page,context)}">Open mock demonstration ${icon('arrowRight')}</a>`:''}</div></article>`).join('')}</div></section>
    <section class="card brief-section"><div class="brief-section-title"><span class="brief-number">03</span><div><h2>Illustrate the intended event journey</h2><p>This animation does not publish a real SAP event or update a real employee.</p></div><div class="button-group"><button class="btn btn-primary btn-small" data-briefing-action="${briefingState.playing?'pause':'play'}">${icon(briefingState.playing?'clock':'bolt')}${briefingState.playing?'Pause':'Play illustration'}</button><button class="btn btn-small" data-briefing-action="reset">${icon('refresh')}Reset</button></div></div><div class="brief-flow">${briefingFlow.map(([symbol,title,text],i)=>`<article class="brief-flow-node ${i<briefingState.flowStep?'complete':''} ${i===briefingState.flowStep&&briefingState.playing?'current':''}"><span class="brief-flow-index">0${i+1}</span>${icon(i<briefingState.flowStep?'checkCircle':symbol)}<h3>${title}</h3><p>${text}</p></article>`).join('')}</div><div class="brief-flow-caption" role="status">${briefingState.flowStep===6?'Illustration complete. This is a reference workflow—not evidence of live SAP event delivery.':briefingState.playing?`Illustrating step ${briefingState.flowStep+1} of 6…`:'Reference SAP BTP workflow · All six steps are illustrative.'}</div></section>
    <div class="notice section-gap">${icon('info')}<span>The actual demo runs in JavaScript memory. Reloading resets its mock events and custom-field edits. The private live mode disables these writes and never attaches fictional events to real employees.</span></div>`;
}

function briefingArchitecture() {
  const privateNodes = [['code','Private Python backend','FastAPI · Server-side orchestration'],['lock','OAuth2 SAML bearer','Signed assertions · Protected private key'],['users','SuccessFactors OData','GET /odata/v2/User · Core profile fields'],['filter','Pagination & validation','All API-visible records · Count verification'],['dashboard','Private Event Hub UI','Read-only profiles · Search and pagination']];
  return `<section class="card brief-section"><div class="brief-section-title"><span class="brief-number">04</span><div><h2>What is implemented today</h2><p>Two deliberately separate experiences.</p></div></div><div class="brief-architecture-lane"><span class="brief-card-label">PUBLIC MOCK WEBSITE</span><div class="brief-simple-flow"><span>${icon('cloud')}GitHub Pages</span>${icon('arrowRight')}<span>${icon('code')}HTML / CSS / JavaScript</span>${icon('arrowRight')}<span>${icon('database')}Fictional in-memory data</span></div><p>No SAP credentials or real employee records are bundled into this public experience.</p></div><div class="brief-architecture-lane live"><span class="brief-card-label">VERIFIED PRIVATE DATA PATH</span><div class="brief-flow five">${privateNodes.map(([symbol,title,text],i)=>`<article class="brief-flow-node"><span class="brief-flow-index">0${i+1}</span>${icon(symbol)}<h3>${title}</h3><p>${text}</p></article>`).join('')}</div><p>The private connection reads employee ID, name, email, department, division, job title, location, manager, and employment status. Payroll, bank details, national IDs, and medical fields are not requested.</p></div></section>
    <section class="card brief-section"><div class="brief-section-title"><span class="brief-number">05</span><div><h2>Target SAP BTP extensibility architecture</h2><p>Reference design—not the current deployed backend.</p></div>${briefingStatus('Planned / illustrative','pending')}</div><div class="brief-flow">${briefingFlow.map(([symbol,title,text],i)=>`<article class="brief-flow-node"><span class="brief-flow-index">0${i+1}</span>${icon(symbol)}<h3>${title}</h3><p>${text}</p></article>`).join('')}</div><div class="brief-stack-tags"><span class="tag">Frontend target: SAPUI5 / Fiori Elements</span><span class="tag">Backend target: Node.js / SAP CAP</span><span class="tag">SAP BTP Event Mesh</span><span class="tag">Destination service</span><span class="tag">OData v2 / MDF</span></div><div class="notice section-gap">${icon('info')}<span>The shipped UI is Fiori/Horizon-inspired HTML, CSS, and JavaScript—not a SAPUI5/Fiori Elements runtime. The working live-data backend is Python, not SAP CAP or SAP BTP.</span></div></section>
    <section class="card brief-section"><div class="brief-section-title"><span class="brief-number">06</span><div><h2>Security and data boundaries</h2><p>What remains protected as the demo evolves.</p></div></div><div class="brief-three-col">${[['lock','Credentials stay server-side','Private keys are excluded from source and Docker build context. API tokens are not returned to the frontend.'],['shield','Live access is read-only','The backend exposes no employee update endpoint. Demonstration role switching is not production authorization.'],['database','No public employee-data export','Live snapshots remain in memory. Public briefing files contain aggregate delivery information, not personal records.']].map(([symbol,title,text])=>`<article><div class="brief-feature-icon">${icon(symbol)}</div><h3>${title}</h3><p>${text}</p></article>`).join('')}</div></section>`;
}

function briefingDelivery(context) {
  const rows = [
    ['Responsive Event Hub UI','Implemented','Dashboard, monitoring, employee extension, console, architecture, and user journey.','ready'],
    ['Public mock scenario','Available online','50 fictional employees and 200 seeded events. Processing, retry, and MDF updates are simulated.','demo'],
    ['Real employee profile reads',context.live&&context.ready?'Live in private session':'Validated locally','OAuth-secured Python/OData connection; verified baseline of 1,887 API-visible User records.','ready'],
    ['Authenticated online backend',context.online?'Available in this session':'Not deployed publicly','GitHub sign-in/account allowlist code is prepared and tested; reachable hosting is still required. ',context.online?'ready':'pending'],
    ['Live event subscription','Not configured','Requires a reachable authenticated receiver and confirmation of supported Intelligent Services events.','pending'],
    ['Live custom MDF data','Not configured','A tenant-specific MDF object and field mapping have not been selected.','pending'],
    ['Real employee/MDF writeback','Disabled','Requires a separately approved business rule, least-privilege API user, and controlled write scope.','pending']
  ];
  return `<section class="card brief-section"><div class="brief-section-title"><span class="brief-number">07</span><div><h2>Delivery status: facts, not assumptions</h2><p>Use this table when answering “what is real today?”</p></div></div><div class="table-scroll"><table class="brief-status-table"><thead><tr><th>Capability</th><th>Status</th><th>What to explain</th></tr></thead><tbody>${rows.map(([name,status,text,kind])=>`<tr><td><strong>${name}</strong></td><td>${briefingStatus(status,kind)}</td><td>${text}</td></tr>`).join('')}</tbody></table></div></section>
    <div class="brief-two-col"><section class="card brief-section"><h2>What we should not claim</h2><ul class="brief-checklist negative"><li>The public demo receives real SuccessFactors events.</li><li>The mock KPIs are live production integration metrics.</li><li>SAP BTP or CAP is already deployed for this website.</li><li>The demo changed an actual employee or MDF object.</li><li>All SuccessFactors domains—including payroll—were retrieved.</li><li>The online real-data workspace is ready before its hosting and access controls are verified.</li></ul></section><section class="card brief-section"><h2>The next decisions</h2><ol class="brief-roadmap"><li><strong>Approve a reachable hosting/access path.</strong><span>Authenticated HTTPS service; no publicly exposed employee data.</span></li><li><strong>Deploy and validate read-only access.</strong><span>Verify identity, secrets, pagination, and the full UI.</span></li><li><strong>Confirm event availability and configure subscriptions.</strong><span>Use a controlled employee-action test only with approval.</span></li><li><strong>Approve any MDF/business-rule write scope separately.</strong><span>Use a dedicated least-privilege API user and clear audit controls.</span></li></ol></section></div>
    <details class="card brief-deployment-notes"><summary>${icon('info')}Why the real-data version stays local</summary><p>GitHub Pages serves static HTML, CSS, and JavaScript. It cannot run the Python backend or safely hold SAP signing keys. The selected delivery is a public mock demonstration plus a private local live-data workspace. Cloud attempts encountered billing or network constraints; no paid service was activated and no SAP credentials were uploaded to those hosts. A separately authenticated host is needed only if real employee data must be demonstrated online.</p></details>
    <section class="brief-talking-point"><span class="brief-card-label">THE ASK TO YOUR FLL</span><blockquote>“Approve the next controlled demonstration milestone: secure hosting and read-only access first, then an agreed event catalogue and business-rule scope. We are not requesting uncontrolled production employee updates.”</blockquote></section>`;
}

function briefingSpeakerNotes() {
  return 'SUCCESSFACTORS EVENT HUB — FLL TALK TRACK\n\n0:00 — Purpose: make employee moments visible and demonstrate an intelligent, traceable next step.\n0:30 — Show the Dashboard. Its public metrics are seeded demo data, not production integration statistics.\n1:00 — Simulate a fictional employee transfer. The browser changes Processing to Processed and updates a mock extension field. No SAP event or employee write occurs.\n1:30 — Show monitoring, errors/retries, and the employee extension. Explain how correlation IDs and status improve operational visibility.\n2:00 — Separate the real capability: a Python backend has validated OAuth-secured, read-only OData profile reads for 1,887 records in a private environment. This is not a live event subscription or MDF writeback.\n2:30 — Explain the target BTP/CAP/OData/MDF architecture and the next approval: reachable secure hosting, identity controls, an agreed event catalogue, and separately approved business rules.\n\nKey boundary: the public GitHub Pages site is a mock demo. Private keys and personal employee records are not published to GitHub. Real employee writes remain disabled.';
}

function renderHowItWorks(context = {}) {
  briefingContext = { ...context };
  const content = { overview: briefingExecutive, demo: briefingDemo, architecture: briefingArchitecture, status: briefingDelivery };
  return `<div class="briefing" data-briefing-root><div class="breadcrumb"><span>SuccessFactors Event Hub</span>${icon('chevronRight')}<span>FLL briefing</span></div><div class="page-heading"><div><h1>How It Works</h1><p class="page-subtitle">A presentation-ready explanation for your FLL and SAP stakeholders.</p></div><div class="heading-actions"><button class="btn" data-briefing-action="print">${icon('book')}Print / Save PDF</button><a class="btn btn-primary" href="briefing.html" download>${icon('download')}Download HTML</a></div></div><div class="brief-summary-line"><span class="tag">FLL / STAKEHOLDER BRIEFING</span><span>${context.live?'Private live context · Read only':'Public presentation · No personal employee records'}</span></div><div class="brief-tabs" role="tablist" aria-label="Briefing sections">${[['overview','Executive overview'],['demo','Demo walkthrough'],['architecture','Technical design'],['status','Delivery & next steps']].map(([tab,label])=>`<button id="brief-tab-${tab}" role="tab" aria-controls="brief-content" aria-selected="${briefingState.tab===tab}" tabindex="${briefingState.tab===tab?0:-1}" class="${briefingState.tab===tab?'active':''}" data-briefing-tab="${tab}">${label}</button>`).join('')}</div><div id="brief-content" class="brief-tab-content" role="tabpanel" aria-labelledby="brief-tab-${briefingState.tab}">${content[briefingState.tab](context)}</div><details class="card brief-speaker-notes"><summary>${icon('book')}Three-minute speaker notes <span>Ready to read aloud</span></summary><div><textarea aria-label="FLL speaker notes" readonly>${esc(briefingSpeakerNotes())}</textarea><button class="btn btn-small" data-briefing-action="copy">${icon('book')}Copy talk track</button></div></details><footer class="brief-footer"><span>${icon('shield')}Briefing content contains no personal employee records.</span><span data-briefing-announcement role="status"></span><a href="${briefingLink(context.live?'employees':'dashboard',context)}">${context.live?'Open employee workspace':'Open mock website'} ${icon('arrowRight')}</a></footer></div>`;
}

function briefingRefresh() {
  const root = document.querySelector('[data-briefing-root]');
  if (root) root.outerHTML = renderHowItWorks(briefingContext);
}

function briefingTick() {
  if (!document.querySelector('[data-briefing-root]') || !briefingState.playing) return;
  briefingState.flowStep++;
  if (briefingState.flowStep >= 6) briefingState.playing = false;
  briefingRefresh();
  if (briefingState.playing) briefingState.timer = setTimeout(briefingTick, 900);
}

if (typeof document !== 'undefined') document.addEventListener('keydown', event => {
  const tab=event.target.closest('[data-briefing-tab]');
  if(!tab||!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
  event.preventDefault();
  const tabs=['overview','demo','architecture','status'];
  const index=tabs.indexOf(tab.dataset.briefingTab);
  const next=event.key==='Home'?0:event.key==='End'?3:(index+(event.key==='ArrowRight'?1:3))%4;
  clearTimeout(briefingState.timer);briefingState.playing=false;briefingState.tab=tabs[next];briefingRefresh();
  document.getElementById('brief-tab-'+tabs[next]).focus();
});

if (typeof document !== 'undefined') document.addEventListener('click', async event => {
  const button = event.target.closest('[data-briefing-tab],[data-briefing-action]');
  if (!button) return;
  if (button.dataset.briefingTab) {
    clearTimeout(briefingState.timer); briefingState.playing = false;
    briefingState.tab = button.dataset.briefingTab; briefingRefresh(); return;
  }
  const action = button.dataset.briefingAction;
  if (action === 'play') {
    if (briefingState.flowStep >= 6) briefingState.flowStep = 0;
    briefingState.playing = true; briefingRefresh();
    clearTimeout(briefingState.timer); briefingState.timer = setTimeout(briefingTick, 900);
  }
  if (action === 'pause' || action === 'reset') {
    clearTimeout(briefingState.timer); briefingState.playing = false;
    if (action === 'reset') briefingState.flowStep = 0;
    briefingRefresh();
  }
  if (action === 'copy') {
    try { await navigator.clipboard.writeText(briefingSpeakerNotes()); document.querySelector('[data-briefing-announcement]').textContent = 'Talk track copied.'; }
    catch { const notes=document.querySelector('.brief-speaker-notes'); notes.open=true; notes.querySelector('textarea').focus(); notes.querySelector('textarea').select(); document.querySelector('[data-briefing-announcement]').textContent='Select and copy the speaker notes manually.'; }
  }
  if (action === 'print') {
    const print = document.createElement('article'); print.id='briefing-print';
    print.innerHTML=`<h1>SuccessFactors Event Hub</h1><p class="brief-print-subtitle">FLL / Stakeholder Briefing · Public mock + verified private read-only data connection</p>${briefingExecutive(briefingContext)}${briefingDemo(briefingContext)}${briefingArchitecture()}${briefingDelivery(briefingContext)}`;
    document.body.appendChild(print); document.body.classList.add('briefing-printing');
    const cleanup=()=>{print.remove();document.body.classList.remove('briefing-printing');};
    window.addEventListener('afterprint',cleanup,{once:true}); window.print();
  }
});
