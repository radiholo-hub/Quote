// 114 年第 qa–qb 題：每輪全選 A…J（該題沒有此選項則不作答、不記錄），再加一輪全部答對；交卷後抓 #review-all、#review-wrong 卡片全文（預設畫面與展開所有收合區塊後）
// 用法：node allview-range7b.js <port> <phone|desktop> <out.json> <qa> <qb>
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,out,qa,qb]=process.argv.slice(2);const A=+qa,B=+qb;const base=`http://127.0.0.1:${port}/index.html`;
(async()=>{
  const b=await chromium.launch();
  const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true}:{viewport:{width:1280,height:900}});
  const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
  await p.goto(base);await p.waitForFunction(()=>window.DATA&&window.DATA.length===10);
  const ans=await p.evaluate(([A,B])=>{const o={};const e=DATA.find(x=>x.year==114);for(const s of e.sections)for(const g of s.groups)for(const q of g.questions)if(q.n>=A&&q.n<=B)o[q.n]=q.ans;return o},[A,B]);
  const res={},def={},hs=[];const nopt=await p.evaluate(([A,B])=>{const o={};const e=DATA.find(x=>x.year==114);for(const s of e.sections)for(const g of s.groups)for(const q of g.questions)if(q.n>=A&&q.n<=B)o[q.n]=(g.bank||q.opts).length;return o},[A,B]);const hasL=(n,m)=>m==='correct'||'ABCDEFGHIJ'.indexOf(m)<nopt[n];
  for(const mode of ['A','B','C','D','E','F','G','H','I','J','correct']){
    await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-114');await p.reload();
    await p.click('#begin');await p.waitForSelector('#submit');
    await p.evaluate(([mode,ans])=>{for(const n in ans){const L=mode==="correct"?ans[n]:mode;const el=document.querySelector(`.opt[data-id="114-${n}"][data-l="${L}"]`);if(el)el.click()}},[mode,ans]);
    await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');
    for(const view of ['review-all','review-wrong']){
      await p.goto(base+'#'+view);await p.waitForSelector('.rvtabs');await p.waitForTimeout(150);
      const g=await p.evaluate(([A,B])=>{const o={},d={};for(let n=A;n<=B;n++){const box=document.getElementById('q114-'+n);if(!box)continue;d[n]=box.innerText;box.querySelectorAll('details').forEach(x=>x.open=true);o[n]=box.innerText}return {o,d,sw:document.documentElement.scrollWidth,iw:innerWidth}},[A,B]);
      if(g.sw>g.iw)hs.push(`${mode} ${view}`);
      for(const n in g.o){if(!hasL(n,mode))continue;res[`${mode}|${view}|${n}`]=g.o[n];def[`${mode}|${view}|${n}`]=g.d[n]}
    }
  }
  fs.writeFileSync(out,JSON.stringify({ans,errors:errs,hscroll:hs,cards:res,cards_default:def},null,1));console.error('done',Object.keys(res).length,errs.length,hs.length);await b.close();
})();
