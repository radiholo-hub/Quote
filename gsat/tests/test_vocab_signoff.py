"""單字／片語詞條的獨立簽核與 legacy 基準（P2-A）。只使用合成假資料，絕不把真實草稿寫進 repository。
真實資料只檢查「基準與現況」：快照雜湊、筆數、外部錨點、repository 沒有非 legacy 詞條。"""
import copy
import hashlib
import importlib.util
import json
import pathlib
import sys

import pytest

from conftest import ROOT

REPO = ROOT.parent
sys.path.insert(0, str(REPO / 'tools'))
import gsat_vocab_signoff as S  # noqa: E402

# 固定值（測試端另存一份：和 tools/gsat_vocab_signoff.py 的常數、快照檔必須三者一致）
SNAPSHOT_SHA = '1f6f655938f666f6cb114e79415d0097be604bc0e4fb3a1f5c0d210fd99d7104'
RUN175_VOCAB_SHA = 'bceec3d15787f1660458291356fec4d2e801a5db41866e1b8edef68ae49d18d9'
BASE_COMMIT = 'dd95c20e7c9e8ca05ef22a529aadcd9a844005c0'
HEADER = '// 測試用合成資料\n'


# ------------------------------------------------------------------ 合成 repository
def entry(i, fam=None, **kw):
    e = {'id': i, 'hw': i.split('-')[0], 'key': i.split('-')[1], 'pos': 'n.', 'zh': '測試', 'forms': [i.split('-')[0]], 'family': fam or i.split('-')[0],
         'coll': [{'t': f'{i.split("-")[0]} alpha', 'zh': '甲'}], 'ex': [{'en': f'This is a synthetic sentence about {i.split("-")[0]}.', 'zh': '合成句'}],
         'note': '合成說明', 'full': False, 'status': 'draft', 'amb': {}, 'alsoPos': '', 'rel': {'syn': [], 'ant': [], 'confusable': []}}
    e.update(kw)
    return e


def legacy_vocab():
    return {'meta': {'schema': 1, 'note': '合成'}, 'entries': {'aa-n': entry('aa-n'), 'bb-n': entry('bb-n')},
            'families': {'aa': {'root': 'aa', 'members': ['aa-n']}, 'bb': {'root': 'bb', 'members': ['bb-n']}},
            'phrases': {'p1': {'t': 'legacy phrase', 'zh': '舊片語'}}}


def man_item(text, kind, refs, rate='normal'):
    h = S.sr_hash(('slow\n' + text) if rate == 'slow' else text)                 # 真實的雜湊規則（合成資料也必須符合）
    it = {'hash': h, 'kind': kind, 'text': text, 'rate': rate, 'file': h + '.mp3', 'refs': refs}
    if S.spoken(text) != text:
        it['speak'] = S.spoken(text)
    return it


def legacy_ext():
    return [{'id': 'x1', 'forQuestion': '115-1', 'type': 'collocation', 'targets': ['aa-n'], 'q': 'q', 'options': ['a', 'b'], 'answer': 0, 'explain': 'e', 'status': 'draft'}]


def legacy_man():
    return {'voice': 'v', 'items': [man_item('aa', 'word', ['aa-n']), man_item('legacy phrase', 'phrase', ['phrase:p1']),
                                    man_item('A mock passage.', 'passage', ['mock:r0'])]}


def make_snapshot(vocab, ext, man):
    cores = {S.sha({k: v for k, v in i.items() if k != 'refs'}): sorted(i['refs']) for i in man['items']}
    return {'schema': 1, 'baseCommit': BASE_COMMIT, 'entries': copy.deepcopy(vocab['entries']), 'phrases': copy.deepcopy(vocab['phrases']),
            'families': copy.deepcopy(vocab['families']), 'extPracticeItems': {e['id']: S.sha(e) for e in ext},
            'audioManifest': {'voice': man['voice'], 'itemSha256': [S.sha(i) for i in man['items']], 'cores': cores}}


def write_js(path, var, obj, indent=1):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEADER + f'window.{var} = ' + json.dumps(obj, ensure_ascii=False, indent=indent) + ';\n', encoding='utf8')


class Repo:
    def __init__(self, root):
        self.root = root
        self.vocab, self.ext, self.man = legacy_vocab(), legacy_ext(), legacy_man()
        self.snap = make_snapshot(self.vocab, self.ext, self.man)
        self.save()

    def save(self):
        write_js(self.root / 'gsat/data/vocab.js', 'VOCAB', self.vocab)
        write_js(self.root / 'gsat/data/ext_practice.js', 'EXT_PRACTICE', self.ext, 1)
        write_js(self.root / 'gsat/data/audio_manifest.js', 'AUDIO_MANIFEST', self.man, 0)

    def add_word(self, i, fam=None, sign=True, **kw):
        e = entry(i, fam, status='reviewed', reviewer='教師（負責人）', reviewedAt='2026-12-20', **kw)
        self.vocab['entries'][i] = e
        f = e['family']
        self.vocab['families'].setdefault(f, {'root': f, 'members': []})
        if i not in self.vocab['families'][f]['members']:
            self.vocab['families'][f]['members'].append(i)
        self.save()
        if sign:
            self.sign('word', i)
        return e

    def add_phrase(self, i, sign=True, **kw):
        p = {'t': 'new phrase', 'zh': '新片語', 'status': 'reviewed', 'reviewer': '教師（負責人）', 'reviewedAt': '2026-12-20'}
        p.update(kw)
        self.vocab['phrases'][i] = p
        self.save()
        if sign:
            self.sign('phrase', i)
        return p

    def sign(self, k, i, **over):
        kind = k
        try:
            fp = S.fingerprint(kind, i, self.vocab)
        except KeyError:
            fp = 'f' * 64
        rec = {'schema': 1, 'kind': kind, 'id': i, 'fingerprint': fp, 'reviewer': '教師（負責人）', 'reviewedAt': '2026-12-20',
               'method': 'AI 輔助內容審查＋負責人最終核准', 'scope': '詞條教學文字（不含 KK 音標與音檔試聽）'}
        rec.update(over)
        d = self.root / S.SIGNOFF_DIR
        d.mkdir(parents=True, exist_ok=True)
        (d / f'{kind}-{i}.json').write_text(json.dumps(rec, ensure_ascii=False), encoding='utf8')

    def problems(self, grams=None):
        return S.vocab_problems(self.root, self.snap, grams, counts=None)[0]


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)


def has(problems, needle):
    return any(needle in p for p in problems)


# ------------------------------------------------------------------ 真實資料的基準
def test_legacy_snapshot_is_pinned_three_ways_and_matches_run175_anchor():
    p = REPO / S.SNAPSHOT_PATH
    snap = S.strict_json(p.read_text(encoding='utf8'))
    assert S.LEGACY_SNAPSHOT_SHA256 == SNAPSHOT_SHA == S.sha(snap)            # 工具常數、測試常數、快照檔三者一致
    assert S.LEGACY_BASE_COMMIT == snap['baseCommit'] == BASE_COMMIT
    assert S.LEGACY_VOCAB_JS_SHA256 == snap['vocabJsSha256'] == RUN175_VOCAB_SHA
    assert (len(snap['entries']), len(snap['phrases']), len(snap['families'])) == (59, 10, 41) == tuple(S.LEGACY_COUNTS.values())
    assert len(snap['extPracticeItems']) == 20 and len(snap['audioManifest']['itemSha256']) == 187
    assert snap['entries'] and all(e['status'] == 'draft' for e in snap['entries'].values())    # 基準本身沒有任何 reviewed


def test_real_vocab_js_is_exactly_the_run175_file_and_has_no_non_legacy_content():
    assert hashlib.sha256((REPO / 'gsat/data/vocab.js').read_bytes()).hexdigest() == RUN175_VOCAB_SHA
    probs, words, phrases, vocab = S.vocab_problems(REPO)
    assert probs == [] and len(words) == 59 and len(phrases) == 10
    snap = S.load_snapshot(REPO)
    assert set(vocab['entries']) == set(snap['entries']) and set(vocab['phrases']) == set(snap['phrases'])    # 政策：repository 不存放非 legacy 草稿
    assert sorted(p.name for p in (REPO / S.SIGNOFF_DIR).iterdir()) == ['README.md']


def test_check_does_not_need_git_history(tmp_path, monkeypatch):
    monkeypatch.setattr(S.subprocess, 'run', lambda *a, **k: pytest.fail('必要檢查不可呼叫 git'))
    assert S.cmd_check(REPO) == 0


def test_tampered_snapshot_fails_closed(tmp_path):
    r = Repo(tmp_path)
    p = tmp_path / S.SNAPSHOT_PATH
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(r.snap), encoding='utf8')
    with pytest.raises(ValueError, match='基準被改動'):
        S.load_snapshot(tmp_path)                                       # 合成快照的雜湊不是固定值
    real = json.loads((REPO / S.SNAPSHOT_PATH).read_text(encoding='utf8'))
    real['entries'][next(iter(real['entries']))]['zh'] = '被改過'
    p.write_text(json.dumps(real), encoding='utf8')
    with pytest.raises(ValueError):
        S.load_snapshot(tmp_path)
    probs = S.vocab_problems(tmp_path)[0]                               # 不傳 snap＝用固定雜湊：快照不符就整個失敗
    assert has(probs, 'legacy 基準')


# ------------------------------------------------------------------ 嚴格解析
@pytest.mark.parametrize('text', ['{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}', '{"a":1} x'])
def test_strict_json_rejects_duplicates_constants_and_trailing_garbage(text):
    with pytest.raises(ValueError):
        S.strict_json(text)


@pytest.mark.parametrize('text', ['alert(1);\nwindow.VOCAB = {};\n', 'window.VOCAB = {};\nalert(1);\n', '// c\nwindow.VOCAB = {}\n', 'x = 1;\n'])
def test_data_file_must_be_comments_then_one_assignment(text):
    with pytest.raises(ValueError):
        S.split_js(text, 'VOCAB')


def test_data_file_parser_executes_nothing(tmp_path):
    p = tmp_path / 'v.js'
    p.write_text('window.VOCAB = (function(){ throw 1 })();\n', encoding='utf8')
    with pytest.raises(ValueError):
        S.load_js(p, 'VOCAB')


def test_duplicate_keys_in_vocab_js_are_refused(tmp_path):
    r = Repo(tmp_path)
    t = (tmp_path / 'gsat/data/vocab.js').read_text(encoding='utf8').replace('"aa-n": {', '"aa-n": {"id": "aa-n"}, "aa-n": {', 1)
    (tmp_path / 'gsat/data/vocab.js').write_text(t, encoding='utf8')
    assert has(r.problems(), '無法嚴格解析')


# ------------------------------------------------------------------ 新詞條必須有效的獨立簽核（單字與片語都要）
def test_valid_signed_word_and_phrase_are_public(repo):
    repo.add_word('cc-n')
    repo.add_phrase('p2')
    probs, words, phrases, _ = S.vocab_problems(repo.root, repo.snap, counts=None)
    assert probs == [] and 'cc-n' in words and 'p2' in phrases and {'aa-n', 'bb-n'} <= words


@pytest.mark.parametrize('kind', ['word', 'phrase'])
def test_reviewed_without_signoff_is_refused(repo, kind):
    repo.add_word('cc-n', sign=False) if kind == 'word' else repo.add_phrase('p2', sign=False)
    assert has(repo.problems(), '沒有獨立簽核')


@pytest.mark.parametrize('kind', ['word', 'phrase'])
@pytest.mark.parametrize('status', ['draft', 'pending', ''])
def test_non_legacy_unreviewed_content_is_refused_even_with_a_signoff(repo, kind, status):
    if kind == 'word':
        repo.add_word('cc-n'); repo.vocab['entries']['cc-n']['status'] = status
    else:
        repo.add_phrase('p2'); repo.vocab['phrases']['p2']['status'] = status
    repo.save()
    assert repo.problems()


def test_question_signoffs_cannot_substitute_for_entry_signoffs(repo):
    repo.add_word('cc-n', sign=False)
    d = repo.root / 'docs/gsat/signoffs'
    d.mkdir(parents=True)
    (d / '115-1.json').write_text('{}', encoding='utf8')
    assert has(repo.problems(), '沒有獨立簽核')


def test_fingerprint_mismatch_after_content_change_is_refused(repo):
    repo.add_word('cc-n')
    repo.vocab['entries']['cc-n']['zh'] = '改過'
    repo.save()
    assert has(repo.problems(), '內容指紋與簽核不符')


def test_fingerprint_ignores_status_and_review_metadata_but_not_content(repo):
    e = repo.add_word('cc-n')
    fp = S.fingerprint('word', 'cc-n', repo.vocab)
    e['status'] = 'draft'; e['reviewer'] = '別人'; e['reviewedAt'] = '2030-01-01'; e['reviewNotes'] = 'x'; e['aiFlags'] = ['y']
    assert S.fingerprint('word', 'cc-n', repo.vocab) == fp              # 狀態轉換、審核中繼資料不改變內容指紋
    e['note'] = '改了教學內容'
    assert S.fingerprint('word', 'cc-n', repo.vocab) != fp
    repo.vocab['families']['cc']['members'].append('zz-n')
    fp2 = S.fingerprint('word', 'cc-n', repo.vocab)
    repo.vocab['families']['cc']['members'].append('yy-n')
    assert S.fingerprint('word', 'cc-n', repo.vocab) != fp2             # 公開字族成員 id 屬於內容指紋


@pytest.mark.parametrize('over,needle', [
    ({'reviewer': ''}, 'reviewer 必須是人'), ({'reviewer': 'AI 助理'}, 'reviewer 必須是人'), ({'reviewer': 'Claude'}, 'reviewer 必須是人'),
    ({'reviewedAt': '2026-13-40'}, 'reviewedAt'), ({'reviewedAt': '12/20'}, 'reviewedAt'), ({'reviewedAt': '2026-12-21'}, '詞條的 reviewer／reviewedAt 與簽核紀錄不符'),
    ({'reviewer': '另一位老師'}, '詞條的 reviewer／reviewedAt 與簽核紀錄不符'),
    ({'method': '逐項人工審閱全部內容'}, '不得宣稱'), ({'scope': 'KK 音標已核對完成'}, '不得宣稱'), ({'notes': '已完成音檔試聽'}, '不得宣稱'),
    ({'method': ''}, 'method 與 scope 必填'), ({'extra': 1}, '未知欄位'), ({'id': 'other'}, 'schema／kind／id'), ({'kind': 'phrase'}, 'schema／kind／id'),
    ({'fingerprint': 'a' * 64}, '內容指紋'),
])
def test_signoff_record_rules_fail_closed(repo, over, needle):
    repo.add_word('cc-n', sign=False)
    repo.sign('word', 'cc-n', **over)
    assert has(repo.problems(), needle)


def test_signoff_for_missing_entry_or_legacy_id_or_bad_filename_is_refused(repo):
    repo.add_word('cc-n')
    repo.sign('word', 'ghost-n')
    repo.sign('word', 'aa-n')                                           # legacy 不得另有簽核檔
    (repo.root / S.SIGNOFF_DIR / 'nonsense.json').write_text('{}', encoding='utf8')
    probs = repo.problems()
    assert has(probs, 'ghost-n 的簽核沒有對應詞條') and has(probs, '是 legacy，不得另有詞條簽核檔') and has(probs, '簽核檔名不符')


def test_honest_draft_command_prints_json_only_and_makes_no_forbidden_claims(repo, capsys, monkeypatch):
    repo.add_word('cc-n', sign=False)
    monkeypatch.setattr(S, 'ROOT', repo.root)
    assert S.main(['draft', 'word', 'cc-n', '--reviewer', '教師（負責人）', '--date', '2026-12-20']) == 0
    rec = json.loads(capsys.readouterr().out)
    assert not list((repo.root / S.SIGNOFF_DIR).glob('*.json')) and not S.FORBIDDEN_CLAIMS.search(rec['method'] + rec['scope'])
    assert rec['fingerprint'] == S.fingerprint('word', 'cc-n', repo.vocab)


# ------------------------------------------------------------------ 欄位規則：白名單、剝除、巢狀、未知欄位
@pytest.mark.parametrize('field', ['kk', '_meta', 'level', 'evidence', 'sourceNotes', 'grade', 'audio'])
def test_unknown_top_level_fields_are_refused(repo, field):
    repo.add_word('cc-n', sign=False)
    repo.vocab['entries']['cc-n'][field] = 'x'
    repo.save(); repo.sign('word', 'cc-n')
    assert has(repo.problems(), f'未知欄位 {field}')


@pytest.mark.parametrize('patch,needle', [
    (lambda e: e['coll'][0].update(kk='x'), 'coll'), (lambda e: e['coll'][0].update(reviewer='x'), 'coll'),
    (lambda e: e['ex'][0].update(aiFlags='x'), 'ex'), (lambda e: e['ex'][0].update(source='exam'), 'ex'),
    (lambda e: e.update(rel={'syn': [{'w': 'a', 'evidence': 'x'}]}), 'rel'), (lambda e: e.update(rel={'weird': []}), 'rel'),
    (lambda e: e.update(amb={'a': 1}), 'amb'), (lambda e: e.update(forms=[]), 'forms'), (lambda e: e.update(forms='x'), 'forms'),
    (lambda e: e.update(full='yes'), 'full'), (lambda e: e.update(zh=''), 'zh'), (lambda e: e.update(ex={'en': 'x'}), 'ex'),
    (lambda e: e.update(aiFlags='not a list'), 'aiFlags'),
])
def test_nested_and_typed_fields_are_checked(repo, patch, needle):
    repo.add_word('cc-n', sign=False)
    patch(repo.vocab['entries']['cc-n'])
    repo.save(); repo.sign('word', 'cc-n')
    assert has(repo.problems(), needle)


def test_phrase_fields_are_checked_too(repo):
    repo.add_phrase('p2', sign=False, kk='x')
    repo.save(); repo.sign('phrase', 'p2')
    assert has(repo.problems(), '未知欄位 kk')


def test_top_level_review_metadata_is_allowed_and_stripped_in_public_form(repo):
    e = repo.add_word('cc-n', reviewNotes='note', aiFlags=['f'])
    assert repo.problems() == []
    pub = S.public_form(e)
    assert not set(pub) & set(S.STRIP) and pub['hw'] == 'cc' and pub['status'] == 'reviewed'


# ------------------------------------------------------------------ legacy：不是漏洞
@pytest.mark.parametrize('patch,needle', [
    (lambda v: v['entries']['aa-n'].update(zh='被改'), 'legacy word aa-n 內容與基準快照不同'),
    (lambda v: v['entries']['aa-n'].update(status='reviewed'), 'legacy word aa-n 內容與基準快照不同'),         # 不能把 legacy 悄悄標成 reviewed
    (lambda v: v['entries']['aa-n'].update(reviewer='x'), 'legacy word aa-n 內容與基準快照不同'),
    (lambda v: v['entries']['aa-n'].update(extra='x'), 'legacy word aa-n 內容與基準快照不同'),
    (lambda v: v['phrases']['p1'].update(zh='被改'), 'legacy phrase p1 內容與基準快照不同'),
    (lambda v: v['entries'].pop('bb-n'), 'legacy word bb-n 被刪除'),
    (lambda v: v['phrases'].pop('p1'), 'legacy phrase p1 被刪除'),
    (lambda v: v['families'].pop('bb'), 'legacy family bb 被刪除'),
    (lambda v: v['families']['aa'].update(root='zz'), '基準成員不可改動'),
    (lambda v: v['families']['aa'].update(members=[]), '基準成員不可改動'),
])
def test_legacy_content_cannot_be_modified_deleted_or_promoted(repo, patch, needle):
    patch(repo.vocab); repo.save()
    assert has(repo.problems(), needle)


def test_legacy_snapshot_counts_are_fixed(repo):
    assert has(S.vocab_problems(repo.root, repo.snap)[0], 'legacy 快照筆數必須固定')          # 合成快照不是 59/10/41
    assert not has(repo.problems(), 'legacy 快照筆數')


def test_entry_claiming_to_be_legacy_does_not_make_it_legacy(repo):
    repo.vocab['entries']['cc-n'] = entry('cc-n', legacy=True)         # 自稱 legacy：不是信任依據
    repo.save()
    probs = repo.problems()
    assert has(probs, '未知欄位 legacy')


# ------------------------------------------------------------------ 字族
def test_unsigned_or_unknown_member_cannot_enter_a_legacy_family(repo):
    repo.vocab['families']['aa']['members'] += ['draft-n', 'ghost-n']
    repo.vocab['entries']['draft-n'] = entry('draft-n', 'aa')
    repo.save()
    probs = repo.problems()
    assert has(probs, 'draft-n 不是已簽核的公開詞條') and has(probs, 'ghost-n 不是已簽核的公開詞條')


def test_new_family_may_only_contain_public_members(repo):
    repo.add_word('cc-n')
    repo.vocab['families']['cc']['members'].append('dd-n')
    repo.vocab['entries']['dd-n'] = entry('dd-n', 'cc')
    repo.save()
    assert has(repo.problems(), 'dd-n 不是已簽核的公開詞條')


def test_family_expansion_is_reported_and_refused_when_it_touches_signed_questions(repo):
    repo.add_word('cc-n', fam='aa')                                     # 已簽核的新成員加入 legacy 字族 aa
    probs = repo.problems()
    assert not has(probs, '必須另案處理')                                # 沒有已簽核題目引用：允許（新成員自己已簽核）
    (repo.root / 'gsat/exam').mkdir(parents=True)
    write_js(repo.root / 'gsat/exam/explain.js', 'EXPLAIN', {'115-1': {'words': ['aa-n'], 'focus': None, 'options': {}}})
    d = repo.root / 'docs/gsat/signoffs'
    d.mkdir(parents=True); (d / '115-1.json').write_text('{}', encoding='utf8')
    probs = repo.problems()
    assert has(probs, '必須另案處理') and has(probs, '115-1') and has(probs, 'aa-n')
    imp = S.impact(repo.root, repo.vocab, repo.snap)
    assert imp['questions'] == {'115-1'} and imp['entries'] == {'aa-n'} and imp['families'] == {'aa'}


def test_family_member_must_agree_with_its_family_field(repo):
    repo.add_word('cc-n')
    repo.vocab['entries']['cc-n']['family'] = 'bb'
    repo.save(); repo.sign('word', 'cc-n')
    assert has(repo.problems(), 'family 欄位不一致') or has(repo.problems(), '不在自己的字族')


# ------------------------------------------------------------------ 原創性
def test_new_entries_may_not_copy_exam_text(repo):
    repo.add_word('cc-n', ex=[{'en': 'The committee decided to postpone every public meeting until the weather improved.', 'zh': '合成'}])
    sentence = repo.vocab['entries']['cc-n']['ex'][0]['en']
    grams = S.exam_ngrams({'stem': 'Intro. ' + sentence + ' Outro.'})
    assert has(repo.problems(grams), '與歷屆試題文字相同')
    assert repo.problems(S.exam_ngrams({'stem': 'Something entirely different here for the exam text only.'})) == []


# ------------------------------------------------------------------ CI 設定
def test_ci_checks_out_and_triggers_on_the_new_tools():
    sys.path.insert(0, str(ROOT / 'tests'))
    from test_deploy_workflow import ci_push_paths, ci_sparse_entries, covered
    for t in ('tools/gsat_vocab_signoff.py', 'tools/gsat_public_vocab.py'):
        assert covered(t, ci_sparse_entries()) and t in ci_push_paths(), t
    for d in ('docs/gsat/vocab-legacy/vocab-legacy-snapshot.json', 'docs/gsat/vocab-signoffs/README.md'):
        assert covered(d, ci_sparse_entries()) and 'docs/gsat/**' in ci_push_paths()


# ------------------------------------------------------------------ 審查補強：前端必要資料結構與 meta
REAL_VOCAB = S.load_js(REPO / 'gsat/data/vocab.js', 'VOCAB')[1]


def test_every_real_legacy_entry_already_satisfies_the_strict_front_end_contract():
    for rid, e in REAL_VOCAB['entries'].items():
        assert S.schema_problems('word', e, rid) == [], rid
    for rid, e in REAL_VOCAB['phrases'].items():
        assert S.schema_problems('phrase', e, rid) == [], rid


@pytest.mark.parametrize('field', list(S.WORD_REQUIRED))
def test_new_word_missing_any_required_front_end_field_is_refused(repo, field):
    repo.add_word('cc-n', sign=False)
    del repo.vocab['entries']['cc-n'][field]
    repo.save(); repo.sign('word', 'cc-n') if field != 'id' else None
    assert has(repo.problems(), f'缺少必要欄位 {field}') or field in ('status', 'family')       # status／family 缺少時另有更早的拒絕訊息


@pytest.mark.parametrize('field', ['status', 'family'])
def test_missing_status_or_family_is_also_refused(repo, field):
    repo.add_word('cc-n', sign=False)
    del repo.vocab['entries']['cc-n'][field]
    repo.save()
    assert repo.problems()


@pytest.mark.parametrize('patch', [
    lambda e: e['rel'].pop('syn'), lambda e: e['rel'].pop('ant'), lambda e: e['rel'].pop('confusable'), lambda e: e.update(rel={}),
    lambda e: e['rel'].update(syn=[{'w': 'x'}]), lambda e: e['rel'].update(ant=[{'w': 'x'}]), lambda e: e['rel'].update(confusable=[{'w': 'x', 'zh': 'y'}]),
    lambda e: e['rel'].update(syn=['plain string']), lambda e: e['rel'].update(syn={'w': 'x', 'zh': 'y'}),
    lambda e: e.update(amb=[]), lambda e: e.update(alsoPos=None), lambda e: e.update(note=None), lambda e: e.update(coll=None), lambda e: e.update(ex=None),
    lambda e: e.update(family=''), lambda e: e.update(full=1),
])
def test_front_end_contract_violations_are_refused(repo, patch):
    repo.add_word('cc-n', sign=False)
    patch(repo.vocab['entries']['cc-n'])
    repo.save(); repo.sign('word', 'cc-n')
    assert repo.problems()


def test_legitimately_empty_optional_content_is_allowed(repo):
    repo.add_word('cc-n', note='', alsoPos='', coll=[], ex=[], amb={})
    e = repo.vocab['entries']['cc-n']
    assert e['rel'] == {'syn': [], 'ant': [], 'confusable': []} and repo.problems() == []        # 空陣列、空字串合法；不強迫選填教材非空


def test_rel_items_with_proper_shape_are_allowed(repo):
    repo.add_word('cc-n', rel={'syn': [{'w': 'a', 'zh': '甲'}], 'ant': [{'w': 'b', 'zh': '乙'}], 'confusable': [{'w': 'c', 'note': '辨析'}]})
    assert repo.problems() == []


@pytest.mark.parametrize('meta', [{'schema': 1, 'note': 'x', 'privateDraft': 'SYNTHETIC_UNAPPROVED_TEXT'}, {'schema': 2, 'note': 'x'}, {'schema': True, 'note': 'x'},
                                  {'schema': 1}, {'note': 'x'}, {'schema': 1, 'note': ''}, {'schema': 1, 'note': 5}, [], None])
def test_vocab_meta_is_whitelisted_and_typed(repo, meta):
    repo.vocab['meta'] = meta
    repo.save()
    assert has(repo.problems(), 'vocab.meta')


def test_real_meta_with_an_injected_field_is_refused(tmp_path):
    """審查重現：在真實 vocab.js 的 meta 加入 privateDraft，兩層驗證都必須拒絕。"""
    t = (REPO / 'gsat/data/vocab.js').read_text(encoding='utf8')
    bad = t.replace('"schema": 1,', '"schema": 1,\n  "privateDraft": "SYNTHETIC_UNAPPROVED_TEXT",', 1)
    assert bad != t
    (tmp_path / 'gsat/data').mkdir(parents=True)
    (tmp_path / 'gsat/data/vocab.js').write_text(bad, encoding='utf8')
    probs = S.vocab_problems(tmp_path, S.load_snapshot(REPO))[0]
    assert has(probs, 'vocab.meta')


# ------------------------------------------------------------------ 音檔雜湊與朗讀文字規則與既有工具一致
def _load(path, cut=None):
    src = path.read_text(encoding='utf8')
    g = {'__name__': 'x', '__file__': str(path)}
    exec(src[:src.index(cut)] if cut else src, g)
    return g


def test_sr_hash_and_spoken_are_identical_to_the_existing_tools():
    ref_hash = _load(REPO / 'tools/make_score_rescue_audio.py', 'async def main')['sr_hash']
    ref_spoken = _load(REPO / 'tools/build_gsat_audio_manifest.py')['spoken']
    for t in ['tight', 'a tight schedule', 'sb. should tell sth. to sb', 'Hello, sb.', 'slow\nsth. is', '中文 text', '', 'x' * 200]:
        assert S.sr_hash(t) == ref_hash(t) and S.spoken(t) == ref_spoken(t), t
