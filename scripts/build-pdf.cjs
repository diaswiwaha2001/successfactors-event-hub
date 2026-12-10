// Builds a presentation-only PDF. No SAP requests, employee datasets, or credentials.
const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=path.resolve(__dirname,'..');
const input=path.join(root,'briefing.html');
const output=path.join(root,'briefing.pdf');
if(fs.existsSync(output)&&!process.argv.includes('--overwrite'))throw new Error('A briefing.pdf already exists. It will not be overwritten without --overwrite.');
if(!fs.readFileSync(input,'utf8').includes('EventHubBriefingGenerator'))throw new Error('Only the generated, presentation-safe HTML may be printed.');
(async()=>{
  const browser=await chromium.launch({headless:true,channel:process.env.BROWSER_CHANNEL||'msedge'});
  try{
    const page=await browser.newPage({viewport:{width:1440,height:1000},reducedMotion:'reduce'});
    const requests=[];page.on('request',request=>{if(/^https?:/.test(request.url()))requests.push(request.url());});
    await page.goto(pathToFileURL(input).href);
    await page.evaluate(()=>{window.print=()=>{};});
    await page.getByRole('button',{name:'Print / Save PDF'}).click();
    await page.locator('#briefing-print').waitFor({state:'attached'});
    await page.pdf({path:output,format:'A4',printBackground:true,margin:{top:'13mm',bottom:'13mm',left:'12mm',right:'12mm'},displayHeaderFooter:true,headerTemplate:'<div></div>',footerTemplate:'<div style="width:100%;text-align:center;font:8px Arial;color:#8493a5">SuccessFactors Event Hub · FLL Briefing · <span class="pageNumber"></span> / <span class="totalPages"></span></div>'});
    if(requests.length)throw new Error('PDF build unexpectedly made an HTTP request.');
    console.log('Generated briefing.pdf: all briefing sections, no external requests or personal employee records.');
  }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
