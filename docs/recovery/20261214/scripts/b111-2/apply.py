# 111 第 21–25 題：40 則（v2 定稿）＋ Q25 正解理由；先核對基準
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]
P = '/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/docs/recovery/20261214/proposals/111-21-25/v2/'
E = json.load(open(P + 'b111-2-proposal-v2.json', encoding='utf-8'))['entries']
Q = json.load(open(P + 'q25-why-proposal.json', encoding='utf-8'))
assert len(E) == 40
fx, fd = root / 'explain/111.json', root / 'detail/111.json'
X = json.loads(fx.read_text(encoding='utf-8')); D = json.loads(fd.read_text(encoding='utf-8'))
log = []
for e in E:
    n = str(e['n']); o = X[n].setdefault('opts', {})
    assert e['L'] not in o, ('基準不符：已有內容', n, e['L'])
    assert not any(t['opt'] == e['L'] for t in D['q'][n]['traps'])
    log.append(['explain/111.json', f'{n}/opts/{e["L"]}', None, e['say']])
    if mode == 'apply': o[e['L']] = e['say']
assert D['q']['25']['why'] == Q['old'], '基準不符：Q25 why'
log.append(['detail/111.json', 'q/25/why', Q['old'], Q['new']])
if mode == 'apply':
    D['q']['25']['why'] = Q['new']
    fx.write_text(json.dumps(X, ensure_ascii=False, indent=1), encoding='utf-8')
    fd.write_text(json.dumps(D, ensure_ascii=False, indent=1), encoding='utf-8')
json.dump(log, open('/tmp/claude-0/s/760847939579/scratchpad/rec/b111-2w/plan.json', 'w'), ensure_ascii=False, indent=1)
print(mode, len(log), 'fields OK')
