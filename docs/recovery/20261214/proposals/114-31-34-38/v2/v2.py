# 由 v1 產生 v2：32A、33C、34A、38D 逐字採用教師修訂全文（34A 分類改為段落主題不合）；Q38 正解理由改用 v1 原文證據版；38A、易錯 B 沿用
import json,sys
V1=sys.argv[1]
P=json.load(open(V1+'/b114-4-proposal.json',encoding='utf-8'));T=json.load(open('teacher-texts.json',encoding='utf-8'))
diff=[]
for e in P['entries']:
    k=f"{e['n']}{e['L']}"
    if k in T:
        diff.append(dict(field=k,kind_v1=e['kind'],kind_v2=T[k]['kind'],v1=e['say'],v2=T[k]['say'],source='教師 2026-12-16 修訂全文，逐字採用'))
        e['say']=T[k]['say'];e['kind']=T[k]['kind'];e['status']='教師修訂定稿（2026-12-16），待寫入'
    elif k=='38A':
        e['status']='12/13 學生頁逐字救回，教師核准沿用（2026-12-16），待寫入';e['current_note']='目前無；U-8 已於 2026-12-16 由教師結案'
    else:
        e['status']='教師核准 v1 原文（2026-12-16），待寫入'
Q=P['q38_decisions'];assert Q['why_proposed']==T['38why']['say']
diff.append(dict(field='38why',v1_current=Q['why_current'],v2=T['38why']['say'],source='教師核准 v1 提案的原文證據版（2026-12-16），取代 11/30 版本'))
P['q38_decisions']=dict(why_current=Q['why_current'],why_v2=T['38why']['say'],why_decision='改用原文證據版，取代含「紅黃綠三色燈至今各地都在用」的 11/30 版本',
    trapB_current=Q['trapB_current'],trapB_decision='維持目前原文，不修改')
P.update(version='v2',approved=False,based_on='v1 commit 3e58bc3e0bc7d85bb6f9f812df62c4062a90eef0',u8='closed',
  status='v2 教師確認稿：Q31–34 五則核准 v1 原文、32A／33C／34A 採教師修訂全文；38A 沿用 12/13 逐字、38D 採教師修訂全文；Q38 正解理由改用原文證據版；易錯 B 不變。文字已核准，尚未寫入')
json.dump(P,open('b114-4-proposal-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump(diff,open('v1-v2-diff.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(P['entries']),len(diff))
