# 114 年 Q1–10：40 種作答狀態（10 題 × 4 選項）逐一判定是否改變、差異原因是否只來自核准的 23 則替換
# 用法：python3 states7.py <before.json> <after.json> <v2.json> <out.json>
import json,sys,difflib
A=json.load(open(sys.argv[1]));B=json.load(open(sys.argv[2]));P=json.load(open(sys.argv[3],encoding='utf-8'))
ans=A['ans'];assert ans==B['ans']
REP={e['key']:(e['current'],e['final']) for e in P['entries'] if e['decision']!='保留'}
def lines(a,b):
    d=list(difflib.ndiff(a.splitlines(),b.splitlines()));return sorted(l[2:] for l in d if l[:2]=='- '),sorted(l[2:] for l in d if l[:2]=='+ ')
def expect(n,L,expanded):
    rs=[];rm=[];ad=[]
    for k,(o,f) in REP.items():
        if not k.startswith(n) or len(k)!=len(n)+1:continue
        opt=k[-1]
        if opt==L and L!=ans[n]:rs.append(f'{k} 你選擇');rm.append(f'你選擇 ({L}):'+o);ad.append(f'你選擇 ({L}):'+f)
        elif expanded:rs.append(f'{k} 選項清單');rm.append(('{} '.format(opt))+o);ad.append(('{} '.format(opt))+f)
    return rs,sorted(rm),sorted(ad)
st={};uex={'expanded':[],'default':[]}
for key in A['cards']:
    mode,view,n=key.split('|');L=ans[n] if mode=='correct' else mode
    s=st.setdefault(f'{n}{L}',dict(n=int(n),opt=L,correct=L==ans[n],seen=[],changed_expanded=[],changed_default=[]))
    s['seen'].append(key)
    for kind,src in (('expanded','cards'),('default','cards_default')):
        a,b=A[src][key],B[src][key];rm,ad=lines(a,b);rs,erm,ead=expect(n,L,kind=='expanded')
        # 選項清單的行在 innerText 可能是「A\t文字」或「A 文字」：比對時把第一個空白類字元正規化
        norm=lambda xs:sorted(x.replace('\t',' ',1) for x in xs)
        if a!=b:s['changed_'+kind].append(key)
        if (norm(rm),norm(ad))!=(norm(erm),norm(ead)):uex[kind].append(key)
for k,s in st.items():
    s['reasons_expanded']=expect(str(s['n']),s['opt'],True)[0];s['reasons_default']=expect(str(s['n']),s['opt'],False)[0]
out=dict(states=len(st),changed_expanded=sorted(k for k,s in st.items() if s['changed_expanded']),changed_default=sorted(k for k,s in st.items() if s['changed_default']),
  unexplained=uex,errors=A['errors']+B['errors'],hscroll=A['hscroll']+B['hscroll'],
  detail=dict(sorted(st.items(),key=lambda x:(x[1]['n'],x[1]['opt']))))
json.dump(out,open(sys.argv[4],'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('states',out['states'],'changed(expanded)',len(out['changed_expanded']),'changed(default)',len(out['changed_default']),'unexplained',{k:len(v) for k,v in uex.items()},'err',len(out['errors']),'hs',len(out['hscroll']))
