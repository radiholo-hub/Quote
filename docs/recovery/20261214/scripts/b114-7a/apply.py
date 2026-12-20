# 第七批 A 寫入（草案）：唯一來源 v2 JSON。用法：python3 apply.py <repo root> <v2 json> check|apply
# explain/114.json：23 則替換（v1 新稿 16、教師修訂 7）；7 則保留只核對、不寫入
import json,sys,pathlib
R=pathlib.Path(sys.argv[1]);P=json.load(open(sys.argv[2],encoding='utf-8'));mode=sys.argv[3]
assert P['version']=='v2' and P['approved'] is False and len(P['entries'])==30
XF=R/'exam-en/explain/114.json';X=json.loads(XF.read_text(encoding='utf-8'));n_r=n_k=0
for e in P['entries']:
    n,L=str(e['n']),e['L'];assert e['target']==f'explain/114.json /{n}/opts/{L}'
    assert X[n]['opts'][L]==e['current'],(n,L)
    if e['decision']=='保留':assert e['final']==e['current'];n_k+=1
    else:assert e['final']!=e['current'];X[n]['opts'][L]=e['final'];n_r+=1
assert (n_r,n_k)==(23,7)
if mode=='apply':XF.write_text(json.dumps(X,ensure_ascii=False,indent=1),encoding='utf-8')
print(mode,'OK replace',n_r,'keep',n_k)
