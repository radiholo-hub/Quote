// 隔離副本的暫時顯示測試：114 第 11–20 題 20 則核准詳解（測試用 app.js 不進 commit）
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,outDir]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
const E=JSON.parse(fs.readFileSync('/tmp/claude-0/s/760847939579/scratchpad/rec/b114-1w/source-v2.json')).entries;const norm=s=>s.replace(/\s+/g,'');
(async()=>{const b=await chromium.launch();const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2});
 const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);const R={vp,errs,checks:[]};
 const runs=[{},{}];for(const e of E){const r=runs[0][e.n]?runs[1]:runs[0];r[e.n]=e.L}
 for(const picks of runs){await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-114');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
  await p.evaluate(m=>{for(const n in m)document.querySelector(`.opt[data-id="114-${n}"][data-l="${m[n]}"]`).click()},picks);await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(200);
  for(const n in picks){const m=await p.evaluate(id=>[...document.getElementById(id).querySelectorAll('.dxmine')].map(x=>x.innerText),'q114-'+n);const e=E.find(x=>x.n==n&&x.L===picks[n]);
   R.checks.push({k:`114-${n}${picks[n]}`,lines:m.length,ok:m.length===1&&norm(m[0])===norm(`你選擇 (${picks[n]}):`+e.say)});
   if(['11D','18D','19A','19D','12D','15A'].includes(n+picks[n]))await (await p.$('#q114-'+n)).screenshot({path:`${outDir}/${vp}-114-Q${n}${picks[n]}.png`})}
  R.hscroll=(R.hscroll||false)||await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth)}
 fs.writeFileSync(`${outDir}/view-${vp}.json`,JSON.stringify(R,null,1));console.log(vp,R.checks.filter(c=>c.ok).length+'/'+R.checks.length,'errs',errs.length,'hscroll',R.hscroll);await b.close()})();
