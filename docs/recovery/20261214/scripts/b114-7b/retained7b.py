# 第七批 B：17 則「教師核准保留」B 級（114 年 Q11–34 易錯說明，detail traps[0] 的分類與說明）的品質升級證據（只讀；不修改題庫）
# 用法：python3 retained7b.py <repo root> <out.json> [worktree]
#   預設：以 HEAD commit 的題庫檔核對；worktree：寫入後、提交前以工作區題庫檔核對，並記錄兩個題庫檔的 sha256（提交後可用重新 clone 驗證）
# 以 git HEAD 的題庫檔逐字比對 v2 核准文字；任一欄不一致 match=false，該則不升 A。
import json,sys,subprocess,hashlib
R=sys.argv[1];OUT=sys.argv[2]
git=lambda *a:subprocess.run(['git','-C',R,*a],capture_output=True,text=True,check=True).stdout
import pathlib
WT=len(sys.argv)>3 and sys.argv[3]=='worktree'
sha=git('rev-parse','HEAD').strip();dirty=git('status','--porcelain','--','exam-en').strip()
if WT: src={f:pathlib.Path(R,'exam-en',f).read_text(encoding='utf-8') for f in ('detail/114.json',)}
else:
    assert not dirty,'exam-en 有未提交修改，不能作為核對基準'
    src={f:git('show',f'{sha}:exam-en/{f}') for f in ('detail/114.json',)}
D=json.loads(src['detail/114.json'])['q']
FILES={f:hashlib.sha256(v.encode('utf-8')).hexdigest() for f,v in src.items()}
V2P='docs/recovery/20261214/proposals/114-11-34-traps/v2/b114-7b-proposal-v2.json'
P=json.loads(git('show',f'{sha}:{V2P}'));v2sha=hashlib.sha256(git('show',f'{sha}:{V2P}').encode('utf-8')).hexdigest()
KEYS=['11A','12A','14A','15B','17A','20C','21C','24D','25F','26E','28H','29C','30G','31A','32B','33D','34C']
h=lambda s:hashlib.sha256(s.encode('utf-8')).hexdigest()
recs=[]
for k in KEYS:
    r=[e for e in P['entries'] if e['key']==k][0];n,L=str(r['n']),r['opt']
    ts=D[n]['traps'];assert len(ts)==1 and ts[0]['opt']==L
    cur=dict(kind=ts[0]['kind'],say=ts[0]['say']);app=dict(kind=r['final_kind'],say=r['final_say']);tgt=f'detail/114.json q.{n}.traps[0]'
    cmp={f:dict(equal=cur[f]==app[f],approved_sha256=h(app[f]),bank_sha256=h(cur[f]),approved_len=len(app[f]),bank_len=len(cur[f])) for f in app}
    m=all(c['equal'] for c in cmp.values()) and r['decision']=='核准保留' and r['final_say']==r['current_say'] and r['final_kind']==r['current_kind']
    recs.append(dict(key=f'114-{k}',year=114,question=int(n),option=L,option_word=r['option_text'],answer=r['answer'],field_type='trap',target=tgt,
        teacher_decisions=[dict(date='2026-12-20',decision='第七批 B v1 審查核准保留題庫原文及分類（逐字，不調整標點）')],
        v2_decision_text=r['teacher_decision'],approved=app,bank_value=cur,comparison=cmp,match=m,verified_commit=sha,
        level_before='B 有較完整文字但無法確認簽核',level_after=('A 有明確教師核准保留紀錄且題庫逐字一致' if m else 'B（不一致，不升級）'),
        upgrade_basis=('方案甲（教師 2026-12-17 決定）：明確教師核准紀錄（第七批 B v2 決定紀錄）＋核對時題庫內容與核准版本逐字一致（分類與說明）；未重新寫入、未調整標點' if m else '不一致，不得自動升級')))
out=dict(check_mode=('worktree（寫入後、提交前；基準 commit '+sha+'）' if WT else 'commit'),bank_files_sha256=FILES,rule='A 級：具有明確教師核准紀錄，且目前題庫內容與教師核准版本逐字一致；不要求修改文字的 commit（教師 2026-12-17 決定方案甲）',
    verified_commit=sha,v2_proposal=V2P,v2_proposal_sha256=v2sha,decision_record='docs/recovery/20261214/proposals/114-11-34-traps/v2/教師決定紀錄-20261220-114第11-34題v1審查.md',
    total=len(recs),matched=sum(r['match'] for r in recs),records=recs)
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(sha,out['matched'],'/',out['total'],[r['key'] for r in recs if not r['match']])
