# 114 年 Q11–34：156 種作答狀態（Q11–20、31–34 各 4 選項；Q21–30 各 10 選項）逐一判定是否改變、差異是否只來自核准的 10 個葉節點
# 用法：python3 states7b.py <before.json> <after.json> <v2.json> <out.json>
# 一個狀態 =（題號, 學生作答選項）；每次出現（不同輪、#review-all／#review-wrong、預設／展開）都分別核對
#  作答選項＝該易錯選項：預期只有「你選擇 (X):說明」一行由舊說明換成新說明（分類不在此行顯示）
#  作答選項≠該易錯選項：預期只有易錯清單「(X) 分類 說明」一行改變；展開後必定可見，預設畫面只在改前該行已顯示時才改變
#  其餘 17 題：不得有任何差異
import json,sys,difflib
A=json.load(open(sys.argv[1]));B=json.load(open(sys.argv[2]));P=json.load(open(sys.argv[3],encoding='utf-8'))
ans=A['ans'];assert ans==B['ans'] and A['cards'].keys()==B['cards'].keys()
CH={str(e['n']):e for e in P['entries'] if e['decision']!='核准保留'}
st={};uex=[]
for key in A['cards']:
    mode,view,n=key.split('|');L=ans[n] if mode=='correct' else mode
    s=st.setdefault(f'{n}{L}',dict(n=int(n),opt=L,correct=L==ans[n],seen=[],changed_default=[],changed_expanded=[],reasons=set()))
    s['seen'].append(key)
    for kind,src in (('default','cards_default'),('expanded','cards')):
        a,b=A[src][key],B[src][key];d=list(difflib.ndiff(a.splitlines(),b.splitlines()))
        rm=[l[2:] for l in d if l[:2]=='- '];ad=[l[2:] for l in d if l[:2]=='+ ']
        if a!=b:s['changed_'+kind].append(key)
        e=CH.get(n)
        if not e: exp=([],[])
        elif L==e['opt']:
            exp=([f"你選擇 ({L}):{e['current_say']}"],[f"你選擇 ({L}):{e['final_say']}"]);s['reasons'].add(f"{e['key']} 你選擇（說明）")
        else:
            o=f"({e['opt']}) {e['current_kind']} {e['current_say']}";f=f"({e['opt']}) {e['final_kind']} {e['final_say']}"
            vis=o in a.splitlines()
            if kind=='expanded' and not vis: uex.append(f'{key} {kind} 展開後看不到易錯清單')
            exp=([o],[f]) if vis else ([],[])
            if vis:s['reasons'].add(f"{e['key']} 易錯清單（"+('分類＋說明' if e['current_kind']!=e['final_kind'] else '說明')+'）')
        if (rm,ad)!=exp: uex.append(f'{key} {kind}')
for s in st.values(): s['reasons']=sorted(s['reasons'])
chq={k for k,s in st.items() if str(s['n']) in CH}
ce={k for k,s in st.items() if s['changed_expanded']};cd={k for k,s in st.items() if s['changed_default']}
full=[k for k in ce if len(st[k]['changed_expanded'])==len(st[k]['seen'])]
out=dict(states=len(st),view_instances=len(A['cards']),states_in_changed_questions=len(chq),changed_expanded=sorted(ce),changed_default=sorted(cd),
  changed_expanded_every_instance=len(full)==len(ce),changed_outside_7_questions=sorted((ce|cd)-chq),unchanged_in_7_questions=sorted(chq-ce),
  unexplained=uex,errors=A['errors']+B['errors'],hscroll=A['hscroll']+B['hscroll'],detail=dict(sorted(st.items(),key=lambda x:(x[1]['n'],x[1]['opt']))))
json.dump(out,open(sys.argv[4],'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('states',out['states'],'instances',out['view_instances'],'in7q',len(chq),'changed(expanded)',len(ce),'changed(default)',len(cd),'every-instance',out['changed_expanded_every_instance'],
 'outside',out['changed_outside_7_questions'],'unchanged-in-7q',out['unchanged_in_7_questions'],'unexplained',len(uex),'err',len(out['errors']),'hs',len(out['hscroll']))
