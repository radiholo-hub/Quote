// 唯讀：各年度檢討頁上方提示（.rvdraft）與整頁文字；單選題全選 A 交卷 → review-all、review-wrong、review-blank；有完整原卷的年度另測完整原卷檢討
// 用法：node probe-rv.js <port> <phone|desktop> <years,comma> <out.json> [shot前綴]
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,ys,out,shot]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
(async()=>{const b=await chromium.launch();
const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},deviceScaleFactor:shot?2:1,isMobile:true,hasTouch:true}:{viewport:{width:1280,height:900},deviceScaleFactor:shot?2:1});
const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
const R={};
await p.goto(base);await p.waitForFunction(()=>window.DATA&&window.DATA.length===10);
for(const y of ys.split(',')){
  for(const mode of ['mc','full']){
    await p.evaluate(()=>localStorage.clear());await p.goto(base);await p.waitForTimeout(200);
    if(mode==='mc'){await p.goto(base+'#start-mc-'+y);await p.reload();await p.click('#begin')}
    else{await p.click(`.hmyr[data-year="${y}"]`);const fb=await p.$(`.fullbtn[data-full="${y}"]`);if(!fb)continue;await fb.click();await p.waitForTimeout(200);const bg=await p.$('#begin');if(bg)await bg.click()}
    await p.waitForSelector('#submit');
    if(mode==='mc')await p.evaluate(()=>{document.querySelectorAll('.opt[data-l="A"]').forEach(o=>o.click())});
    await p.click('#submit');const ok=await p.$('.modal [data-m="ok"]');if(ok)await ok.click();await p.waitForSelector('.rshero');
    for(const v of ['review-all','review-wrong','review-blank']){
      await p.goto(base+'#'+v);await p.waitForSelector('.rvtabs');await p.waitForTimeout(150);
      const g=await p.evaluate(()=>({note:[...document.querySelectorAll('.rvdraft')].map(e=>e.innerText),body:document.body.innerText,sw:document.documentElement.scrollWidth,iw:innerWidth}));
      R[`${y}|${mode}|${v}`]=g;
      if(shot&&v==='review-all'&&mode==='mc')await p.screenshot({path:`${shot}-${y}-${vp}.png`,clip:{x:0,y:0,width:vp==='phone'?390:1280,height:260}});
    }
  }
}
fs.writeFileSync(out,JSON.stringify({errors:errs,pages:R},null,1));await b.close()})();
