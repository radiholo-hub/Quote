// 隔離副本暫時顯示測試：114 第 31–34 題 12 個錯選項（8 則核准詳解＋4 則既有易錯）；測試用 app.js 不進 commit
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,outDir]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
const B='/tmp/claude-0/s/760847939579/scratchpad/rec/b114-4w/';const S=JSON.parse(fs.readFileSync(B+'source-v2.json'));const PL=JSON.parse(fs.readFileSync(B+'plan.json')).group1;
const norm=s=>s.replace(/\s+/g,'');const exp={};for(const e of S.entries)if(e.n<35)exp[e.n+e.L]=e.say;for(const n in PL)for(const t of PL[n].trap)exp[n+t.opt]=t.say;
const wrong={};for(let n=31;n<=34;n++)wrong[n]=[...'ABCD'].filter(l=>l!==S.answers[n]);
(async()=>{const b=await chromium.launch();const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2});
 const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);const R={vp,errs,checks:[],hscroll:false};
 for(let i=0;i<3;i++){const picks={};for(let n=31;n<=34;n++)picks[n]=wrong[n][i];
  await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-114');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
  await p.evaluate(m=>{for(const n in m)document.querySelector(`.opt[data-id="114-${n}"][data-l="${m[n]}"]`).click()},picks);await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(200);
  for(const n in picks){const k=n+picks[n];const m=await p.evaluate(id=>[...document.getElementById(id).querySelectorAll('.dxmine')].map(x=>x.innerText),'q114-'+n);
   const isTrap=PL[n].trap.some(t=>t.opt===picks[n]);const txt=await p.evaluate(id=>document.getElementById(id).innerText,'q114-'+n);
   R.checks.push({k:'114-'+k,type:isTrap?'既有易錯':'核准詳解',lines:m.length,ok:m.length===1&&norm(m[0])===norm(`你選擇 (${picks[n]}):`+exp[k]),noDraft:!txt.includes('草稿')});
   if(['32A','33C','34A','34D'].includes(k))await (await p.$('#q114-'+n)).screenshot({path:`${outDir}/${vp}-114-Q${k}.png`})}
  R.hscroll=R.hscroll||await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth)}
 fs.writeFileSync(`${outDir}/view-${vp}.json`,JSON.stringify(R,null,1));const c=t=>R.checks.filter(x=>x.type===t);
 console.log(vp,'核准',c('核准詳解').filter(x=>x.ok).length+'/'+c('核准詳解').length,'易錯',c('既有易錯').filter(x=>x.ok).length+'/'+c('既有易錯').length,'noDraft',R.checks.every(x=>x.noDraft),'errs',errs.length,'hscroll',R.hscroll);await b.close()})();
