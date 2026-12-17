# 114 年 Q35–46：48 種作答狀態（12 題 × 4 選項）逐一判定是否改變及原因
# 輸入：allview 前後兩份（每輪全選 A/B/C/D＋全部答對；#review-all、#review-wrong），v2 JSON
# 用法：python3 states.py <before.json> <after.json> <v2.json> <out.json>
# 一個狀態 =（題號, 學生作答選項）；同一狀態在不同輪/不同檢視出現多次時，每次差異都必須相同且可歸因
import json,sys,difflib
A=json.load(open(sys.argv[1]));B=json.load(open(sys.argv[2]));P=json.load(open(sys.argv[3],encoding='utf-8'))
ans=A['ans'];assert ans==B['ans']
new={f"{e['n']}{e['L']}":e['say'] for e in P['entries']};old={f"{e['n']}{e['L']}":e['current'] for e in P['entries']}
R={r['key']:r for r in P['b_review']};new['45C']=R['45C']['say_v2'];old['45C']=R['45C']['current']
TRAP={'36':('36B 分類','(B) 範圍太小 '+R['36B']['current'],'(B) 與原文不符 '+R['36B']['current']),
      '45':('45C 說明','(C) 偷換概念 '+R['45C']['current'],'(C) 偷換概念 '+R['45C']['say_v2'])}
def expect(n,L):
    rs=[];rm=[];ad=[]
    if f'{n}{L}' in new:rs.append(f'{n}{L} 錯選說明（你選擇）');rm.append(f'你選擇 ({L}):'+old[f'{n}{L}']);ad.append(f'你選擇 ({L}):'+new[f'{n}{L}'])
    if n in TRAP and L!={'36':'B','45':'C'}[n]:rs.append(TRAP[n][0]+'（易錯清單）');rm.append(TRAP[n][1]);ad.append(TRAP[n][2])
    return rs,sorted(rm),sorted(ad)
st={}
for k in A['cards']:
    mode,view,n=k.split('|');L=ans[n] if mode=='correct' else mode
    a=A['cards'][k];b=B['cards'][k];d=list(difflib.ndiff(a.splitlines(),b.splitlines()))
    rm=sorted(l[2:] for l in d if l[:2]=='- ');ad=sorted(l[2:] for l in d if l[:2]=='+ ')
    s=st.setdefault(f'{n}{L}',dict(n=int(n),opt=L,correct=L==ans[n],seen=[],changed_in=[],unexplained=[]))
    s['seen'].append(k)
    if a!=b:s['changed_in'].append(k)
    rs,erm,ead=expect(n,L)
    if (rm,ad)!=((erm,ead) if a!=b or erm else ([],[])):s['unexplained'].append(k)
for key,s in st.items():
    rs,erm,ead=expect(str(s['n']),s['opt']);s['expected_reasons']=rs;s['expected_change']=bool(rs)
    s['changed']=bool(s['changed_in']);s['consistent']=s['changed']==s['expected_change'] and (not s['changed'] or len(s['changed_in'])==len(s['seen'])) and not s['unexplained']
out=dict(states=len(st),changed=sorted(k for k,s in st.items() if s['changed']),unchanged=sorted(k for k,s in st.items() if not s['changed']),
  inconsistent=sorted(k for k,s in st.items() if not s['consistent']),view_instances=len(A['cards']),changed_view_instances=sum(len(s['changed_in']) for s in st.values()),
  errors=A['errors']+B['errors'],hscroll=A['hscroll']+B['hscroll'],detail=dict(sorted(st.items(),key=lambda x:(x[1]['n'],x[1]['opt']))))
json.dump(out,open(sys.argv[4],'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('states',out['states'],'changed',len(out['changed']),'unchanged',len(out['unchanged']),'inconsistent',out['inconsistent'],'view instances',out['view_instances'],'changed instances',out['changed_view_instances'],'err',len(out['errors']),'hs',len(out['hscroll']))
for k in out['changed']:print(' ',k,'答對' if st[k]['correct'] else '答錯','；'.join(st[k]['expected_reasons']))
