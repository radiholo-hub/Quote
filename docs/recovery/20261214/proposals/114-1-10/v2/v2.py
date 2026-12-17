# 由 v1 產生第七批 A v2：7 則保留題庫原文、16 則核准 v1 新稿、7 則逐字採用教師修訂全文（分類維持 v1）
import json,sys
V1=sys.argv[1]
P=json.load(open(V1+'/b114-7a-proposal.json',encoding='utf-8'));T={k:v for k,v in json.load(open('teacher-texts.json',encoding='utf-8')).items() if not k.startswith('_')}
DATE='2026-12-17'
KEEP=['1B','6C','7A','7C','8D','9A','9C']
V1NEW=['1A','1D','2B','2D','3B','3D','4A','4D','5B','6A','6B','7B','8B','8C','10B','10D']
REV=['2C','3C','4B','5A','5D','9D','10C']
assert set(KEEP)|set(V1NEW)|set(REV)=={e['key'] for e in P['entries']} and len(KEEP)+len(V1NEW)+len(REV)==30
diff=[]
for e in P['entries']:
    k=e['key'];e['recommendation_v1']=e.pop('recommendation');e['proposed_v1']=e['proposed']
    if k in KEEP:
        assert e['recommendation_v1']=='保留' and e['proposed']==e['current']
        e.update(decision='保留',final=e['current'],status=f'教師核准保留題庫原文（{DATE}），不重新寫入',teacher_decision=f'{DATE} 核准保留題庫原文（逐字，不調整標點）')
    elif k in V1NEW:
        assert e['recommendation_v1']=='修訂'
        e.update(decision='採用 v1 新稿',final=e['proposed'],status=f'教師核准 v1 新稿（{DATE}），待寫入',teacher_decision=f'{DATE} 核准 v1 新撰全文；分類與原文線索不變')
    else:
        assert T[k]['kind']==e['kind'],k
        diff.append(dict(field=k,option=e['option'],kind=e['kind'],recommendation_v1=e['recommendation_v1'],current=e['current'],v1=e['proposed'],v2=T[k]['say'],source=f'教師 {DATE} 修訂全文，逐字採用'))
        e.update(decision='教師修訂',final=T[k]['say'],status=f'教師修訂定稿（{DATE}），待寫入',teacher_decision=f'{DATE} 教師修訂全文（逐字採用）；分類維持 v1「{e["kind"]}」')
    e.pop('proposed');e.pop('status_v1',None)
P.update(version='v2',approved=False,based_on='v1 commit ff43141b9d9293cf0ebae095554cf8e75d1a6b7f',
  status='v2 教師確認稿：保留題庫原文 7 則、核准 v1 新稿 16 則、教師修訂 7 則；文字已核准，尚未寫入',
  write_scope=dict(replace=[e['key'] for e in P['entries'] if e['decision']!='保留'],keep=KEEP))
json.dump(P,open('b114-7a-proposal-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump(diff,open('v1-v2-diff.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(P['entries']),len(P['write_scope']['replace']),len(KEEP),len(diff))
