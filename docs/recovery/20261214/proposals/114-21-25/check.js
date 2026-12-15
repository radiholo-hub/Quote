// 114 Q21–25 提案完整性檢查
const vm=require('vm'),fs=require('fs');const W={};W.window=W;vm.createContext(W);
const E='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/';
for(const f of ['data.js','explain.js','detail.js'])vm.runInContext(fs.readFileSync(E+'exam-en/'+f,'utf8'),W);
const P=JSON.parse(fs.readFileSync('b114-2-proposal.json'));
const rec=JSON.parse(fs.readFileSync(E+'docs/recovery/20261214/recovered/114-12題-1213學生頁逐字-recovered.json')).items;
const csv=fs.readFileSync(E+'docs/recovery/20261214/inventory/gap-rows.csv','utf8').replace(/^﻿/,'').trim().split('\n').slice(1).map(l=>l.split(','));
const lvl=Object.fromEntries(csv.map(r=>[r[0],r[7]]));
const g=W.DATA.find(d=>d.year==='114').sections.find(s=>s.type==='bank').groups[0];
const T=g.passage.join(' ').replace(/【\d+】/g,'___');const L='ABCDEFGHIJ';
const R={checks:[],fail:[]};const ok=(c,m)=>{R.checks.push([m,!!c]);if(!c)R.fail.push(m)};
ok(JSON.stringify(Object.values(P.bank))===JSON.stringify(g.bank),'選項庫 10 字與題庫相同');
const ansOf={};for(const q of g.questions){ansOf[q.ans]=q.n;if(q.n<=25)ok(P.answers[q.n]===q.ans,`Q${q.n} 答案 ${q.ans}`)}
const expect=[];for(const q of g.questions){if(q.n>25)continue;const tr=W.DETAIL['114'].q[q.n].traps.map(t=>t.opt);for(const l of L)if(l!==q.ans&&!tr.includes(l))expect.push(q.n+l)}
const got=P.entries.map(e=>e.n+e.L);ok(JSON.stringify([...got].sort())===JSON.stringify([...expect].sort())&&new Set(got).size===40,`涵蓋 40 則非易錯錯選項，無重複（${got.length}）`);
for(const e of P.entries){const k=`114-${e.n}${e.L}`;const w=g.bank[L.indexOf(e.L)];const ans=g.bank[L.indexOf(P.answers[e.n])];
 if(e.status.startsWith('12/03')){ok(e.say===W.EXPLAIN['114'][e.n].opts[e.L],`${k} 定稿與題庫現值相同`);const r=rec.find(x=>x.id===k);ok(r&&r.text1213===e.say,`${k} 定稿與 12/13 學生頁逐字相同`);ok(lvl[k].startsWith('A'),`${k} 盤點等級 A`);continue}
 ok(lvl[k].startsWith('D'),`${k} 目前完全缺漏（${lvl[k]}）`);
 for(const c of e.clues)ok(T.includes(c),`${k} 線索逐字在原文：${c}`);
 ok(e.say.startsWith(w+' '),`${k} 說明以選項字 ${w} 開頭`);ok(e.say.includes(`所以用 ${ans}`),`${k} 說明指出正解 ${ans}`);
 ok(e.say.endsWith(`（${e.L} 是第 ${ansOf[e.L]} 題的正解。）`),`${k} 註明 ${e.L} 是第 ${ansOf[e.L]} 題的正解`);
 ok(!/'/.test(e.say),`${k} 撇號一律用 ’`);}
const quotes=['for its intricate architecture','one of the most famous cathedrals in Europe','above all','its bells','have been ringing for over 800 years','to the ringing of bells','even before the cathedral’s construction was completed','the rest were melted down for weapons','the French Revolution','poor acoustic quality','were replaced','its renowned, excellent sound','dating as far back as the 12th century'];
const all=P.entries.map(e=>e.say).join('');for(const s of quotes){ok(T.includes(s),`引用片語逐字在原文：${s}`);ok(all.includes(s),`引用片語出現在說明中：${s}`)}
fs.writeFileSync('integrity-check.json',JSON.stringify(R,null,1));console.log('checks',R.checks.length,'fail',R.fail);
const kc={};for(const e of P.entries.filter(e=>e.status.startsWith('新撰')))kc[e.kind]=(kc[e.kind]||0)+1;console.log(kc);
