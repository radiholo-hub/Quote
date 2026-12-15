"""P2-B：歷屆索引對「新詞條」的政策（合成資料；真實的第一批草稿從不寫入版本庫）。
legacy 59 個詞條的完整索引資料列與固定基準逐筆相同；新詞條的每個字面命中預設「待審核」（已確認次數 0）；
只有綁定到該筆命中（審核者、詞條、詞性、詞形、次數、來源語境雜湊）的有效人工裁定才會生效；缺少或損壞 legacy 快照時，正式產生路徑停止。"""
import copy
import importlib.util
import json
import shutil
import subprocess
import sys

import pytest

from conftest import ROOT, needs_exam

REPO = ROOT.parent


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    m = importlib.util.module_from_spec(spec); sys.modules.setdefault(name, m); spec.loader.exec_module(m); return m


VS = load('gsat_vocab_signoff', 'tools/gsat_vocab_signoff.py')
bvi = load('build_vocab_index_p2b', 'tools/build_vocab_index.py')
bam = load('build_gsat_audio_manifest_p2b', 'tools/build_gsat_audio_manifest.py')


def entry(eid, forms, amb=None):
    hw, key = eid.rsplit('-', 1)
    return {'id': eid, 'hw': hw, 'key': key, 'pos': key + '.', 'zh': 'x', 'forms': forms, 'amb': amb or {}, 'alsoPos': '', 'family': hw, 'coll': [], 'ex': [], 'rel': {'syn': [], 'ant': [], 'confusable': []}, 'full': False, 'status': 'draft'}


PASSAGE = 'We communicate here and communicated twice. Express it.'
STEM = 'Why do they communicate?'


def corpus(reviews=None, extra_text=None):
    vocab = {'entries': {e['id']: e for e in [entry('communicate-v', ['communicate', 'communicated']), entry('express-v', ['express']), entry('known-adj', ['known'])]}}
    passage = (extra_text or PASSAGE)
    return {'vocab': vocab, 'reviews': reviews or {}, 'answers': {'901': 'AA'}, 'exams': [{'year': '901', 'sections': [
        {'type': 'reading', 'groups': [{'passage': [passage, 'A known fact.'], 'questions': [{'n': 1, 'stem': STEM, 'opts': ['communicate', 'x', 'y', 'z']}, {'n': 2, 'stem': 'Known?', 'opts': ['a', 'b', 'c', 'd']}]}]}]}]}


LEGACY = {'known-adj'}            # 合成：只有 known-adj 是 legacy


def build(data, problems=None, legacy=LEGACY):
    return bvi.build(data, legacy_ids=legacy, problems=problems)


def keys(idx, eid):
    return {r['k']: r for r in idx['entries'][eid]['review']}


def ruling(rec, eid, entry_pos, ctx_text, by='審核者'):
    return {'by': by, 'verdict': 'confirmed', 'entry': eid, 'pos': entry_pos, 'form': rec['f'][0].lower(), 'c': rec['c'], 'ctx': VS.ctx_hash(ctx_text)}


def test_default_build_without_legacy_ids_keeps_old_behaviour():
    idx = bvi.build(corpus())
    assert idx['entries']['communicate-v']['total'] > 0 and idx['entries']['communicate-v']['review'] == []


def test_new_entry_unconfirmed_has_zero_confirmed_and_all_hits_pending():
    idx = build(corpus())
    e = idx['entries']['communicate-v']
    assert e['total'] == 0 and e['records'] == [] and e['years'] == [] and e['questions'] == 0
    assert len(e['review']) == 4 and all(r['r'] in ('pos', 'compound') for r in e['review'])        # 沿用 pos 欄位，不新增 amb
    assert idx['entries']['known-adj']['total'] == 2                                                # legacy 不受影響
    assert 'amb' not in json.dumps(idx['meta'])


def test_each_form_in_one_segment_is_its_own_pending_record():
    ks = keys(build(corpus()), 'communicate-v')
    assert any(k.endswith('|communicate') for k in ks) and any(k.endswith('|communicated') for k in ks)


def one(idx_data, eid, loc_part, form):
    e = build(idx_data)['entries'][eid]['review']
    return [r for r in e if loc_part in r['loc'] and r['k'].endswith('|' + form)][0]


def test_valid_human_ruling_takes_effect_and_is_not_applied_to_siblings():
    base = corpus(); rec = one(base, 'communicate-v', '第 1 段', 'communicate')
    rv = {rec['k']: ruling(rec, 'communicate-v', 'v.', PASSAGE)}
    probs = []; idx = build(corpus(rv), probs); e = idx['entries']['communicate-v']
    assert probs == [] and e['total'] == 1 and [r['k'] for r in e['records']] == [rec['k']] and e['records'][0]['reviewed'] == '審核者'
    assert len(e['review']) == 3                                                                    # 同段的 communicated 與其他位置仍待審核
    assert any(r['k'].endswith('|communicated') and '第 1 段' in r['loc'] for r in e['review'])


def test_rejected_ruling_moves_to_rejected_only_when_bound():
    base = corpus(); rec = one(base, 'communicate-v', '題幹', 'communicate')
    v = ruling(rec, 'communicate-v', 'v.', STEM); v['verdict'] = 'rejected'
    e = build(corpus({rec['k']: v}))['entries']['communicate-v']
    assert len(e['rejected']) == 1 and e['total'] == 0


@pytest.mark.parametrize('mut,why', [
    (lambda v: v.pop('by'), '缺少審核者'), (lambda v: v.update(by='  '), '缺少審核者'), (lambda v: v.update(ctx='0' * 64), '語境'),
    (lambda v: v.update(pos='n.'), '詞性'), (lambda v: v.update(form='communicated'), '詞形'), (lambda v: v.update(entry='express-v'), '詞條'),
    (lambda v: v.update(c=2), '次數'), (lambda v: v.update(c=True), '次數'), (lambda v: v.update(verdict='maybe'), 'verdict'), (lambda v: v.pop('ctx'), '語境')])
def test_mismatched_or_incomplete_ruling_never_confirms(mut, why):
    base = corpus(); rec = one(base, 'communicate-v', '第 1 段', 'communicate')
    v = ruling(rec, 'communicate-v', 'v.', PASSAGE); mut(v)
    probs = []; e = build(corpus({rec['k']: v}), probs)['entries']['communicate-v']
    assert e['total'] == 0 and len(e['review']) == 4 and any(why in p for p in probs), probs


def test_source_location_mismatch_leaves_pending():
    base = corpus(); rec = one(base, 'communicate-v', '第 1 段', 'communicate')
    v = ruling(rec, 'communicate-v', 'v.', PASSAGE)
    wrong = rec['k'].replace('第 1 段', '第 2 段')                                                    # 裁定掛在別的位置
    e = build(corpus({wrong: v}))['entries']['communicate-v']
    assert e['total'] == 0 and len(e['review']) == 4


def test_ruling_goes_stale_when_source_context_changes():
    base = corpus(); rec = one(base, 'communicate-v', '第 1 段', 'communicate')
    v = ruling(rec, 'communicate-v', 'v.', PASSAGE)
    changed = PASSAGE.replace('here', 'there')
    probs = []; e = build(corpus({rec['k']: v}, extra_text=changed), probs)['entries']['communicate-v']
    assert e['total'] == 0 and any('語境' in p for p in probs)


def test_legacy_style_review_value_cannot_confirm_a_new_entry():
    base = corpus(); rec = one(base, 'communicate-v', '第 1 段', 'communicate')
    e = build(corpus({rec['k']: {'by': 'x', 'verdict': 'confirmed'}}))['entries']['communicate-v']
    assert e['total'] == 0


def test_legacy_entry_still_uses_old_ruling_format():
    d = corpus(); d['vocab']['entries']['known-adj']['amb'] = {'known': '也可作別的詞性'}
    pend = build(d)['entries']['known-adj']['review']; assert pend
    d2 = copy.deepcopy(d); d2['reviews'] = {pend[0]['k']: {'by': '老師', 'verdict': 'confirmed'}}
    assert len(build(d2)['entries']['known-adj']['review']) == len(pend) - 1


def test_production_main_refuses_when_legacy_snapshot_is_missing_or_corrupt(tmp_path):
    fake = tmp_path / 'repo'; (fake / 'tools').mkdir(parents=True); (fake / 'docs/gsat/vocab-legacy').mkdir(parents=True); (fake / 'gsat/exam').mkdir(parents=True)
    for n in ('build_vocab_index.py', 'gsat_vocab_signoff.py'): shutil.copy(REPO / 'tools' / n, fake / 'tools' / n)
    shutil.copy(REPO / 'docs/gsat/vocab-legacy/vocab-legacy-index-rows.json', fake / 'docs/gsat/vocab-legacy/')
    out = tmp_path / 'o.js'
    r = subprocess.run([sys.executable, str(fake / 'tools/build_vocab_index.py'), '--out', str(out)], capture_output=True, text=True)
    assert r.returncode != 0 and not out.exists() and '停止' in r.stderr                              # 快照缺少
    (fake / 'docs/gsat/vocab-legacy/vocab-legacy-snapshot.json').write_text('{"entries": {}}', encoding='utf8')
    r = subprocess.run([sys.executable, str(fake / 'tools/build_vocab_index.py'), '--out', str(out)], capture_output=True, text=True)
    assert r.returncode != 0 and not out.exists() and '停止' in r.stderr                              # 快照損壞


def test_legacy_snapshot_functions_fail_closed(tmp_path):
    with pytest.raises((OSError, ValueError)): VS.legacy_entry_ids(tmp_path)
    (tmp_path / 'docs/gsat/vocab-legacy').mkdir(parents=True)
    (tmp_path / 'docs/gsat/vocab-legacy/vocab-legacy-snapshot.json').write_text('{}', encoding='utf8')
    with pytest.raises((OSError, ValueError)): VS.legacy_entry_ids(tmp_path)


@needs_exam
def test_legacy_index_rows_baseline_is_pinned_and_real_index_matches_all_59_rows():
    rows = VS.load_index_rows(REPO)
    legacy, _ = VS.legacy_entry_ids(REPO)
    assert len(rows['rows']) == 59 and set(rows['rows']) == set(legacy)
    _, idx = VS.load_js(str(REPO / 'gsat/exam/vocab_index.js'), 'VOCAB_INDEX')
    assert VS.legacy_index_problems(idx, rows, legacy) == []
    bad = copy.deepcopy(idx); first = sorted(legacy)[0]; bad['entries'][first]['total'] += 1
    assert VS.legacy_index_problems(bad, rows, legacy)
    bad = copy.deepcopy(idx); bad['entries'][first]['records'][0]['f'] = ['zzz']                    # 只改資料列、不改總數也要被抓到
    assert VS.legacy_index_problems(bad, rows, legacy)
    with pytest.raises(ValueError): VS.load_index_rows(REPO, pin='0' * 64)                          # 基準檔被改動（與固定雜湊不符）


@needs_exam
@pytest.mark.skipif(shutil.which('node') is None, reason='需要 node')
def test_real_index_and_manifest_rebuild_byte_identical_and_manifest_excludes_new_entries(tmp_path):
    out = tmp_path / 'vi.js'
    subprocess.run([sys.executable, str(REPO / 'tools/build_vocab_index.py'), '--out', str(out)], check=True, capture_output=True)
    assert out.read_bytes() == (REPO / 'gsat/exam/vocab_index.js').read_bytes()
    items = bam.build()
    cur = json.loads(subprocess.run(['node', '-e', 'global.window={};require(process.argv[1]+"/gsat/data/audio_manifest.js");console.log(JSON.stringify(window.AUDIO_MANIFEST.items))', str(REPO)], capture_output=True, text=True, check=True).stdout)
    assert items == cur and len(items) == 187


def test_manifest_excludes_new_words_and_phrases_but_keeps_shared_legacy_items_and_mock_passages():
    snap_e, snap_p = VS.legacy_entry_ids(REPO)
    e_old, e_new = entry('old-v', ['old']), entry('fresh-v', ['fresh'])
    e_old['coll'] = [{'t': 'shared phrase', 'zh': 'x'}]; e_new['coll'] = [{'t': 'shared phrase', 'zh': 'x'}, {'t': 'only new phrase', 'zh': 'x'}]
    e_new['ex'] = [{'en': 'A fresh sentence.', 'zh': 'x'}]
    d = {'vocab': {'entries': {'old-v': e_old, 'fresh-v': e_new}, 'phrases': {'p-old': {'t': 'legacy phrase'}, 'p-new': {'t': 'brand new phrase'}}},
         'mock': {'reading': [{'text': 'Mock one.\n\nMock two.'}], 'cloze': [], 'structure': []}}
    items = bam.build(d, legacy=({'old-v'}, {'p-old'}))
    texts = {i['text']: i for i in items}
    assert 'old' in texts and 'fresh' not in texts and 'A fresh sentence.' not in texts and 'only new phrase' not in texts and 'brand new phrase' not in texts
    assert texts['shared phrase']['refs'] == ['old-v'] and texts['legacy phrase']['refs'] == ['phrase:p-old']      # 共用項目與其參照保留
    assert {'Mock one.\nMock two.'} <= set(texts)                                                             # 原創模擬文章保留（正常與慢速）
    assert sum(1 for i in items if i['kind'] == 'passage') == 2
    assert all(set(i) <= {'hash', 'kind', 'text', 'rate', 'file', 'refs', 'speak'} for i in items)           # 沒有選擇加入的欄位


def test_manifest_build_fails_closed_without_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(bam, 'ROOT', tmp_path)
    d = {'vocab': {'entries': {}, 'phrases': {}}, 'mock': {'reading': [], 'cloze': [], 'structure': []}}
    with pytest.raises((OSError, ValueError)): bam.build(d)
