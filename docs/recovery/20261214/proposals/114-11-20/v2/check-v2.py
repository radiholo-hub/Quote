# v2（教師最終核准版）完整性檢查
import json, hashlib, subprocess
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
V1P=W+'docs/recovery/20261214/proposals/114-11-20/b114-1-proposal.json'
V1=json.load(open(V1P,encoding='utf-8')); V2=json.load(open('b114-1-proposal-v2.json',encoding='utf-8')); TT=json.load(open('teacher-texts.json',encoding='utf-8'))
X=json.load(open(W+'exam-en/explain/114.json',encoding='utf-8')); D=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q']
DH=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))
GD=json.loads(subprocess.run(['git','-C',W,'show','676f1ceb98c12bcfd6e47e45601d8d613dc1dbec:exam-en/detail/114.json'],capture_output=True,text=True).stdout)
Q=json.loads(subprocess.run(['node','-e',"const vm=require('vm'),fs=require('fs');const W={};W.window=W;vm.createContext(W);vm.runInContext(fs.readFileSync('%sexam-en/data.js','utf8'),W);const d=W.DATA.find(d=>d.year==='114');const o={};for(const s of d.sections)if(s.type==='cloze')for(const g of s.groups)for(const q of g.questions)o[q.n]={opts:q.opts,ans:q.ans};console.log(JSON.stringify(o))"%W],capture_output=True,text=True).stdout)
R=[];ok=lambda c,m:R.append([m,bool(c)])
ok(V2['approved'] is False and V2['version']=='v2' and V2['notice']=='教師審查提案，尚未核准，禁止直接套用題庫','approved false、v2、警示文字')
ok(V2['approval']=={'text_approved':True,'approved_on':'2026-12-15','written_to_bank':False,'shown_to_students':False,'note':V2['approval']['note']},'核准狀態：文字已核准、未寫入、未顯示')
ok(hashlib.sha256(open(V1P,'rb').read()).hexdigest()==V2['based_on']['v1_sha256'],'v1 檔案未被覆蓋（雜湊與 v2 記錄相同）')
k1=[f"{e['n']}{e['L']}" for e in V1['entries']];k2=[f"{e['n']}{e['L']}" for e in V2['entries']]
ok(k1==k2 and len(set(k2))==20,'20 則、無重複、與 v1 相同')
L='ABCD'
for n in range(11,21):
    ok(V2['answers'][str(n)]==Q[str(n)]['ans'],f'Q{n} 正解 {Q[str(n)]["ans"]} 與題庫相同')
    t=[x['opt'] for x in D[str(n)]['traps']]
    ok(D[str(n)]['traps']==GD['q'][str(n)]['traps'],f'Q{n} 既有易錯 {t} 與 v1 基準相同（未修改）')
OLD11='「would have + 過去分詞」通常用來說「本來會……（但實際上沒有）」。';NEW11='在這一句裡，would have + 過去分詞容易讓人理解為『本來會……（但實際上沒有）』。'
for a,b in zip(V1['entries'],V2['entries']):
    k=f"{b['n']}{b['L']}";n=b['n']
    ok(b['L']!=Q[str(n)]['ans'] and b['L'] not in [x['opt'] for x in D[str(n)]['traps']],f'{k} 是非易錯的錯選項')
    ok(a['kind']==b['kind'],f'{k} 分類不變：{b["kind"]}')
    ok(b['status'].startswith('教師核准定稿'),f'{k} 狀態：教師核准定稿、未寫入、未顯示')
    if k=='18D': ok(b['say'].replace('’',"'")==TT[k] and "'" not in b['say'],'18D 與教師文字相同，只有撇號標準化為 ’')
    elif k in TT: ok(b['say']==TT[k],f'{k} 逐字採用教師修訂文字')
    elif k=='11D': ok(b['say']==NEW11+a['say'][len(OLD11):] and a['say']==X['11']['opts']['D'],'11D 第一句為教師核准句，其餘與 12/03 定稿逐字相同')
    elif a['status'].startswith('12/03'): ok(b['say']==a['say']==X[str(n)]['opts'][b['L']],f'{k} 維持 12/03 定稿（與題庫現值相同）')
    else: ok(b['say']==a['say'],f'{k} 維持 v1 原文')
fail=[m for m,c in R if not c]
json.dump(dict(checks=R,fail=fail,notes=['11D 教師核准句以『』標示「本來會……（但實際上沒有）」，同一則其餘部分用「」；依指示逐字保留，未自行改成「」']),open('integrity-check-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(R),'fail',fail)
