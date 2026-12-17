# 第六批：11 則「教師核准保留」B 級的品質升級證據（只讀；不修改題庫）
# 用法：python3 retained.py <repo root> <out.json> [worktree]
#   預設：以 HEAD commit 的題庫檔核對；worktree：寫入後、提交前以工作區題庫檔核對，並記錄兩個題庫檔的 sha256（提交後可用重新 clone 驗證）
# 以 git HEAD 的題庫檔逐字比對 v2 核准文字；任一欄不一致 match=false，該則不升 A。
import json,sys,subprocess,hashlib
R=sys.argv[1];OUT=sys.argv[2]
git=lambda *a:subprocess.run(['git','-C',R,*a],capture_output=True,text=True,check=True).stdout
import pathlib
WT=len(sys.argv)>3 and sys.argv[3]=='worktree'
sha=git('rev-parse','HEAD').strip();dirty=git('status','--porcelain','--','exam-en').strip()
if WT: src={f:pathlib.Path(R,'exam-en',f).read_text(encoding='utf-8') for f in ('detail/114.json','explain/114.json')}
else:
    assert not dirty,'exam-en 有未提交修改，不能作為核對基準'
    src={f:git('show',f'{sha}:exam-en/{f}') for f in ('detail/114.json','explain/114.json')}
D=json.loads(src['detail/114.json'])['q'];X=json.loads(src['explain/114.json'])
FILES={f:hashlib.sha256(v.encode('utf-8')).hexdigest() for f,v in src.items()}
V2P='docs/recovery/20261214/proposals/114-35-46/v2/b114-6-proposal-v2.json'
P=json.loads(git('show',f'{sha}:{V2P}'));v2sha=hashlib.sha256(git('show',f'{sha}:{V2P}').encode('utf-8')).hexdigest()
KEYS=['35B','35C','37A','38B','39D','40D','41A','42C','43B','44B','46D']
DATES={'38B':[('2026-12-16','第 38 題審查時決定易錯 B 維持目前原文，不修改'),('2026-12-17','第六批 v1 審查再次核准保留原文')],
       '35C':[('2026-12-17','第六批 v1 審查正式核准保留原文（不再標記為等待教師確認）')]}
h=lambda s:hashlib.sha256(s.encode('utf-8')).hexdigest()
recs=[]
for k in KEYS:
    r=[b for b in P['b_review'] if b['key']==k][0];n,L=k[:2],k[2]
    trap=r['type']=='易錯說明'
    if trap:
        t=[t for t in D[n]['traps'] if t['opt']==L];assert len(t)==1;cur=dict(say=t[0]['say'],kind=t[0]['kind'])
        app=dict(say=r['say_v2'],kind=r['kind_v2']);tgt=f'detail/114.json q.{n}.traps[opt={L}]'
    else:
        cur=dict(say=X[n]['opts'][L]);app=dict(say=r['say_v2']);tgt=f'explain/114.json /{n}/opts/{L}'
    cmp={f:dict(equal=cur[f]==app[f],approved_sha256=h(app[f]),bank_sha256=h(cur[f]),approved_len=len(app[f]),bank_len=len(cur[f])) for f in app}
    m=all(c['equal'] for c in cmp.values()) and r['say_v2']==r['current'] and r['kind_v2']==r['kind'] and '保留原文' in r['decision']
    recs.append(dict(key=f'114-{k}',year=114,question=int(n),option=L,field_type='trap' if trap else 'explain_opt',target=tgt,
        teacher_decisions=[dict(date=d,decision=s) for d,s in DATES.get(k,[('2026-12-17','第六批 v1 審查核准保留原文')])],
        v2_decision_text=r['decision'],approved=app,bank_value=cur,comparison=cmp,match=m,verified_commit=sha,
        level_before='B 有較完整文字但無法確認簽核',level_after=('A 有明確教師核准保留紀錄且題庫逐字一致' if m else 'B（不一致，不升級）'),
        upgrade_basis=('教師 2026-12-17 決定方案甲：明確教師核准紀錄（v2 決定紀錄）＋核對 commit 的題庫內容與核准版本逐字一致；未重新寫入、未調整標點' if m else '不一致，不得自動升級')))
out=dict(check_mode=('worktree（寫入後、提交前；基準 commit '+sha+'）' if WT else 'commit'),bank_files_sha256=FILES,rule='A 級：具有明確教師核准紀錄，且目前題庫內容與教師核准版本逐字一致；不要求修改文字的 commit（教師 2026-12-17 決定方案甲）',
    verified_commit=sha,v2_proposal=V2P,v2_proposal_sha256=v2sha,decision_record='docs/recovery/20261214/proposals/114-35-46/v2/教師決定紀錄-20261217-114第35-46題v1審查.md',
    total=len(recs),matched=sum(r['match'] for r in recs),records=recs)
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(sha,out['matched'],'/',out['total'],[r['key'] for r in recs if not r['match']])
