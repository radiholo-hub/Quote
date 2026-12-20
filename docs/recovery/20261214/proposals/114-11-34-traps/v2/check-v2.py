# 第七批 B v2 教師確認稿完整性檢查（只讀）；含 17 則保留項目與題庫逐字比對
import json,re,subprocess,hashlib,collections
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/';PD=W+'docs/recovery/20261214/proposals/114-11-34-traps/'
F='b114-7b-proposal-v2.json';P=json.load(open(F,encoding='utf-8'))
V1=json.load(open(PD+'v1/b114-7b-proposal.json',encoding='utf-8'));E1={e['key']:e for e in V1['entries']}
T=json.load(open('teacher-texts.json',encoding='utf-8'));DF=json.load(open('v1-v2-diff.json',encoding='utf-8'))
DATA=json.loads(subprocess.run(['node','-e',"const vm=require('vm'),fs=require('fs');const c={window:{}};vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);process.stdout.write(JSON.stringify(c.window.DATA))",W+'exam-en/data.js'],capture_output=True,text=True).stdout)
D=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q']
HEAD=subprocess.run(['git','-C',W,'rev-parse','HEAD'],capture_output=True,text=True).stdout.strip()
Q={};G={}
for e in DATA:
    if str(e['year'])!='114':continue
    for s in e['sections']:
        for g in s['groups']:
            for q in g['questions']:
                if 11<=q['n']<=34:Q[q['n']]=q;G[q['n']]=g
res=[];ok=lambda n,c,i='':res.append(dict(check=n,ok=bool(c),info=i))
ok('notice',P['notice']==V1['notice']=='教師審查提案，尚未核准，禁止直接套用題庫');ok('approved=false',P['approved'] is False);ok('version v2',P['version']=='v2')
ok('v1 SHA256SUMS 相符（v1 保留不改）',all(hashlib.sha256(open(PD+'v1/'+l.split('  ',1)[1],'rb').read()).hexdigest()==l.split('  ',1)[0] for l in open(PD+'v1/SHA256SUMS.txt',encoding='utf-8').read().splitlines() if l.strip()))
ok('v1 資料夾無修改',subprocess.run(['git','-C',W,'status','--porcelain','--',PD+'v1'],capture_output=True,text=True).stdout.strip()=='')
ok('exam-en 自題庫基準 c0b5ec3 起未變動',subprocess.run(['git','-C',W,'diff','--quiet',V1['base_commit'],'--','exam-en'],capture_output=True).returncode==0)
E={e['key']:e for e in P['entries']}
KEEP=['11A','12A','14A','15B','17A','20C','21C','24D','25F','26E','28H','29C','30G','31A','32B','33D','34C'];V1T=['16C','19C','22B','27C'];V1K={'18A':'語意不合','23D':'文法不合'};TE=['13D']
ok('24 則、四類互斥且完整',set(E)==set(E1) and len(E)==24 and len(KEEP)+len(V1T)+len(V1K)+len(TE)==24 and set(KEEP)|set(V1T)|set(V1K)|set(TE)==set(E))
ok('每題一則易錯、欄位對應題庫',all(len(D[str(n)]['traps'])==1 and f"{n}{D[str(n)]['traps'][0]['opt']}" in E for n in range(11,35)))
ANS={11:'B',12:'B',13:'A',14:'C',15:'D',16:'D',17:'C',18:'C',19:'B',20:'A',21:'I',22:'A',23:'B',24:'F',25:'D',26:'C',27:'E',28:'G',29:'J',30:'H',31:'D',32:'C',33:'A',34:'B'}
L='ABCDEFGHIJ'
for n in range(11,35): ok(f'{n} 正解 {ANS[n]}（題庫與詳解一致）',Q[n]['ans']==ANS[n]==D[str(n)]['ans'])
ABS=re.compile(r'所有.{0,8}都不能|一定不能|絕對|永遠不|從不|不用 \w+ 來|不接 to|不能用 be')
RET=[]
for k in sorted(E,key=lambda k:E[k]['n']):
    e=E[k];e1=E1[k];n=e['n'];t=D[str(n)]['traps'][0];g=G[n];opts=g.get('bank') or Q[n]['opts']
    ok(f'{k} 選項、正解文字與題庫相同',e['option_text']==opts[L.index(e['opt'])]==e1['option_text'] and e['answer_text']==opts[L.index(ANS[n])])
    ok(f'{k} 上下文段落等於題庫原文',f'【{n}】' in e['context'] and e['context']==g['passage'][e['paragraph']-1])
    ok(f'{k} 現行分類與說明等於題庫',e['current_kind']==t['kind']==e1['current_kind'] and e['current_say']==t['say']==e1['current_say'])
    ok(f'{k} v1 建議原樣保存',e['proposed_kind_v1']==e1['proposed_kind'] and e['proposed_say_v1']==e1['proposed_say'] and e['recommendation_v1']==e1['recommendation'])
    ok(f'{k} 有教師決定紀錄（2026-12-20）',e['teacher_decision'].startswith('2026-12-20'))
    ok(f'{k} 目標為 detail traps[0]',e['target']==f'detail/114.json q.{n}.traps[0]' and t['opt']==e['opt'])
    if k in KEEP:
        same=e['final_kind']==t['kind']==e['current_kind'] and e['final_say']==t['say']==e['current_say']
        ok(f'{k} 保留＝題庫原文逐字（分類與說明）',same and e['decision']=='核准保留')
        RET.append(dict(key=k,kind=t['kind'],say=t['say'],approved_kind=e['final_kind'],approved_say=e['final_say'],kind_equal=e['final_kind']==t['kind'],say_equal=e['final_say']==t['say'],
            bank_say_sha256=hashlib.sha256(t['say'].encode()).hexdigest(),approved_say_sha256=hashlib.sha256(e['final_say'].encode()).hexdigest(),teacher_decision=e['teacher_decision']))
    elif k in V1T:
        ok(f'{k} 與 v1 修訂全文逐字相同、分類不變',e['final_say']==e1['proposed_say']!=e['current_say'] and e['final_kind']==e['current_kind'] and e['decision']=='只改文字')
    elif k in V1K:
        ok(f'{k} 與 v1 修訂全文逐字相同',e['final_say']==e1['proposed_say']!=e['current_say'])
        ok(f'{k} 分類 {e["current_kind"]}→{V1K[k]}（教師指定）',e['final_kind']==V1K[k]==T[k]['kind'] and T[k]['kind_v1_current']==e['current_kind'] and e['decision']=='分類與文字皆改')
        ok(f'{k} 改分類理由逐字為教師理由',e['kind_change_reason']==T[k]['reason'])
    else:
        ok(f'{k} 與教師修訂全文逐字相同',e['final_say']==T[k]['say'] and e['final_say']!=e1['proposed_say'] and e['final_say']!=e['current_say'])
        ok(f'{k} 分類 與上下文相反→語意不合（教師指定）',e['current_kind']=='與上下文相反' and e['final_kind']=='語意不合'==T[k]['kind'])
    if k not in KEEP:
        s=e['final_say']
        ok(f'{k} 無直撇號',"'" not in s);ok(f'{k} 提到選項字',e['option_text'].split()[0].lower() in s.lower());ok(f'{k} 說明為什麼不能選','不能選' in s)
        ok(f'{k} 無絕對化用語',not ABS.search(s),ABS.search(s).group(0) if ABS.search(s) else '')
# 13D 教師修訂中引用的英文片語
full13=' '.join(G[13]['passage'])
for p in ['switch tables','insights and ideas','deepen']: ok(f'13D 引用「{p}」存在於原文',p in full13)
ok('13D 引用「the insights and ideas might ___ and deepen」與原文結構一致',re.search(r'the insights and ideas might 【13】 and deepen',full13) is not None)
ok('18A 承認 aren’t 在文法上可解讀（不判為文法錯誤）','文法上可以' in E['18A']['final_say'])
ok('23D 不以時態不同為理由','時態' not in E['23D']['final_say'])
ok('23D 說明含逗號拼接與過去分詞接受詞兩項結構理由','缺少連接詞' in E['23D']['final_say'] and '過去分詞' in E['23D']['final_say'])
ok('Q31–34 分類維持「表面同主題但接不起來」',all(E[k]['final_kind']==E[k]['current_kind']=='表面同主題但接不起來' for k in ['31A','32B','33D','34C']))
kc0=collections.Counter(e['current_kind'] for e in E.values());kc=collections.Counter(e['final_kind'] for e in E.values())
exp=kc0.copy();exp['與上下文相反']-=1;exp['語意不合']+=1;exp['文法不合']-=1;exp['語意不合']+=1;exp['語意不合']-=1;exp['文法不合']+=1;exp=+exp
ok('分類總數變化只有 13D、18A、23D 三則',dict(kc)==dict(exp) and sum(E[k]['final_kind']!=E[k]['current_kind'] for k in E)==3,str(dict(kc)))
ok('v1→v2 對照 7 則',[d['field'] for d in DF]==['13D','16C','18A','19C','22B','23D','27C'])
ws=P['write_scope']
ok('寫入範圍：說明 7、分類 3、葉節點 10、保留 17',ws['say']==['13D','16C','18A','19C','22B','23D','27C'] and ws['kind']==['13D','18A','23D'] and ws['leaves']==10 and ws['keep']==KEEP)
ok('17 則保留逐字比對全數一致',len(RET)==17 and all(r['kind_equal'] and r['say_equal'] for r in RET))
st=subprocess.run(['git','-C',W,'status','--porcelain','--','.',':!docs/recovery/20261214/proposals/114-11-34-traps/v2'],capture_output=True,text=True).stdout
ok('v2 資料夾以外無修改',st.strip()=='',st)
json.dump(dict(checked_at_commit=HEAD,bank_file='exam-en/detail/114.json',bank_sha256=hashlib.sha256(open(W+'exam-en/detail/114.json','rb').read()).hexdigest(),
  rule='方案甲：教師核准紀錄＋題庫現值與核准版本逐字一致；本檔只是 v2 時點的比對，正式升級仍須在寫入前、提交前與推送後重新比對',
  total=len(RET),equal=sum(r['kind_equal'] and r['say_equal'] for r in RET),items=RET),open('retained-verbatim-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
dc=collections.Counter(e['decision'] for e in E.values())
out=dict(total=len(res),passed=sum(r['ok'] for r in res),checked_at_commit=HEAD,decisions=dict(dc),kinds_current=dict(kc0),kinds_final=dict(kc),
  proposal_sha256=hashlib.sha256(open(F,'rb').read()).hexdigest(),v1_sha256=hashlib.sha256(open(PD+'v1/b114-7b-proposal.json','rb').read()).hexdigest(),checks=res)
json.dump(out,open('integrity-check-v2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(out['passed'],'/',out['total'],dict(dc));print(dict(kc0));print(dict(kc));[print('FAIL',r) for r in res if not r['ok']]
