# 114 explain opts 11 則 + 115 八欄：依 12/03 / 12/13 逐字定稿寫入（檢查修改前基準）
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]  # check | apply
P = json.load(open('/tmp/claude-0/s/760847939579/scratchpad/recovery/proposal-114-115-verbatim.json', encoding='utf-8'))
SEL = [0,1,2,4,5,6,7,8,9,10,11] + [12,13,14,15,16,17,18,19]   # 排除 3(114 Q38 A)、20(115 bank A)
def loc(e):
    y = e['year']; p = e['path']
    if p.startswith('explain/'):
        f = f'explain/{y}.json'; rest = p.split(' ', 1)[1].strip('/').split('/')
        return f, rest                         # ['26','opts','I'] or ['33','key']
    if p.startswith('detail/'):
        f = f'detail/{y}.json'; rest = p.split(' ', 1)[1].strip('/').split('/')
        assert rest[0] == 'questions'; return f, ['q'] + rest[1:]
    if p.startswith('translate/'):
        f = f'translate/{y}.json'; s = p.split(' ', 1)[1].strip('/')   # passage/21[1]
        a, b = s.split('/'); g, i = b[:-1].split('['); return f, [a, g, int(i)]
    raise ValueError(p)
def walk(o, ks):
    for k in ks[:-1]:
        o = o[int(k) if isinstance(o, list) else k]
    return o, (int(ks[-1]) if isinstance(o, list) else ks[-1])
docs = {}; rows = []
for i in SEL:
    e = P[i]; f, ks = loc(e)
    if f not in docs: docs[f] = json.loads((root / f).read_text(encoding='utf-8'))
    par, k = walk(docs[f], ks)
    have = par[k] if (isinstance(par, list) or k in par) else None
    expect = e['cur']
    ok = (have if have is not None else '') == expect
    rows.append((i, e['year'], e['q'], e.get('opt',''), f, '/'.join(map(str, ks)), ok, have is None))
    assert ok, ('基準不符', i, f, ks, have, expect)
    if mode == 'apply': par[k] = e['new']
for r in rows: print(r)
if mode == 'apply':
    for f, o in docs.items(): (root / f).write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding='utf-8')
    print('written', list(docs))
