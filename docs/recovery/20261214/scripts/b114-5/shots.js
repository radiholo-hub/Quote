// 第五批版面抽樣：開放後 114 Q11–34 的代表卡片截圖（綜合測驗、文意選填、篇章結構）
const {chromium}=require('playwright');const [port,vp,out]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
const picks={11:'C',18:'D',23:'A',26:'J',29:'B',33:'C'};
(async()=>{const b=await chromium.launch();const p=await (await b.newContext(vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2})).newPage();
 const errs=[];p.on('pageerror',e=>errs.push(e.message));await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);
 await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-114');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
 await p.evaluate(m=>{for(const n in m)document.querySelector(`.opt[data-id="114-${n}"][data-l="${m[n]}"]`).click()},picks);await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');
 await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(300);
 for(const n in picks){const c=await p.$('#q114-'+n);await c.screenshot({path:`${out}/${vp}-114-Q${n}${picks[n]}.png`})}
 const hs=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth);console.log(vp,'errs',errs.length,'hscroll',hs);await b.close()})();
