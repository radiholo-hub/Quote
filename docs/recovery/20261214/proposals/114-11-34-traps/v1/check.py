# 第七批 B v1 提案完整性檢查（只讀）
import json,re,subprocess,hashlib,collections,csv
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/';SW='/tmp/claude-0/s/760847939579/scratchpad/rec/b7w/'
F='b114-7b-proposal.json';P=json.load(open(F,encoding='utf-8'))
DATA=json.loads(subprocess.run(['node','-e',"const vm=require('vm'),fs=require('fs');const c={window:{}};vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);process.stdout.write(JSON.stringify(c.window.DATA))",W+'exam-en/data.js'],capture_output=True,text=True).stdout)
D=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q']
Q={};G={}
for e in DATA:
    if str(e['year'])!='114':continue
    for s in e['sections']:
        for g in s['groups']:
            for q in g['questions']:
                if 11<=q['n']<=34:Q[q['n']]=q;G[q['n']]=g
SWEEP={vp:json.load(open(SW+f'N1-{vp}.json'))['res'] for vp in ('phone','desktop')}
GAP=[x for x in csv.DictReader(open(SW+'gapout/gap-rows.csv',encoding='utf-8-sig')) if x['year']=='114' and x['evidence_level'][0]=='B']
res=[];ok=lambda n,c,i='':res.append(dict(check=n,ok=bool(c),info=i))
ok('notice',P['notice']=='教師審查提案，尚未核准，禁止直接套用題庫');ok('approved=false',P['approved'] is False);ok('version v1',P['version']=='v1')
ok('基準 commit c0b5ec3',P['base_commit']=='c0b5ec387867649196fd8d5704d9cf3e1299c56f')
E={e['key']:e for e in P['entries']}
need={f"{n}{D[str(n)]['traps'][0]['opt']}" for n in range(11,35)}
ok('涵蓋 24 則易錯（每題一則）',set(E)==need and len(E)==24 and all(len(D[str(n)]['traps'])==1 for n in range(11,35)))
ok('114 年剩餘 B 級正好是這 24 則',{x['key'][4:] for x in GAP}==need and len(GAP)==24,str({x['key'][4:] for x in GAP}^need))
ANS={11:'B',12:'B',13:'A',14:'C',15:'D',16:'D',17:'C',18:'C',19:'B',20:'A',21:'I',22:'A',23:'B',24:'F',25:'D',26:'C',27:'E',28:'G',29:'J',30:'H',31:'D',32:'C',33:'A',34:'B'}
L='ABCDEFGHIJ'
for n in range(11,35): ok(f'{n} 正解 {ANS[n]}',Q[n]['ans']==ANS[n]==D[str(n)]['ans'])
ABS=re.compile(r'所有.{0,8}都不能|一定不能|絕對|永遠不|從不|不用 \w+ 來|不接 to|不能用 be')
EX={'a pipe burst','burst into tears','take risks','have a bearing on','reference to','the poor','the faithful','fall silent','fall asleep'}
CATS={'核准保留','只改分類','只改文字','分類與文字皆改'}
for k in sorted(E,key=lambda k:E[k]['n']):
    e=E[k];n=e['n'];t=D[str(n)]['traps'][0];g=G[n];opts=g.get('bank') or Q[n]['opts']
    ok(f'{k} 選項與正解文字與題庫相同',e['option_text']==opts[L.index(e['opt'])] and e['answer_text']==opts[L.index(ANS[n])] and e['opt']!=ANS[n])
    ok(f'{k} 上下文段落含空格',f'【{n}】' in e['context'] and e['context']==g['passage'][e['paragraph']-1])
    ok(f'{k} 現行分類與說明等於題庫',e['current_kind']==t['kind'] and e['current_say']==t['say'])
    for vp in ('phone','desktop'):ok(f'{k} 學生頁（{vp}）「你選擇」等於題庫說明',SWEEP[vp][f'114-{k}']['mine']==[f'你選擇 ({e["opt"]}):'+t['say']])
    r=e['recommendation'];ok(f'{k} 建議類別有效',r in CATS)
    sk=e['proposed_kind']==e['current_kind'];ss=e['proposed_say']==e['current_say']
    ok(f'{k} 建議類別與實際變動一致',{'核准保留':sk and ss,'只改分類':(not sk) and ss,'只改文字':sk and not ss,'分類與文字皆改':(not sk) and (not ss)}[r])
    ok(f'{k} 有審查理由',len(e['reason'])>=15)
    if not ss:
        s=e['proposed_say']
        ok(f'{k} 新說明無直撇號',"'" not in s);ok(f'{k} 新說明無絕對化用語',not ABS.search(s),ABS.search(s).group(0) if ABS.search(s) else '')
        ok(f'{k} 新說明提到選項字',e['option_text'].split()[0].lower().replace('’',"'") in s.lower().replace('’',"'"))
        ok(f'{k} 新說明說明為什麼不能選','不能選' in s)
        full=' '.join(g['passage'])
        # 允許來源：空格換成 ___ 的原文、所有空格填入正解的原文、本題空格填入此選項（其他空格填正解）的原文、選項
        src=re.sub(r'【\d+】','___',full)+' '+re.sub(r'【(\d+)】',lambda x:(G[int(x.group(1))].get('bank') or Q[int(x.group(1))]['opts'])[L.index(ANS[int(x.group(1))])],full)+' '+' '.join(opts)
        for m in range(11,35):
            if f'【{m}】' in full:
                ob=G[m].get('bank') or Q[m]['opts']
                src+=' '+re.sub(r'【(\d+)】',lambda x:ob[L.index(e['opt'])] if int(x.group(1))==n else (G[int(x.group(1))].get('bank') or Q[int(x.group(1))]['opts'])[L.index(ANS[int(x.group(1))])],full)
        eng=[x.strip() for x in re.findall(r'[A-Za-z][A-Za-z’\-, _]{6,}[A-Za-z_]',s) if ' ' in x.strip()]
        bad=[x for x in eng if x.lower() not in src.lower() and x not in EX and not any(x in y or y in x for y in EX)]
        ok(f'{k} 新說明英文片語來自原文、選項或列為用法示例',not bad,str(bad))
ok('18A 分類改為語意不合，且說明承認文法可成立',E['18A']['proposed_kind']=='語意不合' and E['18A']['current_kind']=='文法不合' and '文法上可以' in E['18A']['proposed_say'])
ok('23D 不以時態不同作為理由','時態' not in E['23D']['proposed_say'])
ok('exam-en 未修改',subprocess.run(['git','-C',W,'diff','--quiet','HEAD','--','exam-en'],capture_output=True).returncode==0)
st=subprocess.run(['git','-C',W,'status','--porcelain','--','.',':!docs/recovery/20261214/proposals/114-11-34-traps/v1'],capture_output=True,text=True).stdout
ok('提案資料夾以外無修改',st.strip()=='',st)
rc=collections.Counter(e['recommendation'] for e in E.values())
kc_cur=collections.Counter(e['current_kind'] for e in E.values());kc_new=collections.Counter(e['proposed_kind'] for e in E.values())
out=dict(total=len(res),passed=sum(r['ok'] for r in res),recommendations=dict(rc),kinds_current=dict(kc_cur),kinds_proposed=dict(kc_new),
  proposal_sha256=hashlib.sha256(open(F,'rb').read()).hexdigest(),checks=res)
json.dump(out,open('integrity-check.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(out['passed'],'/',out['total'],dict(rc));print(dict(kc_new));[print('FAIL',r) for r in res if not r['ok']]
