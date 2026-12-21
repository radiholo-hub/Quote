#!/usr/bin/env python3
"""
產生 exam-en/approved.js：檢討頁「錯選項說明審核狀態」提示用的教師核准版本。

用法: python3 tools/gen_exam_en_approved.py

- 核准版本只取自教師核准紀錄（docs/recovery/20261214 的各批寫入差異 leafdiff、v2 教師確認稿、
  保留逐字證據），不從題庫讀取，所以重跑本腳本不會把未經核准的題庫文字變成「已核准」。
- 依學生實際看到的文字核對：有分步驟詳解且該選項是易錯選項 → detail traps 的說明 say 與分類 kind；
  其他 → explain opts 的說明（與 app.js wrongSay 相同規則）。
- 同一欄位以時間最晚的一批紀錄為準；同一批內多份紀錄必須一致。
- 某年度所有錯選項都有核准版本且與題庫逐字一致，才寫入該年度；任一則缺漏或不符，該年度不寫入，結束碼 2。
- 執行期 app.js 會再逐則比對 approved.js 與當時載入的題庫（explain.js、detail.js），
  不一致、缺漏或讀取失敗都顯示原有草稿提示；本腳本只是產生與預先檢查。
"""
import json, re, subprocess, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
EN = ROOT / 'exam-en'
REC = ROOT / 'docs/recovery/20261214'
RES = REC / 'results'
PROP = REC / 'proposals'

# 114 年教師核准紀錄，依時間先後；每批可有多份紀錄
LEDGER = {
    114: [
        ('b114-115', [('leafdiff', 'b114-115-leafdiff.json')]),
        ('b114-1', [('leafdiff', 'b114-1-leafdiff.json')]),
        ('b114-2', [('leafdiff', 'b114-2-leafdiff.json')]),
        ('b114-3', [('leafdiff', 'b114-3-leafdiff.json')]),
        ('b114-4a', [('leafdiff', 'b114-4a-leafdiff.json')]),
        ('b114-4b', [('leafdiff', 'b114-4b-leafdiff.json')]),
        ('b114-6', [('leafdiff', 'b114-6-leafdiff.json'), ('v2-b6', '114-35-46/v2/b114-6-proposal-v2.json'),
                    ('retained', 'b114-6-retained-approval.json')]),
        ('b114-7a', [('leafdiff', 'b114-7a-leafdiff.json'), ('v2-b7a', '114-1-10/v2/b114-7a-proposal-v2.json'),
                     ('retained', 'b114-7a-retained-approval.json')]),
        ('b114-7b', [('leafdiff', 'b114-7b-leafdiff.json'), ('v2-b7b', '114-11-34-traps/v2/b114-7b-proposal-v2.json'),
                     ('retained', 'b114-7b-retained-approval.json')]),
    ],
}


def load(p):
    return json.loads(pathlib.Path(p).read_text(encoding='utf-8'))


def records(year, kind, f, detail):
    """回傳 [(n, L, field, value)]；field 為 say 或 kind。"""
    out = []
    if kind == 'leafdiff':
        for r in load(RES / f):
            if not r[0].endswith(f'{year}.json'):
                continue
            m = re.match(r'^/(\d+)/opts/([A-J])$', r[1])
            if r[0].startswith('explain/') and m:
                out.append((int(m.group(1)), m.group(2), 'say', r[3]))
            m = re.match(r'^/q/(\d+)/traps\[(\d+)\]/(say|kind)$', r[1])
            if r[0].startswith('detail/') and m:
                n, i, fld = int(m.group(1)), int(m.group(2)), m.group(3)
                t = detail[str(n)]['traps'][i]
                out.append((n, t['opt'], fld, r[3]))
    elif kind == 'v2-b6':
        P = load(PROP / f)
        for e in P['entries']:
            assert e['decision'].startswith('教師')
            out.append((e['n'], e['L'], 'say', e['say']))
        for r in P['b_review']:
            assert r['decision'].startswith('教師')
            n, L = int(r['key'][:-1]), r['key'][-1]
            out.append((n, L, 'say', r['say_v2']))
            if r['type'] == '易錯說明':
                out.append((n, L, 'kind', r['kind_v2']))
    elif kind == 'v2-b7a':
        for e in load(PROP / f)['entries']:
            out.append((e['n'], e['L'], 'say', e['final']))
    elif kind == 'v2-b7b':
        for e in load(PROP / f)['entries']:
            out.append((e['n'], e['opt'], 'say', e['final_say']))
            out.append((e['n'], e['opt'], 'kind', e['final_kind']))
    elif kind == 'retained':
        for r in load(RES / f)['records']:
            out.append((r['question'], r['option'], 'say', r['approved']['say']))
            if 'kind' in r['approved']:
                out.append((r['question'], r['option'], 'kind', r['approved']['kind']))
    return out


def shown(year, n, L, explain, detail):
    """學生實際看到的錯選說明（與 app.js wrongSay 同規則；本腳本只處理 111–115 第 11–46 題這類有白名單的範圍）。"""
    d = detail.get(str(n))
    x = explain.get(str(n)) or {}
    if not d:
        return dict(src='explain', say=(x.get('opts') or {}).get(L, ''))
    tr = [t for t in d.get('traps', []) if t['opt'] == L]
    if len(tr) > 1:
        return dict(src='trap', say=None, err='同一選項有多則易錯')
    if tr:
        return dict(src='trap', say=tr[0]['say'], kind=tr[0]['kind'])
    return dict(src='explain', say=(x.get('opts') or {}).get(L, ''))


def main():
    data = json.loads(subprocess.run(['node', '-e', "const vm=require('vm'),fs=require('fs');const c={window:{}};vm.createContext(c);"
                                      "vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);process.stdout.write(JSON.stringify(c.window.DATA))",
                                      str(EN / 'data.js')], capture_output=True, text=True, check=True).stdout)
    out, bad = {}, {}
    for year, batches in LEDGER.items():
        explain = load(EN / f'explain/{year}.json')
        detail = load(EN / f'detail/{year}.json')['q']
        # 依時間先後套用；同批內不一致就記錄錯誤
        appr, src, errs = {}, {}, []
        for bname, srcs in batches:
            seen = {}
            for kind, f in srcs:
                for n, L, fld, v in records(year, kind, f, detail):
                    k = (n, L, fld)
                    if k in seen and seen[k] != v:
                        errs.append(f'{n}{L} {fld}：{bname} 內紀錄不一致')
                    seen[k] = v
            for k, v in seen.items():
                appr[k] = v
                src[k] = bname
        paper = [e for e in data if str(e['year']) == str(year)][0]
        items = {}
        for s in paper['sections']:
            for g in s['groups']:
                for q in g['questions']:
                    k = len(g.get('bank') or q.get('opts') or [])
                    for L in 'ABCDEFGHIJ'[:k]:
                        if L == q['ans']:
                            continue
                        n = q['n']
                        cur = shown(year, n, L, explain, detail)
                        a_say = appr.get((n, L, 'say'))
                        if cur.get('err'):
                            errs.append(f"{n}{L}：{cur['err']}")
                            continue
                        if a_say is None:
                            errs.append(f'{n}{L}：沒有核准紀錄')
                            continue
                        if a_say != cur['say']:
                            errs.append(f'{n}{L}：題庫說明與核准版本（{src[(n, L, "say")]}）不一致')
                            continue
                        it = {'say': a_say}
                        if cur['src'] == 'trap':
                            a_kind = appr.get((n, L, 'kind'))
                            if a_kind is None:
                                errs.append(f'{n}{L}：易錯分類沒有核准紀錄')
                                continue
                            if a_kind != cur['kind']:
                                errs.append(f'{n}{L}：易錯分類與核准版本（{src[(n, L, "kind")]}）不一致')
                                continue
                            it['kind'] = a_kind
                        items[f'{n}{L}'] = it
        if errs:
            bad[year] = errs
        else:
            out[str(year)] = {'items': items}
        print(year, '錯選項', len(items) + len(errs), '核准且一致', len(items), '問題', len(errs))
        for e in errs:
            print('  ', e)
    body = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
    (EN / 'approved.js').write_text(
        '/* 由 tools/gen_exam_en_approved.py 產生，請勿手改。錯選項說明的教師核准版本；檢討頁執行時逐則比對題庫，'
        '全部一致才顯示該年度的審核狀態提示，否則顯示原有草稿提示。 */\n'
        'window.APPROVED = ' + body + ';\n', encoding='utf-8')
    sys.exit(2 if bad else 0)


if __name__ == '__main__':
    main()
