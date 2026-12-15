"""公開輸出的單字資料投影（P2-A）：草稿不可經由字族、索引、延伸練習、音檔清單或內部欄位外洩；
正常部署與 GSAT_PUBLISH_EXAMS=0 緊急模式都要驗證。只使用合成假資料；真實資料只驗證「沒有任何變動」。"""
import copy
import hashlib
import json
import pathlib
import subprocess
import sys

import pytest

from conftest import ROOT
from test_vocab_signoff import Repo, S, has, man_item, write_js  # noqa: F401  (repo 是 fixture)

REPO = ROOT.parent
sys.path.insert(0, str(REPO / 'tools'))
import gsat_public_vocab as P  # noqa: E402

DATA = ('vocab.js', 'ext_practice.js', 'audio_manifest.js')
INDEX = 'window.VOCAB_INDEX = {"meta":{"schema":1},"entries":{}};\n'


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)


def src_problems(r):
    return P.source_problems(r.root, r.snap, grams=None, counts=None)[0] if S.vocab_problems(r.root, r.snap, counts=None)[0] == [] else S.vocab_problems(r.root, r.snap, counts=None)[0]


def prob(r):
    """vocab 規則（不含快照筆數）＋ ext／manifest 規則。"""
    out, pw, pp, vocab = S.vocab_problems(r.root, r.snap, None, counts=None)
    if vocab is None:
        return out
    _, ext = S.load_js(r.root / 'gsat/data/ext_practice.js', 'EXT_PRACTICE')
    _, man = S.load_js(r.root / 'gsat/data/audio_manifest.js', 'AUDIO_MANIFEST')
    return out + P.ext_problems(ext, r.snap, pw) + P.manifest_problems(man, r.snap, vocab, pw, pp)


def stage_out(r, tmp, emergency=False):
    """合成 repo 的投影＋公開輸出檢查。回傳公開 gsat/ 資料夾。"""
    site = tmp / ('site0' if emergency else 'site1') / 'gsat'
    (site / 'data').mkdir(parents=True)
    (site / 'exam').mkdir()
    P.project(r.root / 'gsat/data', site / 'data', r.root, r.snap, grams=None, counts=None)
    shells = {'exams.js': 'window.EXAMS=[];\n', 'answers.js': 'window.ANSWERS={};\n', 'nonmc.js': 'window.NONMC={};\n',
              'explain.js': 'window.EXPLAIN={};\n', 'mixed.js': 'window.MIXED={};\n', 'vocab_index.js': 'window.VOCAB_INDEX=null;\n'}
    for n, t in shells.items():
        (site / 'exam' / n).write_text(t if emergency or n != 'vocab_index.js' else INDEX, encoding='utf8')
    return site


# ------------------------------------------------------------------ 真實資料：完全不變
def test_real_data_projects_byte_identically(tmp_path):
    out = tmp_path / 'data'
    out.mkdir()
    P.project(REPO / 'gsat/data', out, REPO)
    for n in DATA:
        assert (out / n).read_bytes() == (REPO / 'gsat/data' / n).read_bytes(), n


def test_real_vocab_js_round_trips_through_the_serializer():
    raw = (REPO / 'gsat/data/vocab.js').read_text(encoding='utf8')
    head, obj = S.split_js(raw, 'VOCAB')
    assert P.render_vocab(head, obj) == raw


def test_real_source_and_run175_data_anchors():
    assert hashlib.sha256((REPO / 'gsat/data/ext_practice.js').read_bytes()).hexdigest() == 'a02dd9fac0c5b01afda8f47e8384f3e97cbd3a77a7ebd4e33ea8e161f70fde22'
    assert hashlib.sha256((REPO / 'gsat/data/audio_manifest.js').read_bytes()).hexdigest() == '9dbf8b5d41bf701eb292a46cc933ee22e8fa060faa7692bc0a09d60aef5caa8e'
    assert P.source_problems(REPO)[0] == []


def test_real_manifest_has_187_items_and_20_ext_items_and_all_are_recognised():
    _, man = S.load_js(REPO / 'gsat/data/audio_manifest.js', 'AUDIO_MANIFEST')
    _, ext = S.load_js(REPO / 'gsat/data/ext_practice.js', 'EXT_PRACTICE')
    assert len(man['items']) == 187 and len(ext) == 20
    kinds = {r.split(':')[0] if ':' in r else 'word' for it in man['items'] for r in it['refs']}
    assert kinds == {'word', 'phrase', 'mock'}                               # 既有的 phrase: 與 mock: 前綴引用都被正確辨識


# ------------------------------------------------------------------ 投影：簽核過的新詞條公開、內部欄位剝除
def test_signed_new_entries_are_published_with_internal_fields_stripped(repo, tmp_path):
    repo.add_word('cc-n', reviewNotes='內部備註', aiFlags=['f'])
    repo.add_phrase('p2')
    site = stage_out(repo, tmp_path)
    _, v = S.load_js(site / 'data/vocab.js', 'VOCAB')
    assert {'cc-n', 'aa-n'} <= set(v['entries']) and 'p2' in v['phrases']
    for e in list(v['entries'].values()) + list(v['phrases'].values()):
        assert not set(e) & set(S.STRIP)
    assert 'reviewNotes' not in (site / 'data/vocab.js').read_text(encoding='utf8')
    assert P.site_problems(site, False, repo.snap) == []


def test_projection_writes_nothing_when_anything_is_wrong(repo, tmp_path):
    repo.add_word('cc-n', sign=False)
    out = tmp_path / 'o'
    out.mkdir()
    with pytest.raises(SystemExit):
        P.project(repo.root / 'gsat/data', out, repo.root, repo.snap, grams=None, counts=None)
    assert list(out.iterdir()) == []


# ------------------------------------------------------------------ 間接洩漏：字族
def test_draft_member_in_family_never_reaches_output(repo, tmp_path):
    repo.vocab['entries']['dd-n'] = S.__dict__.get('x') or {'id': 'dd-n'}
    repo.vocab['entries']['dd-n'] = dict(repo.vocab['entries']['aa-n'], id='dd-n', hw='dd', status='draft')
    repo.vocab['families']['aa']['members'].append('dd-n')
    repo.save()
    assert has(prob(repo), 'dd-n')
    with pytest.raises(SystemExit):
        stage_out(repo, tmp_path)


# ------------------------------------------------------------------ 間接洩漏：延伸練習
def test_new_or_modified_extension_practice_is_not_public_just_because_targets_are_public(repo):
    repo.add_word('cc-n')
    repo.ext.append(dict(repo.ext[0], id='x2', targets=['cc-n']))                   # 新增教材：target 雖公開，但教材本身未簽核
    repo.save()
    assert has(prob(repo), 'ext_practice x2：不是 legacy 的內容')
    repo.ext.pop()
    repo.ext[0]['q'] = '被改過的題幹'
    repo.save()
    assert has(prob(repo), 'ext_practice x1：不是 legacy 的內容')


def test_extension_target_must_be_a_public_entry_and_legacy_items_cannot_disappear(repo):
    repo.vocab['entries']['dd-n'] = dict(repo.vocab['entries']['aa-n'], id='dd-n', status='draft')
    repo.ext[0]['targets'] = ['dd-n']
    repo.save()
    assert has(prob(repo), 'target dd-n 不是公開詞條')
    repo.ext.clear(); repo.save()
    assert has(prob(repo), 'legacy 題 x1 不見了')


def test_extension_unknown_fields_are_refused(repo):
    repo.ext[0]['reviewer'] = 'x'
    repo.save()
    assert has(prob(repo), '未知欄位')


# ------------------------------------------------------------------ 間接洩漏：音檔清單（每筆都帶原文）
def test_manifest_legacy_ref_with_replaced_text_is_refused_without_leaking_it(repo):
    secret = 'This unapproved sentence must never appear in the output.'
    repo.man['items'].append(man_item(secret, 'sentence', ['aa-n']))                # ref 合法（legacy 詞條），文字卻是未核准例句
    repo.save()
    probs = prob(repo)
    assert has(probs, '朗讀文字不是該詞條的公開內容') and not any(secret in p for p in probs)


def test_manifest_unknown_unpublished_or_malformed_refs_are_refused(repo):
    repo.vocab['entries']['dd-n'] = dict(repo.vocab['entries']['aa-n'], id='dd-n', hw='dd', status='draft')
    repo.save()
    for ref in ('ghost-n', 'dd-n', 'phrase:ghost', 'mock:r9', 'weird:thing', ''):
        repo.man['items'] = legacy_items(repo) + [man_item('dd', 'word', [ref])]
        repo.save()
        assert has(prob(repo), '未公開、未知'), ref


def legacy_items(repo):
    return [copy.deepcopy(i) for i in __import__('test_vocab_signoff').legacy_man()['items']]


def test_manifest_legitimate_item_mixed_with_unapproved_source_is_refused(repo):
    repo.vocab['entries']['dd-n'] = dict(repo.vocab['entries']['aa-n'], id='dd-n', status='draft')
    repo.save()
    it = repo.man['items'][0]
    it['refs'] = it['refs'] + ['dd-n']                                              # 合法項目混入未核准來源
    repo.save()
    assert has(prob(repo), '未公開、未知')
    it['refs'] = ['bb-n']                                                           # legacy 的 ref 被換掉
    repo.save()
    assert has(prob(repo), 'legacy 項目的 ref 被移除或替換')


def test_manifest_legacy_ref_kinds_are_recognised_and_legacy_items_pass(repo):
    assert prob(repo) == []                                                         # 含 word、phrase:、mock: 三種 legacy 項目


def test_manifest_new_item_for_signed_entry_is_derived_from_public_text_only(repo):
    e = repo.add_word('cc-n')
    ok = [man_item('cc', 'word', ['cc-n']), man_item(e['coll'][0]['t'], 'phrase', ['cc-n']), man_item(e['ex'][0]['en'], 'sentence', ['cc-n'])]
    repo.man['items'] += ok
    repo.save()
    assert prob(repo) == []
    repo.man['items'].append(man_item('cc', 'sentence', ['cc-n']))                  # kind 不符
    repo.save()
    assert has(prob(repo), '未公開、未知')


def test_manifest_shared_text_may_gain_a_public_ref_but_not_a_mock_ref(repo):
    repo.add_word('cc-n', hw='aa')                                                  # 新詞條與 legacy 共用同一段朗讀文字
    repo.man['items'][0]['refs'] = ['aa-n', 'cc-n']
    repo.save()
    assert prob(repo) == []
    repo.man['items'] = [man_item('Some new passage.', 'passage', ['mock:r5'])] + repo.man['items'][1:]
    repo.save()
    assert has(prob(repo), '未公開、未知')


@pytest.mark.parametrize('patch', [
    lambda m: m.update(extra=1), lambda m: m['items'][0].update(secret='x'), lambda m: m['items'][0].update(file='x.mp3'),
    lambda m: m.update(voice='other'),
])
def test_manifest_structure_is_strict(repo, patch):
    patch(repo.man)
    repo.save()
    assert prob(repo)


# ------------------------------------------------------------------ 間接洩漏：索引與內部欄位
def test_index_may_not_bring_out_unpublished_entries_or_internal_fields(repo, tmp_path):
    site = stage_out(repo, tmp_path)
    ix = site / 'exam/vocab_index.js'
    ix.write_text('window.VOCAB_INDEX = {"meta":{"schema":1},"entries":{"aa-n":{"total":1},"dd-n":{"total":1}}};\n', encoding='utf8')
    assert has(P.site_problems(site, False, repo.snap), '索引不得帶出未公開詞條')
    ix.write_text('window.VOCAB_INDEX = {"meta":{"schema":1},"entries":{"aa-n":{"reviewer":"x"}}};\n', encoding='utf8')
    assert has(P.site_problems(site, False, repo.snap), '含內部審核欄位')


@pytest.mark.parametrize('name', ['vocab.js', 'ext_practice.js', 'audio_manifest.js'])
def test_internal_review_fields_anywhere_in_output_data_are_refused(repo, tmp_path, name):
    site = stage_out(repo, tmp_path)
    p = site / 'data' / name
    t = p.read_text(encoding='utf8')
    p.write_text(t.replace('"status": "draft"', '"status": "draft", "aiFlags": ["x"]', 1) if name != 'audio_manifest.js' else t.replace('"voice": "v"', '"voice": "v", "reviewer": "x"'), encoding='utf8')
    assert P.site_problems(site, False, repo.snap)


def test_output_with_a_draft_or_modified_legacy_entry_is_refused(repo, tmp_path):
    site = stage_out(repo, tmp_path)
    p = site / 'data/vocab.js'
    t = p.read_text(encoding='utf8')
    head, v = S.split_js(t, 'VOCAB')
    v['entries']['ee-n'] = dict(v['entries']['aa-n'], id='ee-n', hw='ee')
    v['families']['aa']['members'].append('ee-n')
    p.write_text(P.render_vocab(head, v), encoding='utf8')
    probs = P.site_problems(site, False, repo.snap)
    assert has(probs, 'ee-n') and has(probs, '字族')


# ------------------------------------------------------------------ 正常模式與緊急關閉模式
@pytest.mark.parametrize('emergency', [False, True])
def test_signed_new_content_is_published_in_both_modes_without_exam_data(repo, tmp_path, emergency):
    repo.add_word('cc-n'); repo.add_phrase('p2')
    site = stage_out(repo, tmp_path, emergency)
    assert P.site_problems(site, emergency, repo.snap) == []
    _, v = S.load_js(site / 'data/vocab.js', 'VOCAB')
    assert 'cc-n' in v['entries'] and 'p2' in v['phrases']
    if emergency:
        assert (site / 'exam/vocab_index.js').read_text(encoding='utf8') == 'window.VOCAB_INDEX=null;\n'


def test_emergency_mode_refuses_exam_text_or_an_occurrence_index(repo, tmp_path):
    site = stage_out(repo, tmp_path, emergency=True)
    (site / 'exam/vocab_index.js').write_text(INDEX, encoding='utf8')
    probs = P.site_problems(site, True, repo.snap)
    assert has(probs, '必須是空殼') and has(probs, 'exam/vocab_index.js 不是空殼')
    (site / 'exam/vocab_index.js').write_text('window.VOCAB_INDEX=null;\n', encoding='utf8')
    (site / 'exam/exams.js').write_text('window.EXAMS=[{"year":"115"}];\n', encoding='utf8')
    assert has(P.site_problems(site, True, repo.snap), 'exam/exams.js 不是空殼')


def test_draft_in_source_blocks_both_modes(repo, tmp_path):
    repo.add_word('cc-n', sign=False)
    for em in (False, True):
        with pytest.raises(SystemExit):
            stage_out(repo, tmp_path / str(em), em)


# ------------------------------------------------------------------ 真正的 stage_site.sh（真實資料；用 test_deploy.stage 的縮小版 repo，CI 的 sparse-checkout 也能跑）
@pytest.mark.parametrize('emergency', [False, True])
def test_real_stage_site_publishes_unchanged_single_vocabulary_data(tmp_path, emergency):
    from test_deploy import stage
    site = stage(tmp_path, exams='0' if emergency else None, name='o')                # 失敗時 stage 會直接斷言（整理必須成功）
    for n in DATA:
        assert (site / 'data' / n).read_bytes() == (REPO / 'gsat/data' / n).read_bytes(), n
    root = site.parent
    assert not (root / 'docs').exists() and not list(root.rglob('vocab-signoffs')) and not list(root.rglob('vocab-legacy'))
    if emergency:
        assert (site / 'exam/vocab_index.js').read_text(encoding='utf8') == 'window.VOCAB_INDEX=null;\n'


def test_stage_site_runs_the_projection_and_both_site_checks():
    t = (REPO / 'tools/stage_site.sh').read_text(encoding='utf8')
    assert 'gsat_public_vocab.py project gsat/data "$OUT"/gsat/data' in t
    assert t.count('gsat_public_vocab.py check-site') == 2 and '--emergency' in t
    assert t.index('gsat_public_vocab.py project') < t.index('gsat_public_exams.py --check-site') < t.index('gsat_public_vocab.py check-site')
    assert 'CF_PAGES' in t and '_headers' in t                                       # GitHub Pages 與 Cloudflare Pages 共用同一段整理流程


def test_cloudflare_staging_is_the_same_plus_headers_only(tmp_path):
    from test_deploy import stage
    a = stage(tmp_path, name='gh').parent
    q = stage(tmp_path, extra_env={'CF_PAGES': '1'}, name='cf')
    assert q.returncode == 0, q.stdout + q.stderr
    b = tmp_path / 'cf' / '_site'
    fa = {str(x.relative_to(a)) for x in a.rglob('*') if x.is_file()}
    fb = {str(x.relative_to(b)) for x in b.rglob('*') if x.is_file()}
    assert fb - fa == {'_headers'} and fa <= fb


def test_stage_site_fails_when_a_real_draft_is_added(tmp_path):
    """用「複製來的」最小 repo 驗證 stage_site.sh 真的會因草稿而整理失敗（不動真實檔案）。"""
    r = Repo(tmp_path / 'syn')
    r.add_word('cc-n', sign=False)
    with pytest.raises(SystemExit):
        P.project(r.root / 'gsat/data', tmp_path, r.root, r.snap, grams=None, counts=None)


def test_cli_check_commands_pass_on_the_real_repository():
    for tool in ('gsat_vocab_signoff.py', 'gsat_public_vocab.py'):
        p = subprocess.run([sys.executable, str(REPO / 'tools' / tool), 'check'], capture_output=True, text=True)
        assert p.returncode == 0, p.stdout + p.stderr
