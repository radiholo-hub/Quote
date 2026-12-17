"""115 年 Q11–Q46 詳解（2026-11-18 教師文字簽核）的結構與一致性檢查：資料結構、官方答案一致、審核欄位與簽核紀錄一致、audio 一律 pending。
內容對錯由教師審核，這裡不判斷。"""
import json
import re
import subprocess

import pytest

from conftest import ROOT

LET = 'ABCDEFGHIJ'
Y115 = [f'115-{n}' for n in range(11, 47)]            # 115 年 Q11–Q46：2026-11-18 教師文字簽核
SIGNED = [f'115-{n}' for n in range(1, 11)]
Y114 = [f'114-{n}' for n in range(1, 47)]             # 114 年 Q1–Q46：2026-11-19 教師文字簽核
Y113 = [f'113-{n}' for n in range(1, 47)]             # 113 年 Q1–Q46：2026-11-24 教師文字簽核
Y112 = [f'112-{n}' for n in range(1, 47)]             # 112 年 Q1–Q46：2026-11-29 AI 輔助審查＋負責人最終核准的文字簽核
Y111 = [f'111-{n}' for n in range(1, 47)]             # 111 年 Q1–Q46：2026-12-09 AI 輔助審查＋負責人最終核准的文字簽核
DRAFT_KEYS = Y115 + Y114 + Y113 + Y112 + Y111


def load():
    js = """global.window={};for (const f of ['data/vocab.js','exam/exams.js','exam/answers.js','exam/explain.js']) require(process.argv[1]+'/gsat/'+f);
const qs={};
for (const e of window.EXAMS) if (['111','112','113','114','115'].includes(e.year)) for (const s of e.sections) for (const g of s.groups) for (const q of g.questions) qs[e.year+'-'+q.n]={type:s.type,n:q.n,nopts:(s.type==='bank'||s.type==='structure')?g.bank.length:q.opts.length,bank:g.bank||null};
console.log(JSON.stringify({explain:window.EXPLAIN,ans:{111:window.ANSWERS['111'],112:window.ANSWERS['112'],113:window.ANSWERS['113'],114:window.ANSWERS['114'],115:window.ANSWERS['115']},qs,vocab:Object.keys(window.VOCAB.entries),phrases:Object.keys(window.VOCAB.phrases)}));"""
    return json.loads(subprocess.run(['node', '-e', js, str(ROOT.parent)], capture_output=True, text=True, check=True).stdout)


@pytest.fixture(scope='module')
def D():
    return load()


def test_all_36_signed_115_explanations_exist_and_q1_to_q10_are_still_reviewed(D):
    ex = D['explain']
    assert [k for k in Y115 + SIGNED if k not in ex] == []
    for k in SIGNED:
        assert ex[k]['status'] == 'reviewed'
    for k in Y115:
        e = ex[k]
        assert e['status'] == 'reviewed' and e['reviewer'] == '教師（負責人）' and e['reviewedAt'] == '2026-11-18', k
        assert '教學文字內容已完成教師審核' in e['reviewNotes'] and '音檔狀態以 signoff 的 audio 區塊為準' in e['reviewNotes'], k       # 只簽文字，不暗示音檔通過
        assert 'production 發音尚未進行人工試聽簽核' in e['reviewNotes'] and 'productionApproved' not in e['reviewNotes'], k


def test_112_has_46_text_signed_explanations_that_state_the_ai_assisted_review_and_keep_ai_flags(D):
    ex = D['explain']
    assert [k for k in Y112 if k not in ex] == []
    for k in Y112:
        e = ex[k]
        assert e['status'] == 'reviewed' and e['reviewer'] == '教師（負責人）' and e['reviewedAt'] == '2026-11-29', k
        n = e['reviewNotes']
        assert 'AI 輔助內容審查' in n and '負責人最終核准' in n and '並非逐項人工審閱' in n, k                # 如實記錄審核方式，不宣稱逐項人工審閱
        assert '音檔、完整詞條與延伸練習未經教師審核' in n and '音檔狀態以 signoff 的 audio 區塊為準' in n, k
        assert e['words'] == [] and e['phrases'] == [] and 'focus' not in e, k                              # 沒有新增詞條
    assert sorted(k for k in ex if k.startswith('112-')) == sorted(Y112)                                    # 112 年只有這 46 題
    flagged = sorted(int(k.split('-')[1]) for k in Y112 if ex[k].get('aiFlags'))
    assert flagged == [3, 4, 7, 8, 10, 11, 12, 18, 19, 22, 26, 28, 30, 37, 39, 40, 41, 42, 43, 44, 45]     # 21 題 aiFlags 保留


def test_111_has_46_text_signed_explanations_that_state_the_ai_assisted_review_and_keep_ai_flags(D):
    ex = D['explain']
    assert [k for k in Y111 if k not in ex] == []
    for k in Y111:
        e = ex[k]
        assert e['status'] == 'reviewed' and e['reviewer'] == '教師（負責人）' and e['reviewedAt'] == ('2026-12-14' if k == '111-37' else '2026-12-09'), k      # 111-37 於 2026-12-14 做過單題最小文字修訂簽核,其他 45 題仍是 2026-12-09
        n = e['reviewNotes']
        assert 'AI 輔助內容審查' in n and '負責人最終核准' in n and '並非逐項人工審閱' in n, k                # 如實記錄審核方式，不宣稱逐項人工審閱
        assert '音檔、完整詞條與延伸練習未經教師審核' in n and '音檔狀態以 signoff 的 audio 區塊為準' in n, k
        assert e['words'] == [] and e['phrases'] == [] and 'focus' not in e, k                              # 沒有新增詞條
    assert sorted(k for k in ex if k.startswith('111-')) == sorted(Y111)                                    # 111 年只有這 46 題
    flagged = sorted(int(k.split('-')[1]) for k in Y111 if ex[k].get('aiFlags'))
    assert flagged == [2, 3, 5, 7, 13, 16, 17, 24, 25, 32, 33, 34, 35, 36, 37, 40, 41, 44, 46]             # 19 題 aiFlags 保留
    assert sum(len(ex[k]['aiFlags']) for k in Y111) == 22


def test_113_has_46_signed_explanations_with_text_only_review_notes(D):
    ex = D['explain']
    assert [k for k in Y113 if k not in ex] == []
    for k in Y113:
        e = ex[k]
        assert e['status'] == 'reviewed' and e['reviewer'] == '教師（負責人）' and e['reviewedAt'] == '2026-11-24', k
        assert '教學文字內容已完成教師審核' in e['reviewNotes'] and '音檔狀態以 signoff 的 audio 區塊為準' in e['reviewNotes'], k
        assert 'production 發音尚未進行人工試聽簽核' in e['reviewNotes'] and 'productionApproved' not in e['reviewNotes'], k
    assert sorted(k for k in ex if k.startswith('113-')) == sorted(Y113)                    # 113 年只有這 46 題


def test_114_has_46_signed_explanations_with_text_only_review_notes(D):
    ex = D['explain']
    assert [k for k in Y114 if k not in ex] == []
    for k in Y114:
        e = ex[k]
        assert e['status'] == 'reviewed' and e['reviewer'] == '教師（負責人）' and e['reviewedAt'] == '2026-11-19', k
        assert '教學文字內容已完成教師審核' in e['reviewNotes'] and '音檔狀態以 signoff 的 audio 區塊為準' in e['reviewNotes'], k
        assert 'production 發音尚未進行人工試聽簽核' in e['reviewNotes'] and 'productionApproved' not in e['reviewNotes'], k
    assert sorted(k for k in ex if k.startswith('114-')) == sorted(Y114)                    # 114 年只有這 46 題


@pytest.mark.parametrize('k', DRAFT_KEYS)
def test_explanation_matches_the_official_answer_and_has_the_required_fields(D, k):
    year, nn = k.split('-'); e, n = D['explain'][k], int(nn)
    q = D['qs'][k]
    assert e['schema'] == 2 and e['answer'] == D['ans'][year][n - 1], k                    # 答案與官方答案完全一致
    for f in ('key', 'options', 'words', 'phrases', 'patterns', 'zh', 'aiFlags'):
        assert f in e, (k, f)
    assert isinstance(e['grammar'], str) and e['zh'].strip(), k
    assert 3 <= len(e['key']) <= 4 and all(isinstance(t, str) and len(t) > 20 for t in e['key']), k
    if q['type'] == 'structure':                                                           # 篇章結構：Before／Candidate／After／Link 四步
        assert [re.split('[：:]', t)[0] for t in e['key']] == ['Before', 'Candidate', 'After', 'Link'], k       # 冒號全形或半形都可以
    letters = sorted(e['options'])
    assert e['answer'] in letters and all(L in LET[:q['nopts']] for L in letters), k
    if q['type'] in ('cloze', 'reading', 'vocab'):
        assert letters == list('ABCD'), k                                                  # 四個選項都要有說明
    else:
        assert len(letters) >= 3, k                                                        # 字庫題：正確答案＋至少 2 個易誤選的選項
    for L, o in e['options'].items():
        assert len(o['why']) >= 30, (k, L)
        if 'entry' in o:
            assert o['entry'] in D['vocab'], (k, L)
    assert e['words'] == [] and e['phrases'] == [], k                                      # 不新增詞條，也不引用片語詞條
    assert 'focus' not in e or e['focus'] in D['vocab'], k
    for note in e.get('notes', []):
        assert note['type'] in ('word', 'phrase') and note['t'] and note['zh'] and note['note'], (k, note)
    assert len(e.get('notes', [])) <= (8 if q['type'] == 'vocab' else 6), k
    assert isinstance(e['aiFlags'], list) and all(isinstance(x, str) and x.strip() for x in e['aiFlags']), k


def test_public_output_has_exactly_the_230_signed_explanations(D):
    import importlib.util
    spec = importlib.util.spec_from_file_location('gsat_public_exams', ROOT.parent / 'tools' / 'gsat_public_exams.py')
    pub = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pub)
    txt = pub.public_copy(ROOT / 'exam' / 'explain.js')
    pubd = json.loads(txt[txt.index('window.EXPLAIN = ') + 17:].strip().rstrip(';'))
    assert sorted(pubd) == sorted(Y111 + Y112 + Y113 + Y114 + SIGNED + Y115) and len(pubd) == 230 and {v['status'] for v in pubd.values()} == {'reviewed'}       # 只有已簽核的 111、112、113、114、115 年詳解
    assert not any(int(k.split('-')[0]) < 111 for k in pubd)                                 # 110 年以下沒有詳解、不公開


def test_public_output_drops_the_teacher_internal_fields_but_keeps_everything_the_student_ui_reads(D):
    """公開詳解不含審核者、日期、審核備註與 AI 提示；學生端要用的欄位（含 status）都在。不寫死年度。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location('gsat_public_exams', ROOT.parent / 'tools' / 'gsat_public_exams.py')
    pub = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pub)
    txt = pub.public_copy(ROOT / 'exam' / 'explain.js')
    pubd = json.loads(txt[txt.index('window.EXPLAIN = ') + 17:].strip().rstrip(';'))
    reviewed = {k for k, v in D['explain'].items() if v['status'] == 'reviewed'}
    assert set(pubd) == reviewed and reviewed                                                  # 公開的就是所有 reviewed 題，沒有多也沒有少
    for k, v in pubd.items():
        assert not any(f in v for f in ('aiFlags', 'reviewer', 'reviewedAt', 'reviewNotes')), k
        assert v['status'] == 'reviewed' and {'answer', 'key', 'options', 'zh'} <= set(v), k   # 學生端 learn.js 讀的欄位都還在
        assert all(v[f] == D['explain'][k][f] for f in v), k                                   # 公開的每個欄位與來源逐字相同



# ---- 題庫轉錄回歸測試(tools/parse_gsat.py 已知問題:PDF 底線空格消失、上標序數字序錯亂;見 docs/gsat/MAINTENANCE_parse_gsat_known_issues.md)----
def _exams():
    raw = (ROOT / 'exam' / 'exams.js').read_text(encoding='utf8')
    return json.loads(raw[raw.index('['):raw.rindex(']') + 1])


def _stem(exams, year, n):
    for e in exams:
        if e['year'] == year:
            for s in e['sections']:
                for g in s['groups']:
                    for q in g['questions']:
                        if q['n'] == n:
                            return q['stem']
    raise AssertionError(f'{year}-{n} not found')


def test_all_125_vocab_stems_in_106_to_115_have_a_blank_marker():
    ex = _exams()
    stems = [(e['year'], q['n'], q['stem']) for e in ex for s in e['sections'] if s['type'] == 'vocab' for g in s['groups'] for q in g['questions']]
    assert len(stems) == 125
    assert [(y, n) for y, n, st in stems if '____' not in st] == []


FIXED_BLANKS = {
    ('112', 1): 'because it is ______ and very hard to remove.',
    ('112', 2): 'adopt an elegant ______ for a camera shoot.',
    ('112', 3): 'trace her ______ back to their arrival',
    ('112', 4): None,   # 原本就有 ______,只檢查存在
    ('112', 5): 'did not feel any ______ in his apology.',
    ('112', 6): 'powers of ______. He can still',
    ('112', 7): 'evidence to ______ the drug company',
    ('112', 8): 'policies have ______ the country',
    ('112', 9): 'were ______ with traffic all day.',
    ('112', 10): 'Studies show that the ______ unbiased media',
    ('111', 4): 'due to its ______ fatal side effects.',
}


def test_the_10_repaired_blank_positions_match_the_official_paper_and_112_q4_has_one():
    ex = _exams()
    for (y, n), frag in FIXED_BLANKS.items():
        stem = _stem(ex, y, n)
        assert stem.count('______') == 1, (y, n, stem)
        if frag:
            assert frag in stem, (y, n, stem)


def test_112_q35_group_keeps_four_paragraphs_with_18th_century_and_no_th_18_regression():
    ex = _exams()
    e = next(x for x in ex if x['year'] == '112')
    g = next(g for s in e['sections'] for g in s['groups'] if any(q['n'] == 35 for q in g['questions']))
    assert len(g['passage']) == 4
    text = ' '.join(g['passage'])
    assert 'until the 18th century, toy hoops' in text
    assert 'th 18 century' not in text and not any(p.strip().startswith('th ') for p in g['passage'])
