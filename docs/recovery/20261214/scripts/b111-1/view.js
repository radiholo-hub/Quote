// 111 第一批＋U-2 實際畫面：DOM 檢查與截圖
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,outDir]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
const B=JSON.parse(fs.readFileSync('/tmp/claude-0/s/760847939579/scratchpad/recovery/b111/b111-1.json'));
const U2=JSON.parse(fs.readFileSync('/tmp/claude-0/s/760847939579/scratchpad/rec/b111w/plan.json')).find(r=>r[1].endsWith('/say'));
const norm=s=>s.replace(/\s+/g,'');
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2});
  const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));
  await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);const R={vp,errs,checks:[]};
  async function run(y,picks){await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-'+y);await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
    await p.evaluate(([y,m])=>{for(const n in m)document.querySelector(`.opt[data-id="${y}-${n}"][data-l="${m[n]}"]`).click()},[y,picks]);
    await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(200)}
  await run('111',{16:'B',31:'A',34:'C',40:'B'});
  for(const [n,o] of [[16,'B'],[31,'A'],[34,'C'],[40,'B']]){const e=B.find(x=>x.n===n&&x.L===o);
    const m=await p.evaluate(id=>[...document.getElementById(id).querySelectorAll('.dxmine')].map(x=>x.innerText),'q111-'+n);
    R.checks.push({k:`111-${n}${o}`,ok:m.length===1&&norm(m[0])===norm(`你選擇 (${o}):`+e.say)});
    await (await p.$('#q111-'+n)).screenshot({path:`${outDir}/${vp}-111-Q${n}${o}.png`})}
  await run('112',{20:'B'});
  const m=await p.evaluate(()=>[...document.getElementById('q112-20').querySelectorAll('.dxmine')].map(x=>x.innerText));
  R.checks.push({k:'112-20B',ok:m.length===1&&norm(m[0])===norm('你選擇 (B):'+U2[3]),tagNew:await p.evaluate(()=>document.getElementById('q112-20').textContent.includes('文法不合'))});
  await (await p.$('#q112-20')).screenshot({path:`${outDir}/${vp}-112-Q20B.png`});
  await run('113',{44:'A'});
  await p.evaluate(()=>document.querySelectorAll('#q113-44 details.tr').forEach(d=>d.open=true));
  R.u3=await p.evaluate(()=>[...document.querySelectorAll('#q113-44 .tropts li')].map(x=>x.innerText));
  R.hscroll=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
  fs.writeFileSync(`${outDir}/view-${vp}-${port}.json`,JSON.stringify(R,null,1));console.log(JSON.stringify(R));await b.close();
})();
