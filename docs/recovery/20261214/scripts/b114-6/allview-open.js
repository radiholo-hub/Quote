// 114 年 Q35–46：每輪全部選同一個字母（A/B/C/D），另一輪全部答對；交卷後抓 #review-all 與 #review-wrong 的 Q35–46 卡片全文
// 用法：node allview.js <port> <phone|desktop> <out.json>
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,out]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
(async()=>{
  const b=await chromium.launch();
  const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true}:{viewport:{width:1280,height:900}});
  const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
  await p.goto(base);await p.waitForFunction(()=>window.DATA&&window.DATA.length===10);
  const ans=await p.evaluate(()=>{const o={};const e=DATA.find(x=>x.year==114);for(const s of e.sections)for(const g of s.groups)for(const q of g.questions)if(q.n>=35&&q.n<=46)o[q.n]=q.ans;return o});
  const res={},hs=[];
  for(const mode of ['A','B','C','D','correct']){
    await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-114');await p.reload();
    await p.click('#begin');await p.waitForSelector('#submit');
    await p.evaluate(([mode,ans])=>{for(const n in ans){const L=mode==='correct'?ans[n]:mode;document.querySelector(`.opt[data-id="114-${n}"][data-l="${L}"]`).click()}},[mode,ans]);
    await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');
    for(const view of ['review-all','review-wrong']){
      await p.goto(base+'#'+view);await p.waitForSelector('.rvtabs');await p.waitForTimeout(150);
      const g=await p.evaluate(()=>{const o={};for(let n=35;n<=46;n++){const box=document.getElementById('q114-'+n);if(box){box.querySelectorAll('details').forEach(d=>d.open=true);o[n]=box.innerText}}return {o,sw:document.documentElement.scrollWidth,iw:innerWidth}});
      if(g.sw>g.iw)hs.push(`${mode} ${view}`);
      for(const n in g.o)res[`${mode}|${view}|${n}`]=g.o[n];
    }
  }
  fs.writeFileSync(out,JSON.stringify({ans,errors:errs,hscroll:hs,cards:res},null,1));console.error('done',Object.keys(res).length,errs.length,hs.length);await b.close();
})();
