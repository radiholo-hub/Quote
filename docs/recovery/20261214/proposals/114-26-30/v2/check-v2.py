# 114 年第 26–30 題 v2 教師確認稿完整性檢查（只讀，不修改題庫）
import json,hashlib,re,sys
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
P=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'b114-3-proposal-v2.json',encoding='utf-8'))
X=json.load(open(W+'exam-en/explain/114.json',encoding='utf-8'))
R={i['id']:i['text1213'] for i in json.load(open(W+'docs/recovery/20261214/recovered/114-12題-1213學生頁逐字-recovered.json',encoding='utf-8'))['items']}
d=open(W+'exam-en/data.js',encoding='utf-8').read()
i=d.find('The Notre-Dame de Paris');PASS=d[i:d.find('"bank"',i)]
BANK=dict(zip('ABCDEFGHIJ',["reference","bearing","familiar","retained","faithful","survived","celebration","restoration","noted","silent"]))
ANS={26:'C',27:'E',28:'G',29:'J',30:'H'};TRAP={26:'E',27:'C',28:'H',29:'C',30:'G'}
OWN={'A':22,'B':23,'C':26,'D':25,'E':27,'F':24,'G':28,'H':30,'I':21,'J':29}
KEEP={(26,'F'),(26,'I'),(27,'F'),(29,'E')};KINDS={'詞性不合','文法不合','語意不合','搭配不當'}
res=[];ok=lambda name,c,info='':res.append(dict(check=name,ok=bool(c),info=info))
ok('notice',P['notice']=='教師審查提案，尚未核准，禁止直接套用題庫')
ok('approved=false',P['approved'] is False);ok('version v2',P['version']=='v2')
ok('bank 與題庫一致',P['bank']==BANK and all(f'"{w}"' in d[i:i+8000] for w in BANK.values()))
for n,a in ANS.items(): ok(f'{n} 正解 {a}', re.search(r'"n":%d,"ans":"%s"'%(n,a),d[i:i+8000]) is not None)
E={(e['n'],e['L']):e for e in P['entries']}
ok('共 40 則',len(E)==40==len(P['entries']))
need={(n,L) for n in ANS for L in BANK if L!=ANS[n] and L!=TRAP[n]}
ok('涵蓋所有非正解、非陷阱選項',set(E)==need,str(sorted(set(E)^need)))
ok('新撰 36 則',len(need-KEEP)==36 and sum(e['status'].startswith(('教師核准 v1 原文','教師修訂定稿')) for e in E.values())==36)
for n in ANS:
    ok(f'{n} 陷阱 {TRAP[n]} 未列入提案',(n,TRAP[n]) not in E)
    ok(f'{n} 正解 {ANS[n]} 未列入提案',(n,ANS[n]) not in E)
for (n,L),e in sorted(E.items()):
    k=f'{n}{L}';s=e['say']
    if (n,L) in KEEP:
        ok(f'{k} 沿用文字＝題庫現值',s==X[str(n)]['opts'][L])
        ok(f'{k} 沿用文字＝12/13 學生頁逐字',s==R.get('114-'+k),'' if s==R.get('114-'+k) else 'diff')
        ok(f'{k} 狀態為定稿沿用',e['status'].startswith('12/03 定稿'))
        continue
    ok(f'{k} 題庫目前無此欄（將為新增）',L not in X[str(n)]['opts'])
    ok(f'{k} 分類合法',e['kind'] in KINDS,e['kind'])
    ok(f'{k} 結尾標示正解題號',s.endswith(f'（{L} 是第 {OWN[L]} 題的正解。）'))
    ok(f'{k} 以選項字開頭',s.startswith(BANK[L]+' '))
    ok(f'{k} 提到本題正解字',BANK[ANS[n]] in s)
    ok(f'{k} 無直撇號',"'" not in s)
    ok(f'{k} 線索皆在原文',all(c in PASS for c in e['clues']) and len(e['clues'])>0,str([c for c in e['clues'] if c not in PASS]))
    ok(f'{k} 未使用「分詞構句」',('分詞構句' not in s))
    ok(f'{k} 語意不合者不稱文法錯誤',not(e['kind']=='語意不合' and '文法錯誤' in s))
    ok(f'{k} 無絕對化用語',not re.search(r'所有.{0,8}都不能|一定不能|絕對',s))
# 題庫未被修改
import subprocess
st=subprocess.run(['git','-C',W,'status','--porcelain','exam-en'],capture_output=True,text=True).stdout
ok('exam-en 工作區無修改',st.strip()=='',st)
from collections import Counter
kc=Counter(e['kind'] for e in E.values() if (e['n'],e['L']) not in KEEP)
out=dict(total=len(res),passed=sum(r['ok'] for r in res),kinds=dict(kc),
 proposal_sha256=hashlib.sha256(open(sys.argv[1] if len(sys.argv)>1 else 'b114-3-proposal-v2.json','rb').read()).hexdigest(),
 explain114_sha256=hashlib.sha256(open(W+'exam-en/explain/114.json','rb').read()).hexdigest(),checks=res)
json.dump(out,open('integrity-check.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(out['passed'],'/',out['total'],dict(kc));[print('FAIL',r) for r in res if not r['ok']]

# ---- v2 追加檢查 ----
V1=json.load(open(W+'docs/recovery/20261214/proposals/114-26-30/b114-3-proposal.json',encoding='utf-8'))
E1={(e['n'],e['L']):e for e in V1['entries']}
T=json.load(open('teacher-texts.json',encoding='utf-8'))['26J']['say']
res2=[]
def ok2(n,c,info=''): res2.append(dict(check=n,ok=bool(c),info=info))
ok2('v2 version',P['version']=='v2');ok2('v2 approved=false',P['approved'] is False)
for k,e in sorted(E.items()):
    f=f'{k[0]}{k[1]}'
    if k==(26,'J'):
        ok2('26J 與教師修訂全文逐字相同',e['say']==T)
        ok2('26J 與 v1 不同',e['say']!=E1[k]['say'])
    else:
        ok2(f'{f} 與 v1 逐字相同',e['say']==E1[k]['say'])
    ok2(f'{f} 分類與 v1 相同',e['kind']==E1[k]['kind'])
    ok2(f'{f} 線索與 v1 相同',e['clues']==E1[k]['clues'])
ok2('26I 註記 U-4 結案',E[(26,'I')]['doubt'].startswith('U-4 已於 2026-12-15 由教師結案'))
ok2('分類統計 17/15/3/1',kc==Counter({'語意不合':17,'詞性不合':15,'搭配不當':3,'文法不合':1}),str(kc))
ok2('第 29 題分類核准值',[E[(29,L)]['kind'] for L in 'ABDFGHI']==['詞性不合','文法不合','搭配不當','搭配不當','詞性不合','詞性不合','搭配不當'])
out['checks']+=res2;out['total']+=len(res2);out['passed']+=sum(r['ok'] for r in res2)
out['v1_sha256']=hashlib.sha256(open(W+'docs/recovery/20261214/proposals/114-26-30/b114-3-proposal.json','rb').read()).hexdigest()
json.dump(out,open('integrity-check-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('v2',out['passed'],'/',out['total']);[print('FAIL',r) for r in res2 if not r['ok']]
