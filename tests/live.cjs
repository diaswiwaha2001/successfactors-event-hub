// Live tests are read-only. No employee names, payloads, tokens, or screenshots are logged/saved.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const url = process.env.APP_URL || 'http://localhost:8000/';

(async()=>{
  const browser=await chromium.launch({headless:true,channel:process.env.BROWSER_CHANNEL||'msedge'});
  try {
    const page=await browser.newPage({viewport:{width:1440,height:1000},reducedMotion:'reduce'});
    const errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    const response=await page.goto(url);
    assert.equal(response.status(),200,'Private preview homepage opens normally');
    await page.waitForFunction(()=>['ready','error'].includes(document.querySelector('main')?.dataset.syncState),{},{timeout:180000});
    assert.equal(await page.locator('main').getAttribute('data-sync-state'),'ready','Real employee synchronization completed');
    const previousSync=await page.locator('main').getAttribute('data-synced-at');
    await page.locator('[data-live-action="sync"]').first().click();
    await page.waitForFunction(previous=>{
      const main=document.querySelector('main');
      if(main?.dataset.syncState==='error')throw new Error('Read-only re-synchronization failed.');
      return main?.dataset.syncState==='ready'&&main.dataset.syncedAt!==previous;
    },previousSync,{timeout:180000});
    const api=await page.request.get(url+'api/employees');
    assert.equal(api.status(),200,'Private employee API succeeds');
    assert.ok(api.headers()['cache-control'].includes('no-store'),'Employee data is not cached');
    const snapshot=await api.json();
    assert.ok(snapshot.complete&&snapshot.readOnly,'Snapshot is complete and read-only');
    assert.equal(snapshot.count,snapshot.total,'All API-visible profile records were loaded');
    assert.equal(snapshot.employees.length,snapshot.total,'Pagination did not truncate profiles');
    assert.ok(snapshot.count>0,'Real profiles are available');
    assert.equal(Number(await page.locator('.kpi-value').first().innerText()),snapshot.count,'Dashboard uses real profile count');
    assert.equal(await page.locator('.welcome-banner .banner-node.center').getAttribute('data-label'),'Python API','Live integration illustration identifies Python, not BTP');
    await page.locator('[data-page="employees"]').click();
    await page.locator('#employee-select').waitFor();
    assert.equal(await page.locator('#employee-select option').count(),snapshot.count,'All loaded profiles can be selected');
    assert.equal(await page.locator('#mdf-form').count(),0,'No live employee writeback form');
    await page.getByRole('button',{name:'Next employee page'}).click();
    assert.ok((await page.locator('#live-directory-pagination').innerText()).includes('11–20'),'Directory pagination works');
    const employee=snapshot.employees.find(record=>record.id.length>=2)||snapshot.employees[0];
    await page.locator('#live-directory-search').fill(employee.id);
    assert.ok((await page.locator('#live-directory-rows').innerText()).includes(employee.id),'Search finds a real employee without a mock fallback');
    await page.locator('#employee-select').selectOption(employee.id);
    assert.ok((await page.locator('.profile-copy h2').innerText())===employee.name,'Selected profile matches the real API snapshot');
    await page.locator('[data-page="events"]').click();
    await page.getByRole('heading',{name:'No live event subscription'}).waitFor();
    assert.equal(await page.locator('[data-event]').count(),0,'No mock events are attributed to live employees');
    await page.locator('[data-page="integration"]').click();
    await page.getByRole('heading',{name:'Real Connection Configuration'}).waitFor();
    assert.equal(await page.locator('[data-subscription]').count(),0,'No simulated live subscription controls');
    for(const width of [1440,1024,768,390]){
      await page.setViewportSize({width,height:1000});
      for(const route of ['dashboard','events','employees','integration','architecture','overview','how-it-works']){
        await page.goto(url+'#'+route);
        await page.waitForFunction(()=>document.querySelector('main')?.dataset.mode==='live');
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),`${width}px ${route}: responsive page without global overflow`);
      }
    }
    const forbidden=await page.request.post(url+'api/employees',{data:{employeeId:employee.id}});
    assert.equal(forbidden.status(),405,'Backend rejects employee writes');
    const privateFile=await page.request.get(url+'backend/.secrets/private-key.pem');
    assert.equal(privateFile.status(),404,'Private key cannot be served');
    const foreignOrigin=await page.request.get(url+'api/employees',{headers:{Origin:'https://attacker.example'}});
    assert.equal(foreignOrigin.status(),403,'Cross-origin data reads are blocked');
    assert.deepEqual(errors,[],'No client-side JavaScript errors');
    const fixturePage=await browser.newPage();
    const fixtureErrors=[];
    fixturePage.on('pageerror',error=>fixtureErrors.push(error.message));
    let fixtureReads=0;
    await fixturePage.route('**/api/connection',route=>route.fulfill({status:200,json:{phase:'ready',loaded:1,total:1,companyId:'FIXTURE',apiUser:'fixture-1',lastSync:'2026-12-01T00:00:00Z',duration:0,tokenValid:true}}));
    await fixturePage.route('**/api/employees',route=>{
      ++fixtureReads;
      if(fixtureReads===1)return route.fulfill({status:202,json:{phase:'loading',loaded:0,total:1}});
      return route.fulfill({status:200,json:{complete:true,readOnly:true,count:1,total:1,employees:[{id:'fixture-1',name:'Synthetic Profile',initials:'SP',department:'Fixture Department',title:'Fixture Analyst',location:'Fixture Office',manager:'Not provided',email:'fixture@example.test',division:'Fixture Division',employmentStatus:'Active'}]}});
    });
    await fixturePage.goto(url);
    await fixturePage.waitForFunction(()=>document.querySelector('main')?.dataset.syncState==='ready',null,{timeout:10000});
    assert.equal(await fixturePage.locator('main').getAttribute('data-employee-count'),'1','Loader waits for a complete snapshot after a 202 response');
    assert.equal(fixtureReads,2,'Incomplete employee response is retried once after the polling delay');
    assert.deepEqual(fixtureErrors,[],'Loading-state regression has no JavaScript errors');
    await fixturePage.close();
    console.log(`PASS: ${snapshot.count} real API-visible employee profiles freshly re-synchronized and count-verified; selection, search, directory pagination, and read-only UI validated.`);
    console.log('PASS: seven screens, including the FLL briefing, at 1440/1024/768/390px; no mock employee events, no employee write endpoint, private-key access denied, and cross-origin data access denied.');
    console.log('PASS: HTTP 202 employee-loading regression waits for a complete snapshot instead of displaying partial data.');
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
