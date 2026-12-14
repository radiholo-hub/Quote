const fs=require('fs'),vm=require('vm');const dir=process.argv[2];
const ctx={window:{}};vm.createContext(ctx);
for(const f of ['data.js','explain.js','detail.js'])vm.runInContext(fs.readFileSync(dir+'/'+f,'utf8'),ctx);
const W=ctx.window,app=fs.readFileSync(dir+'/app.js','utf8');
const cond=app.match(/if\(!t&&\((\(y>=111[^&]*?.*?)\)&&x&&x\.opts/)[1];const wl=new Function('y','n','return '+cond);
const out={};let T=0,S=0;
for(const p of W.DATA){const y=+p.year;let tot=0,sh=0;
 for(const s of p.sections)for(const g of s.groups)for(const q of g.questions){
  if(!q.opts&&!g.bank&&!g.options)continue;const n=q.n;const L=(q.opts||g.bank||g.options||[]).map((_,i)=>'ABCDEFGHIJ'[i]);
  const d=(W.DETAIL[y]||{}).q?.[n],x=(W.EXPLAIN[y]||{})[n];
  for(const a of L){if(a===q.ans)continue;tot++;let t='';
   if(d){const tr=(d.traps||[]).find(t=>t.opt===a);t=tr?tr.say:'';
     if(!t&&wl(y,n)&&x&&x.opts&&x.opts[a])t=x.opts[a];
     if(!t&&y===115&&n>=21&&n<=34){if((s.type==='bank'||s.type==='structure'||g.type==='bank'||g.type==='structure')){const o=g.questions.find(z=>z.n!==n&&z.ans===a);t=o?'x':((s.type==='structure'||g.type==='structure')?'x':'')}}
   }else t=x&&x.opts&&x.opts[a]||'';
   if(t)sh++}}
 out[y]=sh+'/'+tot;T+=tot;S+=sh}
console.log(JSON.stringify(out),'ALL',S+'/'+T);
