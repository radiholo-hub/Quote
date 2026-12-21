"""部署檔案整理（tools/stage_site.sh）：GitHub Pages 與 Cloudflare Pages 共用。
內容要和原本部署流程直接複製的結果完全相同；只有在 Cloudflare 建置（CF_PAGES=1）時多一個 noindex 的 _headers。"""
import filecmp
import os
import shutil
import subprocess

import pytest

from conftest import ROOT

SCRIPT = ROOT.parent / 'tools' / 'stage_site.sh'
HEADERS = ('https://:project.pages.dev/*\n  X-Robots-Tag: noindex\n\n'
           'https://:version.:project.pages.dev/*\n  X-Robots-Tag: noindex\n')


@pytest.fixture
def repo(tmp_path):
    """一個縮小版的 repo：部署會用到的檔案，加上不該部署的檔案。"""
    r = tmp_path / 'repo'
    files = ['index.html', 'style.css', 'app.js', 'quotes.js', 'audio/001.mp3', 'audio/m/en/001.mp3',
             'gsat/index.html', 'gsat/app.js', 'gsat/data/mock.js', 'gsat/exam/exams.js', 'gsat/exam/answers.js', 'gsat/exam/nonmc.js',
             'gsat/exam/explain.js', 'gsat/exam/mixed.js', 'gsat/exam/vocab_index.js', 'gsat/audio/abc.mp3', 'gsat/exam/img/a.jpg', 'gsat/exam/img/ns/b.jpg', 'gsat/tests/test_x.py', 'score-rescue/index.html', 'score-rescue/privacy.html', 'score-rescue/audio/ab.mp3', 'score-rescue/.gitignore',
             'README.md', 'tools/make_audio.py', '.github/workflows/pages.yml', 'notes.md']
    for f in files:
        (r / f).parent.mkdir(parents=True, exist_ok=True)
        (r / f).write_text('x ' + f)
    (r / 'tools').mkdir(exist_ok=True)
    shutil.copy(SCRIPT, r / 'tools' / 'stage_site.sh')
    shutil.copy(SCRIPT.parent / 'gsat_audio_provenance.py', r / 'tools' / 'gsat_audio_provenance.py')
    shutil.copy(SCRIPT.parent / 'gsat_public_exams.py', r / 'tools' / 'gsat_public_exams.py')
    for t in ('gsat_vocab_signoff.py', 'gsat_public_vocab.py'):                                           # 單字資料投影（缺少時整理必須失敗，不可跳過）
        shutil.copy(SCRIPT.parent / t, r / 'tools' / t)
    shutil.copy(SCRIPT.parent / 'listening_switch.py', r / 'tools' / 'listening_switch.py')   # 正式 repo 一定有（缺少時整理會失敗）
    # 公開輸出工具會解析 gsat/exam 的資料格式，所以用最小的有效內容取代上面的佔位文字
    (r / 'gsat' / 'data' / 'figures').mkdir(parents=True)
    (r / 'gsat' / 'data' / 'figures' / '115-38.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"/>')       # 原創替代圖 allowlist 裡的檔案
    ex = r / 'gsat' / 'exam'
    (ex / 'exams.js').write_text('window.EXAMS = [{"year":"115","sections":[{"type":"vocab","name":"詞彙","groups":[{"questions":[{"n":1,"stem":"Q?","opts":["a","b"]},{"n":38,"stem":"Fig?","opts":["圖 A","圖 B"],"img":"exam/img/a.jpg"}]}]}]}];\n')
    for f, v in (('answers.js', "window.ANSWERS = {'115': \"AB\"};\n"), ('explain.js', 'window.EXPLAIN = {};\n'), ('vocab_index.js', 'window.VOCAB_INDEX = {"meta":{"schema":1,"questions":0,"units":0,"years":["115"],"entriesIndexed":0,"scope":"s","notice":"n","rules":["r"]},"entries":{}};\n')):
        (ex / f).write_text('// 維護者註解\n' + v)
    (r / 'docs' / 'gsat').mkdir(parents=True)
    shutil.copytree(SCRIPT.parent.parent / 'docs' / 'gsat' / 'vocab-legacy', r / 'docs' / 'gsat' / 'vocab-legacy')      # legacy 基準快照
    for f in ('vocab.js', 'ext_practice.js', 'audio_manifest.js'):                                       # 投影工具檢查的三個單字資料檔（複製真實內容，與基準一致）
        shutil.copy(SCRIPT.parent.parent / 'gsat' / 'data' / f, r / 'gsat' / 'data' / f)
    (r / 'docs' / 'gsat' / 'audio-provenance.json').write_text('{"schema":1,"productionEngines":["azure-paid"],"files":{}}')
    return r


def stage(repo, out, cf=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('CF_PAGES', 'LISTENING_'))}
    # 縮小版 repo 的頁面是佔位文字（沒有聽力文案），聽力開關延後不執行；開關本身由 test_listening_switch.py 驗證
    env['LISTENING_DEFER'] = '1'
    if cf:
        env['CF_PAGES'] = '1'
    return subprocess.run(['bash', 'tools/stage_site.sh', out], cwd=repo, env=env, capture_output=True, text=True)


def old_inline(repo, out):
    """原本 pages.yml 裡直接執行的整理步驟。"""
    subprocess.run('mkdir %s && cp index.html style.css app.js quotes.js %s/ && cp -r audio %s/audio && cp -r score-rescue %s/score-rescue'
                   % ((out,) * 4), cwd=repo, shell=True, check=True)


def same_tree(a, b, ignore=()):
    """兩個資料夾內容完全相同；ignore 是第一層要略過的名稱（學測英文 gsat/ 另有自己的測試）。"""
    c = filecmp.dircmp(a, b, ignore=list(ignore) + filecmp.DEFAULT_IGNORES)
    if c.left_only or c.right_only or c.diff_files or c.funny_files:
        return False
    return all(same_tree(os.path.join(a, d), os.path.join(b, d)) for d in c.common_dirs)


def test_same_files_as_previous_deploy_step(repo):
    old_inline(repo, 'old')
    p = stage(repo, '_site')
    assert p.returncode == 0, p.stdout + p.stderr
    assert same_tree(repo / 'old', repo / '_site', ignore=('gsat',))
    assert not (repo / '_site' / '_headers').exists()
    assert not (repo / '_site' / 'tools').exists() and not (repo / '_site' / 'README.md').exists()


def test_cloudflare_build_adds_noindex_for_both_pages_dev_urls(repo):
    old_inline(repo, 'old')
    p = stage(repo, '_site', cf=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert (repo / '_site' / '_headers').read_text() == HEADERS
    (repo / '_site' / '_headers').unlink()
    assert same_tree(repo / 'old', repo / '_site', ignore=('gsat',))


def files_under(d):
    return sorted(str(p.relative_to(d)) for p in d.rglob('*') if p.is_file())


def stage_gsat(repo, publish=None):
    """publish=None 不設定（預設發布 allowlist）；'0' 緊急關閉（只放空殼）。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith(('CF_PAGES', 'GSAT_', 'LISTENING_'))}
    env['LISTENING_DEFER'] = '1'                     # 縮小版 repo 沒有聽力文案，開關延後（見 stage()）
    if publish is not None:
        env['GSAT_PUBLISH_EXAMS'] = publish
    p = subprocess.run(['bash', 'tools/stage_site.sh', '_site'], cwd=repo, env=env, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    return repo / '_site' / 'gsat'


def test_gsat_default_publishes_only_the_exam_allowlist(repo):
    """歷屆試題文字／答案／詳解／索引依 allowlist 公開；圖片、img/、測試檔不公開；非選擇題與混合題只有空殼。"""
    g = stage_gsat(repo)
    assert files_under(g) == ['app.js', 'data/audio_manifest.js', 'data/ext_practice.js', 'data/figures/115-38.svg', 'data/mock.js', 'data/vocab.js', 'exam/answers.js', 'exam/exams.js', 'exam/explain.js', 'exam/mixed.js', 'exam/nonmc.js', 'exam/vocab_index.js', 'index.html']
    exams = (g / 'exam' / 'exams.js').read_text(encoding='utf8')
    assert '"stem":"Q?"' in exams and 'exam/img' not in exams and '"img":"data/figures/115-38.svg"' in exams and '"imgSource":"original replacement illustration"' in exams   # 附圖題改用 allowlist 的原創替代圖
    assert (g / 'exam' / 'nonmc.js').read_text() == 'window.NONMC={};\n' and (g / 'exam' / 'mixed.js').read_text() == 'window.MIXED={};\n'
    assert not (g / 'exam' / 'img').exists() and '維護者註解' not in (g / 'exam' / 'answers.js').read_text(encoding='utf8')


def test_gsat_emergency_off_switch_publishes_only_empty_shells(repo):
    g = stage_gsat(repo, publish='0')
    assert files_under(g) == ['app.js', 'data/audio_manifest.js', 'data/ext_practice.js', 'data/figures/115-38.svg', 'data/mock.js', 'data/vocab.js', 'exam/answers.js', 'exam/exams.js', 'exam/explain.js', 'exam/mixed.js', 'exam/nonmc.js', 'exam/vocab_index.js', 'index.html']
    assert (g / 'exam' / 'exams.js').read_text() == 'window.EXAMS=[];\n'
    assert (g / 'exam' / 'answers.js').read_text() == 'window.ANSWERS={};\n'
    assert (g / 'exam' / 'nonmc.js').read_text() == 'window.NONMC={};\n'
    assert (g / 'exam' / 'explain.js').read_text() == 'window.EXPLAIN={};\n'
    assert (g / 'exam' / 'mixed.js').read_text() == 'window.MIXED={};\n'
    assert (g / 'exam' / 'vocab_index.js').read_text() == 'window.VOCAB_INDEX=null;\n'


def test_gsat_unknown_publish_flag_value_is_refused(repo):
    """GSAT_PUBLISH_EXAMS 只接受空值、1、0；其他值視為設定錯誤，整理直接失敗且不留輸出。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith(('CF_PAGES', 'GSAT_', 'LISTENING_'))}
    env['LISTENING_DEFER'] = '1'                     # 縮小版 repo 沒有聽力文案，開關延後（見 stage()）
    env['GSAT_PUBLISH_EXAMS'] = 'true'
    p = subprocess.run(['bash', 'tools/stage_site.sh', '_site'], cwd=repo, env=env, capture_output=True, text=True)
    assert p.returncode != 0 and not (repo / '_site').exists()


def test_gsat_audio_without_official_provenance_is_not_deployed(repo):
    g = stage_gsat(repo)
    assert not (g / 'audio' / 'abc.mp3').exists()                         # 沒有來源紀錄的 mp3 不部署
    assert (repo / '_site' / 'audio' / '001.mp3').exists() and (repo / '_site' / 'score-rescue' / 'audio' / 'ab.mp3').exists()        # 多益與每日佳句的音檔不受影響


def test_refuses_existing_output(repo):
    (repo / '_site').mkdir()
    p = stage(repo, '_site')
    assert p.returncode != 0


def test_private_lessons_never_deployed(repo):
    """在有教材的工作目錄部署：private/、上傳用壓縮檔、完整頁面備份、第 4～7 課影片都不會進公開輸出。"""
    for f in ['score-rescue/private/l4.js', 'score-rescue/private/l4.full.html', 'score-rescue/private/lesson4.mp4',
              'score-rescue/private/audio-texts-paid.json', 'score-rescue/lessons_upload.zip', 'score-rescue/pos/lesson5.mp4',
              'score-rescue/tests/test_l4.py', 'score-rescue/pos/l4.html', 'score-rescue/private/final.js', 'score-rescue/private/exams.json']:
        (repo / f).parent.mkdir(parents=True, exist_ok=True)
        (repo / f).write_text('x ' + f)
    p = stage(repo, '_site')
    assert p.returncode == 0, p.stdout + p.stderr
    out = repo / '_site' / 'score-rescue'
    assert not (out / 'private').exists() and not (out / 'tests').exists()
    assert not (out / 'lessons_upload.zip').exists() and not (out / 'pos' / 'lesson5.mp4').exists()
    assert (out / 'pos' / 'l4.html').exists(), '公開外殼照常部署'


@pytest.mark.parametrize('leak', ['score-rescue/pos/l6.html', 'score-rescue/pos/l6.js', 'score-rescue/pos/final.html'])
def test_deploy_fails_if_paid_content_leaks(repo, leak):
    (repo / leak).parent.mkdir(parents=True, exist_ok=True)
    (repo / leak).write_text('var PR=[{"id": "L6-PR-01"}];' if 'l6' in leak else 'FINAL=[{"id": "FINAL-01"}];')
    p = stage(repo, '_site')
    assert p.returncode != 0 and '完整方案教材' in p.stdout + p.stderr


def test_test_temp_files_never_deployed(repo):
    """本機測試暫存頁（.test-index*.html）不進部署包；其餘檔案（含 .gitignore）與原本的部署步驟相同。"""
    (repo / 'score-rescue' / '.test-index.html').write_text('<a href="./listening/">聽力模考</a>')
    (repo / 'score-rescue' / '.test-index-ecpay.html').write_text('x')
    p = stage(repo, '_site')
    assert p.returncode == 0, p.stdout + p.stderr
    out = repo / '_site' / 'score-rescue'
    assert not list(out.rglob('.test-*'))
    assert (out / '.gitignore').exists()


def test_switch_script_required_for_score_rescue_site(repo):
    """有 Score Rescue 課程頁（pos/l4.html）時，缺少 tools/listening_switch.py 必須停止，延後模式也一樣。"""
    (repo / 'score-rescue' / 'pos').mkdir(parents=True, exist_ok=True)
    (repo / 'score-rescue' / 'pos' / 'l4.html').write_text('x')
    (repo / 'tools' / 'listening_switch.py').unlink()
    p = stage(repo, '_site')
    assert p.returncode != 0 and '缺少 tools/listening_switch.py' in p.stdout + p.stderr
