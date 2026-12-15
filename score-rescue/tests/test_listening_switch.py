"""聽力模考開關（tools/listening_switch.py）：停用時首頁沒有聽力連結、方案不承諾聽力；啟用時文案與連結完整保留。"""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SWITCH = ROOT / 'tools' / 'listening_switch.py'
sys.path.insert(0, str(ROOT / 'tools'))
import listening_switch  # noqa: E402

PROMISES = ['聽力模考 33 題（Part 2、3）免費作答', '聽力模考 33 題（Part 2、3）的完整詳解', '聽力模考完整詳解', 'href="./listening/"']


def make_site(tmp_path, enabled):
    site = tmp_path / '_site'
    shutil.copytree(ROOT / 'score-rescue', site / 'score-rescue', ignore=shutil.ignore_patterns('tests', 'private', '.test-*'))
    if enabled:
        (site / 'score-rescue' / 'listening').mkdir()
        (site / 'score-rescue' / 'listening' / 'index.html').write_text('<!doctype html><title>聽力模考</title>', encoding='utf-8')
    return site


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
    """停用時，第 4～7 課與 #111 之前的網站逐字相同；首頁只差一個不提聽力的標籤（「閱讀 100 題」）。"""
    site = make_site(tmp_path, enabled=False)
    assert run(site).returncode == 0
    base = 'origin/claude/daily-quotes-website-lbh2wi'
    if subprocess.run(['git', 'rev-parse', '--verify', '-q', base], cwd=ROOT, capture_output=True).returncode:
        pytest.skip('沒有基準分支')
    for n in (4, 5, 6, 7):
        old = subprocess.run(['git', 'show', f'{base}:score-rescue/pos/l{n}.html'], cwd=ROOT, capture_output=True, text=True).stdout
        if '聽力模考' not in old and '3 份模擬試題' in old:
            assert read(site, f'score-rescue/pos/l{n}.html') == old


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


@pytest.mark.skipif(not (ROOT / 'gsat').is_dir(), reason='CI 的 Score Rescue 測試只取部分檔案（沒有 gsat/），無法執行完整整理；本機完整 checkout 與 Deploy site 的 PR 乾跑會執行')
def test_real_stage_site_is_disabled_by_default(tmp_path):
    """實際執行 tools/stage_site.sh（Cloudflare Pages 與本機整理都走這裡）：沒有聽力頁 → 聽力文案與連結都不出現。"""
    import os
    env = {k: v for k, v in os.environ.items() if not k.startswith(('CF_PAGES', 'GSAT_', 'LISTENING_'))}
    out = tmp_path / 'site'
    p = subprocess.run(['bash', 'tools/stage_site.sh', str(out)], cwd=ROOT, env=env, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert '聽力模考：停用' in p.stdout
    assert not (out / 'score-rescue' / 'listening').exists()
    for f in (out / 'score-rescue').rglob('*.html'):
        if f.name.startswith('.'):
            continue                                             # 其他測試同時產生的本機暫存頁，不屬於部署內容
        s = f.read_text(encoding='utf-8')
        assert 'listening/' not in s and '聽力模考' not in s, f
    # 延後模式（GitHub Pages 正式部署）：整理時不套用，由 pages.yml 之後的步驟套用
    out2 = tmp_path / 'site2'
    p2 = subprocess.run(['bash', 'tools/stage_site.sh', str(out2)], cwd=ROOT, env={**env, 'LISTENING_DEFER': '1'}, capture_output=True, text=True)
    assert p2.returncode == 0 and '聽力模考' not in p2.stdout
    assert 'href="./listening/"' in (out2 / 'score-rescue' / 'index.html').read_text(encoding='utf-8')
