"""30 天路線的付費題目（第二批，方案 2，Lo 2026-12-26 核准）：

  python3 score-rescue/tools/split_plan.py            拆分：公開頁換成佔位，內容寫到 private/plan.json
  python3 score-rescue/tools/split_plan.py --restore  還原：把 private/plan.json 合併回公開頁（回到拆分前）
  python3 score-rescue/tools/split_plan.py --check    只檢查：公開頁已拆分、plan.json 與佔位一一對應

搬到私有檔（score-rescue/private/plan.json → 上傳到 Supabase 私有儲存桶 paid-content，經 paid-content 函式下載）：
  - 重測保留題：題庫 RAW 第 13 欄為 1 的 146 題（只給 Day 14、30 重測用）
  - 付費閱讀題：閱讀題庫 RBANK 每種技巧前 4 篇以外的 20 篇（編號 20～39）
公開頁保留：
  - 442 題共用題庫、模擬試題佔位（見 split_exams.py）、每種技巧前 4 篇閱讀題（共 20 篇）
  - 佔位列保留題號與閱讀題編號：RAW 佔位列 [分類, "\\u0000plan-row-N", [], 0, null, null, 難度, null×5, 1]；
    RBANK 佔位 {"skill": 技巧, "locked": 1}。網頁只用有選項的列與有文章的閱讀題，佔位自動排除。
付費帳號登入後由首頁下載並合併（loadPaidPlan／mergePaidPlan）；登出、換帳號、到期或退款時清除。

第一次執行時從目前的完整首頁抽出內容；之後重跑會以 private/plan.json 為準（不會重複抽出佔位）。
private/ 不進 git，也不進部署輸出（tools/stage_site.sh 會刪除並檢查）。
"""
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = ROOT / 'index.html'
PRIV = ROOT / 'private'
SRC = PRIV / 'plan.json'
FREE_PER_SKILL = 4
EXPECT_ROWS, EXPECT_READING = 146, 20
PH = '\u0000plan-row-'


def find(s, name):
    m = re.search(r'const %s=(\[.*?\]);\n' % name, s, re.S)
    if not m:
        sys.exit('找不到 const %s' % name)
    return json.loads(m.group(1)), m


def put(s, name, value):
    _, m = find(s, name)
    return s[:m.start()] + 'const %s=%s;\n' % (name, json.dumps(value, ensure_ascii=False, separators=(',', ':'))) + s[m.end():]


def is_ph_row(r):
    return isinstance(r[1], str) and r[1].startswith(PH)


def ph_row(i, r):
    return [r[0], PH + str(i), [], 0, None, None, r[6], None, None, None, None, None, 1]


def extract(raw, rb):
    rows = {str(i): r for i, r in enumerate(raw) if len(r) > 12 and r[12] == 1 and not is_ph_row(r)}
    count, reading = {}, {}
    for i, r in enumerate(rb):
        k = r['skill']
        count[k] = count.get(k, 0) + 1
        if count[k] > FREE_PER_SKILL:
            reading[str(i)] = r
    if len(rows) != EXPECT_ROWS or len(reading) != EXPECT_READING:
        sys.exit('題數不符：保留題 %d（應為 %d）、付費閱讀 %d（應為 %d）' % (len(rows), EXPECT_ROWS, len(reading), EXPECT_READING))
    return {'v': 1, 'rows': rows, 'reading': reading}


def digest(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def split():
    s = PAGE.read_text(encoding='utf-8')
    raw, _ = find(s, 'RAW')
    rb, _ = find(s, 'RBANK')
    already = any(is_ph_row(r) for r in raw)
    if already:
        if not SRC.exists():
            sys.exit('公開頁已拆分，但找不到 private/plan.json：請先取得私有檔')
        d = json.loads(SRC.read_text(encoding='utf-8'))
    else:
        d = extract(raw, rb)
        PRIV.mkdir(exist_ok=True)
        SRC.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    for k, r in d['rows'].items():
        raw[int(k)] = ph_row(int(k), r)
    for k, r in d['reading'].items():
        rb[int(k)] = {'skill': r['skill'], 'locked': 1}
    s = put(put(s, 'RAW', raw), 'RBANK', rb)
    PAGE.write_text(s, encoding='utf-8')
    check()
    print('拆分完成：保留題 %d、付費閱讀 %d；plan.json sha256 %s' % (len(d['rows']), len(d['reading']),
          hashlib.sha256(SRC.read_bytes()).hexdigest()))


def restore():
    s = PAGE.read_text(encoding='utf-8')
    d = json.loads(SRC.read_text(encoding='utf-8'))
    raw, _ = find(s, 'RAW')
    rb, _ = find(s, 'RBANK')
    for k, r in d['rows'].items():
        assert is_ph_row(raw[int(k)]), k
        raw[int(k)] = r
    for k, r in d['reading'].items():
        assert rb[int(k)].get('locked') == 1, k
        rb[int(k)] = r
    PAGE.write_text(put(put(s, 'RAW', raw), 'RBANK', rb), encoding='utf-8')
    print('已還原：保留題 %d、付費閱讀 %d' % (len(d['rows']), len(d['reading'])))


def check():
    s = PAGE.read_text(encoding='utf-8')
    raw, _ = find(s, 'RAW')
    rb, _ = find(s, 'RBANK')
    ph = [i for i, r in enumerate(raw) if is_ph_row(r)]
    locked = [i for i, r in enumerate(rb) if r.get('locked') == 1]
    assert len(ph) == EXPECT_ROWS and len(locked) == EXPECT_READING, (len(ph), len(locked))
    assert all(raw[i][1] == PH + str(i) and raw[i][2] == [] and raw[i][12] == 1 for i in ph)
    assert all(set(rb[i]) == {'skill', 'locked'} for i in locked)
    free = {}
    for r in rb:
        if 'passages' in r:
            free[r['skill']] = free.get(r['skill'], 0) + 1
    assert set(free.values()) == {FREE_PER_SKILL} and len(free) == 5, free
    if SRC.exists():
        d = json.loads(SRC.read_text(encoding='utf-8'))
        assert sorted(map(int, d['rows'])) == ph and sorted(map(int, d['reading'])) == locked
        for k, r in d['rows'].items():
            assert r[0] == raw[int(k)][0] and r[6] == raw[int(k)][6] and r[12] == 1 and r[2], k
        for k, r in d['reading'].items():
            assert r['skill'] == rb[int(k)]['skill'] and r.get('passages'), k
        for k, r in d['rows'].items():   # 私有題目的題幹不得出現在公開頁
            assert json.dumps(r[1], ensure_ascii=False)[1:-1] not in s, k
        for k, r in d['reading'].items():
            assert json.dumps(r['q'], ensure_ascii=False)[1:-1] not in s, k
    print('檢查通過：佔位 %d、閱讀佔位 %d、每種技巧公開 %d 篇' % (len(ph), len(locked), FREE_PER_SKILL))


if __name__ == '__main__':
    arg = sys.argv[1] if len(sys.argv) > 1 else ''
    {'': split, '--restore': restore, '--check': check}.get(arg, lambda: sys.exit('用法：split_plan.py [--restore|--check]'))()
