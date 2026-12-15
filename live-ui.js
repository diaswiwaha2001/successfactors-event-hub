/* Private live mode: data is fetched from the same-origin Python backend, never bundled in GitHub. */
if (window.EVENT_HUB_RUNTIME?.mode === 'live') {
  const online = window.EVENT_HUB_RUNTIME.hosting === 'production';
  const codespaces = window.EVENT_HUB_RUNTIME.hosting === 'codespaces';
  const live = { connection: null, phase: 'loading', error: '', directorySearch: '', directoryPage: 1, poll: null, loadGeneration: 0, notifications: [], notificationCount: 0, receiver: null, notificationError: '', feed: null };
  events.splice(0);
  employees.splice(0);
  eventTypes.forEach(type => subscriptions[type] = false);
  state.role = 'Viewer';
  state.employeeId = null;
  const liveAvatar = employee => `<span class="avatar">${esc(employee.initials)}</span>`;
  const privateFlow = () => `<div class="banner-flow" aria-label="SuccessFactors employee profiles flow through the private Python backend into Event Hub"><div class="banner-node" data-label="SuccessFactors">${icon('users')}</div><span class="banner-line"></span><div class="banner-node center" data-label="Python API">${icon('code')}</div><span class="banner-line"></span><div class="banner-node" data-label="Event Hub">${icon('dashboard')}</div></div>`;
  const liveEmployeeButton = employee => `<button class="employee-cell row-link" data-employee="${esc(employee.id)}">${liveAvatar(employee)}<span><span class="employee-name">${esc(employee.name)}</span><span class="employee-id">${esc(employee.id)}</span></span></button>`;
  const liveActions = () => `<span class="live-indicator"><span class="status-dot"></span>Live · Read only</span><button class="btn btn-primary" data-live-action="sync" ${live.phase==='loading'?'disabled':''}>${icon('refresh')}<span>${live.phase==='loading'?'Synchronizing…':'Sync Employees'}</span></button>`;
  const liveFootnote = () => `<footer class="page-footer"><span class="footer-status"><span class="status-dot"></span>Private SuccessFactors data · ${live.connection?.lastSync?`Synced ${esc(dateTime(live.connection.lastSync))}`:'Awaiting initial synchronization'}</span><span class="footer-right">Python · OAuth2 · Read-only OData</span></footer>`;
  const liveNotice = () => `<div class="notice">${icon('shield')}<span>Private live connection · ${esc(live.connection?.companyId||'Connecting…')} · Employee profiles are read-only. Event subscriptions and MDF writeback are not configured.</span></div>`;
  const liveEmpty = () => `<div class="empty-state">${icon(live.phase==='error'?'xCircle':'refresh')}<h3>${live.phase==='error'?'Employee synchronization failed':'Loading SuccessFactors profiles'}</h3><p>${live.phase==='error'?esc(live.error):`${live.connection?.loaded||0}${live.connection?.total?` / ${live.connection.total}`:''} profiles read. A complete snapshot will appear when pagination finishes.`}</p>${live.phase==='error'?'<button class="btn" data-live-action="sync">Retry Read-Only Sync</button>':''}</div>`;
  const profileOptions = () => employees.map(employee=>`<option value="${esc(employee.id)}" ${employee.id===state.employeeId?'selected':''}>${esc(employee.name)} · ${esc(employee.id)}</option>`).join('');
  const field = (label,value) => `<div><span class="field-label">${esc(label)}</span><span class="field-value" style="overflow-wrap:anywhere">${esc(value||'Not provided')}</span></div>`;
  const liveStatusBadge = employee => `<span class="status-badge ${employee.employmentStatus==='Active'?'':'pending'}">${icon(employee.employmentStatus==='Active'?'check':'clock')}${esc(employee.employmentStatus)}</span>`;

  function liveKpis() {
    const active = employees.filter(employee=>employee.employmentStatus==='Active').length;
    const departments = new Set(employees.map(employee=>employee.department).filter(value=>value!=='Not provided')).size;
    return `<div class="kpi-grid">${[
      ['Employees Loaded',employees.length,'users','',live.phase==='ready'?'Complete tenant snapshot':'Synchronization pending'],
      ['Active Employees',active,'checkCircle','green','Active and inactive profiles included'],
      ['Departments',departments,'building','purple','Distinct departments from Employee Central'],
      ['Last Sync Duration',live.connection?.duration??'—','clock','',live.connection?.lastSync?relativeTime(live.connection.lastSync):'Initial synchronization']
    ].map(([label,value,symbol,cls,meta])=>`<article class="card kpi-card"><div class="kpi-label">${label}<span class="kpi-icon ${cls}">${icon(symbol)}</span></div><div class="kpi-value">${esc(value)}${label==='Last Sync Duration'&&value!=='—'?'<small>s</small>':''}</div><div class="kpi-meta">${icon('shield','text-green')}<span>${esc(meta)}</span></div></article>`).join('')}</div>`;
  }

  function departmentChart() {
    const grouped = new Map();
    employees.forEach(employee=>grouped.set(employee.department,(grouped.get(employee.department)||0)+1));
    const counts = [...grouped].sort((a,b)=>b[1]-a[1]).slice(0,6);
    const max = Math.max(1,...counts.map(([,count])=>count));
    return `<div class="live-department-chart">${counts.map(([name,count])=>`<div class="live-bar-row"><span title="${esc(name)}">${esc(name)}</span><div class="live-bar-track"><div style="width:${count/max*100}%"></div></div><strong>${count}</strong></div>`).join('')}</div>`;
  }

  function liveDashboard() {
    return `${breadcrumb('Dashboard')}${pageHeading('Dashboard','Your real SuccessFactors workforce, connected through Python.',liveActions())}${liveNotice()}
      <section class="welcome-banner"><div class="welcome-copy"><div class="eyebrow">${icon('plug')} REAL DATA. PRIVATE CONNECTION.</div><h2>Your workforce. Now connected.</h2><p>${live.phase==='ready'?`<strong>${employees.length.toLocaleString()} employee profiles</strong> loaded from your SuccessFactors tenant.<br>OAuth-secured reads. No employee writes. No private data in GitHub.`:'Reading a complete, paginated employee snapshot from SuccessFactors.'}</p></div>${privateFlow()}</section>
      ${liveKpis()}${live.phase!=='ready'?`<section class="card">${liveEmpty()}</section>`:`<div class="analytics-grid"><section class="card"><div class="card-header"><div><h2>Employees by Department</h2><p class="card-subtitle">Top six departments · Live profile data</p></div><span class="tag">${employees.length} profiles</span></div>${departmentChart()}</section><section class="card"><div class="card-header"><h2>Connection Workflow</h2>${badge('Connected')}</div><div class="card-body">${[['Dedicated OAuth client','Registered certificate · Bound API user'],['SAML bearer authentication','Server-side signed assertions'],['OData employee reads','All pages fetched and count verified'],['Private UI snapshot','Read-only · In-memory only']].map(([label,detail])=>`<div class="settings-line"><div><h4>${label}</h4><p>${detail}</p></div>${icon('checkCircle','text-green')}</div>`).join('')}</div></section></div><section class="card section-gap"><div class="card-header" style="padding-bottom:20px"><div><h2>Employee Preview</h2><p class="card-subtitle">Real records from the connected tenant</p></div><a href="#employees" class="btn btn-quiet">View all ${employees.length} profiles ${icon('arrowRight')}</a></div><div class="table-scroll"><table class="live-directory-table"><thead><tr><th>Employee</th><th>Job title</th><th>Department</th><th>Location</th><th>Status</th></tr></thead><tbody>${employees.slice(0,6).map(employee=>`<tr><td>${liveEmployeeButton(employee)}</td><td>${esc(employee.title)}</td><td>${esc(employee.department)}</td><td class="muted">${esc(employee.location)}</td><td>${liveStatusBadge(employee)}</td></tr>`).join('')}</tbody></table></div></section>`}${liveFootnote()}`;
  }

  function directoryMatches() {
    const query = live.directorySearch.toLowerCase().trim();
    return employees.filter(employee=>!query||`${employee.name} ${employee.id} ${employee.department} ${employee.title} ${employee.location}`.toLowerCase().includes(query));
  }

  function directoryRows() {
    const rows=directoryMatches();
    const pages=Math.max(1,Math.ceil(rows.length/10));
    live.directoryPage=Math.min(live.directoryPage,pages);
    const start=(live.directoryPage-1)*10;
    return {body:rows.slice(start,start+10).map(employee=>`<tr><td>${liveEmployeeButton(employee)}</td><td>${esc(employee.title)}</td><td>${esc(employee.department)}</td><td>${liveStatusBadge(employee)}</td><td><button class="icon-button row-arrow" data-employee="${esc(employee.id)}" aria-label="View employee profile">${icon('chevronRight')}</button></td></tr>`).join('')||'<tr><td colspan="5"><div class="empty-state">No matching employee profiles.</div></td></tr>',footer:`<span>${rows.length?`${start+1}–${Math.min(start+10,rows.length)} of ${rows.length} employees`:'No results'}</span><div class="pagination"><button class="page-button" data-live-page="${live.directoryPage-1}" ${live.directoryPage===1?'disabled':''} aria-label="Previous employee page">${icon('chevronLeft')}</button><span class="tag">Page ${live.directoryPage} of ${pages}</span><button class="page-button" data-live-page="${live.directoryPage+1}" ${live.directoryPage===pages?'disabled':''} aria-label="Next employee page">${icon('chevronRight')}</button></div>`};
  }

  function liveEmployees() {
    const employee=employees.find(item=>item.id===state.employeeId)||employees[0];
    if(!employee) return `${breadcrumb('Employee Extension')}${pageHeading('Employee Extension','All available employee profiles from SuccessFactors.',liveActions())}<section class="card">${liveEmpty()}</section>${liveFootnote()}`;
    state.employeeId=employee.id;
    const directory=directoryRows();
    return `${breadcrumb('Employee Extension')}<div class="page-heading employee-heading"><div><h1>Employee Extension</h1><p class="page-subtitle">${employees.length.toLocaleString()} real employee profiles · Read-only SuccessFactors integration.</p></div><div class="heading-actions"><select class="small-select filter-select employee-select" id="employee-select" aria-label="Select employee">${profileOptions()}</select></div></div>${liveNotice()}
      <section class="card profile-card"><span class="avatar profile-avatar">${esc(employee.initials)}</span><div class="profile-copy"><h2>${esc(employee.name)}</h2><p>${esc(employee.title)} · ${esc(employee.department)}</p><div class="profile-meta"><span>${icon('user')}${esc(employee.id)}</span><span>${icon('location')}${esc(employee.location)}</span><span>${icon('mail')}${esc(employee.email)}</span></div></div><div class="profile-status">${liveStatusBadge(employee)}<p>Live source · ${esc(live.connection?.companyId||'')}</p></div></section>
      <div class="employee-grid"><section class="card"><div class="card-header"><div><h2>Employee Profile Overview</h2><p class="card-subtitle">Actual values returned by SuccessFactors OData</p></div><span class="tag">Read only</span></div><div class="card-body form-grid">${[['Employee ID',employee.id],['Department',employee.department],['Job title',employee.title],['Manager',employee.manager],['Division',employee.division],['Employment status',employee.employmentStatus],['Email',employee.email],['Location',employee.location]].map(([label,value])=>field(label,value)).join('')}</div></section><section class="card"><div class="card-header"><h2>Extension & Event Status</h2><span class="tag">Not configured</span></div><div class="card-body"><div class="settings-line"><div><h4>Custom MDF object</h4><p>No live MDF object has been selected. No fictional extension data is attached to this employee.</p></div>${icon('database','muted')}</div><div class="settings-line"><div><h4>Event subscriptions</h4><p>No live event receiver is configured. Historical employee actions are not available from this User API query.</p></div>${icon('bell','muted')}</div><div class="settings-line"><div><h4>Employee writeback</h4><p>Disabled in the frontend and backend. The service exposes no employee write API.</p></div>${icon('lock','text-green')}</div></div></section></div>
      <section class="card section-gap"><div class="card-header"><div><h2>Employee Directory <span class="count-text">${employees.length}</span></h2><p class="card-subtitle">Search and paginate all loaded records</p></div><button class="btn btn-small" data-live-action="sync">${icon('refresh')}Sync</button></div><div class="filter-bar"><div class="search-input" style="max-width:none">${icon('search')}<input id="live-directory-search" aria-label="Search live employees" placeholder="Search names, employee IDs, departments, or locations…" value="${esc(live.directorySearch)}"></div></div><div class="table-scroll"><table class="live-directory-table"><thead><tr><th>Employee</th><th>Job title</th><th>Department</th><th>Status</th><th aria-label="Actions"></th></tr></thead><tbody id="live-directory-rows">${directory.body}</tbody></table></div><div class="table-card-footer" id="live-directory-pagination">${directory.footer}</div></section>${liveFootnote()}`;
  }

  function liveIntegration() {
    const connection=live.connection||{};
    return `${breadcrumb('Integration Console')}${pageHeading('Integration Console','A real, private Python → SuccessFactors OData connection.',liveActions())}${liveNotice()}<div class="integration-summary"><section class="card service-card"><div class="service-card-icon">${icon('users')}</div><div><h3>SuccessFactors</h3><p><span class="status-dot"></span>${live.phase==='ready'?'Employee reads verified':'Synchronizing'} · ${esc(connection.companyId||'')}</p></div></section><section class="card service-card"><div class="service-card-icon">${icon('code')}</div><div><h3>Python Backend</h3><p><span class="status-dot"></span>Private · Loopback only · FastAPI</p></div></section><section class="card service-card"><div class="service-card-icon">${icon('shield')}</div><div><h3>OAuth Authentication</h3><p>${connection.tokenValid?'Token valid · Server-side only':'Awaiting token validation'}</p></div></section></div>
      <div class="console-grid"><section class="card"><div class="card-header"><div><h2>Real Connection Configuration</h2><p class="card-subtitle">No passwords or bearer tokens are returned to the browser</p></div><span class="tag">Read only</span></div><div class="card-body form-grid">${[['Company ID',connection.companyId],['API user',connection.apiUser],['API base URL',connection.apiBaseUrl],['Authentication',connection.authentication],['OAuth application',connection.oauthApplication],['Loaded profiles',employees.length],['Last successful sync',connection.lastSync?dateTime(connection.lastSync):'Pending'],['Pagination status',live.phase==='ready'?'Complete · Count verified':live.phase]].map(([label,value])=>field(label,value)).join('')}</div></section><section class="card"><div class="card-header"><h2>Safety & Integration Boundaries</h2>${icon('shield','text-green')}</div><div class="card-body">${[['Employee data','All API-visible active and inactive User profile records'],['Sensitive domains','No payroll, bank, national-ID, or medical fields requested'],['Credentials',online?'Private signing key is protected server-side; never in GitHub':'Private signing key stays on this computer; never in GitHub'],['Data retention','Employee snapshot is held only in server/browser memory'],['Events & MDF','Not configured · No invented event history or MDF fields'],['Hosting',online?'GitHub-authenticated HTTPS workspace · Explicit account allowlist':'Private localhost preview. Public GitHub Pages remains the mock demo.']].map(([label,value])=>`<div class="settings-line"><div><h4>${label}</h4><p>${value}</p></div>${icon('check','text-green')}</div>`).join('')}</div></section></div><section class="card section-gap"><div class="card-header" style="padding-bottom:20px"><div><h2>Live API Monitoring</h2><p class="card-subtitle">Actual API connectivity, not simulated health checks</p></div></div><div class="table-scroll"><table class="api-table"><thead><tr><th>Endpoint</th><th>Method</th><th>Purpose</th><th>Status</th><th>Records</th></tr></thead><tbody><tr><td class="mono">/oauth/token</td><td><span class="tag">POST</span></td><td>Obtain server-side OAuth token</td><td>${connection.tokenValid?badge('Healthy'):'Pending'}</td><td>—</td></tr><tr><td class="mono">/odata/v2/User</td><td><span class="tag">GET</span></td><td>Read employee profile pages</td><td>${live.phase==='ready'?badge('Healthy'):esc(live.phase)}</td><td>${employees.length} / ${connection.total??'—'}</td></tr></tbody></table></div></section>${live.phase==='error'?`<div class="notice section-gap">${icon('xCircle')}<span>${esc(live.error)}</span></div>`:''}${liveFootnote()}`;
  }

  function liveEvents() {
    const receiver=live.receiver||live.connection?.eventReceiver||{};
    return `${breadcrumb('Event Monitoring')}${pageHeading('Event Monitoring','Real receiver prepared. SuccessFactors publisher connection still needs verification.',`<button class="btn" data-live-action="refresh-events">${icon('refresh')}Refresh Notifications</button>`)}<div class="notice">${icon('info')}<span>No simulated events are mixed into this view. An authenticated notification is not yet proof of a genuine SF business event: corroborate it with SF Event Monitoring. Employee and MDF writes remain disabled.</span></div><section class="card section-gap"><div class="card-header"><div><h2>Job Transfer Receiver</h2><p class="card-subtitle">Integration Center REST/JSON · Dedicated Basic auth · Private durable inbox</p></div><span class="tag">${receiver.configured?'Publisher verification pending':'Awaiting approved endpoint'}</span></div><div class="card-body form-grid">${[['Tenant event','Job Transfer — confirmed in Intelligent Services Center'],['Approved callback URL',receiver.callbackUrl||'Not provided'],['Authentication',receiver.authentication||'Prepared Basic adapter; gateway method must be confirmed'],['Publisher subscription','Not yet confirmed'],['Event data retention',receiver.retentionHours?`${receiver.retentionHours} hours in the private inbox`:'Private retention policy'],['Received business notifications',live.notificationCount]].map(([label,value])=>field(label,value)).join('')}</div></section><section class="card section-gap">${live.notifications.length?`<div class="card-header" style="padding-bottom:20px"><h2>Authenticated Notifications <span class="count-text">${live.notificationCount}</span></h2><span class="tag">Source corroboration required</span></div><div class="table-scroll"><table class="monitor-table"><thead><tr><th>Delivery ID</th><th>Event type</th><th>Employee ID</th><th>Received at</th><th>Status</th><th>Business origin</th><th aria-label="Actions"></th></tr></thead><tbody>${live.notifications.map(notification=>`<tr><td class="mono"><button class="row-link" data-notification="${esc(notification.deliveryId)}">${esc(notification.deliveryId.slice(0,15))}…</button></td><td>${esc(notification.eventType)}</td><td class="mono">${esc(notification.employeeId||'—')}</td><td class="time-cell">${esc(dateTime(notification.receivedAt))}</td><td><span class="status-badge processing">${icon('check')}Authenticated</span></td><td><span class="tag">Not yet corroborated</span></td><td><button class="icon-button" data-notification="${esc(notification.deliveryId)}" aria-label="View minimized notification">${icon('chevronRight')}</button></td></tr>`).join('')}</tbody></table></div>`:`<div class="empty-state">${icon('bell')}<h3>${receiver.configured?'Waiting for authenticated notifications':'No live event subscription'}</h3><p>${receiver.configured?'The receiver is configured, but no business notification has arrived. Configure and verify the SF publisher before performing the approved test transfer.':'Provide the company-approved HTTPS receiver URL and authentication method. Localhost and GitHub Pages cannot receive SF server delivery.'}</p><a href="#integration" class="btn">View Real Connection ${icon('arrowRight')}</a></div>`}</section>${live.notificationError?`<div class="notice section-gap">${icon('info')}<span>${esc(live.notificationError)}</span></div>`:''}<section class="card section-gap"><div class="card-body"><h3>Controlled acceptance sequence</h3><ol class="brief-roadmap"><li><strong>Deploy the authenticated receiver on the approved HTTPS service.</strong><span>Keep its credentials and inbox outside public source.</span></li><li><strong>Add a separate Integration Center activity to Job Transfer.</strong><span>Preserve the tenant's existing Benefits subscriber.</span></li><li><strong>You perform the approved test-employee transfer.</strong><span>Only after sender/receiver configuration is ready.</span></li><li><strong>Corroborate SF publication, delivery, and the inbox record.</strong><span>Do not count connectivity tests or synthetic fixtures as real employee events.</span></li></ol></div></section>${liveFootnote()}`;
  }

  function liveOverview() {
    return `${breadcrumb('Getting Started')}<section class="landing-hero"><div class="landing-copy"><div class="eyebrow">${icon('shield')} PRIVATE SUCCESSFACTORS CONNECTION</div><h1>Real people data.<br><span>Securely connected.</span></h1><p>The same Event Hub experience now reads ${employees.length||'your'} real employee profiles through a local Python backend. OAuth credentials stay server-side, and employee updates are disabled.</p><div class="button-group"><a href="#employees" class="btn btn-primary">Explore Live Employees ${icon('arrowRight')}</a><a href="#integration" class="btn">View Connection</a></div><div class="landing-proof"><span>${icon('checkCircle')}Paginated profile reads</span><span>${icon('shield')}No live employee writes</span><span>${icon('lock')}No private data in GitHub</span></div></div>${privateFlow()}</section><div class="notice section-gap">${icon('info')}<span>This live version runs only on this computer. Hosting it publicly requires a protected backend and real user authentication; GitHub Pages alone is not a private-data hosting service.</span></div>${liveFootnote()}`;
  }

  render = function renderPrivateLive() {
    const views={dashboard:liveDashboard,events:liveEvents,employees:liveEmployees,integration:liveIntegration,architecture:renderArchitecture,overview:liveOverview,'how-it-works':()=>renderHowItWorks({live:true,ready:live.phase==='ready',employeeCount:employees.length,online})};
    main.innerHTML=views[state.page]();
    if(state.page==='architecture') main.insertAdjacentHTML('afterbegin','<div class="notice">'+icon('info')+'<span>Reference architecture only. The current live connection uses Python and direct OAuth/OData—not SAP BTP. No live event subscription or MDF update is configured.</span></div>');
    document.querySelectorAll('[data-page]').forEach(link=>{const active=link.dataset.page===state.page;link.classList.toggle('active',active);if(active)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');});
    $('#nav-event-count').textContent=String(live.notificationCount);
    main.dataset.mode='live';
    main.dataset.employeeCount=String(employees.length);
    main.dataset.syncState=live.phase;
    main.dataset.syncedAt=live.phase==='ready'?(live.connection?.lastSync||''):'';
    $('.tenant-label').innerHTML=`${esc(live.connection?.companyId||'Private tenant')} <span class="tenant-chip">LIVE</span>`;
    $('.user-name').textContent=online?(live.connection?.viewer?.login||'Read-only'):(live.connection?.apiUser||'Read-only');
    $('.user-avatar').textContent=online?'GH':'SF';
    $('.environment-title').innerHTML=`<span class="status-dot"></span>Private SF connection`;
    $('.environment-detail').textContent='Python · OAuth2 · Read only';
    $('.environment-caption').textContent=live.phase==='ready'?`${employees.length} real profiles · No employee writes`:live.phase==='error'?'Synchronization needs attention':'Synchronizing employee profiles…';
    $('.sidebar-footnote').textContent='Python + SAP SuccessFactors';
    document.title=`${state.page==='how-it-works'?'How It Works · FLL Briefing':state.page==='employees'?'Employee Extension':state.page==='integration'?'Integration Console':state.page==='events'?'Event Monitoring':'Event Hub'} · Live SuccessFactors`;
  };

  universalSearch = function searchPrivateEmployees(query) {
    const normalized=query.toLowerCase().trim();
    if(normalized.length<2){$('#universal-results').innerHTML='<p class="field-help">Type at least two characters to search live employee profiles.</p>';return;}
    const matches=employees.filter(employee=>`${employee.name} ${employee.id} ${employee.department}`.toLowerCase().includes(normalized)).slice(0,20);
    $('#universal-results').innerHTML=matches.map(employee=>`<button class="search-result" data-employee="${esc(employee.id)}">${liveAvatar(employee)}<span>${esc(employee.name)}<small>${esc(employee.id)} · ${esc(employee.department)}</small></span>${icon('chevronRight')}</button>`).join('')||'<div class="empty-state">No matching live employee profiles.</div>';
  };

  function liveHelp() {
    const hosting = online?'This HTTPS workspace is protected by GitHub sign-in and an explicit account allowlist.':codespaces?'This temporary preview is protected by a verified PRIVATE GitHub Codespaces forwarded port. Only the Codespace owner can access it. Never change its port visibility to Public.':'This server is loopback-only and rejects cross-origin access. Do not expose it with a tunnel. Public hosting requires authenticated users, protected secrets, and an HTTPS backend.';
    openModal('Private Live Connection','Python + OAuth2 SAML bearer + SuccessFactors OData.',`<div class="docs-content"><p>All API-visible active and inactive employee profiles are fetched in pages, with a final count check. Search the employee directory or use the profile selector to inspect any record.</p><h3>Read-only boundaries</h3><p>There is no employee update endpoint, no live MDF writeback, and no event subscription. Payroll, bank, national-ID, and medical fields are not requested.</p><h3>Credential & data handling</h3><p>The signing key stays in protected backend storage. Bearer tokens and employee snapshots remain in memory. No private employee data is included in GitHub Pages, logs, or saved source files.</p><h3>Hosting</h3><p>${hosting}</p></div>`,`<button class="btn btn-primary" data-action="close-overlay">Close</button>`);
  }

  document.addEventListener('click',event=>{
    const button=event.target.closest('button,a');
    if(!button)return;
    if(button.id==='global-search'){
      event.preventDefault();event.stopImmediatePropagation();
      openModal('Search Live Employees',`${employees.length} real profiles · Read-only search.`,`<div class="search-input" style="max-width:none">${icon('search')}<input id="universal-search" placeholder="Search employee names, IDs, or departments…" aria-label="Search live employee profiles"></div><div id="universal-results" class="search-results"><p class="field-help">Type at least two characters to start searching.</p></div>`);
    }
    if(button.id==='user-menu-button'||button.id==='notifications'){
      event.preventDefault();event.stopImmediatePropagation();
      openModal('Read-Only API Workspace','Private SuccessFactors live connection.',`<div class="docs-content">${online?`<p>Signed in with GitHub: <strong>${esc(live.connection?.viewer?.login||'')}</strong></p>`:''}<p>API account: <strong>${esc(live.connection?.apiUser||'Not configured')}</strong></p><p>Company: ${esc(live.connection?.companyId||'Not configured')}</p><h3>Live authorization</h3><p>Demo role switching is disabled. This backend only reads employee profiles. It does not provide employee writes or tenant administration APIs.</p></div>`,`${online?'<button class="btn" data-live-action="logout">Sign Out</button>':''}<button class="btn btn-primary" data-action="close-overlay">Close</button>`);
    }
    if(button.id==='documentation'||button.id==='help-button'||button.dataset.action==='docs'){
      event.preventDefault();event.stopImmediatePropagation();liveHelp();
    }
    if(button.dataset.liveAction==='sync'){
      event.preventDefault();event.stopImmediatePropagation();startSync();
    }
    if(button.dataset.liveAction==='logout'&&online){
      event.preventDefault();event.stopImmediatePropagation();
      live.feed?.close();live.feed=null;
      fetch('/auth/logout',{method:'POST',credentials:'same-origin'}).finally(()=>window.location.assign('/signed-out'));
    }
    if(button.dataset.liveAction==='refresh-events'){
      event.preventDefault();event.stopImmediatePropagation();loadNotifications(true);
    }
    if(button.dataset.notification){
      event.preventDefault();event.stopImmediatePropagation();
      const notification=live.notifications.find(item=>item.deliveryId===button.dataset.notification);
      if(notification)openModal('Authenticated Notification','Minimized receiver data — business origin must be checked against the SF monitor.',`<div class="notice">${icon('info')}<span>The delivery ID is generated by Event Hub, not by SuccessFactors. No employee/MDF writeback has occurred.</span></div><pre class="payload">${esc(JSON.stringify(notification,null,2))}</pre>`,`<button class="btn btn-primary" data-action="close-overlay">Close</button>`);
    }
    if(button.dataset.livePage){
      event.preventDefault();event.stopImmediatePropagation();live.directoryPage=Number(button.dataset.livePage);updateDirectory();
    }
    if(button.dataset.action==='simulate'||button.dataset.action==='roles'||button.dataset.retry){
      event.preventDefault();event.stopImmediatePropagation();toast('Live employee access is read-only.',true);
    }
  },true);
  document.addEventListener('input',event=>{if(event.target.id==='live-directory-search'){live.directorySearch=event.target.value;live.directoryPage=1;updateDirectory();}});
  function updateDirectory(){const rows=directoryRows();$('#live-directory-rows').innerHTML=rows.body;$('#live-directory-pagination').innerHTML=rows.footer;}

  async function loadNotifications(rerender=false){
    try{
      const response=await fetch('/api/event-notifications',{credentials:'same-origin',cache:'no-store'});
      if(response.status===401&&online){live.feed?.close();live.feed=null;window.location.assign('/auth/login');return;}
      if(!response.ok)throw new Error('The private notification inbox is unavailable.');
      const data=await response.json();
      if(!Array.isArray(data.notifications)||typeof data.count!=='number')throw new Error('Unexpected notification response.');
      live.notifications=data.notifications;live.notificationCount=data.count;live.receiver=data.receiver;live.notificationError='';
      $('#nav-event-count').textContent=String(data.count);
      if(data.receiver?.configured&&!live.feed){
        live.feed=new EventSource('/api/event-notifications/stream');
        live.feed.addEventListener('notification',()=>loadNotifications(state.page==='events'));
        live.feed.onerror=()=>{live.feed?.close();live.feed=null;live.notificationError='Live updates paused. Refresh notifications to reconnect.';if(state.page==='events')render();};
      }
    }catch(error){live.notificationError=error.message;}
    if(rerender&&state.page==='events')render();
  }

  async function startSync(){
    if(live.phase==='loading')return;
    clearTimeout(live.poll);
    ++live.loadGeneration;
    live.phase='loading';live.error='';render();
    try {
      const response=await fetch('/api/sync',{method:'POST',credentials:'same-origin'});
      if(!response.ok)throw new Error('The private backend rejected synchronization.');
      await loadLiveData();
    } catch(error){live.phase='error';live.error=error.message;render();}
  }

  async function loadLiveData(){
    clearTimeout(live.poll);
    const generation=++live.loadGeneration;
    try {
      const connection=await fetch('/api/connection',{credentials:'same-origin',cache:'no-store'});
      if(generation!==live.loadGeneration)return;
      if(connection.status===401&&online){window.location.assign('/auth/login');return;}
      if(!connection.ok)throw new Error('Private session unavailable. Open the local preview homepage directly.');
      const metadata=await connection.json();
      if(generation!==live.loadGeneration)return;
      live.connection=metadata;
      live.phase=live.connection.phase==='ready'?'ready':live.connection.phase==='error'?'error':'loading';
      if(live.phase==='error'){live.error=live.connection.error||'Employee synchronization failed.';await loadNotifications();render();return;}
      if(live.phase!=='ready'){render();live.poll=setTimeout(loadLiveData,2000);return;}
      const response=await fetch('/api/employees',{credentials:'same-origin',cache:'no-store'});
      if(generation!==live.loadGeneration)return;
      if(response.status===401&&online){window.location.assign('/auth/login');return;}
      if(response.status===202){live.phase='loading';render();live.poll=setTimeout(loadLiveData,2000);return;}
      if(!response.ok)throw new Error('The live employee API did not return a complete snapshot.');
      const payload=await response.json();
      if(generation!==live.loadGeneration)return;
      if(!payload.complete||!Array.isArray(payload.employees)||payload.count!==payload.employees.length||payload.count!==payload.total)throw new Error('Employee pagination is incomplete; the snapshot was not loaded.');
      employees.splice(0);
      payload.employees.forEach(employee=>employees.push(employee));
      if(!employees.some(employee=>employee.id===state.employeeId))state.employeeId=employees.find(employee=>employee.id===live.connection.apiUser)?.id||employees[0]?.id||null;
      await loadNotifications();
      render();
    } catch(error){if(generation!==live.loadGeneration)return;live.phase='error';live.error=error.message;render();}
  }
  render();
  loadLiveData();
}
