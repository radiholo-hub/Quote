# 第六批 v1 提案完整性檢查（只讀）
import json,csv,re,subprocess,hashlib,collections
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
P=json.load(open('b114-6-proposal.json',encoding='utf-8'))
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
st=subprocess.run(['git','-C',W,'status','--porcelain'],capture_output=True,text=True).stdout;ok('工作區無修改',st.strip()=='',st)
out=dict(total=len(res),passed=sum(r['ok'] for r in res),proposal_sha256=hashlib.sha256(open('b114-6-proposal.json','rb').read()).hexdigest(),checks=res)
json.dump(out,open('integrity-check.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(out['passed'],'/',out['total']);[print('FAIL',r) for r in res if not r['ok']]
