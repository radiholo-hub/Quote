"""聽力模考開關（tools/listening_switch.py）：停用時首頁沒有聽力連結、方案不承諾聽力；啟用時文案與連結完整保留。"""
import hashlib
import json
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
    shutil.copytree(ROOT / 'score-rescue', site / 'score-rescue', ignore=shutil.ignore_patterns('tests', 'private', '.test-*'))
    if enabled:
        make_listening(site / 'score-rescue' / 'listening')
    return site


def fake_mp3(seed: int) -> bytes:
    """合成的最小 MP3（ID3 標頭＋MPEG 音框標頭＋填充），不是真的音檔內容。"""
    return b'ID3\x04\x00\x00\x00\x00\x00\x00' + b'\xff\xfb\x90\x64' + bytes([seed % 256]) * 400


def make_listening(lis: Path):
    """依正式結構產生的「合成」聽力資料夾（33 題、6 題組、42 段音檔），只用來測檢查程式。"""
    keys = ['sys/soundcheck.mp3', 'p2/dir.mp3', 'p3/dir.mp3'] + [f'p2/q{n:02d}.mp3' for n in range(1, 16)] \
        + [f'p3/s{i}_conv.mp3' for i in range(1, 7)] + [f'p3/q{n}.mp3' for n in range(16, 34)]
    assert len(keys) == 42
    audio = {}
    for i, k in enumerate(keys):
        b = fake_mp3(i)
        (lis / 'audio' / k).parent.mkdir(parents=True, exist_ok=True)
        (lis / 'audio' / k).write_bytes(b)
        audio[k] = {'sec': 1.0, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
    items, sets, flow = {}, {}, [{'type': 'soundcheck', 'audio': 'sys/soundcheck.mp3'}, {'type': 'directions', 'part': 2, 'audio': 'p2/dir.mp3'}]
    for n in range(1, 16):
        items[str(n)] = {'no': n, 'part': 2, 'set': None, 'answer': 'B', 'audio': f'p2/q{n:02d}.mp3', 'letters': ['A', 'B', 'C']}
        flow.append({'type': 'p2', 'no': n})
    flow.append({'type': 'directions', 'part': 3, 'audio': 'p3/dir.mp3'})
    for i in range(1, 7):
        qs = [13 + 3 * i, 14 + 3 * i, 15 + 3 * i]
        sets[f's{i}'] = {'set': f's{i}', 'questions': qs, 'graphic': None}
        flow.append({'type': 'p3_set', 'set': f's{i}', 'audio': f'p3/s{i}_conv.mp3'})
        for n in qs:
            items[str(n)] = {'no': n, 'part': 3, 'set': f's{i}', 'answer': 'D', 'audio': f'p3/q{n}.mp3', 'letters': ['A', 'B', 'C', 'D'],
                             'question': 'Q?', 'options': {x: x for x in 'ABCD'}}
    pub = {'version': 1, 'audio_base': 'audio/', 'audio': audio, 'flow': flow, 'items': items, 'sets': sets}
    (lis / 'listening-public.json').write_text(json.dumps(pub, ensure_ascii=False), encoding='utf-8')
    html = ('<!doctype html><html lang="zh-Hant"><head><title>多益聽力模考｜Score Rescue</title></head><body>'
            f"<script>var SB_URL='{listening_switch.PROD_URL}',SB_KEY='{listening_switch.PROD_KEY}';"
            f"{listening_switch.PLAN_LINE}var CFG={{data:'listening-public.json',paidFn:'paid-content'}};</script>"
            + '<!-- 合成測試頁 -->' * 500 + '</body></html>')
    (lis / 'index.html').write_text(html, encoding='utf-8')
    return pub


def run(site):
    return subprocess.run([sys.executable, str(SWITCH), str(site)], capture_output=True, text=True)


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


def _replace_audio(lis, key, b):
    (lis / 'audio' / key).write_bytes(b)
    p = _pub(lis)
    p['audio'][key].update(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
    _save(lis, p)


BROKEN = {
    'empty_index': lambda l: (l / 'index.html').write_text('', encoding='utf-8'),
    'blank_whitespace_index': lambda l: (l / 'index.html').write_text(' \n' * 4000, encoding='utf-8'),
    'missing_index': lambda l: (l / 'index.html').unlink(),
    'not_listening_page': lambda l: _html(l, lambda h: h.replace('多益聽力模考', '首頁')),
    'test_supabase': lambda l: _html(l, lambda h: h.replace(listening_switch.PROD_URL, 'https://qxjrhqylsfuvdayazcfy.supabase.co')),
    'test_checkout_link': lambda l: _html(l, lambda h: h.replace(listening_switch.PLAN_LINE, "var PLAN_URL='/pay-test/',HOME_URL='/';")),
    'missing_json': lambda l: (l / 'listening-public.json').unlink(),
    'invalid_json': lambda l: (l / 'listening-public.json').write_text('{"items": [', encoding='utf-8'),
    'empty_json': lambda l: (l / 'listening-public.json').write_text('', encoding='utf-8'),
    'only_32_items': lambda l: _save(l, {**_pub(l), 'items': {k: v for k, v in _pub(l)['items'].items() if k != '33'}}),
    'bad_answer_letter': lambda l: _save(l, (lambda p: (p['items']['3'].update(answer='D'), p)[1])(_pub(l))),
    'p3_missing_options': lambda l: _save(l, (lambda p: (p['items']['20'].pop('options'), p)[1])(_pub(l))),
    'broken_set': lambda l: _save(l, (lambda p: (p['sets']['s2'].update(questions=[19, 20]), p)[1])(_pub(l))),
    'paid_field_in_public': lambda l: _save(l, (lambda p: (p['items']['5'].update(explanation='付費'), p)[1])(_pub(l))),
    'paid_file_present': lambda l: (l / 'listening-paid.json').write_text('{}', encoding='utf-8'),
    'paid_file_elsewhere': lambda l: (l.parent / 'listening-paid.json').write_text('{}', encoding='utf-8'),
    'missing_audio_file': lambda l: (l / 'audio' / 'p2' / 'q07.mp3').unlink(),
    'zero_byte_audio': lambda l: (l / 'audio' / 'p3' / 'q20.mp3').write_bytes(b''),
    'not_mp3': lambda l: _replace_audio(l, 'sys/soundcheck.mp3', b'<html>' + b'x' * 408),   # 大小與 SHA 都更新，只剩「不是 MP3」
    'audio_sha_mismatch': lambda l: (l / 'audio' / 'p3' / 's3_conv.mp3').write_bytes(fake_mp3(999)),
    'only_41_audio': lambda l: _save(l, (lambda p: (p['audio'].pop('p2/dir.mp3'), p)[1])(_pub(l))),
    'item_points_to_missing_audio': lambda l: _save(l, (lambda p: (p['items']['9'].update(audio='p2/q99.mp3'), p)[1])(_pub(l))),
    'path_traversal': lambda l: _save(l, (lambda p: (p['audio'].update({'../x.mp3': p['audio'].pop('p2/q01.mp3')}),
                                                  p['items']['1'].update(audio='../x.mp3'), p)[2])(_pub(l))),
    'extra_file': lambda l: (l / 'notes.txt').write_text('x', encoding='utf-8'),
    'home_link_copy_missing': lambda l: (lambda p: p.write_text(p.read_text(encoding='utf-8').replace(
        '聽力請做<a href="./listening/">聽力模考</a>', '聽力請做聽力模考'), encoding='utf-8'))(l.parent / 'index.html'),
    'empty_listening_dir': lambda l: shutil.rmtree(l) or l.mkdir(),
}


def test_valid_fixture_passes(tmp_path):
    site = make_site(tmp_path, enabled=True)
    r = run(site)
    assert r.returncode == 0 and '啟用' in r.stdout, r.stdout + r.stderr


@pytest.mark.parametrize('case', sorted(BROKEN))
def test_enabled_broken_content_stops_deploy(tmp_path, case):
    site = make_site(tmp_path, enabled=True)
    BROKEN[case](site / 'score-rescue' / 'listening')
    r = run(site)
    assert r.returncode != 0, f'{case} 應該停止部署：' + r.stdout
    assert '::error::' in r.stdout + r.stderr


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
