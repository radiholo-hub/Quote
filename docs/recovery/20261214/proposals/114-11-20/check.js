// 114 Q11–20 提案完整性檢查
const vm=require('vm'),fs=require('fs');const W={};W.window=W;vm.createContext(W);
const E='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/';
for(const f of ['data.js','explain.js','detail.js'])vm.runInContext(fs.readFileSync(E+'exam-en/'+f,'utf8'),W);
const P=JSON.parse(fs.readFileSync('b114-1-proposal.json'));
const rec=JSON.parse(fs.readFileSync(E+'docs/recovery/20261214/recovered/114-12題-1213學生頁逐字-recovered.json'));const recItems=Array.isArray(rec)?rec:(rec.items||Object.values(rec).find(Array.isArray));
const csv=fs.readFileSync(E+'docs/recovery/20261214/inventory/gap-rows.csv','utf8').replace(/^﻿/,'').trim().split('\n').slice(1).map(l=>l.split(','));
const lvl=Object.fromEntries(csv.map(r=>[r[0],r[7]]));
const d=W.DATA.find(d=>d.year==='114');const Q={};let text='';
for(const s of d.sections)if(s.type==='cloze')for(const g of s.groups){text+=g.passage.join(' ')+' ';for(const q of g.questions)Q[q.n]=q}
const norm=s=>s.replace(/【\d+】/g,'');const T=norm(text);
const R={checks:[],fail:[]};const ok=(c,m)=>{R.checks.push([m,!!c]);if(!c)R.fail.push(m)};
const L='ABCD';const expect=[];
for(let n=11;n<=20;n++){const q=Q[n];ok(P.answers[n]===q.ans,`Q${n} 答案 ${q.ans}`);const traps=W.DETAIL['114'].q[n].traps.map(t=>t.opt);
 for(let i=0;i<4;i++){const l=L[i];if(l===q.ans||traps.includes(l))continue;expect.push(n+l)}}
const got=P.entries.map(e=>e.n+e.L);ok(JSON.stringify(got.sort())===JSON.stringify(expect.sort()),`涵蓋 20 則非易錯錯選項（${got.length}）`);
for(const e of P.entries){const k=`114-${e.n}${e.L}`;const q=Q[e.n];const opt=q.opts[L.indexOf(e.L)];const ans=q.opts[L.indexOf(q.ans)];
 if(e.status.startsWith('12/03')){ok(e.say===W.EXPLAIN['114'][e.n].opts[e.L],`${k} 定稿與題庫現值相同`);
  const r=recItems.find(x=>x.id===k);ok(r&&r.text1213===e.say,`${k} 定稿與 12/13 學生頁逐字相同`);ok(lvl[k].startsWith('A'),`${k} 盤點等級 A`);continue}
 ok(lvl[k].startsWith('C'),`${k} 目前為 C 未審舊稿（${lvl[k]}）`);
 for(const c of e.clues)ok(T.includes(c),`${k} 線索逐字在原文：${c}`);
 const optWord=opt.replace(/’/g,'’').split(' ')[0];ok(e.say.includes(opt)||e.say.includes(optWord),`${k} 說明提到選項 ${opt}`);
 ok(e.say.includes(ans),`${k} 說明提到正解 ${ans}`);
}
// 說明中引用的英文片語逐字在原文
const quotes=['were about to create','Unfortunately, it started pouring','squeezed into the living room','was supposed to have a large-circle discussion in their beautiful garden','periodically stopped their conversations to switch tables','and deepen','recording their insights on paper tablecloths','the innovative discussion process','a new form of collective effort','Since that rainy morning in Mill Valley','progressing from a feeling of uneasiness to a cold sweat','the signals your brain receives','whether you are stationary or moving','send conflicting information','conflicting information','to help avoid the discomfort','detects'];
for(const s of quotes)ok(T.includes(s),`引用片語逐字在原文：${s}`);
const all=P.entries.map(e=>e.say).join('');for(const s of quotes)ok(all.includes(s),`引用片語確實出現在說明中：${s}`);
fs.writeFileSync('integrity-check.json',JSON.stringify(R,null,1));console.log('checks',R.checks.length,'fail',R.fail);
