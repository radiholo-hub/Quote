# 第七批 A v1 提案完整性檢查（只讀）
import json,re,subprocess,hashlib,collections,csv
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
F='b114-7a-proposal.json';P=json.load(open(F,encoding='utf-8'))
DATA=json.loads(subprocess.run(['node','-e',"const vm=require('vm'),fs=require('fs');const c={window:{}};vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);process.stdout.write(JSON.stringify(c.window.DATA))",W+'exam-en/data.js'],capture_output=True,text=True).stdout)
Q={q['n']:q for e in DATA if str(e['year'])=='114' for s in e['sections'] for g in s['groups'] for q in g['questions'] if q['n']<=10}
X=json.load(open(W+'exam-en/explain/114.json',encoding='utf-8'))
G=[x for x in csv.DictReader(open('/tmp/claude-0/s/760847939579/scratchpad/rec/b6w/gapout/gap-rows.csv',encoding='utf-8-sig')) if x['year']=='114' and int(x['question'])<=10]
res=[];ok=lambda n,c,i='':res.append(dict(check=n,ok=bool(c),info=i))
ok('notice',P['notice']=='教師審查提案，尚未核准，禁止直接套用題庫');ok('approved=false',P['approved'] is False);ok('version v1',P['version']=='v1')
ok('基準 commit 7ecfdf3',P['base_commit']=='7ecfdf3f541ee4614dd41c758da94ed5c1562349')
E={e['key']:e for e in P['entries']}
need={f'{n}{L}' for n in range(1,11) for L in 'ABCD' if L!=Q[n]['ans']}
ok('涵蓋 30 則錯選項',set(E)==need and len(E)==30,str(set(E)^need))
ok('30 則目前皆為 B 級',all(x['evidence_level'][0]=='B' for x in G) and {x['key'][4:] for x in G}==need)
ANS={1:'C',2:'A',3:'A',4:'C',5:'C',6:'D',7:'D',8:'A',9:'B',10:'A'}
for n in range(1,11): ok(f'{n} 正解 {ANS[n]}',Q[n]['ans']==ANS[n])
KINDS={'語意不合','搭配不當','文法不合','詞性不合','與上下文相反'}
ABS=re.compile(r'所有.{0,8}都不能|一定不能|絕對|永遠不|從不|不會用.{0,6}形容|不形容|不說.{0,10}本身')
EX={'a glaring mistake','excessive drinking','He was furious.','a furious storm','a stubborn stain','casual clothes','an exclusive interview','an exclusive club','hatch a plan','seasonal trends','drain away','credit A with B','grace…with one’s presence','be possessed','first draft','fresh seasonal produce'}
for k,e in sorted(E.items(),key=lambda x:(x[1]['n'],x[1]['L'])):
    q=Q[e['n']];s=e['proposed']
    ok(f'{k} 題幹、選項與題庫相同',e['stem']==q['stem'] and e['options']==q['opts'] and e['option']==q['opts']['ABCD'.index(e['L'])])
    ok(f'{k} 非正解',e['L']!=q['ans'] and e['answer']==q['ans'])
    ok(f'{k} 目前值等於題庫',e['current']==X[str(e['n'])]['opts'][e['L']])
    ok(f'{k} 建議為保留或修訂',e['recommendation'] in ('保留','修訂'))
    ok(f'{k} 分類在允許範圍',e['kind'] in KINDS)
    ok(f'{k} 有排除理由摘要',len(e['reason'])>=10)
    if e['recommendation']=='保留':ok(f'{k} 保留＝原文逐字',s==e['current'])
    else:
        ok(f'{k} 修訂與原文不同',s!=e['current'])
        ok(f'{k} 修訂提到選項字（或其原形）',re.search(re.escape(e['option'][:4]),s,re.I) is not None)
        ok(f'{k} 修訂無直撇號',"'" not in s)
        ok(f'{k} 修訂說明為什麼不能選','不能選' in s)
        eng=re.findall(r'[A-Za-z][A-Za-z’…\-\. ]{9,}[A-Za-z\.]',s)
        # 允許：題幹、選項，以及把該選項填入空格後的題幹片語（例如 the first brush of her essay）
        src=q['stem']+' '+' '.join(q['opts'])+' '+q['stem'].replace('______',e['option'])
        bad=[m for m in eng if m.lower() not in src.lower() and m not in EX and not any(m in x for x in EX)]
        ok(f'{k} 英文引用來自題幹或列為用法示例',not bad,str(bad))
    ok(f'{k} 無絕對化用語',not ABS.search(s),ABS.search(s).group(0) if ABS.search(s) else '')
for n in range(1,11):
    ps=[E[f'{n}{L}']['proposed'] for L in 'ABCD' if L!=Q[n]['ans']]
    ok(f'{n} 三則錯選說明各不相同',len(set(ps))==3)
    sim=max(len(set(a)&set(b))/len(set(a)|set(b)) for i,a in enumerate(ps) for b in ps[i+1:])
    ok(f'{n} 三則說明非籠統重複（字元集合相似度 < 0.85）',sim<0.85,f'{sim:.2f}')
ok('exam-en 未修改',subprocess.run(['git','-C',W,'diff','--quiet','HEAD','--','exam-en'],capture_output=True).returncode==0)
st=subprocess.run(['git','-C',W,'status','--porcelain','--','.',':!docs/recovery/20261214/proposals/114-1-10/v1'],capture_output=True,text=True).stdout
ok('提案資料夾以外無修改',st.strip()=='',st)
kc=collections.Counter(e['kind'] for e in E.values());rc=collections.Counter(e['recommendation'] for e in E.values())
out=dict(total=len(res),passed=sum(r['ok'] for r in res),recommendations=dict(rc),kinds=dict(kc),
  kinds_by_recommendation={r:dict(collections.Counter(e['kind'] for e in E.values() if e['recommendation']==r)) for r in rc},
  proposal_sha256=hashlib.sha256(open(F,'rb').read()).hexdigest(),checks=res)
json.dump(out,open('integrity-check.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(out['passed'],'/',out['total'],dict(rc),dict(kc));[print('FAIL',r) for r in res if not r['ok']]
