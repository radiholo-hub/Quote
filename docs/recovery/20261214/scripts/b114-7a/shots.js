// 第七批 A 截圖：全選 A 交卷後，#review-wrong 的第 4 題（選 A＝4A，替換）與第 7 題（選 A＝7A，保留）卡片，展開「其他選項與補充」；手機與桌機
const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();
for(const vp of ['phone','desktop']){
  const ctx=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},deviceScaleFactor:2,isMobile:true,hasTouch:true}:{viewport:{width:1280,height:900},deviceScaleFactor:2});
  const p=await ctx.newPage();const base='http://127.0.0.1:8766/index.html';
  await p.goto(base);await p.waitForFunction(()=>window.DATA&&window.DATA.length===10);
  await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-114');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
  await p.evaluate(()=>{for(let n=1;n<=10;n++){const o=document.querySelector(`.opt[data-id="114-${n}"][data-l="A"]`);o&&o.click()}});
  await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');
  await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(200);
  for(const n of [4,7]){const box=p.locator('#q114-'+n);await box.evaluate(e=>e.querySelectorAll('details.ex').forEach(d=>d.open=true));await box.screenshot({path:`shots/114-${n}A-${vp}.png`})}
  await ctx.close()}
await b.close()})();
