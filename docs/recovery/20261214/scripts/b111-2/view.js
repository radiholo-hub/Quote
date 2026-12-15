// 111 第 21–25 題實際畫面：抽查 21F、22B、23C、24E、25G 與 Q25 正解理由
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,outDir]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
const V='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/docs/recovery/20261214/proposals/111-21-25/v2/';
const E=JSON.parse(fs.readFileSync(V+'b111-2-proposal-v2.json')).entries;const Q=JSON.parse(fs.readFileSync(V+'q25-why-proposal.json'));
const norm=s=>s.replace(/\s+/g,'');
(async()=>{const b=await chromium.launch();const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2});
 const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);
 const picks={21:'F',22:'B',23:'C',24:'E',25:'G'};await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-111');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
 await p.evaluate(m=>{for(const n in m)document.querySelector(`.opt[data-id="111-${n}"][data-l="${m[n]}"]`).click()},picks);
 await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(200);
 const R={vp,errs,checks:[]};
 for(const n in picks){const e=E.find(x=>x.n==n&&x.L===picks[n]);const m=await p.evaluate(id=>[...document.getElementById(id).querySelectorAll('.dxmine')].map(x=>x.innerText),'q111-'+n);
  R.checks.push({k:`111-${n}${picks[n]}`,ok:m.length===1&&norm(m[0])===norm(`你選擇 (${picks[n]}):`+e.say)});await (await p.$('#q111-'+n)).screenshot({path:`${outDir}/${vp}-111-Q${n}${picks[n]}.png`})}
 const t=norm(await p.evaluate(()=>document.getElementById('q111-25').innerText));R.checks.push({k:'Q25 why new',ok:t.includes(norm(Q.new)),oldGone:!t.includes(norm(Q.old))});
 R.hscroll=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth);fs.writeFileSync(`${outDir}/view-${vp}.json`,JSON.stringify(R,null,1));console.log(JSON.stringify(R));await b.close()})();
