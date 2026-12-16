# 114 第 38 題：detail traps 新增 A、why 改原文證據版；explain 38 opts 新增 D（來源 commit 582bd2e 的 v2 教師確認稿）；先核對基準
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]
B = '/tmp/claude-0/s/760847939579/scratchpad/rec/'
S = json.load(open(B+'b114-4w/source-v2.json', encoding='utf-8')); PL = json.load(open(B+'b114-4w/plan.json', encoding='utf-8'))['group2']
assert S['version'] == 'v2' and S['approved'] is False
src = {f"{e['n']}{e['L']}": e for e in S['entries']}; Q = S['q38_decisions']
fd = root / 'detail/114.json'; DD = json.loads(fd.read_text(encoding='utf-8')); q = DD['q']['38']
fx = root / 'explain/114.json'; X = json.loads(fx.read_text(encoding='utf-8'))
assert q['ans'] == 'C' and q['traps'] == PL['traps'] and [t['opt'] for t in q['traps']] == ['B'], '易錯 B 基準不符'
assert q['why'] == PL['why'] == Q['why_current'], 'why 基準不符'
assert q.get('clues') == PL['clues'] and list(X['38']['opts']) == PL['opts38'] == ['C', 'B'] and 'D' not in X['38']['opts']
assert Q['trapB_current'] == q['traps'][0]['say'] and src['38A']['target'].startswith('detail/114.json q.38.traps') and src['38D']['target'] == 'explain/114.json /38/opts/D'
if mode == 'apply':
    q['traps'].append({'opt': 'A', 'kind': src['38A']['kind'], 'say': src['38A']['say']})
    q['why'] = Q['why_v2']
    X['38']['opts']['D'] = src['38D']['say']
    fd.write_text(json.dumps(DD, ensure_ascii=False, indent=1), encoding='utf-8'); fx.write_text(json.dumps(X, ensure_ascii=False, indent=1), encoding='utf-8')
print(mode, 'OK')
