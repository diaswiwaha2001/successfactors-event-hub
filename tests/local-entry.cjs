const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
const base=process.env.APP_URL||'http://localhost:3000/';
(async()=>{
  const browser=await chromium.launch({headless:true,channel:process.env.BROWSER_CHANNEL||'msedge'});
  try{
    const context=await browser.newContext();
    const demo=await context.newPage();
    await demo.goto(base);
    const link=demo.getByRole('link',{name:'Open real SF data (Local)'});
    await link.waitFor();
    const pagePromise=context.waitForEvent('page');
    await link.click();
    const live=await pagePromise;
    await live.waitForFunction(()=>['ready','error'].includes(document.querySelector('main')?.dataset.syncState),null,{timeout:180000});
    assert.equal(await live.locator('main').getAttribute('data-sync-state'),'ready','The real connected workspace opens from the demo');
    assert.equal(await live.locator('main').getAttribute('data-mode'),'live');
    assert.ok(Number(await live.locator('main').getAttribute('data-employee-count'))>0);
    assert.equal(await live.evaluate(()=>window.opener===null),true,'The referring site has no window handle to private data');
    assert.equal(await demo.locator('#nav-event-count').innerText(),'200','Public page stays fictional');
    const denied=await demo.request.get('http://localhost:8000/api/employees',{headers:{Origin:new URL(base).origin}});
    assert.equal(denied.status(),403,'The public site cannot directly read the private API');
    console.log('PASS: the public/local mock can open the real local SF workspace; private data stays in a separate no-opener window and foreign API access is denied.');
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
