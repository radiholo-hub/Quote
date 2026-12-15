# 114 第 26–30 題：新增 36 個 opts（來源 commit 7b006a4 的 v2 教師確認稿）；先核對基準
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]
S = json.load(open('/tmp/claude-0/s/760847939579/scratchpad/rec/b114-3w/source-v2.json', encoding='utf-8'))
PL = json.load(open('/tmp/claude-0/s/760847939579/scratchpad/rec/b114-3w/plan.json', encoding='utf-8'))
assert S['version'] == 'v2' and S['approved'] is False
NEW = {'26':'ABDGHJ','27':'ABDGHIJ','28':'ABCDEFIJ','29':'ABDFGHI','30':'ABCDEFIJ'}
KEEP = ['26F','26I','27F','29E']
fx = root / 'explain/114.json'; X = json.loads(fx.read_text(encoding='utf-8'))
D = json.loads((root / 'detail/114.json').read_text(encoding='utf-8'))['q']
src = {f"{e['n']}{e['L']}": e for e in S['entries']}
assert sorted(src) == sorted([n+L for n, s in NEW.items() for L in s] + KEEP)
for k in KEEP: assert X[k[:2]]['opts'][k[2]] == src[k]['say'], ('定稿不符', k)
for n in NEW:
    assert list(X[n]['opts']) == PL[n]['existing'], ('既有鍵或順序不符', n)
    assert D[n]['traps'] == PL[n]['traps'] and [t['opt'] for t in D[n]['traps']] == [PL[n]['trap']], ('易錯不符', n)
    assert list(NEW[n]) == PL[n]['add']
cnt = 0
for n, s in NEW.items():
    for L in s:
        assert L not in X[n]['opts'], ('欄位已存在', n, L)
        assert src[n+L]['status'].startswith(('教師核准 v1 原文', '教師修訂定稿'))
        if mode == 'apply': X[n]['opts'][L] = src[n+L]['say']
        cnt += 1
if mode == 'apply': fx.write_text(json.dumps(X, ensure_ascii=False, indent=1), encoding='utf-8')
print(mode, cnt, 'fields OK')
