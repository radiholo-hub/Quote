// 逐一點選每個錯誤選項 → 交卷 → 「答錯」檢視，蒐集每張卡片的「你選擇」與卡片全文
// 用法: node acc.js <port> <phone|desktop> <years,comma> <out.json>
const {chromium,devices}=require('playwright');const fs=require('fs'),crypto=require('crypto');
const [port,vpName,yearsArg,out]=process.argv.slice(2);
const base=`http://127.0.0.1:${port}/index.html`;
(async()=>{
  const b=await chromium.launch();
  const ctx=await b.newContext(vpName==='phone'?{viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true}:{viewport:{width:1280,height:900}});
  const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
  await p.goto(base);await p.waitForFunction(()=>window.DATA&&window.DATA.length===10);
  const plan=await p.evaluate(()=>{const o={};for(const e of DATA){const qs=[];for(const s of e.sections)for(const g of s.groups)for(const q of g.questions){const k=(g.bank||q.opts||[]).length;qs.push({n:q.n,ans:q.ans,L:'ABCDEFGHIJ'.slice(0,k).split('')})}o[e.year]=qs}return o});
  const res={},meta={errors:errs,hscroll:[],rounds:0,checked:0};
  for(const y of yearsArg.split(',')){
    const qs=plan[y];const R=Math.max(...qs.map(q=>q.L.length-1));
    for(let r=0;r<R;r++){
      await p.evaluate(()=>localStorage.clear());await p.goto(base+'#start-mc-'+y);await p.reload();
      await p.click('#begin');await p.waitForSelector('#submit');
      const picks={};for(const q of qs){const w=q.L.filter(l=>l!==q.ans);picks[q.n]=w[r]||q.ans}
      await p.evaluate(([y,picks])=>{for(const n in picks){const b=document.querySelector(`.opt[data-id="${y}-${n}"][data-l="${picks[n]}"]`);b.click()}},[y,picks]);
      await p.click('#submit');await p.click('.modal [data-m="ok"]');await p.waitForSelector('.rshero');
      await p.goto(base+'#review-wrong');await p.waitForSelector('.rvtabs');await p.waitForTimeout(150);
      const got=await p.evaluate(([y,picks])=>{const o={};for(const n in picks){const box=document.getElementById('q'+y+'-'+n);if(!box)continue;
        const ms=[...box.querySelectorAll('.dxmine')].map(e=>e.innerText.trim());const fb=(box.querySelector('.fb')||{}).innerText;
        o[n]={opt:picks[n],mine:ms,fb,card:box.innerText}}return {o,sw:document.documentElement.scrollWidth,iw:innerWidth}},[y,picks]);
      if(got.sw>got.iw)meta.hscroll.push(`${y} r${r} ${got.sw}>${got.iw}`);
      for(const n in got.o){const g=got.o[n];if(g.opt===qs.find(q=>q.n==n).ans)continue;
        res[`${y}-${n}${g.opt}`]={mine:g.mine,fb:g.fb,cardSha:crypto.createHash('sha256').update(g.card).digest('hex').slice(0,16)};meta.checked++}
      meta.rounds++;
    }
    console.error(y,'done',meta.checked);
  }
  fs.writeFileSync(out,JSON.stringify({meta,res},null,0));await b.close();
  console.log(JSON.stringify({rounds:meta.rounds,checked:meta.checked,errors:errs.length,hscroll:meta.hscroll.length}));
})();
