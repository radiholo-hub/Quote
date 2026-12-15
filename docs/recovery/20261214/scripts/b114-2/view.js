// 隔離副本的暫時顯示測試：114 第 21–25 題全部 45 個錯選項（40 則核准詳解＋5 則既有易錯）；測試用 app.js 不進 commit
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,outDir]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
const S=JSON.parse(fs.readFileSync('/tmp/claude-0/s/760847939579/scratchpad/rec/b114-2w/source-v2.json'));const PL=JSON.parse(fs.readFileSync('/tmp/claude-0/s/760847939579/scratchpad/rec/b114-2w/plan.json'));
const norm=s=>s.replace(/\s+/g,'');const L='ABCDEFGHIJ';
const exp={};for(const e of S.entries)exp[e.n+e.L]=e.say;for(const n in PL.traps)for(const t of PL.traps[n])exp[n+t.opt]=t.say;
const wrong={};for(let n=21;n<=25;n++)wrong[n]=[...L].filter(l=>l!==S.answers[n]);
(async()=>{const b=await chromium.launch();const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2});
 const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);const R={vp,errs,checks:[],hscroll:false};
 for(let i=0;i<9;i++){const picks={};for(let n=21;n<=25;n++)picks[n]=wrong[n][i];
  await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-114');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
  await p.evaluate(m=>{for(const n in m)document.querySelector(`.opt[data-id="114-${n}"][data-l="${m[n]}"]`).click()},picks);await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(200);
  for(const n in picks){const k=n+picks[n];const m=await p.evaluate(id=>[...document.getElementById(id).querySelectorAll('.dxmine')].map(x=>x.innerText),'q114-'+n);
   const isTrap=PL.traps[n].some(t=>t.opt===picks[n]);R.checks.push({k:'114-'+k,type:isTrap?'既有易錯':'核准詳解',lines:m.length,ok:m.length===1&&norm(m[0])===norm(`你選擇 (${picks[n]}):`+exp[k])});
   if(['21A','22H','23F','23I','24I','23A'].includes(k))await (await p.$('#q114-'+n)).screenshot({path:`${outDir}/${vp}-114-Q${k}.png`})}
  R.hscroll=R.hscroll||await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth)}
 fs.writeFileSync(`${outDir}/view-${vp}.json`,JSON.stringify(R,null,1));
 const c=t=>R.checks.filter(x=>x.type===t);console.log(vp,'核准',c('核准詳解').filter(x=>x.ok).length+'/'+c('核准詳解').length,'易錯',c('既有易錯').filter(x=>x.ok).length+'/'+c('既有易錯').length,'errs',errs.length,'hscroll',R.hscroll);await b.close()})();
