# 114 Q21–25 v2 教師確認稿：27 則維持 v1；21A、21F、22H、23F、23I 逐字採用教師修訂；23A/C/E/G/H/J 只做術語修正；21B、22G 不動
import json, hashlib
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/docs/recovery/20261214/proposals/114-21-25/'
V1P=W+'b114-2-proposal.json'; V1=json.load(open(V1P,encoding='utf-8')); TT=json.load(open('teacher-texts.json',encoding='utf-8'))
NEWT='獨立主格結構，each 是明示的主詞，空格後直接接 a name，在目前選項中需要能直接帶受詞的現在分詞'
TERM={'23A':('這裡是逗號後的分詞構句，each 是意義上的主詞，空格要放分詞，再接受詞 a name','這裡是'+NEWT),
      '23C':('each ___ a name 是逗號後的分詞構句，空格要放能接受詞 a name 的分詞','each ___ a name 是'+NEWT),
      '23E':('each ___ a name 是逗號後的分詞構句，空格要放能接受詞 a name 的分詞','each ___ a name 是'+NEWT),
      '23G':('逗號後的 each ___ a name 是分詞構句，空格要放能接受詞 a name 的分詞','each ___ a name 是'+NEWT),
      '23H':('each ___ a name 是逗號後的分詞構句，空格要放能接受詞 a name 的分詞','each ___ a name 是'+NEWT),
      '23J':('each ___ a name 是逗號後的分詞構句，空格要放能接受詞 a name 的分詞','each ___ a name 是'+NEWT)}
E=[dict(e) for e in V1['entries']]; diff=[]
for e in E:
    k=f"{e['n']}{e['L']}"; old=dict(e)
    if k in TT: e['say']=TT[k]['say']; e['kind']=TT[k]['kind']; e['status']='依教師審查修訂（待最後確認）'
    elif k in TERM:
        a,b=TERM[k]; assert e['say'].count(a)==1,k; e['say']=e['say'].replace(a,b); e['status']='依教師指示只修正術語（待最後確認）'
    elif e['status'].startswith('新撰'): e['status']='新撰，教師核准 v1 原文'
    if e['say']!=old['say'] or e['kind']!=old['kind']:
        diff.append(dict(key=k,type='實質修訂' if k in TT else '術語修正',kind_v1=old['kind'],kind_v2=e['kind'],v1=old['say'],v2=e['say']))
P=dict(V1); P.update(version='v2',status='v2 教師確認稿：27 則核准 v1 原文、5 則依教師審查修訂、6 則術語修正；21B、22G 維持 12/03 定稿',approved=False,
       based_on=dict(v1_commit='e099d6c9bcd6b698bcda765324e84df0466095fb',v1_sha256=hashlib.sha256(open(V1P,'rb').read()).hexdigest()),entries=E)
json.dump(P,open('b114-2-proposal-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump(diff,open('v1-v2-diff.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
from collections import Counter
print(len(E),len(diff),Counter(e['kind'] for e in E if not e['status'].startswith('12/03')))
