# 114 第 11–20 題：16 欄寫入（來源 commit 84d517a 的 v2 教師核准版）；先逐欄核對基準
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]
S = json.load(open('/tmp/claude-0/s/760847939579/scratchpad/rec/b114-1w/source-v2.json', encoding='utf-8'))
PL = json.load(open('/tmp/claude-0/s/760847939579/scratchpad/rec/b114-1w/plan.json', encoding='utf-8'))
assert S['version'] == 'v2' and S['approved'] is False and S['approval']['text_approved'] is True
FIELDS = ['11C','11D','12C','12D','13C','14B','14D','15C','16A','16B','17B','17D','18D','19A','19D','20D']
KEEP = ['13B','15A','18B','20B']
fx = root / 'explain/114.json'; X = json.loads(fx.read_text(encoding='utf-8'))
src = {f"{e['n']}{e['L']}": e['say'] for e in S['entries']}; plan = {r['key']: r for r in PL}
assert sorted(src) == sorted(FIELDS + KEEP)
for k in KEEP: assert X[k[:2]]['opts'][k[2]] == src[k], ('不變欄位不符', k)
for k in FIELDS:
    cur = X[k[:2]]['opts'][k[2]]
    assert cur == plan[k]['current'], ('基準不符', k)
    assert plan[k]['target'] == src[k] and cur != src[k]
    if mode == 'apply': X[k[:2]]['opts'][k[2]] = src[k]
if mode == 'apply': fx.write_text(json.dumps(X, ensure_ascii=False, indent=1), encoding='utf-8')
print(mode, len(FIELDS), 'fields OK')
