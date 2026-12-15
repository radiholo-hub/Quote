"""P2-B：音檔簽核「歷史快照」相容性。尚未試聽簽核(pending)的紀錄，其 totalAudioFiles／notIncludedCount 是簽核當時的歷史快照，
與這一題無關的音檔清單增減不會使文字簽核失效；通過、作廢、逐題按鈕對應與內容指紋的保護完全不放寬。只用既有簽核與合成的清單變動，不寫入任何檔案。"""
import copy
import importlib.util
import json
import shutil

import pytest

from conftest import ROOT, needs_exam

REPO = ROOT.parent
spec = importlib.util.spec_from_file_location('gsat_signoff', REPO / 'tools' / 'gsat_signoff.py')
so = importlib.util.module_from_spec(spec)
spec.loader.exec_module(so)
pytestmark = [needs_exam, pytest.mark.skipif(shutil.which('node') is None, reason='需要 node')]
PENDING = '115-2'


@pytest.fixture(scope='module')
def data():
    return so.load_data()


@pytest.fixture()
def rec():
    return json.loads((REPO / 'docs' / 'gsat' / 'signoffs' / f'{PENDING}.json').read_text(encoding='utf8'))


def with_items(data, items):
    d = copy.copy(data); d['man'] = copy.deepcopy(data['man']); d['man']['items'] = items
    return d


def extra_item(n):
    return {'hash': f'{n:064x}', 'kind': 'word', 'text': f'zz{n}', 'rate': 'normal', 'file': f'{n:064x}.mp3', 'refs': [f'zz{n}-v']}


def test_baseline_pending_record_is_valid_and_historical_snapshot_is_187(data, rec):
    assert rec['audio']['status'] == 'pending' and rec['audio']['totalAudioFiles'] == 187 == len(data['man']['items'])
    assert so.validate(rec, data) == []


def test_unrelated_manifest_growth_does_not_invalidate_a_pending_text_signoff(data, rec):
    grown = with_items(data, data['man']['items'] + [extra_item(i) for i in range(1, 8)])
    assert so.validate(rec, grown) == []
    assert 'totalAudioFiles' in (so.audio_snapshot_notes(rec, grown) or '') or so.audio_snapshot_notes(rec, grown)      # 只提示，不算錯誤


def test_unrelated_manifest_shrink_does_not_invalidate_a_pending_text_signoff(data, rec):
    used = {b['file'] for b in rec['audio']['buttons'] if b['file']}
    keep = [i for i in data['man']['items'] if i['file'] in used]
    assert len(keep) < 187
    assert so.validate(rec, with_items(data, keep)) == []


@pytest.mark.parametrize('field,value', [('totalAudioFiles', True), ('totalAudioFiles', -1), ('totalAudioFiles', 187.0), ('totalAudioFiles', '187'),
                                         ('notIncludedCount', False), ('notIncludedCount', -5), ('distinctFileCount', 1), ('distinctFileCount', True)])
def test_pending_counts_must_be_legal_nonnegative_ints_and_self_consistent(data, rec, field, value):
    rec['audio'][field] = value
    assert so.validate(rec, data), (field, value)


def test_pending_counts_must_be_self_consistent(data, rec):
    rec['audio']['notIncludedCount'] = rec['audio']['totalAudioFiles'] - 1
    assert any('pending' in b for b in so.validate(rec, data))


def test_pending_still_cannot_carry_approved_files_or_production_marker(data, rec):
    r = copy.deepcopy(rec); r['audio']['approvedFiles'] = [{'file': 'a.mp3', 'sha256': '0' * 64}]
    assert so.validate(r, data)
    r = copy.deepcopy(rec); r['audio']['productionApproved'] = True
    assert so.validate(r, data)
    r = copy.deepcopy(rec); r['audio']['nested'] = {'productionApproved': True}
    assert so.validate(r, data)


def test_per_question_button_mapping_and_fingerprint_protections_are_not_loosened(data, rec):
    r = copy.deepcopy(rec); r['audio']['buttons'] = r['audio']['buttons'][:-1] if r['audio']['buttons'] else r['audio']['buttons']
    if rec['audio']['buttons']: assert so.validate(r, data)
    r = copy.deepcopy(rec); r['contentFingerprint']['value'] = '0' * 64
    assert so.validate(r, data)


def test_invalidated_and_passed_still_require_the_current_manifest_size(data):
    q1 = json.loads((REPO / 'docs' / 'gsat' / 'signoffs' / '115-1.json').read_text(encoding='utf8'))
    assert q1['audio']['status'] == 'invalidated' and so.validate(q1, data) == []
    grown = with_items(data, data['man']['items'] + [extra_item(99)])
    assert so.validate(q1, grown)                                                                  # 作廢紀錄仍要求清單大小一致


def test_all_230_signoffs_still_valid_and_none_is_passed(data):
    recs = [json.loads(p.read_text(encoding='utf8')) for p in sorted((REPO / 'docs' / 'gsat' / 'signoffs').glob('*.json'))]
    assert len(recs) == 230 and all(so.validate(r, data) == [] for r in recs)
    assert all(r['audio']['status'] in ('pending', 'invalidated') for r in recs)
