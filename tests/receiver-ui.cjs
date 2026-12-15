// Synthetic browser responses only; no webhook requests, SAP writes, or live inbox inserts.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
const base=process.env.APP_URL||'http://localhost:8000/';
const receiver={prepared:true,configured:true,enabled:true,callbackUrl:'https://approved.example.test/webhooks/successfactors',authentication:'Basic',retentionHours:168,subscriptionConfirmed:false};
const employee={id:'fixture-employee',name:'Synthetic Profile',initials:'SP',title:'Fixture Analyst',department:'Fixture Department',location:'Fixture Office',email:'fixture@example.test',manager:'Not provided',division:'Fixture Division',employmentStatus:'Active'};
const notification={deliveryId:'EH-synthetic-fixture-0001',eventType:'Job Transfer',employeeId:employee.id,companyId:'FIXTURE',messageKind:'business-notification',receivedAt:'2026-12-15T10:00:00Z',sourceEventId:null,authenticationVerified:true,businessOriginVerified:false,status:'Received — authenticated'};
(async()=>{
  const browser=await chromium.launch({headless:true,channel:process.env.BROWSER_CHANNEL||'msedge'});
  try{
    const page=await browser.newPage({viewport:{width:1440,height:1000},reducedMotion:'reduce'});
    const errors=[];page.on('pageerror',error=>errors.push(error.message));
    await page.route('**/api/connection',route=>route.fulfill({status:200,json:{phase:'ready',loaded:1,total:1,lastSync:'2026-12-15T10:00:00Z',companyId:'FIXTURE',apiUser:'fixture-employee',tokenValid:true,eventReceiver:receiver}}));
    await page.route('**/api/employees',route=>route.fulfill({status:200,json:{complete:true,readOnly:true,count:1,total:1,employees:[employee]}}));
    await page.route('**/api/event-notifications',route=>route.fulfill({status:200,json:{receiver,notifications:[notification],count:1,readOnly:true}}));
    await page.route('**/api/event-notifications/stream',route=>route.fulfill({status:409,json:{error:'Synthetic fixture has no stream'}}));
    await page.goto(base+'#events');
    await page.waitForFunction(()=>document.querySelector('main')?.dataset.syncState==='ready');
    await page.getByRole('heading',{name:'Authenticated Notifications 1'}).waitFor();
    assert.equal(await page.locator('#nav-event-count').innerText(),'1');
    assert.ok((await page.locator('.monitor-table').innerText()).includes('Not yet corroborated'),'Transport authentication is not shown as verified business origin');
    await page.locator('[data-notification]').first().click();
    await page.getByRole('heading',{name:'Authenticated Notification',exact:true}).waitFor();
    assert.ok((await page.locator('.modal .notice').innerText()).includes('not by SuccessFactors'));
    assert.ok((await page.locator('.modal .payload').innerText()).includes('"businessOriginVerified": false'));
    await page.locator('[data-action="close-overlay"]').first().click();
    for(const width of [1440,1024,768,390]){
      await page.setViewportSize({width,height:1000});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),`${width}px notification UI has no global overflow`);
    }
    const empty=await browser.newPage();
    await empty.route('**/api/connection',route=>route.fulfill({status:200,json:{phase:'ready',loaded:1,total:1,companyId:'FIXTURE',eventReceiver:{prepared:true,configured:false}}}));
    await empty.route('**/api/employees',route=>route.fulfill({status:200,json:{complete:true,readOnly:true,count:1,total:1,employees:[employee]}}));
    await empty.route('**/api/event-notifications',route=>route.fulfill({status:200,json:{receiver:{prepared:true,configured:false},notifications:[],count:0,readOnly:true}}));
    await empty.goto(base+'#events');
    await empty.getByRole('heading',{name:'No live event subscription'}).waitFor();
    assert.equal(await empty.locator('#nav-event-count').innerText(),'0');
    const independent=await browser.newPage();
    await independent.route('**/api/connection',route=>route.fulfill({status:200,json:{phase:'error',error:'Synthetic profile access unavailable',companyId:'FIXTURE',eventReceiver:receiver}}));
    await independent.route('**/api/event-notifications',route=>route.fulfill({status:200,json:{receiver,notifications:[notification],count:1,readOnly:true}}));
    await independent.route('**/api/event-notifications/stream',route=>route.fulfill({status:409,json:{error:'Synthetic fixture has no stream'}}));
    await independent.goto(base+'#events');
    await independent.getByRole('heading',{name:'Authenticated Notifications 1'}).waitFor();
    assert.equal(await independent.locator('#nav-event-count').innerText(),'1','Notification monitoring does not require successful profile synchronization');
    assert.deepEqual(errors,[]);
    console.log('PASS: prepared receiver and empty-state UI, authenticated notification details, source-corroboration warnings, and 1440/1024/768/390px layouts. All notifications were isolated browser fixtures.');
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
