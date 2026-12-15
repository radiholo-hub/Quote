// 111 第 35 題 (C) 實際畫面：選 C 時顯示核准文字；同時確認選 A、D 的顯示與修改前相同
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,outDir]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
const S=JSON.parse(fs.readFileSync('/tmp/claude-0/s/760847939579/scratchpad/rec/b111-35c/source.json')).say;const norm=s=>s.replace(/\s+/g,'');
(async()=>{const b=await chromium.launch();const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2});
 const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);const R={vp,errs,checks:[]};
 for(const L of ['C','A','D']){await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-111');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
  await p.evaluate(l=>document.querySelector(`.opt[data-id="111-35"][data-l="${l}"]`).click(),L);await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(200);
  const m=await p.evaluate(()=>[...document.getElementById('q111-35').querySelectorAll('.dxmine')].map(x=>x.innerText));
  R.checks.push({k:'111-35'+L,mine:m,ok:L==='C'?(m.length===1&&norm(m[0])===norm('你選擇 (C):'+S)):m.length===1});
  await (await p.$('#q111-35')).screenshot({path:`${outDir}/${vp}-111-Q35${L}.png`})}
 R.hscroll=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth);fs.writeFileSync(`${outDir}/view-${vp}.json`,JSON.stringify(R,null,1));console.log(JSON.stringify(R.checks.map(c=>[c.k,c.ok])),errs.length,R.hscroll);await b.close()})();
