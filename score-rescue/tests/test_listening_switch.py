"""聽力模考開關（tools/listening_switch.py）：停用時首頁沒有聽力連結、方案不承諾聽力；啟用時文案與連結完整保留。"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SWITCH = ROOT / 'tools' / 'listening_switch.py'
sys.path.insert(0, str(ROOT / 'tools'))
import listening_switch  # noqa: E402

# 完整 checkout 才能實際執行 stage_site.sh（CI 的 Score Rescue 測試只取部分檔案）
FULL_CHECKOUT = all((ROOT / f).exists() for f in ('index.html', 'style.css', 'app.js', 'quotes.js', 'audio', 'gsat/exam/exams.js', 'docs/gsat'))
NEED_FULL = pytest.mark.skipif(not FULL_CHECKOUT, reason='CI 的 Score Rescue 測試只取部分檔案，無法執行完整整理；本機完整 checkout 執行，Deploy site 的 PR 乾跑也會實際套用停用狀態')

PROMISES = ['聽力模考 33 題（Part 2、3）免費作答', '聽力模考 33 題（Part 2、3）的完整詳解', '聽力模考完整詳解', 'href="./listening/"']


def make_site(tmp_path, enabled):
    site = tmp_path / '_site'
    shutil.copytree(ROOT / 'score-rescue', site / 'score-rescue', ignore=shutil.ignore_patterns('tests', 'private', '.test-*', '*.mp3', '*.mp4', '*.png', '*.jpg', '*.webp', '*.zip'))   # 檢查只需要頁面，媒體檔不複製
    if enabled:
        make_listening(site / 'score-rescue' / 'listening')
    return site


def fake_mp3(seed: int) -> bytes:
    """只有 ID3 標頭＋一個 MPEG 音框標頭＋填充的假檔：看起來像 MP3，實際無法解碼。"""
    return b'ID3\x04\x00\x00\x00\x00\x00\x00' + b'\xff\xfb\x90\x64' + bytes([seed % 256]) * 400


AUDIO_KEYS = ['sys/soundcheck.mp3', 'p2/dir.mp3', 'p3/dir.mp3'] + [f'p2/q{n:02d}.mp3' for n in range(1, 16)] \
    + [f'p3/s{i}_conv.mp3' for i in range(1, 7)] + [f'p3/q{n}.mp3' for n in range(16, 34)]
_MP3_CACHE = {}


def real_mp3(i: int):
    """用 FFmpeg 產生的合成測試音（正弦波，每段長度不同），可實際解碼。不是課程音檔。"""
    if i not in _MP3_CACHE:
        ff = listening_switch.find_ffmpeg()
        assert ff, '測試需要 FFmpeg（requirements.txt 的 imageio-ffmpeg）'
        sec = round(0.5 + 0.05 * i, 2)
        r = subprocess.run([ff, '-v', 'error', '-f', 'lavfi', '-i', f'sine=frequency={300 + 10 * i}:duration={sec}',
                            '-ac', '1', '-ar', '22050', '-b:a', '32k', '-f', 'mp3', '-'], capture_output=True, check=True)
        _MP3_CACHE[i] = (r.stdout, sec)
    return _MP3_CACHE[i]


def make_listening(lis: Path):
    """依正式結構產生的「合成」聽力資料夾（33 題、6 題組、24 段播放流程、42 段可解碼音檔），只用來測檢查程式。
    同時在旁邊寫一份對應的固定紀錄（pins），測試時以 --pins 指定。"""
    audio, pins = {}, {}
    for i, k in enumerate(AUDIO_KEYS):
        b, sec = real_mp3(i)
        (lis / 'audio' / k).parent.mkdir(parents=True, exist_ok=True)
        (lis / 'audio' / k).write_bytes(b)
        audio[k] = {'sec': sec, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
        pins[k] = dict(audio[k])
    items, sets = {}, {}
    flow = [{'type': 'soundcheck', 'audio': 'sys/soundcheck.mp3'}, {'type': 'directions', 'part': 2, 'audio': 'p2/dir.mp3'}]
    for n in range(1, 16):
        items[str(n)] = {'no': n, 'part': 2, 'set': None, 'answer': 'B', 'audio': f'p2/q{n:02d}.mp3', 'letters': ['A', 'B', 'C'], 'question': None}
        flow.append({'type': 'p2', 'no': n})
    flow.append({'type': 'directions', 'part': 3, 'audio': 'p3/dir.mp3'})
    for i in range(1, 7):
        qs = [13 + 3 * i, 14 + 3 * i, 15 + 3 * i]
        sets[f's{i}'] = {'set': f's{i}', 'questions': qs, 'graphic': None}
        flow.append({'type': 'p3set', 'set': f's{i}', 'questions': qs, 'audio': f'p3/s{i}_conv.mp3', 'preview_sec': 5})
        for n in qs:
            items[str(n)] = {'no': n, 'part': 3, 'set': f's{i}', 'answer': 'D', 'audio': f'p3/q{n}.mp3', 'letters': ['A', 'B', 'C', 'D'],
                             'question': f'Question {n}?', 'options': {x: f'Option {x}{n}' for x in 'ABCD'}}
    pub = {'version': 1, 'audio_base': 'audio/', 'audio': audio, 'flow': flow, 'items': items, 'sets': sets}
    (lis / 'listening-public.json').write_text(json.dumps(pub, ensure_ascii=False), encoding='utf-8')
    (lis.parent.parent.parent / 'pins.json').write_text(json.dumps({'files': pins}), encoding='utf-8')
    html = ('<!doctype html><html lang="zh-Hant"><head><title>多益聽力模考｜Score Rescue</title></head><body>'
            f"<script>var SB_URL='{listening_switch.PROD_URL}',SB_KEY='{listening_switch.PROD_KEY}';"
            f"{listening_switch.PLAN_LINE}var CFG={{data:'listening-public.json',paidFn:'paid-content'}};</script>"
            + '<!-- 合成測試頁 -->' * 500 + '</body></html>')
    (lis / 'index.html').write_text(html, encoding='utf-8')
    return pub


def run(site, switch=SWITCH):
    pins = site.parent / 'pins.json'
    extra = ['--pins', str(pins)] if pins.exists() and switch == SWITCH else []
    return subprocess.run([sys.executable, str(switch), str(site)] + extra, capture_output=True, text=True)


def read(site, rel):
    return (site / rel).read_text(encoding='utf-8')


def test_disabled_no_link_no_promise(tmp_path):
    site = make_site(tmp_path, enabled=False)
    r = run(site)
    assert r.returncode == 0, r.stdout + r.stderr
    assert '停用' in r.stdout
    for p in (site / 'score-rescue').rglob('*.html'):
        s = p.read_text(encoding='utf-8')
        assert 'listening/' not in s, p                         # 沒有任何指向聽力頁的連結
        for t in PROMISES:
            assert t not in s, (p, t)                           # 方案不承諾聽力內容
    home = read(site, 'score-rescue/index.html')
    assert '閱讀 100 題（聽力製作中）。' in home                  # 換回上線前的文字
    assert '目前還沒有聽力測驗（Listening）。' in home
    for n in (4, 5, 6, 7):
        assert '完整方案包含詞性小課第 4～7 課、30 天個人化路線和 3 份模擬試題。' in read(site, f'score-rescue/pos/l{n}.html')


def test_disabled_output_equals_pre_launch_text(tmp_path):
    """停用時，每個被開關的頁面＝原始檔只把聽力文案換回上線前文字，其他內容一個字都不變（和其他 PR 一起合併也成立）。"""
    site = make_site(tmp_path, enabled=False)
    assert run(site).returncode == 0
    for rel in sorted({r for r, *_ in listening_switch.PAIRS}):
        expected = (ROOT / rel).read_text(encoding='utf-8')
        for r, on, off, n in listening_switch.PAIRS:
            if r == rel:
                expected = expected.replace(on, off)
        assert read(site, rel) == expected, rel
    # 換回的文字就是上線前的版本（#111 之前網站上的句子）
    assert listening_switch.LESSON[1] == '完整方案包含詞性小課第 4～7 課、30 天個人化路線和 3 份模擬試題。'


def test_enabled_keeps_copy_and_link_target_exists(tmp_path):
    site = make_site(tmp_path, enabled=True)
    before = {p: p.read_bytes() for p in (site / 'score-rescue').rglob('*.html')}
    r = run(site)
    assert r.returncode == 0 and '啟用' in r.stdout, r.stdout + r.stderr
    assert {p: p.read_bytes() for p in (site / 'score-rescue').rglob('*.html')} == before    # 不修改任何檔案
    home = read(site, 'score-rescue/index.html')
    for t in ['聽力模考 33 題（Part 2、3）免費作答＋ 3 題示範詳解', '聽力模考 33 題（Part 2、3）的完整詳解', 'href="./listening/"']:
        assert t in home
    assert (site / 'score-rescue' / 'listening' / 'index.html').is_file()                      # 連結指向的頁面存在


@pytest.mark.parametrize('enabled', [False, True])
def test_copy_drift_fails_closed(tmp_path, enabled):
    """原始文案被改過、對不上時，兩種狀態都要失敗（部署停止），不能發布半套。"""
    site = make_site(tmp_path, enabled)
    p = site / 'score-rescue' / 'index.html'
    p.write_text(p.read_text(encoding='utf-8').replace('聽力測驗（Listening）請另做聽力模考。', '聽力另外做。'), encoding='utf-8')
    r = run(site)
    assert r.returncode != 0 and '找不到聽力文案' in (r.stdout + r.stderr)


def test_every_switch_text_exists_in_source():
    for rel, on, off, n in listening_switch.PAIRS:
        assert (ROOT / rel).read_text(encoding='utf-8').count(on) == n, (rel, on)
        assert '聽力模考' not in off and 'listening' not in off


@NEED_FULL
def test_real_stage_site_is_disabled_by_default(tmp_path):
    """實際執行 tools/stage_site.sh（Cloudflare Pages 與本機整理都走這裡）：沒有聽力頁 → 聽力文案與連結都不出現。"""
    import os
    env = {k: v for k, v in os.environ.items() if not k.startswith(('CF_PAGES', 'GSAT_', 'LISTENING_'))}
    out = tmp_path / 'site'
    tmp_page = ROOT / 'score-rescue' / '.test-index-switchprobe.html'       # 模擬其他測試留下的暫存頁（含聽力文字）
    tmp_page.write_text('<a href="./listening/">聽力模考</a>', encoding='utf-8')
    try:
        p = subprocess.run(['bash', 'tools/stage_site.sh', str(out)], cwd=ROOT, env=env, capture_output=True, text=True)
    finally:
        tmp_page.unlink()
    assert p.returncode == 0, p.stdout + p.stderr
    assert '聽力模考：停用' in p.stdout
    assert not (out / 'score-rescue' / tmp_page.name).exists()
    assert not (out / 'score-rescue' / 'listening').exists()
    for f in (out / 'score-rescue').rglob('*.html'):
        s = f.read_text(encoding='utf-8')
        assert 'listening/' not in s and '聽力模考' not in s, f
    assert not list((out / 'score-rescue').rglob('.test-*'))             # 測試暫存檔不進部署包
    # 延後模式（GitHub Pages 正式部署）：整理時不套用，由 pages.yml 之後的步驟套用
    out2 = tmp_path / 'site2'
    p2 = subprocess.run(['bash', 'tools/stage_site.sh', str(out2)], cwd=ROOT, env={**env, 'LISTENING_DEFER': '1'}, capture_output=True, text=True)
    assert p2.returncode == 0 and '聽力模考' not in p2.stdout
    assert 'href="./listening/"' in (out2 / 'score-rescue' / 'index.html').read_text(encoding='utf-8')


# ---- 啟用時的完整性檢查：任何必要內容缺少、空白、損壞或設定錯誤，都必須停止 ----
def _pub(lis):
    return json.loads((lis / 'listening-public.json').read_text(encoding='utf-8'))


def _save(lis, pub):
    (lis / 'listening-public.json').write_text(json.dumps(pub, ensure_ascii=False), encoding='utf-8')


def _html(lis, f):
    p = lis / 'index.html'
    p.write_text(f(p.read_text(encoding='utf-8')), encoding='utf-8')


def _pins(lis):
    return lis.parent.parent.parent / 'pins.json'


def _replace_audio(lis, key, b, pins=True):
    """換掉一段音檔，並同步更新題庫紀錄（和固定紀錄），讓檢查只剩下要測的那一項。"""
    (lis / 'audio' / key).write_bytes(b)
    meta = {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
    p = _pub(lis)
    p['audio'][key].update(meta)
    _save(lis, p)
    if pins:
        pf = json.loads(_pins(lis).read_text(encoding='utf-8'))
        pf['files'][key].update(meta)
        _pins(lis).write_text(json.dumps(pf), encoding='utf-8')


def _edit(lis, f):
    p = _pub(lis)
    f(p)
    _save(lis, p)


def _swap_files_and_records(lis, a, b):
    """兩段音檔連同題庫紀錄一起互換（檔案與 JSON 彼此一致），只有固定紀錄能發現。"""
    fa, fb = lis / 'audio' / a, lis / 'audio' / b
    ba, bb = fa.read_bytes(), fb.read_bytes()
    fa.write_bytes(bb), fb.write_bytes(ba)
    _edit(lis, lambda p: p['audio'].update({a: p['audio'][b], b: p['audio'][a]}))


def _p2_flow_removed(p):
    p['flow'] = [f for f in p['flow'] if f['type'] != 'p2']


def _flow_dup(p):
    p['flow'] = [({'type': 'p2', 'no': 5} if f.get('no') == 6 and f['type'] == 'p2' else f) for f in p['flow']]


def _flow_swap(p):
    i = next(i for i, f in enumerate(p['flow']) if f.get('no') == 3)
    p['flow'][i], p['flow'][i + 1] = p['flow'][i + 1], p['flow'][i]


def _set_order_swap(p):
    i = next(i for i, f in enumerate(p['flow']) if f.get('set') == 's1')
    p['flow'][i], p['flow'][i + 1] = p['flow'][i + 1], p['flow'][i]


def _conv_audio_swap(p):
    s1, s2 = (next(f for f in p['flow'] if f.get('set') == k) for k in ('s1', 's2'))
    s1['audio'], s2['audio'] = s2['audio'], s1['audio']


def _item_audio_swap(p):
    p['items']['3']['audio'], p['items']['4']['audio'] = p['items']['4']['audio'], p['items']['3']['audio']


# 每個情境：（破壞方式, 應該出現的錯誤訊息片段）— 確認是被「該項檢查」擋下，而不是被其他檢查碰巧擋下
BROKEN = {
    'empty_index': (lambda l: (l / 'index.html').write_text('', encoding='utf-8'), '聽力首頁不存在、空白'),
    'blank_whitespace_index': (lambda l: (l / 'index.html').write_text(' \n' * 4000, encoding='utf-8'), '聽力首頁不存在、空白'),
    'missing_index': (lambda l: (l / 'index.html').unlink(), '聽力首頁不存在、空白'),
    'not_listening_page': (lambda l: _html(l, lambda h: h.replace('多益聽力模考', '首頁')), '標題不符'),
    'test_supabase': (lambda l: _html(l, lambda h: h.replace(listening_switch.PROD_URL, 'https://qxjrhqylsfuvdayazcfy.supabase.co')), '沒有使用正式 Supabase'),
    'test_checkout_link': (lambda l: _html(l, lambda h: h.replace(listening_switch.PLAN_LINE, "var PLAN_URL='/pay-test/',HOME_URL='/';")), '測試環境設定'),
    'missing_json': (lambda l: (l / 'listening-public.json').unlink(), '缺少 listening-public.json'),
    'invalid_json': (lambda l: (l / 'listening-public.json').write_text('{"items": [', encoding='utf-8'), '無法解析'),
    'empty_json': (lambda l: (l / 'listening-public.json').write_text('', encoding='utf-8'), '無法解析'),
    'only_32_items': (lambda l: _edit(l, lambda p: p['items'].pop('33')), '題庫應為第 1～33 題'),
    'bad_answer_letter': (lambda l: _edit(l, lambda p: p['items']['3'].update(answer='D')), '選項或答案不符'),
    'p3_missing_options': (lambda l: _edit(l, lambda p: p['items']['20'].pop('options')), '選項缺少或空白'),
    'broken_set': (lambda l: _edit(l, lambda p: p['sets']['s2'].update(questions=[19, 20])), '題組 s2 應包含'),
    'paid_field_in_public': (lambda l: _edit(l, lambda p: p['items']['5'].update(explanation='付費')), '付費欄位 explanation'),
    'paid_file_present': (lambda l: (l / 'listening-paid.json').write_text('{}', encoding='utf-8'), 'listening-paid.json'),
    'paid_file_elsewhere': (lambda l: (l.parent / 'listening-paid.json').write_text('{}', encoding='utf-8'), 'listening-paid.json'),
    'missing_audio_file': (lambda l: (l / 'audio' / 'p2' / 'q07.mp3').unlink(), '缺少音檔 p2/q07.mp3'),
    'zero_byte_audio': (lambda l: (l / 'audio' / 'p3' / 'q20.mp3').write_bytes(b''), '是空的或大小與紀錄不同'),
    'not_mp3': (lambda l: _replace_audio(l, 'sys/soundcheck.mp3', b'<html>' + b'x' * 408), '不是有效的 MP3'),
    'audio_sha_mismatch': (lambda l: (l / 'audio' / 'p3' / 's3_conv.mp3').write_bytes(real_mp3(40)[0]), None),
    'only_41_audio': (lambda l: _edit(l, lambda p: p['audio'].pop('p2/dir.mp3')), '音檔應為 42 段'),
    'item_points_to_missing_audio': (lambda l: _edit(l, lambda p: p['items']['9'].update(audio='p2/q99.mp3')), '第 9 題的音檔應為'),
    'path_traversal': (lambda l: _edit(l, lambda p: (p['audio'].update({'../x.mp3': p['audio'].pop('p2/q01.mp3')}), p['items']['1'].update(audio='../x.mp3'))), '第 1 題的音檔應為'),
    'extra_file': (lambda l: (l / 'notes.txt').write_text('x', encoding='utf-8'), '多餘檔案'),
    'home_link_copy_missing': (lambda l: (lambda p: p.write_text(p.read_text(encoding='utf-8').replace(
        '聽力請做<a href="./listening/">聽力模考</a>', '聽力請做聽力模考'), encoding='utf-8'))(l.parent / 'index.html'), '找不到聽力文案'),
    'empty_listening_dir': (lambda l: shutil.rmtree(l) or l.mkdir(), '聽力首頁不存在、空白'),
    # ---- 第三輪審查新增 ----
    'p2_flow_removed': (lambda l: _edit(l, _p2_flow_removed), '播放流程應有 24 段'),
    'flow_missing_one': (lambda l: _edit(l, lambda p: p.update(flow=[f for f in p['flow'] if f.get('no') != 7])), '播放流程應有 24 段'),
    'flow_duplicate_question': (lambda l: _edit(l, _flow_dup), '應為第 6 題，實際第 5 題'),
    'flow_order_swapped': (lambda l: _edit(l, _flow_swap), '應為第 3 題，實際第 4 題'),
    'p3set_order_swapped': (lambda l: _edit(l, _set_order_swap), '應為題組 s1'),
    'flow_set_questions_wrong': (lambda l: _edit(l, lambda p: next(f for f in p['flow'] if f.get('set') == 's4').update(questions=[25, 26, 28])), '應為題組 s4'),
    'item_in_wrong_set': (lambda l: _edit(l, lambda p: p['items']['20'].update(set='s3')), '第 20 題應屬於題組 s2'),
    'p2_item_with_set': (lambda l: _edit(l, lambda p: p['items']['4'].update(set='s1')), '不應屬於題組'),
    'empty_question_text': (lambda l: _edit(l, lambda p: p['items']['18'].update(question='  ')), '題目空白'),
    'empty_option_text': (lambda l: _edit(l, lambda p: p['items']['25']['options'].update(B='')), '選項缺少或空白'),
    'item_audio_swapped': (lambda l: _edit(l, _item_audio_swap), '第 3 題的音檔應為 p2/q03.mp3'),
    'conv_audio_swapped': (lambda l: _edit(l, _conv_audio_swap), '音檔應為 p3/s1_conv.mp3'),
    'audio_files_and_records_swapped': (lambda l: _swap_files_and_records(l, 'p2/q03.mp3', 'p2/q04.mp3'), '與固定紀錄不同'),
    'header_only_mp3': (lambda l: _replace_audio(l, 'p3/q22.mp3', fake_mp3(7)), '無法完整解碼'),
    'truncated_mp3': (lambda l: _replace_audio(l, 'p3/s5_conv.mp3', real_mp3(36)[0][:len(real_mp3(36)[0]) // 2]), None),
}
# 第三輪審查新增、舊版（12/15 1de9f41～12a5d09）會錯誤通過的情境
NEW_IN_ROUND3 = ['p2_flow_removed', 'flow_missing_one', 'flow_duplicate_question', 'flow_order_swapped', 'p3set_order_swapped',
                 'flow_set_questions_wrong', 'item_in_wrong_set', 'p2_item_with_set', 'empty_question_text', 'empty_option_text',
                 'item_audio_swapped', 'conv_audio_swapped', 'audio_files_and_records_swapped', 'header_only_mp3', 'truncated_mp3']


def test_valid_fixture_passes(tmp_path):
    site = make_site(tmp_path, enabled=True)
    r = run(site)
    assert r.returncode == 0 and '啟用' in r.stdout, r.stdout + r.stderr


@pytest.mark.parametrize('case', sorted(BROKEN))
def test_enabled_broken_content_stops_deploy(tmp_path, case):
    site = make_site(tmp_path, enabled=True)
    mutate, expect = BROKEN[case]
    mutate(site / 'score-rescue' / 'listening')
    r = run(site)
    out = r.stdout + r.stderr
    assert r.returncode != 0, f'{case} 應該停止部署：' + out
    assert '::error::' in out
    if expect:
        assert expect in out, f'{case} 應由「{expect}」擋下，實際：{out.strip()}'


def test_truncated_and_sha_cases_caught_by_expected_check(tmp_path):
    """截斷的 MP3：大小與 SHA 都已同步更新，只能靠實際解碼的長度發現；SHA 不符：在解碼前就被擋下。"""
    site = make_site(tmp_path, enabled=True)
    BROKEN['truncated_mp3'][0](site / 'score-rescue' / 'listening')
    out = run(site).stderr
    assert '無法完整解碼' in out or '解碼長度' in out, out
    site2 = make_site(tmp_path / 'b', enabled=True)
    BROKEN['audio_sha_mismatch'][0](site2 / 'score-rescue' / 'listening')
    out2 = run(site2).stderr
    assert 'SHA-256 不同' in out2 or '大小與紀錄不同' in out2, out2


def test_real_pins_match_42_production_files():
    pins = json.loads((ROOT / 'tools' / 'listening_audio_pins.json').read_text(encoding='utf-8'))['files']
    assert sorted(pins) == sorted(AUDIO_KEYS)
    assert all(len(v['sha256']) == 64 and v['bytes'] > 10000 and v['sec'] > 1 for v in pins.values())


def test_missing_ffmpeg_fails_closed(tmp_path, monkeypatch):
    """找不到 FFmpeg 時不能略過解碼檢查，必須停止。"""
    site = make_site(tmp_path, enabled=True)
    monkeypatch.setattr(listening_switch, 'find_ffmpeg', lambda: None)
    with pytest.raises(SystemExit) as e:
        listening_switch.verify_listening(site, site.parent / 'pins.json')
    assert '找不到 FFmpeg' in str(e.value)


@NEED_FULL
def test_stage_site_fails_when_switch_script_missing(tmp_path):
    """正式 repo（有 Score Rescue 課程頁）缺少 listening_switch.py 時，整理網站必須失敗，不能略過檢查。"""
    import os
    r = tmp_path / 'repo'
    (r / 'tools').mkdir(parents=True)
    for f in ('stage_site.sh', 'gsat_audio_provenance.py', 'gsat_public_exams.py', 'gsat_vocab_signoff.py', 'gsat_public_vocab.py'):
        if (ROOT / 'tools' / f).exists():
            shutil.copy(ROOT / 'tools' / f, r / 'tools')
    shutil.copytree(ROOT / 'gsat', r / 'gsat', ignore=shutil.ignore_patterns('tests', '__pycache__'))
    shutil.copytree(ROOT / 'docs' / 'gsat', r / 'docs' / 'gsat')            # GSAT 整理需要的基準資料（原樣複製，不修改）
    for f in ['index.html', 'style.css', 'app.js', 'quotes.js', 'audio/1.mp3', 'score-rescue/index.html', 'score-rescue/pos/l4.html']:
        (r / f).parent.mkdir(parents=True, exist_ok=True)
        (r / f).write_text('x')
    env = {k: v for k, v in os.environ.items() if not k.startswith(('CF_PAGES', 'GSAT_', 'LISTENING_'))}
    for extra in ({}, {'LISTENING_DEFER': '1'}):                 # 延後模式也一樣要求
        p = subprocess.run(['bash', 'tools/stage_site.sh', '_site'], cwd=r, env={**env, **extra}, capture_output=True, text=True)
        assert p.returncode != 0 and '缺少 tools/listening_switch.py' in p.stdout + p.stderr, extra
        shutil.rmtree(r / '_site', ignore_errors=True)
