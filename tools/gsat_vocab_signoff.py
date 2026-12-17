#!/usr/bin/env python3
"""單字／片語詞條的「獨立簽核」與 legacy 基準檢查（P2-A）。不含任何考題文字，不執行資料檔內的程式碼。

為什麼需要：gsat/data/ 整個資料夾會原樣進入公開網站，而 repository 是公開的。所以規則是 fail-closed：
  * legacy＝dd95c20 時已公開的 59 個詞條、10 個片語、41 個字族。完整內容固定在
    docs/gsat/vocab-legacy/vocab-legacy-snapshot.json，快照的雜湊寫死在本檔（LEGACY_SNAPSHOT_SHA256）與測試裡，
    另有 run 175 部署成品的 vocab.js 雜湊當外部錨點（LEGACY_VOCAB_JS_SHA256）。不看詞條自己宣告的任何 legacy 欄位，也不需要 git 歷史。
  * 不在快照裡的詞條／片語＝新內容：repository 只接受 status=reviewed 且有有效獨立簽核（docs/gsat/vocab-signoffs/）的；
    草稿、缺簽核、指紋不符、日期或審核者不符，一律失敗。題目的簽核不能代替詞條簽核。
  * 公開欄位用白名單：未知欄位一律拒絕（含巢狀）；reviewer／reviewedAt／reviewNotes／aiFlags 只允許在詞條最上層，公開輸出會剝除。
誠實的限制：repository 內的錨點擋不住「同一個 PR 同時改快照與雜湊常數」，它只讓這種改動出現在 diff；
審查者可用 run 175 成品的雜湊，或選用的 verify-baseline（需要完整 git 歷史）獨立核對。

用法：python3 tools/gsat_vocab_signoff.py check                    檢查 vocab.js、legacy 基準與所有詞條簽核（結束碼 0＝有效）
      python3 tools/gsat_vocab_signoff.py fingerprint word <id>    印出詞條目前的內容指紋（片語用 phrase <id>）
      python3 tools/gsat_vocab_signoff.py draft word <id> --reviewer 姓名 --date YYYY-MM-DD   只印出簽核 JSON，不存檔
      python3 tools/gsat_vocab_signoff.py impact                   列出「legacy 字族新增成員」會影響的既有詞條與已簽核題目
      python3 tools/gsat_vocab_signoff.py verify-baseline --git-sha <sha>   額外核對：用 git 歷史重算快照（審查者用，不是必要檢查）"""
import argparse, datetime, hashlib, json, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
LEGACY_BASE_COMMIT = 'dd95c20e7c9e8ca05ef22a529aadcd9a844005c0'
LEGACY_VOCAB_JS_SHA256 = 'bceec3d15787f1660458291356fec4d2e801a5db41866e1b8edef68ae49d18d9'      # run 175 成品與 dd95c20 的 gsat/data/vocab.js
LEGACY_SNAPSHOT_SHA256 = '1f6f655938f666f6cb114e79415d0097be604bc0e4fb3a1f5c0d210fd99d7104'                                                     # 快照的標準化 JSON 雜湊（見 canonical）
LEGACY_COUNTS = {'entries': 59, 'phrases': 10, 'families': 41}
SNAPSHOT_PATH = 'docs/gsat/vocab-legacy/vocab-legacy-snapshot.json'
INDEX_ROWS_PATH = 'docs/gsat/vocab-legacy/vocab-legacy-index-rows.json'
LEGACY_INDEX_ROWS_SHA256 = '67de40734a37fcabbaeaeb8b374162bc7c19c9e1d92a3fc8d47d10d4cccc7fd3'                                                       # 59 個 legacy 詞條「完整索引資料列」雜湊檔的標準化雜湊（P2-B，獨立於 P2-A 的快照）
SIGNOFF_DIR = 'docs/gsat/vocab-signoffs'

WORD_PUBLIC = ('id', 'hw', 'key', 'pos', 'zh', 'forms', 'amb', 'alsoPos', 'family', 'coll', 'ex', 'note', 'rel', 'full', 'status')
PHRASE_PUBLIC = ('id', 't', 'zh', 'patterns', 'coll', 'ex', 'note', 'status')
STRIP = ('reviewer', 'reviewedAt', 'reviewNotes', 'aiFlags')              # 審核中繼資料：允許存在於詞條最上層，公開輸出剝除；巢狀出現則拒絕
SIGNOFF_KEYS = ('schema', 'kind', 'id', 'fingerprint', 'reviewer', 'reviewedAt', 'method', 'scope', 'notes')
FORBIDDEN_CLAIMS = re.compile(r'逐項人工|逐項審閱|逐條審閱|KK[^，。,.;；]{0,6}(已核對|核對完成|已確認)|已完成音檔試聽|音檔試聽通過|已試聽')
NOT_HUMAN = re.compile(r'AI|Claude|ChatGPT|GPT|助理|assistant', re.I)


# ------------------------------------------------------------------ 嚴格 JSON 載入（拒絕重複鍵與 NaN；不執行任何程式碼）
def _pairs(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f'重複鍵：{k}')
        d[k] = v
    return d


def _const(c):
    raise ValueError(f'不允許的 JSON 常數：{c}')


def strict_json(text):
    return json.loads(text, object_pairs_hook=_pairs, parse_constant=_const)


def split_js(text, var):
    """資料檔格式：開頭只能有註解／空行，接著 `window.<var> = <JSON>;`。回傳 (標頭文字, 資料)；格式不符就丟 ValueError。"""
    m = re.search(r'^window\.' + re.escape(var) + r'\s*=\s*', text, re.M)
    if not m:
        raise ValueError(f'找不到 window.{var} =')
    head = text[:m.start()]
    if any(l.strip() and not l.lstrip().startswith('//') for l in head.splitlines()):
        raise ValueError('資料檔開頭只能是註解')
    body = text[m.end():]
    if not body.rstrip().endswith(';'):
        raise ValueError('資料檔結尾缺少分號')
    return head, strict_json(body.rstrip()[:-1])


def load_js(path, var):
    return split_js(pathlib.Path(path).read_text(encoding='utf8'), var)


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def sha(obj):
    return hashlib.sha256(canonical(obj).encode('utf8')).hexdigest()


def load_snapshot(root=ROOT, pin=None):
    """讀取 legacy 快照並核對固定雜湊；不符就丟 ValueError（不可略過）。"""
    p = pathlib.Path(root) / SNAPSHOT_PATH
    snap = strict_json(p.read_text(encoding='utf8'))
    want = LEGACY_SNAPSHOT_SHA256 if pin is None else pin
    if sha(snap) != want:
        raise ValueError(f'legacy 快照雜湊不符（{sha(snap)[:12]}… ≠ 固定值 {want[:12]}…）：基準被改動')
    return snap


# ------------------------------------------------------------------ 欄位結構（白名單、型別、巢狀）
def _is_str(v):
    return isinstance(v, str) and v.strip() != ''


def _list_of(v, f):
    return isinstance(v, list) and all(f(x) for x in v)


def _obj(v, allowed, required=()):
    return isinstance(v, dict) and set(v) <= set(allowed) and all(k in v and _is_str(v[k]) for k in required) and all(isinstance(x, str) for x in v.values())


def _str(v):
    return isinstance(v, str)                                              # 允許合法空字串（例如沒有補充說明的 note）


def _rel_item(keys):
    return lambda x: isinstance(x, dict) and set(x) == set(keys) and all(_is_str(v) for v in x.values())


WORD_REQUIRED = ('id', 'hw', 'key', 'pos', 'zh', 'forms', 'family', 'status', 'amb', 'alsoPos', 'coll', 'ex', 'note', 'rel', 'full')   # 前端與工具直接使用，必須存在
PHRASE_REQUIRED = ('t', 'zh')


def schema_problems(kind, e, rid):
    """回傳這筆詞條的結構問題清單。kind＝word／phrase。未知欄位（含巢狀）、巢狀的內部審核欄位、型別錯誤、缺少前端必要欄位都算問題。
    單字詞條的欄位契約來自 gsat/learn.js 與 tools（review sheet、index、audio manifest）的實際用法：
      forms 非空字串陣列；amb 物件（可空）；alsoPos、note 字串（可為空字串）；coll／ex 陣列（可空）；full 布林值；
      rel 必須同時有 syn／ant／confusable 三個陣列，syn／ant 項目為 {w, zh}，confusable 項目為 {w, note}。"""
    out = []
    pub = WORD_PUBLIC if kind == 'word' else PHRASE_PUBLIC
    if not isinstance(e, dict):
        return [f'{kind} {rid}：不是物件']
    for k in e:
        if k not in pub and k not in STRIP:
            out.append(f'{kind} {rid}：未知欄位 {k}')
    for k in (WORD_REQUIRED if kind == 'word' else PHRASE_REQUIRED):
        if k not in e:
            out.append(f'{kind} {rid}：缺少必要欄位 {k}')
    if 'id' in e and e['id'] != rid:
        out.append(f'{kind} {rid}：id 與鍵不一致')
    for k in ('id', 'hw', 'key', 'pos', 'zh', 'family', 't', 'status', 'reviewer', 'reviewedAt', 'reviewNotes'):
        if k in e and not _is_str(e[k]):
            out.append(f'{kind} {rid}：{k} 必須是非空字串')
    for k in ('alsoPos', 'note'):
        if k in e and not _str(e[k]):
            out.append(f'{kind} {rid}：{k} 必須是字串（可為空字串）')
    if 'forms' in e and not (_list_of(e['forms'], _is_str) and e['forms']):
        out.append(f'{kind} {rid}：forms 必須是非空字串陣列')
    if 'patterns' in e and not (_list_of(e['patterns'], _is_str) and e['patterns']):
        out.append(f'{kind} {rid}：patterns 必須是非空字串陣列')
    if 'amb' in e and not (isinstance(e['amb'], dict) and all(_is_str(k) and _is_str(v) for k, v in e['amb'].items())):
        out.append(f'{kind} {rid}：amb 必須是 字串→字串')
    if 'coll' in e and not _list_of(e['coll'], lambda c: _obj(c, ('t', 'zh'), ('t', 'zh'))):
        out.append(f'{kind} {rid}：coll 只允許 {{t, zh}}（巢狀未知欄位或內部審核欄位一律拒絕）')
    if 'ex' in e and not _list_of(e['ex'], lambda c: _obj(c, ('en', 'zh'), ('en', 'zh'))):
        out.append(f'{kind} {rid}：ex 只允許 {{en, zh}}')
    if 'full' in e and not isinstance(e['full'], bool):
        out.append(f'{kind} {rid}：full 必須是布林值')
    if 'aiFlags' in e and not _list_of(e['aiFlags'], _is_str):
        out.append(f'{kind} {rid}：aiFlags 必須是字串陣列')
    if 'rel' in e:
        r = e['rel']
        ok = isinstance(r, dict) and set(r) == {'syn', 'ant', 'confusable'} \
            and _list_of(r['syn'], _rel_item(('w', 'zh'))) and _list_of(r['ant'], _rel_item(('w', 'zh'))) and _list_of(r['confusable'], _rel_item(('w', 'note')))
        if not ok:
            out.append(f'{kind} {rid}：rel 必須同時有 syn／ant／confusable 陣列；syn／ant 項目為 {{w, zh}}，confusable 項目為 {{w, note}}')
    return out


def meta_ok(meta):
    return isinstance(meta, dict) and set(meta) == {'schema', 'note'} and meta['schema'] == 1 and type(meta['schema']) is int and _is_str(meta['note'])


def public_form(e):
    """公開輸出的詞條：剝除允許存在的內部審核欄位。"""
    return {k: v for k, v in e.items() if k not in STRIP}


# ------------------------------------------------------------------ 音檔雜湊與朗讀文字規則（與既有工具逐字相同；測試會逐筆比對）
def sr_hash(text):
    """cyrb53（UTF-16 code unit），和 tools/make_score_rescue_audio.py 的 sr_hash 及前端 srHash() 相同。"""
    M = 0xFFFFFFFF
    mul = lambda a, b: (a * b) & M
    h1, h2 = 0xDEADBEEF, 0x41C6CE57
    b = text.encode('utf-16-le')
    for i in range(0, len(b), 2):
        ch = b[i] | (b[i + 1] << 8)
        h1 = mul(h1 ^ ch, 2654435761)
        h2 = mul(h2 ^ ch, 1597334677)
    h1 = mul(h1 ^ (h1 >> 16), 2246822507) ^ mul(h2 ^ (h2 >> 13), 3266489909)
    h2 = mul(h2 ^ (h2 >> 16), 2246822507) ^ mul(h1 ^ (h1 >> 13), 3266489909)
    return format(4294967296 * (h2 & 2097151) + (h1 & M), 'x')


def spoken(text):
    """朗讀用文字：sb. → somebody、sth. → something（和 tools/build_gsat_audio_manifest.py 的 spoken() 相同）。"""
    t = re.sub(r'\bsb\.?(?=\W|$)', 'somebody', text, flags=re.I)
    return re.sub(r'\bsth\.?(?=\W|$)', 'something', t, flags=re.I)


# ------------------------------------------------------------------ P2-B：legacy 判定、索引資料列基準、語境雜湊（純函式；import 時不讀檔）
def legacy_entry_ids(root=ROOT, pin=None):
    """回傳 (legacy 詞條 id 集合, legacy 片語 id 集合)。快照缺少、損壞或雜湊不符就丟 ValueError／OSError，呼叫端必須停止（fail-closed，不退回寬鬆模式）。"""
    snap = load_snapshot(root, pin)
    return frozenset(snap['entries']), frozenset(snap['phrases'])


def ctx_hash(ctx):
    """人工裁定綁定的「語境雜湊」：對明確的 canonical 結構（命中所在的題幹＋選項＋文章，或字庫項目＋字庫＋文章，或文章段落；
    欄位名稱固定、字串空白正規化）算 SHA-256；新詞條的裁定把「完整命中識別碼 k」與來源語境一起放進結構（{'hit': k, 'context': …}），裁定因此只對那一筆命中有效、複製或移置到別的 k 一律失效。結構化而非拼接字串，所以欄位邊界不會產生歧義；原文不存入裁定或公開索引。"""
    def norm(x):
        if isinstance(x, str): return ' '.join(x.split())
        if isinstance(x, (list, tuple)): return [norm(i) for i in x]
        if isinstance(x, dict): return {str(k): norm(v) for k, v in x.items()}
        return x
    return hashlib.sha256(('ctx/3\n' + canonical(norm(ctx))).encode('utf8')).hexdigest()


def index_row_sha(row):
    return sha(row)


def load_index_rows(root=ROOT, pin=None):
    """讀取 legacy 索引資料列基準並核對固定雜湊；不符丟 ValueError。"""
    obj = strict_json((pathlib.Path(root) / INDEX_ROWS_PATH).read_text(encoding='utf8'))
    want = LEGACY_INDEX_ROWS_SHA256 if pin is None else pin
    if sha(obj) != want:
        raise ValueError('legacy 索引資料列基準雜湊不符：基準被改動')
    return obj


def legacy_index_problems(index, rows_obj, legacy_ids):
    """索引裡 legacy 詞條的完整資料列（不只是統計數字）必須與基準雜湊逐筆相同。"""
    out = []
    rows = rows_obj['rows']
    if set(rows) != set(legacy_ids):
        out.append('legacy 索引資料列基準的詞條集合與 legacy 快照不一致')
    ents = index.get('entries', {}) if isinstance(index, dict) else {}
    for eid in sorted(legacy_ids):
        if eid not in ents:
            out.append(f'legacy 詞條 {eid} 的索引資料列不見了')
        elif index_row_sha(ents[eid]) != rows.get(eid):
            out.append(f'legacy 詞條 {eid} 的索引資料列與基準不同（既有歷屆紀錄與統計不得改變）')
    return out


# ------------------------------------------------------------------ 內容指紋與簽核
def fingerprint(kind, rid, vocab):
    """內容指紋＝公開欄位（排除 status 與內部審核欄位，所以 draft→reviewed 的狀態轉換不會改變指紋）加上公開的字族成員 id。
    狀態本身由 check 獨立驗證：排除 status 不代表放行未核准內容。"""
    if kind == 'word':
        e = vocab['entries'][rid]
        fam = vocab['families'].get(e.get('family'))
        body = {'kind': 'word', 'entry': {k: v for k, v in public_form(e).items() if k != 'status'},
                'family': {'root': fam.get('root'), 'members': list(fam.get('members', []))} if fam else None}
    else:
        body = {'kind': 'phrase', 'phrase': {k: v for k, v in public_form(vocab['phrases'][rid]).items() if k != 'status'}}
    return sha(body)


def signoff_path(root, kind, rid):
    return pathlib.Path(root) / SIGNOFF_DIR / f'{kind}-{rid}.json'


def signoff_problems(rec, kind, rid, entry, vocab):
    out = []
    tag = f'{kind} {rid} 簽核'
    if not isinstance(rec, dict):
        return [f'{tag}：不是物件']
    for k in rec:
        if k not in SIGNOFF_KEYS:
            out.append(f'{tag}：未知欄位 {k}')
    if rec.get('schema') != 1 or rec.get('kind') != kind or rec.get('id') != rid:
        out.append(f'{tag}：schema／kind／id 不符')
    rv, rd = rec.get('reviewer'), rec.get('reviewedAt')
    if not _is_str(rv) or NOT_HUMAN.search(rv):
        out.append(f'{tag}：reviewer 必須是人（不可為空或 AI）')
    try:
        if not (isinstance(rd, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', rd)):
            raise ValueError
        datetime.date.fromisoformat(rd)
    except ValueError:
        out.append(f'{tag}：reviewedAt 必須是 YYYY-MM-DD 的有效日期')
    if not _is_str(rec.get('method')) or not _is_str(rec.get('scope')):
        out.append(f'{tag}：method 與 scope 必填')
    for k in ('method', 'scope', 'notes'):
        if isinstance(rec.get(k), str) and FORBIDDEN_CLAIMS.search(rec[k]):
            out.append(f'{tag}：{k} 不得宣稱逐項人工審閱、已核對 KK 或已完成音檔試聽')
    if rec.get('fingerprint') != fingerprint(kind, rid, vocab):
        out.append(f'{kind} {rid}：內容指紋與簽核不符（內容在簽核後被改動，需重新審核）')
    if entry.get('reviewer') != rv or entry.get('reviewedAt') != rd:
        out.append(f'{kind} {rid}：詞條的 reviewer／reviewedAt 與簽核紀錄不符')
    return out


def words(s):
    return re.findall(r"[a-z']+", s.lower())


def exam_ngrams(exams, n=8):
    seen = set()

    def walk(x):
        if isinstance(x, str):
            w = words(x)
            seen.update(tuple(w[i:i + n]) for i in range(len(w) - n + 1))
        elif isinstance(x, dict):
            for v in x.values(): walk(v)
        elif isinstance(x, list):
            for v in x: walk(v)
    walk(exams)
    return seen


def originality_problems(kind, rid, e, grams, n=8):
    texts = [x['en'] for x in e.get('ex', [])] + [e.get('note', '')] + [c['t'] for c in e.get('coll', [])]
    for t in texts:
        w = words(t)
        if any(tuple(w[i:i + n]) in grams for i in range(len(w) - n + 1)):
            return [f'{kind} {rid}：有連續 {n} 個字與歷屆試題文字相同（詞條必須是原創內容）']
    return []


# ------------------------------------------------------------------ 整體檢查
def vocab_problems(root=ROOT, snap=None, exams=None, counts=LEGACY_COUNTS):
    """回傳 (問題清單, 公開詞條 id 集合, 公開片語 id 集合, vocab)。任何問題都代表不可發布。"""
    root = pathlib.Path(root)
    out = []
    try:
        snap = snap or load_snapshot(root)
    except (ValueError, OSError) as ex:
        return [f'legacy 基準：{ex}'], set(), set(), None
    try:
        _, vocab = load_js(root / 'gsat' / 'data' / 'vocab.js', 'VOCAB')
    except (ValueError, OSError) as ex:
        return [f'vocab.js 無法嚴格解析：{ex}'], set(), set(), None
    if not isinstance(vocab, dict) or set(vocab) != {'meta', 'entries', 'families', 'phrases'}:
        return ['vocab.js 頂層結構不符（只允許 meta／entries／families／phrases）'], set(), set(), vocab
    if not meta_ok(vocab['meta']):
        out.append('vocab.meta 只允許 schema（=1）與 note（字串），不得夾帶其他資料')
    sc = {'entries': len(snap['entries']), 'phrases': len(snap['phrases']), 'families': len(snap['families'])}
    if counts is not None and sc != counts:
        out.append(f'legacy 快照筆數必須固定為 {counts}，現為 {sc}')
    E, P, F = vocab['entries'], vocab['phrases'], vocab['families']
    signoffs = {}
    d = root / SIGNOFF_DIR
    if d.is_dir():
        for p in sorted(d.glob('*.json')):
            m = re.fullmatch(r'(word|phrase)-(.+)\.json', p.name)
            if not m:
                out.append(f'簽核檔名不符：{p.name}'); continue
            try:
                signoffs[(m.group(1), m.group(2))] = strict_json(p.read_text(encoding='utf8'))
            except ValueError as ex:
                out.append(f'簽核檔無法解析：{p.name}（{ex}）')
    public_words, public_phrases = set(), set()
    for kind, table, snap_t, pub in (('word', E, snap['entries'], public_words), ('phrase', P, snap['phrases'], public_phrases)):
        for rid in snap_t:
            if rid not in table:
                out.append(f'legacy {kind} {rid} 被刪除（基準內容不可縮減）')
        for rid, e in table.items():
            sp = schema_problems(kind, e, rid)         # legacy 片語鍵即 id，資料裡可以沒有 id 欄位
            if rid in snap_t:                          # legacy：內容必須與快照完全相同（含狀態），不信任詞條自己的任何欄位
                if canonical(e) != canonical(snap_t[rid]):
                    out.append(f'legacy {kind} {rid} 內容與基準快照不同（基準不可修改）')
                else:
                    pub.add(rid)
                if (kind, rid) in signoffs:
                    out.append(f'{kind} {rid} 是 legacy，不得另有詞條簽核檔')
                continue
            out += sp
            if sp:
                continue
            if e.get('status') != 'reviewed':
                out.append(f'{kind} {rid}：repository 不接受非 legacy 的 {e.get("status")} 詞條（只接受 reviewed 且有獨立簽核）')
                continue
            rec = signoffs.get((kind, rid))
            if rec is None:
                out.append(f'{kind} {rid}：status=reviewed 但沒有獨立簽核（題目簽核不能代替）')
                continue
            if kind == 'word' and e.get('family') not in F:
                out.append(f'word {rid}：family {e.get("family")} 不存在')
                continue
            sg = signoff_problems(rec, kind, rid, e, vocab)
            out += sg
            if exams is not None:
                out += originality_problems(kind, rid, e, exams)
            if not sg:
                pub.add(rid)
    for (kind, rid) in signoffs:
        if rid not in (E if kind == 'word' else P):
            out.append(f'{kind} {rid} 的簽核沒有對應詞條')
    # 字族：legacy 字族成員只可增加「已簽核的公開新詞條」，並且若影響既有詞條或已簽核題目就必須另案處理
    for fk, f in F.items():
        if not isinstance(f, dict) or set(f) != {'root', 'members'} or not _list_of(f['members'], _is_str):
            out.append(f'family {fk}：結構不符'); continue
        lf = snap['families'].get(fk)
        mem = f['members']
        if lf is not None:
            if f['root'] != lf['root'] or mem[:len(lf['members'])] != lf['members']:
                out.append(f'legacy family {fk}：基準成員不可改動、刪除或重排')
            extra = mem[len(lf['members']):]
        else:
            extra = mem
        for m in extra:
            if m not in public_words:
                out.append(f'family {fk}：成員 {m} 不是已簽核的公開詞條（草稿或不存在的詞條不得經字族帶出）')
        for m in mem:
            if m in E and E[m].get('family') != fk:
                out.append(f'family {fk}：成員 {m} 的 family 欄位不一致')
    for fk in snap['families']:
        if fk not in F:
            out.append(f'legacy family {fk} 被刪除')
    for rid, e in E.items():
        if rid in public_words and e.get('family') in F and rid not in F[e['family']]['members']:
            out.append(f'word {rid}：不在自己的字族 {e.get("family")} 成員內')
    if any(f_extra_legacy(F, snap)):
        aff = impact(root, vocab, snap)
        if aff['questions']:
            out.append('legacy 字族新增成員會影響已簽核的題目，必須另案處理（不會自動重簽）：'
                       + f'詞條 {sorted(aff["entries"])}；題目 {sorted(aff["questions"])}')
    return out, public_words, public_phrases, vocab


def f_extra_legacy(F, snap):
    for fk, lf in snap['families'].items():
        if fk in F and isinstance(F[fk], dict) and len(F[fk].get('members', [])) > len(lf['members']):
            yield fk


def impact(root, vocab, snap):
    """列出 legacy 字族新增成員所影響的既有詞條，以及引用這些詞條且已有簽核檔的題目（只報告，不自動重簽）。"""
    root = pathlib.Path(root)
    fams = set(f_extra_legacy(vocab['families'], snap))
    ents = {rid for rid, e in vocab['entries'].items() if rid in snap['entries'] and e.get('family') in fams}
    qs = set()
    try:
        _, exp = load_js(root / 'gsat' / 'exam' / 'explain.js', 'EXPLAIN')
    except (ValueError, OSError):
        exp = {}
    signed = {p.stem for p in (root / 'docs' / 'gsat' / 'signoffs').glob('*.json')} if (root / 'docs' / 'gsat' / 'signoffs').is_dir() else set()
    for k, q in exp.items():
        used = set(q.get('words', [])) | {q.get('focus')} | {o.get('entry') for o in q.get('options', {}).values() if isinstance(o, dict)}
        if used & ents and k in signed:
            qs.add(k)
    return {'families': fams, 'entries': ents, 'questions': qs}


# ------------------------------------------------------------------ 命令列
def cmd_check(root):
    out, w, p, _ = vocab_problems(root)
    for x in out:
        print('✗', x)
    print(f'{"通過" if not out else "失敗"}：公開單字 {len(w)}、公開片語 {len(p)}（含 legacy），問題 {len(out)}')
    return 0 if not out else 1


def git_baseline(sha_):
    txt = subprocess.run(['git', 'show', f'{sha_}:gsat/data/vocab.js'], capture_output=True, text=True, check=True, cwd=ROOT).stdout
    return hashlib.sha256(txt.encode('utf8')).hexdigest(), split_js(txt, 'VOCAB')[1]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('check')
    sub.add_parser('impact')
    for c in ('fingerprint', 'draft'):
        s = sub.add_parser(c); s.add_argument('kind', choices=['word', 'phrase']); s.add_argument('id')
        if c == 'draft':
            s.add_argument('--reviewer', required=True); s.add_argument('--date', required=True)
            s.add_argument('--method', default='AI 輔助內容審查＋負責人最終核准'); s.add_argument('--scope', default='詞條教學文字（不含 KK 音標與音檔試聽）')
    s = sub.add_parser('verify-baseline'); s.add_argument('--git-sha', required=True)
    a = ap.parse_args(argv)
    if a.cmd == 'check':
        return cmd_check(ROOT)
    if a.cmd == 'verify-baseline':
        h, v = git_baseline(a.git_sha)
        snap = load_snapshot()
        same = h == snap['vocabJsSha256'] and all(canonical(v[k]) == canonical(snap[k]) for k in ('entries', 'phrases', 'families'))
        print('一致' if same else '不一致', h)
        return 0 if same else 1
    _, vocab = load_js(ROOT / 'gsat' / 'data' / 'vocab.js', 'VOCAB')
    if a.cmd == 'impact':
        r = impact(ROOT, vocab, load_snapshot())
        print(json.dumps({k: sorted(v) for k, v in r.items()}, ensure_ascii=False)); return 0
    table = vocab['entries'] if a.kind == 'word' else vocab['phrases']
    if a.id not in table:
        print('找不到', a.id); return 1
    fp = fingerprint(a.kind, a.id, vocab)
    if a.cmd == 'fingerprint':
        print(fp); return 0
    print(json.dumps({'schema': 1, 'kind': a.kind, 'id': a.id, 'fingerprint': fp, 'reviewer': a.reviewer, 'reviewedAt': a.date,
                      'method': a.method, 'scope': a.scope}, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
