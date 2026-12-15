# 114 第 21–25 題：新增 38 個 opts（來源 commit 213be43 的 v2 教師核准版）；先核對基準
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]
S = json.load(open('/tmp/claude-0/s/760847939579/scratchpad/rec/b114-2w/source-v2.json', encoding='utf-8'))
PL = json.load(open('/tmp/claude-0/s/760847939579/scratchpad/rec/b114-2w/plan.json', encoding='utf-8'))
assert S['version'] == 'v2' and S['approved'] is False
NEW = {'21':'ADEFGHJ','22':'CDEFHIJ','23':'ACEFGHIJ','24':'ABCEGHIJ','25':'ABCEGHIJ'}
KEYS = {int(n): sorted(v) for n, v in PL['existing_opt_keys'].items()}
fx = root / 'explain/114.json'; X = json.loads(fx.read_text(encoding='utf-8'))
D = json.loads((root / 'detail/114.json').read_text(encoding='utf-8'))['q']
src = {f"{e['n']}{e['L']}": e for e in S['entries']}
assert sorted(src) == sorted([n+L for n, s in NEW.items() for L in s] + ['21B', '22G'])
for k in ['21B', '22G']: assert X[k[:2]]['opts'][k[2]] == src[k]['say'], ('定稿不符', k)
for n in range(21, 26):
    assert sorted(X[str(n)]['opts']) == KEYS[n], ('既有鍵不符', n)
    assert D[str(n)]['traps'] == PL['traps'][str(n)], ('易錯不符', n)
cnt = 0
for n, s in NEW.items():
    for L in s:
        assert L not in X[n]['opts'], ('欄位已存在', n, L)
        assert src[n+L]['status'] != '' and not src[n+L]['status'].startswith('12/03')
        if mode == 'apply': X[n]['opts'][L] = src[n+L]['say']
        cnt += 1
if mode == 'apply': fx.write_text(json.dumps(X, ensure_ascii=False, indent=1), encoding='utf-8')
print(mode, cnt, 'fields OK')
