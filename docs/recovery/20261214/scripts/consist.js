const fs=require('fs'),vm=require('vm');const D=process.argv[2];
const ctx={window:{}};vm.createContext(ctx);for(const f of ['data.js','explain.js','detail.js','evidence.js','translate.js','fullpaper.js','writing.js','format.js'])vm.runInContext(fs.readFileSync(D+'/'+f,'utf8'),ctx);
const W=ctx.window,bad=[];let nq=0,ntrap=0;
for(const p of W.DATA){const y=p.year;const E=W.EXPLAIN[y],DT=(W.DETAIL[y]||{}).q||{},T=W.TRANS[y],EV=W.EVIDENCE[y]||{};const ns=new Set();
 for(const s of p.sections)for(const g of s.groups)for(const q of g.questions){nq++;ns.add(q.n);const L='ABCDEFGHIJ'.slice(0,(g.bank||q.opts||[]).length);
  if(!L.includes(q.ans))bad.push(`${y}-${q.n} 答案不在選項內`);
  if(!E||!E[q.n])bad.push(`${y}-${q.n} 缺 explain`);
  if(E&&E[q.n]&&E[q.n].opts)for(const o in E[q.n].opts)if(!L.includes(o))bad.push(`${y}-${q.n} explain opts ${o} 不在選項`);
  const d=DT[q.n];if(d){if(d.ans!==q.ans)bad.push(`${y}-${q.n} detail ans ${d.ans}≠${q.ans}`);for(const t of d.traps||[]){ntrap++;if(t.opt===q.ans||!L.includes(t.opt))bad.push(`${y}-${q.n} trap ${t.opt} 不合`)}}
  const tq=T&&T.q&&T.q[q.n];if(q.stem&&!tq)bad.push(`${y}-${q.n} 缺題目翻譯`);if(tq&&tq.opts&&q.opts&&tq.opts.length!==q.opts.length)bad.push(`${y}-${q.n} 翻譯選項數不符`)}
 for(const n in DT)if(!ns.has(+n))bad.push(`${y} detail 多出 ${n}`);
 for(const n in EV)if(!ns.has(+n))bad.push(`${y} evidence 多出 ${n}`);
}
console.log(JSON.stringify({questions:nq,traps:ntrap,problems:bad.length,sample:bad.slice(0,10)}));
