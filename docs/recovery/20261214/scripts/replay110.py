import json,re,sys,copy
P='/tmp/claude-0/s/760847939579/scratchpad/recovery/pack/既有上傳附件/'
G=json.load(open('/tmp/claude-0/s/760847939579/scratchpad/recovery/built1130/globals.json'))
st={'explain':copy.deepcopy(G['EXPLAIN']['110']),'detail':copy.deepcopy(G['DETAIL']['110']),'translate':copy.deepcopy(G['TRANS']['110'])}
def cells(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]
def norm(s): return s.replace('<br>','\n')
def rows(fn,start_hdr):
    L=open(P+fn,encoding='utf8').read().split('\n');out=[];on=False
    for i,l in enumerate(L):
        if l.startswith(start_hdr): on=True;continue
        if on:
            if l.startswith('|---'):continue
            if not l.startswith('|'): on=False;continue
            out.append((i+1,cells(l)))
    return out
res=[]
def apply(src,label,obj,key,old,new):
    cur=obj.get(key) if isinstance(obj,dict) else (obj[key] if key<len(obj) else None)
    if old in ('（無）',) : old=None
    if cur==new: s='已是新文字'
    elif cur==old: obj[key]=new; s='舊文字吻合→已套用'
    else: s='不吻合'
    res.append((src,label,s,cur if s=='不吻合' else ''))
# stage4 batches: opts
for fn,hdr in [('110-第四階段-第一批-寫入紀錄-20261208.md','| 題號 | 選項 | 修改前（'),
               ('110-第四階段-第二批-寫入紀錄-20261208.md','| 題號 | 選項 | 修改前 |'),
               ('110-第四階段-第二批-寫入紀錄-20261208.md','| 題號 | 選項 | 舊資料'),
               ('110-第四階段-第三批-寫入紀錄-20261208.md','| 題號 | 選項 | 舊資料'),
               ('110-第四階段-第四批-寫入紀錄-20261208.md','| 題號 | 選項 | 舊資料'),
               ('110-第四階段-結案紀錄-20261209.md','| 選項 | 寫入前')]:
    for ln,c in rows(fn,hdr):
        if hdr.startswith('| 選項'): q,o,old,new='49',c[0],c[1],c[2]
        else: q,o,old,new=c[0],c[1],c[2],c[3]
        apply(fn[:12]+':'+str(ln),f'explain {q}/opts/{o}',st['explain'][q]['opts'],o,norm(old),norm(new))
json.dump(res,open('/tmp/claude-0/s/760847939579/scratchpad/rec/r110a.json','w'),ensure_ascii=False,indent=1)
from collections import Counter
print(Counter((r[0].split(':')[0],r[2]) for r in res))
for r in res:
    if r[2]=='不吻合': print(r[0],r[1],'| 現值:',str(r[3])[:120])
json.dump(st,open('/tmp/claude-0/s/760847939579/scratchpad/rec/st110.json','w'),ensure_ascii=False)
# ---- part 2 (applied on top; order: Q40C refine came after batch3, before batch4 — independent field so order-insensitive here)
def apply2(src,label,container,key,old,new):
    apply(src,label,container,key,old,new)
st['explain']['40']['opts']  # exists
apply2('第四批§一','explain 40/opts/C (Q40C精修)',st['explain']['40']['opts'],'C',
 'point to 是動詞片語，後面直接接受詞（point to an injury），不會再接 for；try to point to for exercise 結構不成立。這裡要的是 make time for exercise（撥出時間運動）。',
 'point to 是「指向、表示」，其中 to 是介系詞，後面通常接所指的事物。填入本句會變成 try to point to for exercise，缺少適當的指向對象，也無法表達「撥出時間運動」。因此選 make time，形成 make time for exercise。')
R=rows('110-第四階段-結案紀錄-20261209.md','| 位置 | 修改前')
def sub_once(src,label,container,key,old,new):
    cur=container[key]
    if isinstance(cur,str) and cur==new: s='已是新文字'
    elif cur==old: container[key]=new; s='舊文字吻合→已套用'
    else: s='不吻合'
    res.append((src,label,s,'' if s!='不吻合' else cur))
for ln,c in R:
    pos,old,new=c[0],norm(c[1]),norm(c[2])
    if pos.startswith('Q41 正解'): sub_once('結案§二','detail 41/why',st['detail']['q']['41'],'why',old,new)
    elif pos.startswith('Q41 舊'): sub_once('結案§二','explain 41/key',st['explain']['41'],'key',old,new)
    elif pos.startswith('Q42'):
        v=st['explain']['42']['vocab'];i=[k for k,x in enumerate(v) if x[0]=='husk']
        if i: sub_once('結案§二','explain 42/vocab husk',v[i[0]],1,old,new)
        else: res.append(('結案§二','explain 42/vocab husk','找不到husk',str(v)))
    elif pos.startswith('Q53'):
        p=st['translate']['passage']['53'];i=[k for k,x in enumerate(p) if x==old or x==new]
        if i: sub_once('結案§二',f'translate passage/53[{i[0]}]',p,i[0],old,new)
        else: res.append(('結案§二','translate passage/53','不吻合',str(p)[:300]))
# stage 2
R=rows('110-第二階段-寫入紀錄-20261210.md','| # | 欄位')
for ln,c in R:
    f,old,new=c[1],norm(c[2]),norm(c[3])
    m=re.search(r'(detail|explain|translate) (/[A-Za-z0-9_/\[\]]+)',f)
    kind,path=m.group(1),m.group(2)
    parts=[p for p in re.split(r'/',path) if p]
    o=st[kind]
    if kind=='detail': parts=['q']+parts[1:]   # /questions/N -> q.N
    toks=[]
    for p in parts:
        mm=re.match(r'^(\w+)((?:\[\d+\])*)$',p)
        toks.append(mm.group(1)); toks+= [int(x) for x in re.findall(r'\[(\d+)\]',mm.group(2))]
    for t in toks[:-1]:
        o=o[t] if not isinstance(o,list) else o[int(t)]
    last=toks[-1]
    if kind=='detail' and 'traps' in toks and isinstance(last,int):   # kind+say in one cell: 〔kind〕say
        mo=re.match(r'〔(.*?)〕(.*)',old,re.S);mn=re.match(r'〔(.*?)〕(.*)',new,re.S)
        sub_once('第二階段#'+c[0],f+' kind',o[last],'kind',mo.group(1),mn.group(1)) if mo else None
        sub_once('第二階段#'+c[0],f+' say',o[last],'say',mo.group(2) if mo else old,mn.group(2) if mn else new)
    elif kind=='translate':
        cur=o[last]
        if cur==new: res.append(('第二階段#'+c[0],f,'已是新文字',''))
        elif cur==old: o[last]=new;res.append(('第二階段#'+c[0],f,'舊文字吻合→已套用',''))
        else: res.append(('第二階段#'+c[0],f,'不吻合',cur[:200]))
    else:
        sub_once('第二階段#'+c[0],f,o,last,old,new)
from collections import Counter
print(Counter((r[0].split(':')[0][:8],r[2]) for r in res))
for r in res:
    if r[2]!='舊文字吻合→已套用': print('!!',r[0],r[1],r[2],'| 現值:',str(r[3])[:300])
json.dump(st,open('/tmp/claude-0/s/760847939579/scratchpad/rec/st110.json','w'),ensure_ascii=False)
json.dump(res,open('/tmp/claude-0/s/760847939579/scratchpad/rec/r110a.json','w'),ensure_ascii=False,indent=1)
