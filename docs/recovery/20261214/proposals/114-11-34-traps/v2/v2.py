# 由 v1 產生第七批 B v2：保留 17、v1 修訂文字 6（其中 18A、23D 改分類）、教師修訂全文 1（13D，改分類）
import json,sys
V1=sys.argv[1]
P=json.load(open(V1+'/b114-7b-proposal.json',encoding='utf-8'));T=json.load(open('teacher-texts.json',encoding='utf-8'))
DATE='2026-12-20'
KEEP=['11A','12A','14A','15B','17A','20C','21C','24D','25F','26E','28H','29C','30G','31A','32B','33D','34C']
V1TXT=['16C','19C','22B','27C'];V1TXT_KIND={'18A':'語意不合','23D':'文法不合'};TEACH={'13D':T['13D']}
assert set(KEEP)|set(V1TXT)|set(V1TXT_KIND)|set(TEACH)=={e['key'] for e in P['entries']} and len(KEEP)+len(V1TXT)+len(V1TXT_KIND)+len(TEACH)==24
diff=[]
for e in P['entries']:
    k=e['key'];e['recommendation_v1']=e.pop('recommendation');e['proposed_kind_v1']=e.pop('proposed_kind');e['proposed_say_v1']=e.pop('proposed_say')
    if k in KEEP:
        assert e['recommendation_v1']=='核准保留'
        e.update(decision='核准保留',final_kind=e['current_kind'],final_say=e['current_say'],teacher_decision=f'{DATE} 核准保留題庫原文及分類（不重新寫入、不調整標點）'+('；分類「表面同主題但接不起來」維持，不統一改為段落主題不合或銜接線索不足' if e['n']>=31 else ''))
    elif k in V1TXT:
        assert e['proposed_kind_v1']==e['current_kind']
        e.update(decision='只改文字',final_kind=e['current_kind'],final_say=e['proposed_say_v1'],teacher_decision=f'{DATE} 核准 v1 修訂全文；分類「{e["current_kind"]}」不變')
    elif k in V1TXT_KIND:
        nk=V1TXT_KIND[k];assert T[k]['kind']==nk
        e.update(decision='分類與文字皆改',final_kind=nk,final_say=e['proposed_say_v1'],kind_change_reason=T[k]['reason'],
                 teacher_decision=f'{DATE} 核准 v1 修訂全文（逐字維持）；分類由「{e["current_kind"]}」改為「{nk}」')
    else:
        assert T[k]['kind_v1_current']==e['current_kind']
        e.update(decision='分類與文字皆改',final_kind=T[k]['kind'],final_say=T[k]['say'],kind_change_reason=T['13D_reason_note'],
                 teacher_decision=f'{DATE} 教師修訂全文（逐字採用）；分類由「{e["current_kind"]}」改為「{T[k]["kind"]}」（v1 建議保留）')
    if e['decision']!='核准保留':
        diff.append(dict(field=k,option=e['option_text'],decision=e['decision'],kind_current=e['current_kind'],kind_v1=e['proposed_kind_v1'],kind_v2=e['final_kind'],
            say_current=e['current_say'],say_v1=e['proposed_say_v1'],say_v2=e['final_say'],say_source='教師修訂全文' if k in TEACH else 'v1 修訂全文',kind_change_reason=e.get('kind_change_reason','')))
    e.pop('status',None)
ch=[e for e in P['entries'] if e['decision']!='核准保留']
P.update(version='v2',approved=False,based_on='v1 commit b2b1fa5cef3315b28d631ebdbdee77b5b52ac77b',
  status='v2 教師確認稿：核准保留 17；需寫入 7（13D、18A、23D 文字＋分類；16C、19C、22B、27C 只改文字）；文字已核准，尚未寫入',
  q31_34_kind_decision=T['Q31-34'],
  write_scope=dict(say=[e['key'] for e in ch],kind=[e['key'] for e in ch if e['final_kind']!=e['current_kind']],keep=KEEP,leaves=len(ch)+sum(e['final_kind']!=e['current_kind'] for e in ch)))
json.dump(P,open('b114-7b-proposal-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump(diff,open('v1-v2-diff.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(P['entries']),P['write_scope'])
