# 111 第 35 題 (C)：老師 2026-12-15 核准文字，只寫 explain/111.json 35/opts/C；先核對基準
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]
S = json.load(open(sys.argv[3], encoding='utf-8'))
assert S['approved'] is True and S['year'] == 111 and S['n'] == 35 and S['L'] == 'C'
fx = root / 'explain/111.json'; X = json.loads(fx.read_text(encoding='utf-8'))
D = json.loads((root / 'detail/111.json').read_text(encoding='utf-8'))
q = X['35']; o = q['opts']
assert set(o) == {'A', 'B'}, ('基準不符', sorted(o))
assert D['q']['35']['ans'] == 'B' and [t['opt'] for t in D['q']['35']['traps']] == ['D']
if mode == 'apply':
    o['C'] = S['say']
    fx.write_text(json.dumps(X, ensure_ascii=False, indent=1), encoding='utf-8')
print(mode, '35/opts/C OK')
