// Builds a single, offline-ready HTML briefing without bundling employee records.
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const root=path.resolve(__dirname,'..');
const app=fs.readFileSync(path.join(root,'script.js'),'utf8');
const start=app.indexOf('const paths =');
const end=app.indexOf('const eventTypes =');
if(start<0||end<=start)throw new Error('Icon helper boundary not found; no briefing generated.');
const icons=app.slice(start,end);
const source=fs.readFileSync(path.join(root,'how-it-works.js'),'utf8');
const styles=fs.readFileSync(path.join(root,'style.css'),'utf8');
const html=vm.runInNewContext(icons+'\n'+source+'\nrenderHowItWorks({standalone:true})',{document:{addEventListener(){}},window:{},setTimeout,clearTimeout});
const file=path.join(root,'briefing.html');
if(fs.existsSync(file)&&!fs.readFileSync(file,'utf8').includes('EventHubBriefingGenerator'))throw new Error('An unfamiliar briefing.html exists; it will not be overwritten.');
const escapeScript=value=>value.replace(/<\/script/gi,'<\\/script');
fs.writeFileSync(file,`<!DOCTYPE html>\n<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="generator" content="EventHubBriefingGenerator"><meta name="description" content="Presentation-ready SuccessFactors Event Hub briefing: business value, demo walkthrough, architecture, verified capabilities, and next steps."><title>SuccessFactors Event Hub — FLL Briefing</title><style>${styles}</style></head><body class="standalone-briefing"><header class="brief-standalone-header"><a class="sap-logo" href="${'https://diaswiwaha2001.github.io/successfactors-event-hub/'}" aria-label="Open Event Hub demo">SAP</a><span>SuccessFactors <strong>Event Hub</strong></span><span class="tag">FLL BRIEFING</span></header><main>${html}</main><script>${escapeScript(icons)}\n${escapeScript(source)}\nbriefingContext={standalone:true};</script></body></html>\n`);
console.log('Generated briefing.html: self-contained presentation, no employee dataset or credentials.');
