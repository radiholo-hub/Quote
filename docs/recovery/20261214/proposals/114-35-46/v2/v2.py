# 由 v1 產生第六批 v2：C 級 19 則核准 v1 原文；45A、45B 逐字採用教師修訂全文；
# B 級 11 則核准保留原文（35C 正式核准）；36B 只改分類；45C 只改說明文字
import json,sys
V1=sys.argv[1]
P=json.load(open(V1+'/b114-6-proposal.json',encoding='utf-8'));T=json.load(open('teacher-texts.json',encoding='utf-8'))
DATE='2026-12-17';diff=[]
for e in P['entries']:
    k=f"{e['n']}{e['L']}"
    if k in ('45A','45B'):
        diff.append(dict(field=k,level='C',target=e['target'],change='說明全文',kind_v1=e['kind'],kind_v2=T[k]['kind'],v1=e['say'],v2=T[k]['say'],current=e['current'],source=f'教師 {DATE} 修訂全文，逐字採用'))
        e['say']=T[k]['say'];e['kind']=T[k]['kind']
        # 原文線索改為教師修訂全文實際引用的英文片語（皆已核對存在於原文）
        CL={'45A':['filled the state treasury with huge revenues','a state monopoly','the alcohol'],
            '45B':['only the government was permitted to produce the alcohol','a state monopoly']}
        diff[-1].update(clues_v1=e['clues'],clues_v2=CL[k]);e['clues']=CL[k]
        e['status']=f'教師修訂定稿（{DATE}），待寫入'
    else:
        e['status']=f'教師核准 v1 原文（{DATE}），待寫入'
    e['decision']=e['status']
for r in P['b_review']:
    k=r['key']
    if k=='36B':
        diff.append(dict(field=k,level='B',target=T[k]['target'],change='只改分類',kind_v1=r['kind'],kind_v2=T[k]['kind'],v1=r['current'],v2=r['current'],reason=T[k]['reason'],source=f'教師 {DATE} 決定'))
        r.update(kind_v2=T[k]['kind'],say_v2=r['current'],decision=f'教師決定（{DATE}）：說明全文不變；分類由「範圍太小」改為「與原文不符」，待寫入',reason=T[k]['reason'])
    elif k=='45C':
        diff.append(dict(field=k,level='B',target=T[k]['target'],change='只改說明文字',kind_v1=r['kind'],kind_v2=T[k]['kind'],v1=r['current'],v2=T[k]['say'],source=f'教師 {DATE} 修訂全文，逐字採用'))
        r.update(kind_v2=r['kind'],say_v2=T[k]['say'],decision=f'教師決定（{DATE}）：分類維持「偷換概念」；說明改用教師修訂全文，待寫入')
    else:
        r.update(kind_v2=r['kind'],say_v2=r['current'],decision=f'教師核准保留原文（{DATE}），不修改'+('；正式審查核准，不再標記為等待教師確認' if k=='35C' else '')+('；2026-12-16 已決定不改，本次再確認' if k=='38B' else ''))
    r['suggestion_v1']=r.pop('suggestion')
P.update(version='v2',approved=False,based_on='v1 commit c283735a91257c85e94da124ebd36f140b5ce323',
  status='v2 教師確認稿：C 級 19 則核准 v1 原文、45A／45B 採教師修訂全文；B 級 11 則核准保留（含 35C）、36B 只改分類、45C 只改說明文字。文字已核准，尚未寫入',
  write_scope=dict(explain_opts_replace=[f"{e['n']}{e['L']}" for e in P['entries']],detail_trap_kind=['36B'],detail_trap_say=['45C'],unchanged_b=[r['key'] for r in P['b_review'] if r['key'] not in ('36B','45C')]))
json.dump(P,open('b114-6-proposal-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump(diff,open('v1-v2-diff.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(P['entries']),len(P['b_review']),len(diff))
