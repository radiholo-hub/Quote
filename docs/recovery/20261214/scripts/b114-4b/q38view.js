// 114 第 38 題寫入前（8766）後（8765）畫面比對：選 A、B、D（答錯）與 C（答對）；檢查 #review-wrong、#review-all 卡片與整頁文字
const {chromium}=require('playwright');const fs=require('fs');
const [vp,outDir]=process.argv.slice(2);
const S=JSON.parse(fs.readFileSync('/tmp/claude-0/s/760847939579/scratchpad/rec/b114-4w/source-v2.json'));const Q=S.q38_decisions;
const E={};for(const e of S.entries)E[e.n+e.L]=e;const norm=s=>s.replace(/\s+/g,'');
const OLD=Q.why_current,NEW=Q.why_v2,TB=Q.trapB_current;
const opts=vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1280,height:900},deviceScaleFactor:2};
async function run(port,shot){const b=await chromium.launch();const p=await (await b.newContext(opts)).newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
 const base=`http://127.0.0.1:${port}/index.html`;await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);const out={};let hs=false;
 for(const L of 'ABCD'){await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-114');await p.reload();await p.click('#begin');await p.waitForSelector('#submit');
  await p.evaluate(L=>document.querySelector(`.opt[data-id="114-38"][data-l="${L}"]`).click(),L);await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');
  const score=await p.evaluate(()=>document.body.innerText);const o={score};
  for(const view of ['review-wrong','review-all']){await p.goto(base+'#'+view);await p.waitForSelector('.rvtabs');await p.waitForTimeout(250);
   const c=await p.$('#q114-38');if(!c){o[view]=null;continue}for(const d of await c.$$('details'))await d.evaluate(x=>x.open=true);
   o[view]=await c.evaluate(x=>({ans:(x.querySelector('.dxans')||{}).innerText||'',mine:[...x.querySelectorAll('.dxmine')].map(m=>m.innerText),
     traps:[...x.querySelectorAll('.dxtraps li')].map(li=>li.querySelector('b').innerText.replace(/[()]/g,'')),trapHead:[...x.querySelectorAll('h4')].map(h=>h.innerText).filter(t=>t.includes('易錯')),
     clues:[...x.querySelectorAll('.dxclues li')].map(li=>li.innerText),opts:[...x.querySelectorAll('.opt')].map(o=>o.innerText.trim()),fb:(x.innerText.match(/[✘✔][^\n]*/)||[''])[0]}));
   o[view+'_page']=await p.evaluate(()=>document.body.innerText);
   if(shot&&view==='review-all')await c.screenshot({path:`${outDir}/${vp}-114-Q38-${L}-${view}.png`});else if(shot&&L!=='C')await c.screenshot({path:`${outDir}/${vp}-114-Q38-${L}-${view}.png`});
   hs=hs||await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth)}
  out[L]=o}
 await b.close();return {out,errs,hs}}
(async()=>{const A=await run(8766,false),B=await run(8765,true);const R={vp,errsBefore:A.errs,errsAfter:B.errs,hscroll:B.hs,checks:[]};
 const ck=(name,c,info='')=>R.checks.push({name,ok:!!c,info});
 for(const L of 'ABCD'){const a=A.out[L],b=B.out[L];const views=L==='C'?['review-all']:['review-wrong','review-all'];
  if(L==='C')ck(`C 答對時不出現在 review-wrong`,b['review-wrong']===null&&a['review-wrong']===null);
  for(const v of views){const x=b[v],y=a[v];
   ck(`${L} ${v} 正解理由為新文字`,x&&norm(x.ans)===norm('正解 (C) '+NEW),x&&x.ans);
   ck(`${L} ${v} 寫入前為舊文字`,y&&norm(y.ans)===norm('正解 (C) '+OLD));
   ck(`${L} ${v} 整頁無舊正解理由`,!b[v+'_page'].includes(OLD)&&!b[v+'_page'].includes('至今各地都在用'));
   const expTr=['B','A'].filter(t=>t!==L);ck(`${L} ${v} 易錯清單 ${expTr.join('、')}`,JSON.stringify(x.traps)===JSON.stringify(expTr),JSON.stringify(x.traps)+' '+JSON.stringify(x.trapHead));
   ck(`${L} ${v} 寫入前易錯清單`,JSON.stringify(y.traps)===JSON.stringify(['B'].filter(t=>t!==L)),JSON.stringify(y.traps));
   ck(`${L} ${v} 原文線索不變`,JSON.stringify(x.clues)===JSON.stringify(y.clues)&&x.clues.length===2);
   ck(`${L} ${v} 選項不變`,JSON.stringify(x.opts)===JSON.stringify(y.opts)&&x.opts.length>=4);
   ck(`${L} ${v} 作答回饋不變`,x.fb===y.fb,x.fb);
   const expMine=L==='A'?'你選擇 (A):'+E['38A'].say:L==='D'?'你選擇 (D):'+E['38D'].say:L==='B'?'你選擇 (B):'+TB:null;
   ck(`${L} ${v} 你選擇`,expMine===null?x.mine.length===0:(x.mine.length===1&&norm(x.mine[0])===norm(expMine)),JSON.stringify(x.mine).slice(0,80));
   if(L==='B')ck(`B ${v} 你選擇與寫入前相同`,JSON.stringify(x.mine)===JSON.stringify(y.mine))}
  ck(`${L} 成績頁無舊正解理由`,!b.score.includes(OLD));
  ck(`${L} 成績頁與寫入前相同`,a.score===b.score)}
 fs.writeFileSync(`${outDir}/q38view-${vp}.json`,JSON.stringify(R,null,1));const f=R.checks.filter(c=>!c.ok);
 console.log(vp,'checks',R.checks.length-f.length+'/'+R.checks.length,'errs',B.errs.length,'hscroll',B.hs);f.forEach(c=>console.log(' FAIL',c.name,c.info))})();
