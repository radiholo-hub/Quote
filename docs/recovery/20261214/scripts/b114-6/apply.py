# 第六批寫入（草案）：唯一來源 v2 JSON。用法：python3 apply.py <repo root> <v2 json> check|apply
# explain/114.json：21 則 C 級 opts 替換；detail/114.json：36B traps kind、45C traps say。每項先核對現行值。
import json,sys,pathlib
R=pathlib.Path(sys.argv[1]);P=json.load(open(sys.argv[2],encoding='utf-8'));mode=sys.argv[3]
assert P['version']=='v2' and P['approved'] is False and len(P['entries'])==21
XF=R/'exam-en/explain/114.json';DF=R/'exam-en/detail/114.json'
X=json.loads(XF.read_text(encoding='utf-8'));D=json.loads(DF.read_text(encoding='utf-8'))
n_x=0
for e in P['entries']:
    n,L=str(e['n']),e['L'];assert e['target']==f'explain/114.json /{n}/opts/{L}'
    assert X[n]['opts'][L]==e['current'],(n,L);X[n]['opts'][L]=e['say'];n_x+=1
B={r['key']:r for r in P['b_review']}
t36=[t for t in D['q']['36']['traps'] if t['opt']=='B'];t45=[t for t in D['q']['45']['traps'] if t['opt']=='C']
assert len(t36)==1 and t36[0]['kind']==B['36B']['kind']=='範圍太小' and t36[0]['say']==B['36B']['current']==B['36B']['say_v2']
assert len(t45)==1 and t45[0]['say']==B['45C']['current'] and t45[0]['kind']==B['45C']['kind_v2']=='偷換概念'
t36[0]['kind']=B['36B']['kind_v2'];t45[0]['say']=B['45C']['say_v2']
for k,r in B.items():
    if k in ('36B','45C'):continue
    assert r['say_v2']==r['current'] and r['kind_v2']==r['kind']
if mode=='apply':
    XF.write_text(json.dumps(X,ensure_ascii=False,indent=1),encoding='utf-8')
    DF.write_text(json.dumps(D,ensure_ascii=False,indent=1),encoding='utf-8')
print(mode,'OK explain',n_x,'detail 2')
