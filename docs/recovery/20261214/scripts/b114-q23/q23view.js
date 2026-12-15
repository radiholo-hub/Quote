// 114 第 23 題：交卷後檢視每個錯選項的整張卡片，比較修改前（8766）與修改後（8765）；預期只差正解理由一句
const {chromium}=require('playwright');const fs=require('fs');
const [vp,outDir]=process.argv.slice(2);
const OLD='逗號後是分詞構句,',NEW='逗號後是獨立主格結構,each 是明示的主詞,bearing 是現在分詞,';
const opts=vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2};
async function cards(port,shot){const b=await chromium.launch();const p=await (await b.newContext(opts)).newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));
 const base=`http://127.0.0.1:${port}/index.html`;await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);const out={};let hs=false;
 for(const L of 'ACDEFGHIJ'){await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-114');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
  await p.evaluate(L=>document.querySelector(`.opt[data-id="114-23"][data-l="${L}"]`).click(),L);await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');
  await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(200);
  const c=await p.$('#q114-23');for(const d of await c.$$('details'))await d.evaluate(x=>x.open=true);
  out[L]=await c.evaluate(x=>({text:x.innerText,opts:[...x.querySelectorAll('.opt,button')].map(o=>o.innerText.trim()).filter(t=>/^[A-J]$/.test(t)),clues:[...x.querySelectorAll('mark,.hl')].map(m=>m.innerText)}));
  if(shot&&(L==='A'||L==='D'))await c.screenshot({path:`${outDir}/${vp}-114-Q23-${L}.png`});hs=hs||await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth)}
 await b.close();return {out,errs,hs}}
(async()=>{const A=await cards(8766,false),B=await cards(8765,true);const R={vp,errsBefore:A.errs,errsAfter:B.errs,hscroll:B.hs,checks:[]};
 for(const L in B.out){const a=A.out[L],b=B.out[L];R.checks.push({opt:L,newWhyShown:b.text.includes(NEW),oldWhyGone:!b.text.includes(OLD),onlyWhyDiffers:a.text.split(OLD).join(NEW)===b.text,optsSame:JSON.stringify(a.opts)===JSON.stringify(b.opts),optCount:b.opts.length,cluesSame:JSON.stringify(a.clues)===JSON.stringify(b.clues),clues:b.clues})}
 fs.writeFileSync(`${outDir}/q23view-${vp}.json`,JSON.stringify(R,null,1));const ok=R.checks.filter(c=>c.newWhyShown&&c.oldWhyGone&&c.onlyWhyDiffers&&c.optsSame&&c.cluesSame).length;
 console.log(vp,'cards ok',ok+'/'+R.checks.length,'opts',R.checks[0].optCount,'clues',JSON.stringify(R.checks[0].clues),'errs',B.errs.length,'hscroll',B.hs)})();
