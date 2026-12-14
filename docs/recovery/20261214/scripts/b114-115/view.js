// 114/115 本批欄位實際畫面驗收：DOM 全文（含收合區）檢查 + 截圖
const {chromium}=require('playwright');const fs=require('fs');
const P=JSON.parse(fs.readFileSync('/tmp/claude-0/s/760847939579/scratchpad/recovery/proposal-114-115-verbatim.json'));
const [port,vp,outDir]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
const norm=s=>s.replace(/[\s【】]+/g,'');
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2});
  const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));
  await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);
  const R={vp,errs,checks:[]};
  async function run(y,picks){
    await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-'+y);await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
    await p.evaluate(([y,m])=>{for(const n in m){document.querySelector(`.opt[data-id="${y}-${n}"][data-l="${m[n]}"]`).click()}},[y,picks]);
    await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');
    await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(200);
  }
  // 114：兩輪（Q26 有 F、I 兩個）
  const p114=P.filter((e,i)=>e.year==='114'&&i!==3);
  for(const round of [0,1]){
    const picks={};const seen=new Set();for(const e of p114){if(seen.has(e.q))continue;if(e.q==='26'&&round===0&&e.opt==='I')continue;if(e.q==='26'&&round===1&&e.opt==='F')continue;picks[e.q]=e.opt;seen.add(e.q)}
    await run('114',picks);
    const txt=norm(await p.evaluate(()=>document.body.textContent));
    for(const q in picks){const e=p114.find(x=>x.q===q&&x.opt===picks[q]);
      const box=await p.evaluate(id=>{const b=document.getElementById(id);return b?[...b.querySelectorAll('.dxmine')].map(x=>x.innerText):null},'q114-'+q);
      R.checks.push({k:`114-${q}${picks[q]}`,newInDom:txt.includes(norm(e.new).slice(0,40)),oldInDom:e.cur?txt.includes(norm(e.cur)):null,mineLines:box});}
    if(round===0){const el=await p.$('#q114-15');if(el)await el.screenshot({path:`${outDir}/${vp}-114-Q15.png`});}
  }
  // 115：31A、32A、33B
  await run('115',{24:'A',31:'A',32:'A',33:'B'});
  for(const sel of ['details.tr'])await p.evaluate(s=>document.querySelectorAll(s).forEach(d=>d.open=true),sel);
  const txt=norm(await p.evaluate(()=>document.body.textContent));
  P.forEach((e,i)=>{if(e.year!=='115'||i===20)return;R.checks.push({k:`115-${e.path}`,newInDom:txt.includes(norm(e.new)),oldInDom:txt.includes(norm(e.cur))})});
  for(const n of [31,32,33]){const el=await p.$('#q115-'+n);if(el)await el.screenshot({path:`${outDir}/${vp}-115-Q${n}.png`})}
  // 翻譯：Q21 組（含 Q24）與 Q31 組（含 Q33）
  for(const n of [24,31]){const el=await p.evaluateHandle(n=>{const q=document.getElementById('q115-'+n);let g=q;while(g&&!g.querySelector('details.tr'))g=g.parentElement;return g?g.querySelector('details.tr'):null},n);
    const e2=el.asElement();if(e2){await e2.scrollIntoViewIfNeeded();await e2.screenshot({path:`${outDir}/${vp}-115-tr${n}.png`})}else R.checks.push({k:'tr'+n,missing:true})}
  R.hscroll=await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
  fs.writeFileSync(`${outDir}/view-${vp}-${port}.json`,JSON.stringify(R,null,1));
  console.log(vp,port,'errs',errs.length,'hscroll',R.hscroll);for(const c of R.checks)console.log(' ',JSON.stringify(c).slice(0,170));
  await b.close();
})();
