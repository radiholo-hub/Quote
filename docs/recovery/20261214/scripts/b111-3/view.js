// 111 第 26–30 題實際畫面：抽查 26D、28G、28H、29F、29I、30F，並確認 35C 不顯示說明
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,outDir]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
const E=JSON.parse(fs.readFileSync('/tmp/claude-0/s/760847939579/scratchpad/rec/b111-3w/source-v2.json')).entries;const norm=s=>s.replace(/\s+/g,'');
(async()=>{const b=await chromium.launch();const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2});
 const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);const R={vp,errs,checks:[]};
 async function run(picks){await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-111');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
  await p.evaluate(m=>{for(const n in m)document.querySelector(`.opt[data-id="111-${n}"][data-l="${m[n]}"]`).click()},picks);await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(200)}
 for(const picks of [{26:'D',28:'G',29:'F',30:'F',35:'C'},{28:'H',29:'I'}]){await run(picks);
  for(const n in picks){const m=await p.evaluate(id=>[...document.getElementById(id).querySelectorAll('.dxmine')].map(x=>x.innerText),'q111-'+n);
   if(n==='35'){R.checks.push({k:'111-35C',mineLines:m.length,ok:m.length===0});continue}
   const e=E.find(x=>x.n==n&&x.L===picks[n]);R.checks.push({k:`111-${n}${picks[n]}`,ok:m.length===1&&norm(m[0])===norm(`你選擇 (${picks[n]}):`+e.say)});
   await (await p.$('#q111-'+n)).screenshot({path:`${outDir}/${vp}-111-Q${n}${picks[n]}.png`})}}
 R.hscroll=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth);fs.writeFileSync(`${outDir}/view-${vp}.json`,JSON.stringify(R,null,1));console.log(JSON.stringify(R));await b.close()})();
