# 114 年第 31–34、38 題 v1 提案完整性檢查（只讀）
import json,hashlib,re,sys,subprocess,collections
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
F=sys.argv[1] if len(sys.argv)>1 else 'b114-4-proposal.json'
P=json.load(open(F,encoding='utf-8'))
X=json.load(open(W+'exam-en/explain/114.json',encoding='utf-8'));D=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q']
R={i['id']:i for i in json.load(open(W+'docs/recovery/20261214/recovered/114-12題-1213學生頁逐字-recovered.json',encoding='utf-8'))['items']}
CE=json.load(open('/tmp/claude-0/s/760847939579/scratchpad/rec/gap/ce/114.json',encoding='utf-8'))
d=open(W+'exam-en/data.js',encoding='utf-8').read()
i=d.find('A capsule hotel');S1=d[i:d.find('"questions"',i)]
j=d.find('While waiting to cross the street');S2=d[j:d.find('"questions"',j)]
res=[];ok=lambda n,c,info='':res.append(dict(check=n,ok=bool(c),info=info))
ok('notice',P['notice']=='教師審查提案，尚未核准，禁止直接套用題庫');ok('approved=false',P['approved'] is False)
for L,s in P['bank'].items(): ok(f'選項庫 {L} 與題庫相同',f'"{s}"' in S1[S1.find('"bank"'):])
for n,a in [('31','D'),('32','C'),('33','A'),('34','B')]: ok(f'{n} 正解 {a}',f'"n":{n},"ans":"{a}"' in d[i:i+6000] and D[n]['ans']==a)
ok('38 正解 C',D['38']['ans']=='C' and '"n":38' in d[j:j+8000])
TR={'31':'A','32':'B','33':'D','34':'C','38':'B'}
for n,t in TR.items(): ok(f'{n} 既有易錯為 {t}',[x['opt'] for x in D[n]['traps']]==[t] and P['existing_traps'][n]==D[n]['traps'])
E={f"{e['n']}{e['L']}":e for e in P['entries']}
need={'31B','31C','32A','32D','33B','33C','34A','34D','38A','38D'}
ok('涵蓋 10 則',set(E)==need,str(set(E)^need))
OWN={'A':33,'B':34,'C':32,'D':31}
for k,e in sorted(E.items()):
    s=e['say'];n=str(e['n'])
    ok(f'{k} 非正解非易錯',e['L']!=P['answers'][n] and e['L']!=TR[n])
    ok(f'{k} 線索皆在原文',e['clues'] and all(c in (S1 if e['n']<35 else S2) for c in e['clues']),str([c for c in e['clues'] if c not in (S1 if e['n']<35 else S2)]))
    ok(f'{k} 無直撇號',"'" not in s)
    ok(f'{k} 無絕對化用語',not re.search(r'所有.{0,8}都不能|一定不能|絕對|矛盾',s))
    if e['n']<35:
        ok(f'{k} 結尾標示正解題號',s.endswith(f'（{e["L"]} 是第 {OWN[e["L"]]} 題的正解。）'))
        ok(f'{k} 目前值核對',e['current']==X[n]['opts'].get(e['L'],''))
        if e['current']: ok(f'{k} 目前值為 11/15 舊簡解',e['current']==CE[n]['opts'].get(e['L']))
        ok(f'{k} 目標為 explain opts',e['target']==f'explain/114.json /{n}/opts/{e["L"]}')
ok('38A 與 12/13 逐字相同',E['38A']['say']==R['114-38A']['text1213'] and E['38A']['kind']==R['114-38A']['kind1213'])
ok('38A 目前不在 traps',all(t['opt']!='A' for t in D['38']['traps']))
ok('38D 目前無文字','D' not in X['38']['opts'])
ok('38 現行 why 記錄正確',P['q38_decisions']['why_current']==D['38']['why'])
ok('38 現行易錯 B 記錄正確',P['q38_decisions']['trapB_current']==D['38']['traps'][0]['say'])
ok('38 why 提案不引用文章外常識','至今' not in P['q38_decisions']['why_proposed'] and 'A major breakthrough' in S2)
ok('33C 不稱矛盾','矛盾' not in E['33C']['say'])
st=subprocess.run(['git','-C',W,'status','--porcelain'],capture_output=True,text=True).stdout
ok('工作區無修改',st.strip()=='',st)
kc=collections.Counter(e['kind'] for e in E.values() if e['status'].startswith('新撰'))
out=dict(total=len(res),passed=sum(r['ok'] for r in res),kinds=dict(kc),proposal_sha256=hashlib.sha256(open(F,'rb').read()).hexdigest(),checks=res)
json.dump(out,open('integrity-check.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(out['passed'],'/',out['total'],dict(kc));[print('FAIL',r) for r in res if not r['ok']]
