# 114 Q11–20 v2（教師最終核准版）：
#  - 12 則新撰維持 v1；18D、19A、19D 逐字採用教師修訂文字（18D 僅將直式撇號 ' 標準化為 ’）
#  - 11D 第一句改為教師核准的微調句，其餘逐字不變；13B、15A、18B、20B 維持 12/03 定稿
#  - JSON 維持 approved: false（文字已核准，尚未寫入題庫、尚未開放學生顯示）
import json, hashlib
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/docs/recovery/20261214/'
V1P=W+'proposals/114-11-20/b114-1-proposal.json'
V1=json.load(open(V1P,encoding='utf-8')); TT=json.load(open('teacher-texts.json',encoding='utf-8'))
U=open(W+'recovered/111-115-已知未決問題完整對照-20261213.md',encoding='utf-8').read().split('\n')
u5=U[[i for i,l in enumerate(U) if l.startswith('## U-5')][0]:[i for i,l in enumerate(U) if l.startswith('## U-6')][0]]
u5q=[l[2:] for l in u5 if l.startswith('> still')]; assert len(u5q)==2
OLD11='「would have + 過去分詞」通常用來說「本來會……（但實際上沒有）」。'
NEW11='在這一句裡，would have + 過去分詞容易讓人理解為『本來會……（但實際上沒有）』。'   # 教師核准原文，逐字
APPROVED='教師核准定稿（2026-12-15）；尚未寫入正式題庫；尚未開放學生顯示'
E=[dict(e) for e in V1['entries']]; diff=[]
for e in E:
    k=f"{e['n']}{e['L']}"; old=e['say']
    if k in TT:
        new=TT[k].replace("'",'’') if k=='18D' else TT[k]
        assert k!='18D' or new.replace('’',"'")==TT[k]
        e['say']=new; e['source']='教師審查修訂文字'+('（直式撇號標準化為 ’）' if k=='18D' else '')
    elif k=='11D':
        assert old.startswith(OLD11); e['say']=NEW11+old[len(OLD11):]; e['source']='12/03 定稿，第一句依教師核准微調（U-7）'
    elif e['status'].startswith('新撰'): e['source']='v1 原文'
    else: e['source']='12/03 定稿原文'+{'15A':'（U-5 結案：保留完整版）','18B':'（U-6 結案：保留原文）'}.get(k,'')
    e['status']=APPROVED
    if e['say']!=old: diff.append(dict(key=k,kind=e['kind'],v1=old,v2=e['say']))
P=dict(V1); P.update(version='v2',
    status='v2 教師最終核准版：20 則教材文字已核准；尚未寫入正式題庫；尚未開放學生顯示',
    approved=False, approval=dict(text_approved=True,approved_on='2026-12-15',written_to_bank=False,shown_to_students=False,
        note='approved 維持 false，避免流程把尚未寫入的提案視為可直接部署資料'),
    based_on=dict(v1_commit='676f1ceb98c12bcfd6e47e45601d8d613dc1dbec',v1_sha256=hashlib.sha256(open(V1P,'rb').read()).hexdigest()),
    entries=E,
    resolved=[dict(key='11D',item='U-7',decision='採用微調版：第一句改為教師指定句，其餘不動；本次寫入並驗證後結案'),
              dict(key='15A',item='U-5',decision='保留 12/03 完整版，不使用 12/13 精簡稿；U-5 結案',rejected_alternative=u5q[1]),
              dict(key='18B',item='U-6',decision='保留原文；U-6 結案'),
              dict(key='13B',item='—',decision='維持 12/03 定稿'),dict(key='20B',item='—',decision='維持 12/03 定稿')])
P.pop('pending_confirmations',None)
json.dump(P,open('b114-1-proposal-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump(diff,open('v1-v2-diff.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(E),[d['key'] for d in diff])
