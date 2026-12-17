# 第七批 A v2 教師確認稿完整性檢查（只讀）
import json,re,subprocess,hashlib,collections
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/';PD=W+'docs/recovery/20261214/proposals/114-1-10/'
F='b114-7a-proposal-v2.json';P=json.load(open(F,encoding='utf-8'))
V1=json.load(open(PD+'v1/b114-7a-proposal.json',encoding='utf-8'));E1={e['key']:e for e in V1['entries']}
T={k:v for k,v in json.load(open('teacher-texts.json',encoding='utf-8')).items() if not k.startswith('_')};DF=json.load(open('v1-v2-diff.json',encoding='utf-8'))
DATA=json.loads(subprocess.run(['node','-e',"const vm=require('vm'),fs=require('fs');const c={window:{}};vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);process.stdout.write(JSON.stringify(c.window.DATA))",W+'exam-en/data.js'],capture_output=True,text=True).stdout)
Q={q['n']:q for e in DATA if str(e['year'])=='114' for s in e['sections'] for g in s['groups'] for q in g['questions'] if q['n']<=10}
X=json.load(open(W+'exam-en/explain/114.json',encoding='utf-8'))
res=[];ok=lambda n,c,i='':res.append(dict(check=n,ok=bool(c),info=i))
ok('notice',P['notice']==V1['notice']=='教師審查提案，尚未核准，禁止直接套用題庫');ok('approved=false',P['approved'] is False);ok('version v2',P['version']=='v2')
ok('v1 SHA256SUMS 相符',all(hashlib.sha256(open(PD+'v1/'+l.split('  ',1)[1],'rb').read()).hexdigest()==l.split('  ',1)[0] for l in open(PD+'v1/SHA256SUMS.txt',encoding='utf-8').read().splitlines() if l.strip()))
E={e['key']:e for e in P['entries']}
KEEP=['1B','6C','7A','7C','8D','9A','9C'];V1NEW=['1A','1D','2B','2D','3B','3D','4A','4D','5B','6A','6B','7B','8B','8C','10B','10D'];REV=['2C','3C','4B','5A','5D','9D','10C']
ok('30 則、三類互斥且完整',set(E)==set(E1) and len(E)==30 and set(KEEP)|set(V1NEW)|set(REV)==set(E) and len(set(KEEP)&set(V1NEW)|set(KEEP)&set(REV)|set(V1NEW)&set(REV))==0)
ANS={1:'C',2:'A',3:'A',4:'C',5:'C',6:'D',7:'D',8:'A',9:'B',10:'A'}
for n in range(1,11): ok(f'{n} 題幹、選項、正解與題庫相同（正解 {ANS[n]}）',Q[n]['ans']==ANS[n] and all(E[k]['stem']==Q[n]['stem'] and E[k]['options']==Q[n]['opts'] and E[k]['answer']==ANS[n] for k in E if E[k]['n']==n))
ABS=re.compile(r'所有.{0,8}都不能|一定不能|絕對|永遠不|從不|不會用.{0,6}形容|不形容|不說.{0,10}本身')
for k in sorted(E,key=lambda k:(E[k]['n'],E[k]['L'])):
    e=E[k];e1=E1[k];q=Q[e['n']];s=e['final']
    ok(f'{k} 目前值等於題庫',e['current']==X[str(e['n'])]['opts'][e['L']]==e1['current'])
    ok(f'{k} 分類與 v1 相同',e['kind']==e1['kind'])
    ok(f'{k} 有教師決定紀錄',e['teacher_decision'].startswith('2026-12-17'))
    ok(f'{k} 目標為 explain opts',e['target']==f"explain/114.json /{e['n']}/opts/{e['L']}")
    if k in KEEP: ok(f'{k} 保留＝題庫原文逐字',s==e['current'] and e['decision']=='保留')
    elif k in V1NEW: ok(f'{k} 與 v1 新稿逐字相同',s==e1['proposed'] and s!=e['current'] and e['decision']=='採用 v1 新稿')
    else:
        ok(f'{k} 與教師修訂全文逐字相同',s==T[k]['say'] and e['decision']=='教師修訂');ok(f'{k} 教師指定分類＝v1 分類',T[k]['kind']==e1['kind'])
        ok(f'{k} 與 v1 稿不同',s!=e1['proposed'])
    if k not in KEEP:
        ok(f'{k} 無直撇號',"'" not in s);ok(f'{k} 提到選項字',re.search(re.escape(e['option'][:4]),s,re.I) is not None)
    ok(f'{k} 無絕對化用語',not ABS.search(s),ABS.search(s).group(0) if ABS.search(s) else '')
# 教師修訂中引用的題幹片語逐一核對
QT={'2C':['offers a variety of fresh seasonal ______ to people in the community'],'3C':['I can no longer recall clearly what happened back then'],'4B':['by nature','Racist remarks','hurtful'],
    '5A':['revised it several times before turning it in','the first ______ of her essay'],'5D':['revised it several times before turning it in'],
    '9D':['the President credited the school’s graduation ceremony with his presence and a heartwarming speech'],'10C':['was sued for','calling them “hopeless losers.”','abusing his colleagues']}
for k,ps in QT.items():
    q=Q[E[k]['n']];full=q['stem'].replace('______',E[k]['option'])
    ok(f'{k} 引用片語存在於題幹（含填入選項）',all(p in q['stem'] or p in full for p in ps),str([p for p in ps if p not in q['stem'] and p not in full]))
ok('9D 填入 credited 後的句子與教師引用一致','the President credited the school’s graduation ceremony with his presence and a heartwarming speech' in Q[9]['stem'].replace('______','credited'))
kc=collections.Counter(e['kind'] for e in E.values())
ok('分類總數維持 語意不合 25、搭配不當 4、文法不合 1',dict(kc)=={'語意不合':25,'搭配不當':4,'文法不合':1},str(dict(kc)))
ok('v1→v2 對照 7 則',[d['field'] for d in DF]==REV)
ok('寫入範圍：替換 23、保留 7',len(P['write_scope']['replace'])==23 and P['write_scope']['keep']==KEEP)
ok('三則錯選說明各不相同（每題）',all(len({E[f'{n}{L}']['final'] for L in 'ABCD' if L!=ANS[n]})==3 for n in range(1,11)))
ok('exam-en 未修改',subprocess.run(['git','-C',W,'diff','--quiet','HEAD','--','exam-en'],capture_output=True).returncode==0)
st=subprocess.run(['git','-C',W,'status','--porcelain','--','.',':!docs/recovery/20261214/proposals/114-1-10/v2'],capture_output=True,text=True).stdout
ok('v2 資料夾以外無修改',st.strip()=='',st)
dc=collections.Counter(e['decision'] for e in E.values())
out=dict(total=len(res),passed=sum(r['ok'] for r in res),decisions=dict(dc),kinds=dict(kc),proposal_sha256=hashlib.sha256(open(F,'rb').read()).hexdigest(),
  v1_sha256=hashlib.sha256(open(PD+'v1/b114-7a-proposal.json','rb').read()).hexdigest(),checks=res)
json.dump(out,open('integrity-check-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(out['passed'],'/',out['total'],dict(dc),dict(kc));[print('FAIL',r) for r in res if not r['ok']]
