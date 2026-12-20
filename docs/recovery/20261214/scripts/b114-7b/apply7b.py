# 第七批 B 寫入（草案）：唯一來源 v2 JSON。用法：python3 apply7b.py <repo root> <v2 json> check|apply
# detail/114.json：說明 7（13D、16C、18A、19C、22B、23D、27C）、分類 3（13D、18A、23D）＝10 個葉節點；17 則保留只核對、不寫入
import json,sys,pathlib
R=pathlib.Path(sys.argv[1]);P=json.load(open(sys.argv[2],encoding='utf-8'));mode=sys.argv[3]
assert P['version']=='v2' and P['approved'] is False and len(P['entries'])==24
F=R/'exam-en/detail/114.json';raw=F.read_text(encoding='utf-8');D=json.loads(raw)
assert json.dumps(D,ensure_ascii=False,indent=1)==raw,'格式與原檔不同'
ns=nk=keep=0
for e in P['entries']:
    n=str(e['n']);ts=D['q'][n]['traps'];assert len(ts)==1 and e['target']==f'detail/114.json q.{n}.traps[0]';t=ts[0]
    assert t['opt']==e['opt'] and t['kind']==e['current_kind'] and t['say']==e['current_say'],e['key']
    if e['decision']=='核准保留':assert e['final_kind']==t['kind'] and e['final_say']==t['say'];keep+=1;continue
    if e['final_say']!=t['say']:t['say']=e['final_say'];ns+=1
    if e['final_kind']!=t['kind']:t['kind']=e['final_kind'];nk+=1
assert (ns,nk,keep)==(7,3,17) and ns==len(P['write_scope']['say']) and nk==len(P['write_scope']['kind'])
if mode=='apply':F.write_text(json.dumps(D,ensure_ascii=False,indent=1),encoding='utf-8')
print(mode,'OK say',ns,'kind',nk,'keep',keep)
