// 114 Q21–25 v2 完整性檢查
const vm=require('vm'),fs=require('fs');const W={};W.window=W;vm.createContext(W);
const E='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/';const V1P=E+'docs/recovery/20261214/proposals/114-21-25/b114-2-proposal.json';
for(const f of ['data.js','explain.js','detail.js'])vm.runInContext(fs.readFileSync(E+'exam-en/'+f,'utf8'),W);
const V1=JSON.parse(fs.readFileSync(V1P)),V2=JSON.parse(fs.readFileSync('b114-2-proposal-v2.json')),TT=JSON.parse(fs.readFileSync('teacher-texts.json'));
const rec=JSON.parse(fs.readFileSync(E+'docs/recovery/20261214/recovered/114-12題-1213學生頁逐字-recovered.json')).items;
const g=W.DATA.find(d=>d.year==='114').sections.find(s=>s.type==='bank').groups[0];const L='ABCDEFGHIJ';
const T=g.passage.join(' ').replace(/【\d+】/g,'___');
const R={checks:[],fail:[]};const ok=(c,m)=>{R.checks.push([m,!!c]);if(!c)R.fail.push(m)};
ok(V2.approved===false&&V2.version==='v2'&&V2.notice==='教師審查提案，尚未核准，禁止直接套用題庫','approved false、v2、警示文字');
ok(require('crypto').createHash('sha256').update(fs.readFileSync(V1P)).digest('hex')===V2.based_on.v1_sha256,'v1 檔案未被覆蓋');
ok(JSON.stringify(Object.values(V2.bank))===JSON.stringify(g.bank),'選項庫 10 字與題庫相同');
const ansOf={};for(const q of g.questions){ansOf[q.ans]=q.n;if(q.n<=25)ok(V2.answers[q.n]===q.ans,`Q${q.n} 正解 ${q.ans}`)}
for(let n=21;n<=25;n++)ok(JSON.stringify(W.DETAIL['114'].q[n].traps.map(t=>t.opt))===JSON.stringify([{21:'C',22:'B',23:'D',24:'D',25:'F'}[n]]),`Q${n} 既有易錯不變`);
const k1=V1.entries.map(e=>e.n+e.L),k2=V2.entries.map(e=>e.n+e.L);ok(JSON.stringify(k1)===JSON.stringify(k2)&&new Set(k2).size===40,'40 則、無重複、與 v1 相同');
const SUB=['21A','21F','22H','23F','23I'],TERM=['23A','23C','23E','23G','23H','23J'];
const NEWT='獨立主格結構，each 是明示的主詞，空格後直接接 a name，在目前選項中需要能直接帶受詞的現在分詞';
const kc={};
V2.entries.forEach((b,i)=>{const a=V1.entries[i],k=b.n+b.L,w=g.bank[L.indexOf(b.L)],ans=g.bank[L.indexOf(V2.answers[b.n])];
 ok(b.clues.every(c=>T.includes(c)),`${k} 原文線索逐字在原文`);
 if(b.status.startsWith('12/03')){ok(b.say===a.say&&b.say===W.EXPLAIN['114'][b.n].opts[b.L]&&rec.find(x=>x.id==='114-'+k).text1213===b.say,`${k} 維持 12/03 定稿（題庫、12/13 逐字相同）`);return}
 kc[b.kind]=(kc[b.kind]||0)+1;
 if(SUB.includes(k)){ok(b.say===TT[k].say&&b.kind===TT[k].kind,`${k} 逐字採用教師修訂文字與分類（${b.kind}）`)}
 else if(TERM.includes(k)){ok(b.say!==a.say&&b.say.includes(NEWT)&&!b.say.includes('分詞構句')&&b.kind===a.kind,`${k} 只修正術語，分類不變`);
   const OLD={'23A':'這裡是逗號後的分詞構句，each 是意義上的主詞，空格要放分詞，再接受詞 a name','23G':'逗號後的 each ___ a name 是分詞構句，空格要放能接受詞 a name 的分詞'}[k]||'each ___ a name 是逗號後的分詞構句，空格要放能接受詞 a name 的分詞';
   const NEW=(k==='23A'?'這裡是':'each ___ a name 是')+NEWT;ok(a.say.split(OLD).length===2&&b.say===a.say.replace(OLD,NEW),`${k} 只替換術語句段，其餘文字與 v1 逐字相同`)}
 else ok(b.say===a.say&&b.kind===a.kind,`${k} 維持 v1 原文與分類`);
 ok(b.say.startsWith(w+' '),`${k} 說明以選項字 ${w} 開頭`);ok(b.say.includes(ans),`${k} 說明提到正解 ${ans}`);
 ok(b.say.endsWith(`（${b.L} 是第 ${ansOf[b.L]} 題的正解。）`),`${k} 結尾正解對應：${b.L} 是第 ${ansOf[b.L]} 題`);
 ok(!/'/.test(b.say),`${k} 撇號一律用 ’`);});
ok(JSON.stringify(kc)===JSON.stringify({'文法不合':8,'詞性不合':23,'搭配不當':3,'語意不合':4})||(kc['詞性不合']===23&&kc['文法不合']===8&&kc['語意不合']===4&&kc['搭配不當']===3),`分類統計 詞性 23、文法 8、語意 4、搭配 3（${JSON.stringify(kc)}）`);
const ch=V2.entries.filter((b,i)=>b.kind!==V1.entries[i].kind).map(b=>b.n+b.L+':'+V1.entries.find(a=>a.n===b.n&&a.L===b.L).kind+'→'+b.kind);
ok(JSON.stringify(ch)===JSON.stringify(['21A:詞性不合→文法不合','21F:語意不合→搭配不當','22H:語意不合→搭配不當']),`分類變更只有 21A、21F、22H（${ch}）`);
for(const s of ['for its intricate architecture','to the ringing of bells','The 10 bells vary in size, each','its renowned, excellent sound','the rest were melted down for weapons','poor acoustic quality'])ok(T.includes(s),`引用片語逐字在原文：${s}`);
fs.writeFileSync('integrity-check-v2.json',JSON.stringify(R,null,1));console.log('checks',R.checks.length,'fail',R.fail);
