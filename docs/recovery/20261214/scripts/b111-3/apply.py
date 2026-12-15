# 111 第 26–30 題：40 則（v2 定稿，來源 commit 2129eb9）；先核對基準
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]
E = json.load(open('/tmp/claude-0/s/760847939579/scratchpad/rec/b111-3w/source-v2.json', encoding='utf-8'))
assert E['approved'] is False and E['version'] == 'v2'; E = E['entries']; assert len(E) == 40
fx = root / 'explain/111.json'; X = json.loads(fx.read_text(encoding='utf-8'))
D = json.loads((root / 'detail/111.json').read_text(encoding='utf-8'))
log = []
for e in E:
    n = str(e['n']); assert 26 <= e['n'] <= 30; o = X[n].setdefault('opts', {})
    assert e['L'] not in o, ('基準不符：已有內容', n, e['L'])
    assert not any(t['opt'] == e['L'] for t in D['q'][n]['traps'])
    log.append(['explain/111.json', f'{n}/opts/{e["L"]}', None, e['say'], e['kind']])
    if mode == 'apply': o[e['L']] = e['say']
if mode == 'apply': fx.write_text(json.dumps(X, ensure_ascii=False, indent=1), encoding='utf-8')
json.dump(log, open('/tmp/claude-0/s/760847939579/scratchpad/rec/b111-3w/plan.json', 'w'), ensure_ascii=False, indent=1)
print(mode, len(log), 'fields OK')
