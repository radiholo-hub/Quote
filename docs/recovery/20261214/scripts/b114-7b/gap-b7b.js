// 106–115 錯選詳解缺口盤點（第七批 B 版：另讀 b114-7b-leafdiff.json、b114-7b-retained-approval.json）：每個錯選項分「學生畫面狀態」「文字來源」「核准證據可信度」
// 輸入：復原分支建置後的 data/explain/detail.js、逐一點選結果（手機）、11/15（ce34c3a）原始詳解草稿、復原各批 leafdiff
// 用法：node gap.js <exam-en 目錄> <逐一點選 JSON> <ce34c3a explain 目錄> <docs/recovery/20261214 目錄> <輸出目錄>
const vm=require('vm'),fs=require('fs'),path=require('path');
const [EN,SW,CED,DOC,OUT]=process.argv.slice(2);
const W={};W.window=W;vm.createContext(W);
for(const f of ['data.js','explain.js','detail.js'])vm.runInContext(fs.readFileSync(path.join(EN,f),'utf8'),W);
const S=JSON.parse(fs.readFileSync(SW)).res;
const CE={};for(let y=106;y<=115;y++)CE[y]=JSON.parse(fs.readFileSync(path.join(CED,y+'.json')));
const sec={};for(const d of W.DATA)for(const s of d.sections)for(const g of s.groups||[])for(const q of g.questions||[])sec[d.year+'-'+q.n]=s.type;
// 本次復原中老師逐則核准並寫入的錯選說明（依各批 leafdiff）
const A=new Set();const lf=f=>JSON.parse(fs.readFileSync(path.join(DOC,'results',f)));
for(const f of ['b111-1-leafdiff.json','b111-2-leafdiff.json','b111-3-leafdiff.json','b111-35c-leafdiff.json','b114-115-leafdiff.json','b114-1-leafdiff.json','b114-2-leafdiff.json','b114-3-leafdiff.json','b114-4a-leafdiff.json','b114-4b-leafdiff.json','b114-6-leafdiff.json','b114-7a-leafdiff.json','b114-7b-leafdiff.json'])
 for(const r of lf(f)){let m=r[1].match(/^\/(\d+)\/opts\/([A-Z])$/),y=(r[0].match(/(\d{3})\.json/)||[])[1];
  if(r[0].startsWith('explain/')&&m)A.add(`${y}-${m[1]}${m[2]}`);
  m=r[1].match(/^\/q\/(\d+)\/traps/);if(r[0].startsWith('detail/')&&m){const t=W.DETAIL[y].q[m[1]].traps[+r[1].match(/traps\[(\d+)\]/)[1]];A.add(`${y}-${m[1]}${t.opt}`)}}
// 110：12/13 報告列 228/228 已驗收、全年審查核准，且各階段寫入紀錄已重放（results/r110a.json）；以下例外降為 B
// 第六批起（教師 2026-12-17 決定方案甲）：A 級也包含「明確教師核准保留紀錄＋目前題庫內容與核准版本逐字一致」，不要求修改文字的 commit。
// 證據檔 results/b114-6-retained-approval.json、b114-7a-retained-approval.json；每次重算都重新比對題庫現值，任一欄不一致就不算 A。
const RA=new Set(),RAfail=[];for(const rf of ['b114-6-retained-approval.json','b114-7a-retained-approval.json','b114-7b-retained-approval.json']){const fp=path.join(DOC,'results',rf);if(fs.existsSync(fp))for(const r of JSON.parse(fs.readFileSync(fp)).records){
 const [y,n,L]=[r.year,String(r.question),r.option];let cur;
 if(r.field_type==='trap'){const t=((W.DETAIL[y]||{q:{}}).q[n]||{traps:[]}).traps.filter(t=>t.opt===L);cur=t.length===1&&t[0].say===r.approved.say&&t[0].kind===r.approved.kind}
 else cur=((W.EXPLAIN[y]||{})[n]||{opts:{}}).opts[L]===r.approved.say;
 if(r.match===true&&cur)RA.add(`${y}-${n}${L}`);else RAfail.push(`${y}-${n}${L}`)}}
const B110=new Set(['110-27A','110-28D','110-27B','110-27D','110-29C','110-25A','110-25B']); // 12/10 stage33–35 未補回 5 欄；25A、25B 簽核狀態不明
const B110Q=new Set([11,44]);                                                                // 12/08 第一階段 Q11、Q44 是否寫入不明
const BUNK=new Set(['115-11C','115-11D','115-14C','115-17D','115-20B','115-34A']);             // 與草稿逐字相同、落在審定範圍，簽核狀態不明
const rows=[];
for(const k of Object.keys(S)){const [,y,n,L]=k.match(/^(\d+)-(\d+)([A-Z])$/);
 const dx=W.DETAIL[y]&&W.DETAIL[y].q[n];const x=(W.EXPLAIN[y]||{})[n];const op=x&&x.opts&&x.opts[L];
 const ce=CE[y][n]&&CE[y][n].opts&&CE[y][n].opts[L];const shown=S[k].mine.length>0;const text=shown?S[k].mine[0]:'';
 const trap=dx&&(dx.traps||[]).some(t=>t.opt===L);
 let src;
 if(shown){if(trap)src='易錯說明';else if(op&&text.endsWith(op))src=op===ce?'舊簡解(與11/15草稿相同)':'錯選說明(與11/15草稿不同)';else src='其他';}
 else src=op?(op===ce?'舊簡解(與11/15草稿相同)':'錯選說明(與11/15草稿不同)'):'無';
 let ev;
 if(src==='無')ev='D 完全缺漏';
 else if(A.has(k))ev='A 有明確教師核准與寫入紀錄';
 else if(RA.has(k))ev='A 有明確教師核准保留紀錄且題庫逐字一致';
 else if(+y===110&&!B110.has(k)&&!B110Q.has(+n))ev='A 有明確教師核准與寫入紀錄';
 else if(BUNK.has(k)||B110.has(k))ev='B 有較完整文字但無法確認簽核';
 else if(src.startsWith('舊簡解'))ev='C 未審舊稿';
 else ev='B 有較完整文字但無法確認簽核';
 let note='';
 if(B110.has(k))note=['110-25A','110-25B'].includes(k)?'與草稿逐字相同，簽核狀態不明，待找原始核准紀錄':'12/10 最終版未補回，現為較早版本';
 else if(+y===110&&B110Q.has(+n))note='12/08 第一階段是否改寫此題不明';
 else if(BUNK.has(k))note='與草稿逐字相同，落在 115 審定範圍，簽核狀態不明，待找原始核准紀錄';
 else if(ev.startsWith('B')&&(+y===114||+y===115))note='該年度曾全年審查核准，但 12/01–12/03 部分寫入遺失，無法確認是否為最後核准版';
 else if(ev.startsWith('A')&&!shown)note='已核准，尚未開放學生顯示';
 rows.push({k,y:+y,n:+n,L,type:sec[y+'-'+n],shown,src,ev,note});}
fs.writeFileSync(path.join(OUT,'retained-check.json'),JSON.stringify({retained_A:[...RA],failed:RAfail},null,1));
rows.sort((a,b)=>a.y-b.y||a.n-b.n||a.L.localeCompare(b.L));
const q=s=>/[",\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s;
fs.writeFileSync(path.join(OUT,'gap-rows.csv'),'﻿key,year,question,option,section,student_visible,text_source,evidence_level,note\n'+rows.map(r=>[r.k,r.y,r.n,r.L,r.type,r.shown?'yes':'no',r.src,r.ev,r.note].map(String).map(q).join(',')).join('\n')+'\n');
const T={};for(const r of rows){const t=(T[r.y]=T[r.y]||{});const c=r.ev[0]+(r.shown?'+顯示':'+未顯示');t[c]=(t[c]||0)+1;t.all=(t.all||0)+1}
const tot={};for(const y in T)for(const c in T[y])tot[c]=(tot[c]||0)+T[y][c];
const ST={};for(const r of rows){const key=r.y+' '+r.type;const t=(ST[key]=ST[key]||{});t[r.ev[0]]=(t[r.ev[0]]||0)+1}
fs.writeFileSync(path.join(OUT,'gap-summary.json'),JSON.stringify({byYear:T,total:tot,byYearSection:ST,visible:rows.filter(r=>r.shown).length,all:rows.length},null,1));
console.table(T);console.log(tot,rows.filter(r=>r.shown).length);
