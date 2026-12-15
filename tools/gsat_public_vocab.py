#!/usr/bin/env python3
"""公開網站用的 gsat/data/ 單字相關資料投影（P2-A）。stage_site.sh 會在複製 gsat/ 之後呼叫。

gsat/data/ 原本整個資料夾原樣公開，沒有任何草稿篩選。這支工具讓 vocab.js、ext_practice.js、audio_manifest.js 在進入公開輸出前
先通過 fail-closed 檢查（規則見 tools/gsat_vocab_signoff.py），並把允許存在的內部審核欄位剝除：
  vocab.js         legacy 內容必須與基準快照完全相同；新詞條／片語必須 reviewed 且有獨立簽核；字族只能含公開詞條。
  ext_practice.js  目前必須與 legacy 的 20 題完全相同（新增或修改任何一題＝新教材，需另案簽核，不會因 targets 指向公開詞條而取得公開資格）。
  audio_manifest.js 每一筆要嘛與 legacy 項目相同，要嘛是「由公開詞條的公開文字推得」的新項目；text 被換成別的文字、引用未公開或未知的 ref 一律拒絕。
正常情況（沒有新詞條）輸出與原檔逐位元組相同。
不含任何考題文字；錯誤訊息只列 id 與雜湊，不印出被拒絕的原文。

用法：python3 tools/gsat_public_vocab.py project <來源 gsat/data> <輸出 gsat/data> [--root <repo 根目錄>]   檢查並寫出公開版（輸出資料夾必須已存在）
      python3 tools/gsat_public_vocab.py check [--root <repo 根目錄>]                                       只檢查來源（不寫檔）
      python3 tools/gsat_public_vocab.py check-site <公開輸出的 gsat/> [--emergency]                        檢查公開輸出（--emergency＝GSAT_PUBLISH_EXAMS=0 的空殼模式）"""
import argparse, json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gsat_vocab_signoff as S

ROOT = S.ROOT
EXT_KEYS = ('id', 'forQuestion', 'type', 'targets', 'q', 'options', 'answer', 'explain', 'status')
MAN_KEYS = ('hash', 'kind', 'text', 'rate', 'file', 'refs', 'speak')
KINDS = ('word', 'phrase', 'sentence', 'passage')
HEX = re.compile(r'^[0-9a-f]+$')


def ext_problems(items, snap, public_words):
    out = []
    if not isinstance(items, list):
        return ['ext_practice.js：必須是陣列']
    ids = []
    for it in items:
        rid = it.get('id') if isinstance(it, dict) else None
        ids.append(rid)
        if not isinstance(it, dict) or set(it) - set(EXT_KEYS):
            out.append(f'ext_practice {rid}：結構不符或有未知欄位'); continue
        for t in it.get('targets', []):
            if t not in public_words:
                out.append(f'ext_practice {rid}：target {t} 不是公開詞條')
        if S.sha(it) != snap['extPracticeItems'].get(rid):
            out.append(f'ext_practice {rid}：不是 legacy 的內容（新增或修改延伸練習＝新教材，需另案簽核）')
    for rid in snap['extPracticeItems']:
        if rid not in ids:
            out.append(f'ext_practice：legacy 題 {rid} 不見了')
    if len(set(ids)) != len(ids):
        out.append('ext_practice：id 重複')
    return out


def allowed_texts(ref, vocab, public_words, public_phrases):
    """某個 ref 在公開資料下允許朗讀的 {文字: kind}。None＝ref 不合法。"""
    if ref.startswith('phrase:'):
        pid = ref[7:]
        return {vocab['phrases'][pid]['t']: 'phrase'} if pid in public_phrases else None
    if ref.startswith('mock:'):
        return {}                                   # 原創模擬題文章只能出現在 legacy 項目（見 manifest_problems）
    if ref in public_words:
        e = vocab['entries'][ref]
        d = {e['hw']: 'word'}
        d.update({c['t']: 'phrase' for c in e.get('coll', [])})
        d.update({x['en']: 'sentence' for x in e.get('ex', [])})
        return d
    return None


def manifest_problems(man, snap, vocab, public_words, public_phrases):
    out = []
    if not isinstance(man, dict) or set(man) != {'voice', 'items'} or not isinstance(man['items'], list):
        return ['audio_manifest.js：頂層結構不符']
    if man['voice'] != snap['audioManifest']['voice']:
        out.append('audio_manifest.js：voice 與 legacy 不同')
    legacy = set(snap['audioManifest']['itemSha256'])
    for i, it in enumerate(man['items']):
        tag = f'audio_manifest 第 {i} 筆'
        if not isinstance(it, dict) or set(it) - set(MAN_KEYS) or not {'hash', 'kind', 'text', 'rate', 'file', 'refs'} <= set(it):
            out.append(f'{tag}：結構不符'); continue
        tag += f'（{it["hash"]}）' if isinstance(it['hash'], str) and HEX.match(it['hash']) else ''
        if S.sha(it) in legacy:
            continue                                # 與 legacy 完全相同
        if not (isinstance(it['hash'], str) and HEX.match(it['hash']) and it['file'] == it['hash'] + '.mp3'):
            out.append(f'{tag}：hash／file 不符'); continue
        if it['kind'] not in KINDS or it['rate'] not in ('normal', 'slow') or not isinstance(it['text'], str) or not isinstance(it['refs'], list) or not it['refs'] \
                or not all(isinstance(r, str) for r in it['refs']):
            out.append(f'{tag}：kind／rate／text／refs 不符'); continue
        # 雜湊必須是「該文字依既有規則算出的值」（慢速版為 'slow\n' + 文字），不是任意與 file 互相拼接一致的字串
        t = it['text'].strip()
        if it['hash'] != S.sr_hash(('slow\n' + t) if it['rate'] == 'slow' else t):
            out.append(f'{tag}：hash 不是該朗讀文字依既有規則算出的值'); continue
        sp = S.spoken(t)                                       # speak 只能是縮寫展開（sb./sth.），而且只在需要展開時出現
        if ('speak' in it) != (sp != t) or it.get('speak', sp) != sp or not isinstance(it.get('speak', ''), str):
            out.append(f'{tag}：speak 不符合既有朗讀文字轉換規則'); continue
        # 同一段文字（同雜湊）被新詞條共用時，建置工具會在 legacy 項目後面追加 ref：核心欄位必須與 legacy 相同，且 legacy 的 ref 一個都不能少
        core = S.sha({k: v for k, v in it.items() if k != 'refs'})
        old = set(snap['audioManifest']['cores'].get(core, []))
        if old and not old <= set(it['refs']):
            out.append(f'{tag}：legacy 項目的 ref 被移除或替換'); continue
        for r in it['refs']:
            if r in old:
                continue
            ok = (allowed_texts(r, vocab, public_words, public_phrases) or {}).get(it['text'].strip()) == it['kind'] and it['rate'] == 'normal'
            if not ok:
                out.append(f'{tag}：ref {r[:60]} 未公開、未知，或朗讀文字不是該詞條的公開內容（不印出原文）')
    return out


IDX_META = {'schema': int, 'questions': int, 'units': int, 'years': list, 'entriesIndexed': int, 'scope': str, 'notice': str, 'rules': list}
IDX_ENTRY = {'total': int, 'role': dict, 'answerExact': int, 'answerRecords': int, 'passageUnits': int, 'units': int, 'questions': int,
             'years': list, 'perYear': dict, 'first': (str, type(None)), 'last': (str, type(None)), 'records': list, 'review': list, 'rejected': list}
IDX_ROLE = ('answer', 'distractor', 'stem', 'passage')
IDX_REC = {'y': str, 'u': str, 't': str, 'role': str, 'loc': str, 'c': int, 'f': list, 'r': (str, type(None)), 'k': str, 'qs': list, 'n': int, 'exact': bool, 'reviewed': str}
IDX_REC_REQUIRED = ('y', 'u', 't', 'role', 'loc', 'c', 'f', 'r', 'k')


def _typed(v, t):
    ts = t if isinstance(t, tuple) else (t,)
    return any(type(v) is x for x in ts)                     # type() 比對：bool 不冒充 int


def index_shape_problems(idx):
    """歷屆索引（來源與公開輸出共用）的白名單與型別檢查：只允許既有欄位；未知欄位或型別不符一律拒絕。不檢查次數內容，也不改變統計。"""
    out = []
    if not isinstance(idx, dict) or set(idx) != {'meta', 'entries'}:
        return ['vocab_index.js：頂層結構不符']
    m = idx['meta']
    if not isinstance(m, dict) or set(m) != set(IDX_META) or not all(_typed(m[k], t) for k, t in IDX_META.items() if k in m):
        out.append('vocab_index.meta：欄位或型別不符（只允許既有欄位）')
    elif not (all(isinstance(y, str) for y in m['years']) and all(isinstance(r, str) for r in m['rules'])):
        out.append('vocab_index.meta：years／rules 必須是字串陣列')
    if not isinstance(idx['entries'], dict):
        return out + ['vocab_index.entries 必須是物件']
    for k, e in idx['entries'].items():
        tag = f'vocab_index 詞條 {k}'
        if not isinstance(e, dict) or set(e) != set(IDX_ENTRY):
            out.append(f'{tag}：欄位不符（未知或缺少欄位）'); continue
        for f, t in IDX_ENTRY.items():
            if not _typed(e[f], t):
                out.append(f'{tag}：{f} 型別不符')
        if isinstance(e['role'], dict) and not (set(e['role']) == set(IDX_ROLE) and all(_typed(v, int) for v in e['role'].values())):
            out.append(f'{tag}：role 只允許 answer／distractor／stem／passage 整數')
        if isinstance(e['perYear'], dict) and not all(isinstance(a, str) and _typed(b, int) for a, b in e['perYear'].items()):
            out.append(f'{tag}：perYear 必須是 字串→整數')
        if isinstance(e['years'], list) and not all(isinstance(y, str) for y in e['years']):
            out.append(f'{tag}：years 必須是字串陣列')
        for lst in ('records', 'review', 'rejected'):
            for i, r in enumerate(e[lst] if isinstance(e[lst], list) else []):
                if not isinstance(r, dict) or set(r) - set(IDX_REC) or not set(IDX_REC_REQUIRED) <= set(r):
                    out.append(f'{tag}.{lst}[{i}]：欄位不符（未知或缺少欄位）'); continue
                for f, v in r.items():
                    if not _typed(v, IDX_REC[f]):
                        out.append(f'{tag}.{lst}[{i}]：{f} 型別不符')
                if not all(isinstance(x, str) for x in r['f']) or not all(_typed(x, int) for x in r.get('qs', [])):
                    out.append(f'{tag}.{lst}[{i}]：f／qs 內容型別不符')
    return out


def index_problems(idx, public_words):
    out = []
    if idx is None:
        return out
    out += index_shape_problems(idx)
    if isinstance(idx, dict) and isinstance(idx.get('entries'), dict):
        for k in idx['entries']:
            if k not in public_words:
                out.append(f'vocab_index：詞條 {k} 不是公開詞條（索引不得帶出未公開詞條）')
    return out


def internal_key_hits(obj, path=''):
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in S.STRIP:
                hits.append(f'{path}/{k}')
            hits += internal_key_hits(v, f'{path}/{k}')
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits += internal_key_hits(v, f'{path}[{i}]')
    return hits


def exam_grams(root):
    p = pathlib.Path(root) / 'gsat' / 'exam' / 'exams.js'
    if not p.exists():
        return None
    try:
        return S.exam_ngrams(S.load_js(p, 'EXAMS')[1])
    except ValueError:
        return None


def source_problems(root=ROOT, snap=None, grams='auto', counts=S.LEGACY_COUNTS):
    """檢查來源 repository。回傳 (問題, 公開 vocab 物件或 None, 載入的 ext, 載入的 manifest)。"""
    root = pathlib.Path(root)
    if grams == 'auto':
        grams = exam_grams(root)
    out, pw, pp, vocab = S.vocab_problems(root, snap, grams, counts)
    if vocab is None or any(x.startswith('legacy 基準') for x in out):
        return out, None
    snap = snap or S.load_snapshot(root)
    ext = man = None
    try:
        ext = S.load_js(root / 'gsat' / 'data' / 'ext_practice.js', 'EXT_PRACTICE')[1]
        man = S.load_js(root / 'gsat' / 'data' / 'audio_manifest.js', 'AUDIO_MANIFEST')[1]
    except (ValueError, OSError) as ex:
        return out + [f'資料檔無法嚴格解析：{ex}'], None
    out += ext_problems(ext, snap, pw) + manifest_problems(man, snap, vocab, pw, pp)
    ix = root / 'gsat' / 'exam' / 'vocab_index.js'
    if ix.exists():                                                   # 來源索引也要檢查（不只公開輸出）；合成測試 repo 可以沒有
        try:
            out += index_problems(S.load_js(ix, 'VOCAB_INDEX')[1], pw)
        except ValueError as ex:
            out.append(f'vocab_index.js 無法嚴格解析：{ex}')
    return out, (vocab, pw, pp)


def public_vocab(vocab):
    """公開版 vocab 物件：詞條與片語剝除內部審核欄位，其餘不變。"""
    v = dict(vocab)
    v['entries'] = {k: S.public_form(e) for k, e in vocab['entries'].items()}
    v['phrases'] = {k: S.public_form(e) for k, e in vocab['phrases'].items()}
    return v


def render_vocab(head, vocab):
    return head + 'window.VOCAB = ' + json.dumps(vocab, ensure_ascii=False, indent=1) + ';\n'


def project(src, out, root=ROOT, snap=None, grams='auto', counts=S.LEGACY_COUNTS):
    """檢查並寫出公開版。有任何問題就丟 SystemExit，不寫任何檔案。"""
    src, out, root = pathlib.Path(src), pathlib.Path(out), pathlib.Path(root)
    probs, res = source_problems(root, snap, grams, counts)
    if probs or res is None:
        raise SystemExit('單字資料不可發布：\n' + '\n'.join('  ✗ ' + p for p in probs))
    vocab, _, _ = res
    raw = (src / 'vocab.js').read_text(encoding='utf8')
    head, parsed = S.split_js(raw, 'VOCAB')
    pub = public_vocab(parsed)
    text = raw if pub == parsed else render_vocab(head, pub)           # 沒有需要剝除的欄位時維持原檔逐位元組相同
    (out / 'vocab.js').write_text(text, encoding='utf8')
    for name in ('ext_practice.js', 'audio_manifest.js'):
        (out / name).write_bytes((src / name).read_bytes())
    return text


def safe_shell():
    """緊急關閉模式的六個空殼：直接取用 gsat_public_exams.py 的 SAFE_SHELL（單一來源，不重複定義）。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location('gsat_public_exams', pathlib.Path(__file__).resolve().parent / 'gsat_public_exams.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return dict(m.SAFE_SHELL)


def site_problems(site, emergency=False, snap=None, root=ROOT):
    """檢查公開輸出（<site>＝輸出的 gsat/）：只含公開詞條、沒有內部審核欄位、索引與音檔清單沒有帶出未公開內容。"""
    site = pathlib.Path(site)
    out = []
    snap = snap or S.load_snapshot(root)
    try:
        _, vocab = S.load_js(site / 'data' / 'vocab.js', 'VOCAB')
        _, ext = S.load_js(site / 'data' / 'ext_practice.js', 'EXT_PRACTICE')
        _, man = S.load_js(site / 'data' / 'audio_manifest.js', 'AUDIO_MANIFEST')
    except (ValueError, OSError) as ex:
        return [f'公開輸出的資料檔無法嚴格解析：{ex}']
    pw, pp = set(), set()
    if not S.meta_ok(vocab.get('meta')):
        out.append('公開輸出的 vocab.meta 只允許 schema（=1）與 note（字串）')
    for kind, table, snap_t, pub in (('word', vocab['entries'], snap['entries'], pw), ('phrase', vocab['phrases'], snap['phrases'], pp)):
        for rid, e in table.items():
            if rid in snap_t:
                if S.canonical(e) != S.canonical(snap_t[rid]):
                    out.append(f'公開輸出的 legacy {kind} {rid} 與基準不同')
                else:
                    pub.add(rid)
            else:
                bad = S.schema_problems(kind, e, rid)
                out += bad
                if e.get('status') != 'reviewed':
                    out.append(f'公開輸出含非 legacy 的 {kind} {rid}（status={e.get("status")}）')
                elif not bad:
                    pub.add(rid)
    for k, e in {**vocab['entries'], **vocab['phrases']}.items():
        if any(x in e for x in S.STRIP):
            out.append(f'公開輸出的詞條 {k} 含內部審核欄位')
    for fk, f in vocab['families'].items():
        for m in f['members']:
            if m not in pw:
                out.append(f'公開輸出的字族 {fk} 含未公開詞條 {m}')
    out += ext_problems(ext, snap, pw)
    out += manifest_problems(man, snap, vocab, pw, pp)
    for name, obj in (('vocab.js', vocab), ('ext_practice.js', ext), ('audio_manifest.js', man)):
        out += [f'{name} 含內部審核欄位 {h}' for h in internal_key_hits(obj)]
    vi = site / 'exam' / 'vocab_index.js'
    if vi.exists():
        try:
            _, idx = S.load_js(vi, 'VOCAB_INDEX')
        except ValueError as ex:
            return out + [f'vocab_index.js 無法解析：{ex}']
        out += index_problems(idx, pw)
        out += [f'vocab_index.js 含內部審核欄位 {h}' for h in internal_key_hits(idx)]
        if emergency and idx is not None:
            out.append('緊急關閉模式的 vocab_index.js 必須是空殼（不得含歷屆出現索引）')
    if emergency:
        for n, t in safe_shell().items():
            p = site / 'exam' / n
            if not p.exists() or p.read_text(encoding='utf8') != t:
                out.append(f'緊急關閉模式的 exam/{n} 不是空殼')
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('project'); p.add_argument('src'); p.add_argument('out'); p.add_argument('--root', default=str(ROOT))
    c = sub.add_parser('check'); c.add_argument('--root', default=str(ROOT))
    s = sub.add_parser('check-site'); s.add_argument('site'); s.add_argument('--emergency', action='store_true')
    a = ap.parse_args(argv)
    if a.cmd == 'project':
        project(a.src, a.out, a.root); print('單字資料已通過檢查並寫出公開版'); return 0
    if a.cmd == 'check':
        probs, _ = source_problems(a.root)
        for x in probs: print('✗', x)
        print('通過' if not probs else f'失敗（{len(probs)} 項）'); return 1 if probs else 0
    probs = site_problems(a.site, a.emergency)
    for x in probs: print('✗', x)
    print('公開輸出的單字資料檢查通過' if not probs else f'公開輸出檢查失敗（{len(probs)} 項）')
    return 1 if probs else 0


if __name__ == '__main__':
    sys.exit(main())
