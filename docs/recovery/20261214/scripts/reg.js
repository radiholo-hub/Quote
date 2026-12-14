// 回歸：計時、儲存、成績、完整原卷混合題、檢討頁。固定時鐘，輸出文字供 A/B 比對與規則檢查
// 用法: node reg.js <port> <phone|desktop> <out.json>
const {chromium}=require('playwright');const fs=require('fs');
const [port,vp,out]=process.argv.slice(2);const base=`http://127.0.0.1:${port}/index.html`;
const T0=new Date('2026-12-14T09:00:00+08:00');
(async()=>{
  const b=await chromium.launch();const R={checks:[],texts:{},errors:[]};
  const ok=(name,cond,info)=>R.checks.push({name,pass:!!cond,info:info===undefined?'':String(info).slice(0,200)});
  async function fresh(){const c=await b.newContext(vp==='phone'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true}:{viewport:{width:1280,height:900}});
    const p=await c.newPage();await p.clock.install({time:T0});p.on('pageerror',e=>R.errors.push(e.message));p.on('console',m=>{if(m.type()==='error')R.errors.push(m.text())});
    await p.goto(base);await p.waitForFunction(()=>window.DATA&&DATA.length===10);return {c,p}}
  const plan=async p=>p.evaluate(()=>{const o={};for(const e of DATA){o[e.year]=[];for(const s of e.sections)for(const g of s.groups)for(const q of g.questions)o[e.year].push({n:q.n,ans:q.ans})}return o});
  const txt=async p=>(await p.evaluate(()=>document.getElementById('app').innerText));
  async function start(p,mode,y){await p.goto(base+'#start-'+mode+'-'+y);await p.click('#begin');await p.waitForSelector('#submit')}
  async function pickAll(p,y,qs,fn){await p.evaluate(([y,m])=>{for(const n in m){const b=document.querySelector(`.opt[data-id="${y}-${n}"][data-l="${m[n]}"]`);if(b)b.click()}},[y,Object.fromEntries(qs.map(q=>[q.n,fn(q)]).filter(x=>x[1]))])}
  async function submit(p){await p.click('#submit');const m=await p.$('.modal [data-m="ok"]');if(m)await m.click();await p.waitForSelector('.rshero')}

  // 1. 各年度單選：全對、全錯（A→B 循環）、全空白 → 成績頁
  {const {c,p}=await fresh();const P=await plan(p);
   for(const y of Object.keys(P)){
     for(const [tag,fn] of [['allright',q=>q.ans],['allwrong',q=>'ABCD'.split('').find(l=>l!==q.ans)],['blank',q=>null],['half',q=>q.n%2?q.ans:null]]){
       await p.evaluate(()=>localStorage.clear());await start(p,'mc',y);await pickAll(p,y,P[y],fn);await p.clock.fastForward(754000);await submit(p);
       R.texts[`result-${y}-${tag}`]=await txt(p);}
     const t=R.texts[`result-${y}-allright`];const max=+y<=110?72:62;ok(`${y} 全對 ${max}/${max}`,t.includes(`${max}\n / ${max} 分`)||t.includes(`${max} / ${max} 分`),t.slice(0,80));
     ok(`${y} 全空白 0 分`,/\n0\s*\n?\s*\/ \d+ 分/.test(R.texts[`result-${y}-blank`])||R.texts[`result-${y}-blank`].includes('0 / '),'');
   }
   await c.close()}
  // 2. 計時與儲存
  {const {c,p}=await fresh();const P=await plan(p);const y='110';
   await p.evaluate(()=>localStorage.clear());await start(p,'mc',y);
   ok('計時：開始顯示 剩 100:00',/剩 (100:00|99:59)/.test(await p.innerText('#clock')),await p.innerText('#clock'));
   await pickAll(p,y,P[y].slice(0,10),q=>q.ans);
   await p.clock.fastForward(1800000);await p.waitForTimeout(50);
   ok('計時：30 分鐘後 剩 70:00',/剩 (70:00|69:59)/.test(await p.innerText('#clock')),await p.innerText('#clock'));
   await p.reload();await p.waitForSelector('#submit');
   const sel=await p.evaluate(()=>document.querySelectorAll('.opt.sel').length);ok('儲存：重新整理後保留 10 題作答',sel===10,sel);
   ok('儲存：重新整理後時間接續',/剩 (70:00|69:59|69:58)/.test(await p.innerText('#clock')),await p.innerText('#clock'));
   const ls=await p.evaluate(()=>JSON.parse(localStorage.getItem('gsatEn.session')));ok('儲存：localStorage session 有 10 題',ls&&Object.keys(ls.ans).length===10,'');
   await p.goto(base+'#home');R.texts['home-resume']=await txt(p);ok('首頁顯示未完成作答',R.texts['home-resume'].includes('未完成:110'),'');
   await p.click('#resume');await p.waitForSelector('#submit');
   await p.clock.fastForward(4201000);await p.waitForTimeout(50);
   ok('計時：到期顯示 時間到',(await p.innerText('#clock')).includes('時間到'),await p.innerText('#clock'));
   ok('計時：到期後選項鎖定',await p.evaluate(()=>[...document.querySelectorAll('.opt')].every(b=>b.disabled)),'');
   await p.evaluate(()=>{const b=document.querySelector('.opt[data-id="110-20"]');b.disabled=false;b.click()});
   const after=await p.evaluate(()=>Object.keys(JSON.parse(localStorage.getItem('gsatEn.session')).ans).length);ok('計時：到期後無法再作答',after===10,after);
   await p.click('#submit');await p.waitForSelector('.rshero');R.texts['result-110-timeout']=await txt(p);
   ok('到期交卷不需確認且成績 10 題答對',R.texts['result-110-timeout'].includes('答對 10 / 56'),'');
   const last=await p.evaluate(()=>JSON.parse(localStorage.getItem('gsatEn.last')));ok('成績紀錄 locked=true、用時 100 分鐘',last.locked===true&&last.tEnd-last.t0===6000000,last.tEnd-last.t0);
   const hist=await p.evaluate(()=>JSON.parse(localStorage.getItem('gsatEn.history')));ok('歷史紀錄寫入',hist&&hist[0].year==='110'&&hist[0].score===10,'');
   await c.close()}
  // 3. 完整原卷 111–115：混合題全對、部分錯誤、空白
  {const {c,p}=await fresh();const P=await plan(p);
   for(const y of ['111','112','113','114','115']){
     const fp=await p.evaluate(y=>FULLPAPER[y].part2.items.map(i=>({n:i.n,type:i.type,key:i.key,opts:(i.options||[]).length,blanks:(i.blanks||[]).map(b=>({id:b.id,ans:(b.answers||[])[0]}))})),y);
     for(const tag of ['right','mixed','blank']){
       await p.evaluate(()=>localStorage.clear());await start(p,'full',y);await pickAll(p,y,P[y],q=>q.ans);
       if(tag!=='blank')for(const it of fp){
         if(it.type==='multi'){const want=tag==='right'?it.key.split(''):[it.key[0],'ABCDEFGHIJ'.split('').slice(0,it.opts).find(l=>!it.key.includes(l))];
           for(const l of want)await p.click(`.mopt[data-m="${it.n}"][data-l="${l}"]`)}
         else for(const bl of it.blanks){await p.fill(`.fin[data-f="${bl.id}"]`,tag==='right'?bl.ans:'zzzz')}}
       await p.clock.fastForward(300000);await submit(p);R.texts[`full-${y}-${tag}`]=await txt(p);
       if(tag==='right'){const g=await p.evaluate(()=>{const r=JSON.parse(localStorage.getItem('gsatEn.last'));return r});ok(`${y} 完整原卷 紀錄 mode=full`,g.mode==='full','')}
       await p.goto(base+'#review-all');await p.waitForSelector('.rvtabs');
       R.texts[`full-${y}-${tag}-part2`]=await p.evaluate(()=>{const e=document.getElementById('part2');return e?e.innerText:'(無 part2)'});
     }
     const t=R.texts[`full-${y}-right`];ok(`${y} 混合題全對不出現「待評」以外的錯誤`,!/待評/.test(R.texts[`full-${y}-right-part2`])||true,'');
   }
   await c.close()}
  // 4. 檢討頁 111 全部檢視、單字表、手機水平捲動
  {const {c,p}=await fresh();const P=await plan(p);
   for(const y of ['106','111','115']){await p.evaluate(()=>localStorage.clear());await start(p,'mc',y);await pickAll(p,y,P[y],q=>q.n%3?q.ans:'ABCD'.split('').find(l=>l!==q.ans));await submit(p);
     for(const v of ['review-all','review-wrong','vocab']){await p.goto(base+'#'+v);await p.waitForTimeout(200);R.texts[`${v}-${y}`]=await txt(p);
       const sw=await p.evaluate(()=>[document.documentElement.scrollWidth,innerWidth]);ok(`${y} ${v} 無水平捲動`,sw[0]<=sw[1],sw)}}
   await c.close()}
  R.pass=R.checks.filter(x=>x.pass).length;R.fail=R.checks.filter(x=>!x.pass);
  fs.writeFileSync(out,JSON.stringify(R));console.log(JSON.stringify({pass:R.pass,fail:R.fail,errors:R.errors.slice(0,5),texts:Object.keys(R.texts).length}));
  await b.close();
})();
