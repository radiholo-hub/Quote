# 114 第 23 題正解理由單欄修訂：detail/114.json q.23.why「分詞構句」→「獨立主格結構」（教師 2026-12-15 核准全文）
import json, sys, pathlib
root = pathlib.Path(sys.argv[1]); mode = sys.argv[2]
OLD = 'The 10 bells vary in size, each ___ a name:逗號後是分詞構句,each bearing a name 是「每一口各有一個名字」;bear a name 是「帶有名字」。'
NEW = 'The 10 bells vary in size, each ___ a name:逗號後是獨立主格結構,each 是明示的主詞,bearing 是現在分詞,each bearing a name 是「每一口各有一個名字」;bear a name 是「帶有名字」。'
f = root / 'detail/114.json'; D = json.loads(f.read_text(encoding='utf-8'))
q = D['q']['23']
assert q['why'] == OLD, '現值與核准的舊文字不符'
assert q['ans'] == 'B' and [c['text'] for c in q['clues']] == ['The 10 bells vary in size, each', 'a name.'] and [t['opt'] for t in q['traps']] == ['D']
if mode == 'apply':
    q['why'] = NEW; f.write_text(json.dumps(D, ensure_ascii=False, indent=1), encoding='utf-8')
print(mode, 'OK')
