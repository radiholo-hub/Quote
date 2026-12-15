# 由 v1 產生 v2：只把 26J 換成教師修訂全文（逐字），26I 註記 U-4 結案；其餘 39 則逐字沿用
import json,sys
V1=sys.argv[1]
P=json.load(open(V1+'/b114-3-proposal.json',encoding='utf-8'))
T=json.load(open('teacher-texts.json',encoding='utf-8'))['26J']['say']
U4='U-4 已於 2026-12-15 由教師結案：noted 在 a noted part of life in Paris 中文法上可以成立，但上下文強調鐘聲成為巴黎人熟悉的日常生活一部分，所以 familiar 更貼切；既有說明已充分交代，不需再改。'
diff=[]
for e in P['entries']:
    if (e['n'],e['L'])==(26,'J'):
        diff.append(dict(field='26J',kind_v1=e['kind'],kind_v2=e['kind'],v1=e['say'],v2=T,source='教師 2026-12-15 修訂全文，逐字採用',
                         reason='避免「鐘聲一直在響」被誤解為從未中斷'))
        e['say']=T;e['status']='教師修訂定稿（2026-12-15），待寫入'
    elif (e['n'],e['L'])==(26,'I'):
        e['doubt']=U4
    elif e['status']=='新撰，待教師審查':
        e['status']='教師核准 v1 原文（2026-12-15），待寫入'
P.update(version='v2',status='v2 教師確認稿：35 則新撰核准 v1 原文、26J 採教師修訂全文、4 則 12/03 定稿保留；文字已核准，尚未寫入、尚未顯示',
         approved=False,based_on='v1 commit 70190a94646b23688de846d815c484eaf51c2e86',u4='closed')
json.dump(P,open('b114-3-proposal-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump(diff,open('v1-v2-diff.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(P['entries']),len(diff))
