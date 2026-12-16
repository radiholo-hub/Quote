# 114 第 31–34 題：新增 6 欄、替換 2 欄舊簡解（來源 commit 582bd2e 的 v2 教師確認稿）；先核對基準
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]
B = '/tmp/claude-0/s/760847939579/scratchpad/rec/'
S = json.load(open(B+'b114-4w/source-v2.json', encoding='utf-8')); PL = json.load(open(B+'b114-4w/plan.json', encoding='utf-8'))['group1']
CE = json.load(open(B+'gap/ce/114.json', encoding='utf-8'))
assert S['version'] == 'v2' and S['approved'] is False
ADD = ['31B','31C','32A','32D','33B','34A']; REP = ['33C','34D']
fx = root / 'explain/114.json'; X = json.loads(fx.read_text(encoding='utf-8'))
D = json.loads((root / 'detail/114.json').read_text(encoding='utf-8'))['q']
src = {f"{e['n']}{e['L']}": e for e in S['entries']}
for n in ['31','32','33','34']:
    assert list(X[n]['opts']) == PL[n]['existing'], ('既有鍵或順序不符', n)
    assert D[n]['traps'] == PL[n]['trap'], ('易錯不符', n)
for k in ADD: assert k[2] not in X[k[:2]]['opts'], ('欄位已存在', k)
for k in REP: assert X[k[:2]]['opts'][k[2]] == CE[k[:2]]['opts'][k[2]], ('現值不是舊簡解', k)
for k in ADD + REP:
    assert src[k]['status'].startswith(('教師核准 v1 原文', '教師修訂定稿')) and src[k]['target'] == f'explain/114.json /{k[:2]}/opts/{k[2]}'
    if mode == 'apply': X[k[:2]]['opts'][k[2]] = src[k]['say']
if mode == 'apply':
    for n in ['31','32','33','34']: X[n]['opts'] = {L: X[n]['opts'][L] for L in PL[n]['existing'] + sorted(set(X[n]['opts']) - set(PL[n]['existing']))}
    fx.write_text(json.dumps(X, ensure_ascii=False, indent=1), encoding='utf-8')
print(mode, len(ADD), 'add', len(REP), 'replace OK')
