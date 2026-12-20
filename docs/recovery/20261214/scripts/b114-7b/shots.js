// 第七批 B 截圖：全選 D 交卷後 #review-wrong 第 13 題（選 D＝13D「你選擇」）；全部答對後 #review-all 第 13、23 題（答對畫面的易錯清單，含分類）；展開所有收合區塊；手機與桌機
const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();
for(const vp of ['phone','desktop']){
  const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},deviceScaleFactor:2,isMobile:true,hasTouch:true}:{viewport:{width:1280,height:900},deviceScaleFactor:2});
  const p=await ctx.newPage();const base='http://127.0.0.1:8766/index.html';
  await p.goto(base);await p.waitForFunction(()=>window.DATA&&window.DATA.length===10);
  const ans=await p.evaluate(()=>{const o={};for(const s of DATA.find(x=>x.year==114).sections)for(const g of s.groups)for(const q of g.questions)o[q.n]=q.ans;return o});
  for(const mode of ['D','correct']){
    await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-114');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
    await p.evaluate(([mode,ans])=>{for(const n in ans){const o=document.querySelector(`.opt[data-id="114-${n}"][data-l="${mode==='correct'?ans[n]:mode}"]`);o&&o.click()}},[mode,ans]);
    await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');
    await p.goto(base+(mode==='D'?'#review-wrong':'#review-all'));await p.waitForSelector('.rvtabs');await p.waitForTimeout(200);
    for(const n of (mode==='D'?[13]:[13,23])){const box=p.locator('#q114-'+n);await box.evaluate(e=>e.querySelectorAll('details').forEach(d=>d.open=true));
      await box.screenshot({path:`shots/114-${n}-${mode==='D'?'chose-D':'correct'}-${vp}.png`})}
  }
  await ctx.close()}
await b.close()})();
