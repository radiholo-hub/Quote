# 第六批 v2 教師確認稿完整性檢查（只讀）；前段沿用 v1 檢查，後段為 v2 追加檢查
import json,csv,re,subprocess,hashlib,collections
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
F='b114-6-proposal-v2.json';P=json.load(open(F,encoding='utf-8'))
DATA=json.loads(subprocess.run(['node','-e',"const vm=require('vm'),fs=require('fs');const c={window:{}};vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);process.stdout.write(JSON.stringify(c.window.DATA))",W+'exam-en/data.js'],capture_output=True,text=True).stdout)
p=[x for x in DATA if str(x['year'])=='114'][0];PS={};Q={}
for s in p['sections']:
    for g in s['groups']:
        for q in g['questions']:
            if 35<=q['n']<=46: PS[q['n']]=' '.join(g['passage']);Q[q['n']]=q
D=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q'];X=json.load(open(W+'exam-en/explain/114.json',encoding='utf-8'))
G=[x for x in csv.DictReader(open('/tmp/claude-0/s/760847939579/scratchpad/rec/b5w/gap/out/gap-rows.csv',encoding='utf-8-sig')) if x['year']=='114']
res=[];ok=lambda n,c,i='':res.append(dict(check=n,ok=bool(c),info=i))
ok('notice',P['notice']=='教師審查提案，尚未核准，禁止直接套用題庫');ok('approved=false',P['approved'] is False)
for n in range(35,47): ok(f'{n} 正解 {P["answers"][str(n)]}',Q[n]['ans']==P['answers'][str(n)]==D[str(n)]['ans'])
C={x['key'][4:] for x in G if 35<=int(x['question'])<=46 and x['evidence_level'][0]=='C'};B={x['key'][4:] for x in G if 35<=int(x['question'])<=46 and x['evidence_level'][0]=='B'}
E={f"{e['n']}{e['L']}":e for e in P['entries']};R={r['key']:r for r in P['b_review']}
ok('C 級 21 則全部列入',set(E)==C and len(C)==21,str(C^set(E)));ok('B 級 13 則全部列入',set(R)==B and len(B)==13,str(B^set(R)))
for k,e in sorted(E.items()):
    n=e['n'];s=e['say']
    ok(f'{k} 非正解',e['L']!=Q[n]['ans']);ok(f'{k} 非易錯',all(t['opt']!=e['L'] for t in D[str(n)]['traps']))
    ok(f'{k} 線索皆在原文',e['clues'] and all(c in PS[n] for c in e['clues']),str([c for c in e['clues'] if c not in PS[n]]))
    ok(f'{k} 目前值核對',e['current']==X[str(n)]['opts'][e['L']])
    ok(f'{k} 無直撇號',"'" not in s);ok(f'{k} 無絕對化用語',not re.search(r'所有.{0,8}都不能|一定不能|絕對',s))
    ok(f'{k} 引用英文皆在原文或選項',all(m.lower() in (PS[n]+' '+' '.join(Q[n]['opts'])+' '+Q[n]['stem']).lower() for m in re.findall(r'[A-Za-z][A-Za-z’\- ,().0-9]{12,}[A-Za-z)]',s)),str([m for m in re.findall(r'[A-Za-z][A-Za-z’\- ,().0-9]{12,}[A-Za-z)]',s) if m.lower() not in (PS[n]+' '+' '.join(Q[n]['opts'])+' '+Q[n]['stem']).lower()]))
    ans=P['answers'][str(n)]
    # 第 37、41、44 題問「何者正確／可推論」，比照既有易錯說明，只駁斥該敘述，不另指出正解
    if n not in (37,41,44): ok(f'{k} 指出正解',f'（{ans}）' in s or f'選 {ans}' in s or n==36 and '圖 C' in s)
for k,r in sorted(R.items()):
    n,L=k[:2],k[2];tr=[t for t in D[n]['traps'] if t['opt']==L]
    ok(f'{k} 現行文字核對',r['current']==(tr[0]['say'] if tr else X[n]['opts'][L]))
other=[x for x in G if x['evidence_level'][0]=='B' and not(35<=int(x['question'])<=46)]
br=collections.Counter('Q1–10 詞彙' if int(x['question'])<=10 else 'Q11–34 易錯' for x in other)
ok('其他 B 級 54 則',len(other)==54 and dict(br)==P['pending_b_other']['breakdown'],str(dict(br)))
# v1 的「工作區無修改」改由後段「v2 資料夾以外無修改」與「exam-en 未修改」取代（v2 檔案本身尚未提交）
out=dict(total=len(res),passed=sum(r['ok'] for r in res),proposal_sha256=hashlib.sha256(open(F,'rb').read()).hexdigest(),checks=res)
print(out['passed'],'/',out['total']);[print('FAIL',r) for r in res if not r['ok']]

# ---- v2 追加檢查 ----
V1F=W+'docs/recovery/20261214/proposals/114-35-46/b114-6-proposal.json'
V1=json.load(open(V1F,encoding='utf-8'));E1={f"{e['n']}{e['L']}":e for e in V1['entries']};R1={r['key']:r for r in V1['b_review']}
T=json.load(open('teacher-texts.json',encoding='utf-8'));DF=json.load(open('v1-v2-diff.json',encoding='utf-8'))
r2=[];ok2=lambda n,c,i='':r2.append(dict(check=n,ok=bool(c),info=i))
ok2('v2 version',P['version']=='v2');ok2('v2 approved=false',P['approved'] is False)
ok2('v2 notice 不變',P['notice']==V1['notice'])
ok2('v1 檔案 SHA-256 與 v1 SHA256SUMS 相符',all(hashlib.sha256(open(W+'docs/recovery/20261214/proposals/114-35-46/'+l.split('  ',1)[1],'rb').read()).hexdigest()==l.split('  ',1)[0] for l in open(W+'docs/recovery/20261214/proposals/114-35-46/SHA256SUMS.txt',encoding='utf-8').read().splitlines() if l.strip()))
REV={'45A','45B'}
for k,e in sorted(E.items()):
    if k in REV:
        ok2(f'{k} 與教師修訂全文逐字相同',e['say']==T[k]['say']);ok2(f'{k} 分類為教師指定（指涉對不上）',e['kind']==T[k]['kind']=='指涉對不上')
        ok2(f'{k} 與 v1 不同',e['say']!=E1[k]['say']);ok2(f'{k} 狀態為教師修訂',e['status'].startswith('教師修訂定稿'))
        ok2(f'{k} 線索為教師全文所引用',all(c in e['say'] for c in e['clues']))
        ok2(f'{k} 結論指 the state monopoly（D）','the state monopoly（D）' in e['say'])
    else:
        ok2(f'{k} 與 v1 逐字相同',e['say']==E1[k]['say']);ok2(f'{k} 分類與 v1 相同',e['kind']==E1[k]['kind'])
        ok2(f'{k} 線索與 v1 相同',e['clues']==E1[k]['clues']);ok2(f'{k} 狀態為核准 v1 原文',e['status'].startswith('教師核准 v1 原文'))
    ok2(f'{k} 目前值與 v1 記錄相同',e['current']==E1[k]['current']);ok2(f'{k} 寫入位置不變',e['target']==E1[k]['target']==f"explain/114.json /{e['n']}/opts/{e['L']}")
    ok2(f'{k} 有教師決定紀錄',e.get('decision','').startswith('教師'))
ok2('C 級分類變更 0 則',[k for k in E if E[k]['kind']!=E1[k]['kind']]==[])
ok2('C 級文字變更只有 45A、45B',sorted(k for k in E if E[k]['say']!=E1[k]['say'])==['45A','45B'])
ok2('C 級核准 v1 原文 19 則',sum(e['status'].startswith('教師核准 v1 原文') for e in E.values())==19)
for k,r in sorted(R.items()):
    n,L=k[:2],k[2];tr=[t for t in D[n]['traps'] if t['opt']==L]
    ok2(f'{k} 現行文字與 v1 記錄相同',r['current']==R1[k]['current'])
    ok2(f'{k} 有教師決定紀錄',r.get('decision','').startswith('教師'))
    if k=='36B':
        ok2('36B 分類 範圍太小 → 與原文不符',r['kind']=='範圍太小'==tr[0]['kind'] and r['kind_v2']=='與原文不符'==T[k]['kind'])
        ok2('36B 說明全文不變',r['say_v2']==r['current']==tr[0]['say'])
    elif k=='45C':
        ok2('45C 分類維持偷換概念',r['kind_v2']==r['kind']=='偷換概念'==tr[0]['kind'])
        ok2('45C 說明與教師修訂全文逐字相同',r['say_v2']==T[k]['say']!=r['current'])
        ok2('45C 現行文字為題庫易錯原文',r['current']==tr[0]['say'])
        ok2('45C 引用英文皆在原文',all(c in PS[45] for c in ['the rise of illegal production of low-quality vodka','a state monopoly','This soon filled the state treasury with huge revenues','illegal production']))
        ok2('45C 無直撇號',"'" not in r['say_v2'])
    else:
        ok2(f'{k} 保留原文（文字、分類不變）',r['say_v2']==r['current'] and r['kind_v2']==r['kind'] and '保留原文' in r['decision'])
ok2('35C 已正式核准、不再等待確認','正式審查核准' in R['35C']['decision'] and '請老師確認' not in R['35C']['decision'])
ok2('B 級保留 11 則',sorted(P['write_scope']['unchanged_b'])==sorted(['35B','35C','37A','38B','39D','40D','41A','42C','43B','44B','46D']))
ok2('寫入範圍：explain 21、detail kind 36B、detail say 45C',len(P['write_scope']['explain_opts_replace'])==21 and P['write_scope']['detail_trap_kind']==['36B'] and P['write_scope']['detail_trap_say']==['45C'])
ok2('v1→v2 差異只有 4 項',[d['field'] for d in DF]==['45A','45B','36B','45C'])
ok2('教師文字無直撇號',all("'" not in T[k]['say'] for k in ('45A','45B','45C')))
ok2('exam-en 未修改',subprocess.run(['git','-C',W,'diff','--quiet','HEAD','--','exam-en'],capture_output=True).returncode==0)
st2=subprocess.run(['git','-C',W,'status','--porcelain','--','.',':!docs/recovery/20261214/proposals/114-35-46/v2'],capture_output=True,text=True).stdout
ok2('v2 資料夾以外無修改',st2.strip()=='',st2)
out['checks']+=r2;out['total']+=len(r2);out['passed']+=sum(x['ok'] for x in r2)
out['v1_sha256']=hashlib.sha256(open(V1F,'rb').read()).hexdigest()
out['kinds_c_v2']=dict(collections.Counter(e['kind'] for e in E.values()))
json.dump(out,open('integrity-check-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('v2',out['passed'],'/',out['total']);[print('FAIL',x) for x in r2 if not x['ok']]
