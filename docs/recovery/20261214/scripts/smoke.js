const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();
for(const vp of [{width:390,height:844},{width:1280,height:900}]){const p=await b.newPage({viewport:vp});const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
await p.goto('http://127.0.0.1:8765/index.html');await p.waitForTimeout(1500);
const r=await p.evaluate(()=>({y:(window.DATA||[]).length,q28:window.DETAIL['110'].q['28'].why.slice(0,20),o16:window.EXPLAIN['110']['16'].opts.A.slice(0,20),sw:document.documentElement.scrollWidth,iw:innerWidth,txt:document.body.innerText.slice(0,80)}));
console.log(vp.width,JSON.stringify(r),'errors',errs.length,errs.slice(0,3));await p.close()}
await b.close()})();
