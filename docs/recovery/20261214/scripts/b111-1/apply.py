# 111 第一批 29 則（v3 定稿）＋ U-2（112 Q20B）＋ U-3（113 Q44B）寫入；先核對修改前基準
import json, sys, pathlib, re
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]
B = json.load(open('/tmp/claude-0/s/760847939579/scratchpad/recovery/b111/b111-1.json', encoding='utf-8'))
B = [e for e in B if not (e['n'] == 35 and e['L'] == 'C')]
assert len(B) == 29
KIND = {(16, 'B'): '搭配不當', (31, 'A'): '表面同主題但接不起來', (34, 'C'): '表面同主題但接不起來'}
U = open('/tmp/claude-0/s/760847939579/scratchpad/recovery/docs1213/U1-U2-U3-詳細文字對照-20261213.md', encoding='utf-8').read()
U2 = U[U.index('## U-2'):U.index('## U-3')]; U3 = U[U.index('## U-3'):]
row = lambda f, s: [c.strip() for c in re.search(r'^\| ' + f + r' \|(.*)\|$', s, re.M).group(1).split('|')]
u2k, u2s = row('kind', U2), row('say', U2)
u3 = row('題目翻譯 選項 B', U3)
docs = {f: json.loads((root / f).read_text(encoding='utf-8')) for f in ['explain/111.json', 'detail/112.json', 'translate/113.json']}
log = []
E = docs['explain/111.json']
for e in B:
    n = str(e['n']); cur = E[n].get('opts', {}).get(e['L'])
    log.append(['explain/111.json', f'{n}/opts/{e["L"]}', cur, e['say'], KIND.get((e['n'], e['L']), e['kind'])])
    if mode == 'apply': E[n].setdefault('opts', {})[e['L']] = e['say']
t = docs['detail/112.json']['q']['20']['traps'][0]
assert t['opt'] == 'B' and t['kind'] == u2k[0] and t['say'] == u2s[0], ('U-2 基準不符', t)
log.append(['detail/112.json', 'q/20/traps[0]/kind', t['kind'], u2k[1], ''])
log.append(['detail/112.json', 'q/20/traps[0]/say', t['say'], u2s[1], ''])
o = docs['translate/113.json']['q']['44']['opts']
assert o[1] == u3[0] and u3[1] == '(B) ' + u3[0] or u3[1] == '(B)' + u3[0], ('U-3', o[1], u3)
# U-3 不寫入：11/30 基準的選項翻譯一律不含標籤（app.js 渲染時自動加「(X)」），補上會變成「(B) (B)」。只核對、不寫入。
assert not any(x.startswith('(') for x in o), o
U3_SKIPPED = ['translate/113.json', 'q/44/opts[1]', o[1], u3[1]]
if mode == 'apply':
    t['kind'], t['say'] = u2k[1], u2s[1]
    for f, d in docs.items():
        if f == 'translate/113.json': continue
        (root / f).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
json.dump(log, open('/tmp/claude-0/s/760847939579/scratchpad/rec/b111w/plan.json', 'w'), ensure_ascii=False, indent=1)
for r in log: print(r[0], r[1], '| 修改前:', (r[2] or '（無）')[:30], '| kind:', r[4])
print(mode, len(log), 'fields')
