"""付費專屬語音私有化（12/27 Lo 核准方案 A）：
  - 513 個付費專屬語音只有雜湊檔名清單（score-rescue/tools/paid_audio_hashes.json），不含題目文字；repo 原始檔不刪除。
  - 部署整理（tools/stage_site.sh）從公開輸出排除這 513 檔，167 個與免費頁共用的音檔照常公開。
  - 網頁：清單內的語音一律向 paid-content 申請短效網址（每次申請即時驗證資格）；取不到改用裝置語音，絕不改用公開檔。
"""
import json
import subprocess

import pytest

from conftest import ROOT, STUB, TEST_PAGE
from test_stage_site import repo, stage  # noqa: F401  （沿用縮小版 repo）

LIST = json.loads((ROOT / 'tools' / 'paid_audio_hashes.json').read_text(encoding='utf-8'))['hashes']
PAGE = (ROOT / 'index.html').read_text(encoding='utf-8')


HAS_AUDIO = (ROOT / 'audio').is_dir()   # CI 只取部分檔案（不含 142 MB 的音檔），音檔相關的兩項在有完整工作目錄時執行
need_audio = pytest.mark.skipif(not HAS_AUDIO, reason='CI 的部分取出不含 score-rescue/audio')


def test_list_is_513_hash_names_only_and_matches_page():
    assert len(LIST) == 513 == len(set(LIST))
    assert all(10 <= len(h) <= 16 and int(h, 16) >= 0 for h in LIST)
    assert ("const PAID_AUDIO_LIST='%s';" % ','.join(LIST)) in PAGE


@need_audio
def test_repo_originals_are_kept():
    assert all((ROOT / 'audio' / (h + '.mp3')).exists() for h in LIST), 'repo 原始檔沒有刪除'


def test_stage_excludes_paid_audio_and_keeps_others(repo):  # noqa: F811
    (repo / 'score-rescue' / 'tools').mkdir(parents=True, exist_ok=True)
    (repo / 'score-rescue' / 'tools' / 'paid_audio_hashes.json').write_text(json.dumps({'hashes': LIST[:3]}))
    for h in LIST[:3] + ['aaaaaaaaaaaaaa', 'bbbbbbbbbbbbbb']:
        (repo / 'score-rescue' / 'audio' / (h + '.mp3')).write_text('mp3 ' + h)
    p = stage(repo, '_site')
    assert p.returncode == 0, p.stdout + p.stderr
    out = repo / '_site' / 'score-rescue' / 'audio'
    assert not any((out / (h + '.mp3')).exists() for h in LIST[:3])
    assert (out / 'aaaaaaaaaaaaaa.mp3').exists() and (out / 'bbbbbbbbbbbbbb.mp3').exists() and (out / 'ab.mp3').exists()
    assert all((repo / 'score-rescue' / 'audio' / (h + '.mp3')).exists() for h in LIST[:3]), '只排除部署輸出，不刪原始檔'


@need_audio
def test_real_repo_stage_output_has_none_of_the_513(tmp_path):
    """用真實 repo 的 score-rescue/audio 跑排除步驟（只跑語音這一段，其他部署步驟由 test_stage_site 測）。"""
    import shutil
    out = tmp_path / 'sr'
    shutil.copytree(ROOT / 'audio', out / 'audio')
    script = (ROOT.parent / 'tools' / 'stage_site.sh').read_text()
    py = script[script.index("import json, pathlib, sys\nout, hs"):script.index("PY\nfi")]
    r = subprocess.run(['python3', '-', str(out), str(ROOT / 'tools' / 'paid_audio_hashes.json')], input=py, text=True, capture_output=True)
    assert r.returncode == 0, r.stderr
    left = {p.stem for p in (out / 'audio').glob('*.mp3')}
    assert not (left & set(LIST))
    assert len(left) == len(list((ROOT / 'audio').glob('*.mp3'))) - 513


# ---------- 網頁播放 ----------

AUD = r"""(function(){window.__aud=[];const A=window.Audio;window.Audio=function(src){const a=new A();a.__src=src||'';window.__aud.push(a);
  Object.defineProperty(a,'src',{get(){return a.__src},set(v){a.__src=v;window.__aud.push({set:v})}});a.play=function(){window.__aud.push({play:a.__src});return Promise.resolve()};return a};
  window.__tts=[];Object.defineProperty(window,'speechSynthesis',{configurable:true,value:{cancel(){},speak(u){window.__tts.push(u.text)}}});window.SpeechSynthesisUtterance=function(t){this.text=t}})();"""

SIGNED = r"""(function(){const of=window.fetch.bind(window);window.fetch=async(u,o)=>{const m=String(u).match(/paid-content[?]f=audio&h=([0-9a-f]+)/);if(!m)return of(u,o);
  window.__audreq=(window.__audreq||0)+1;const k=window.__SBK||{};const paid='paidUsers' in k?k.paidUsers.indexOf((k.user||{id:'1'}).id)>=0:!!k.paid;
  if(!paid)return new Response('{"error":"not_paid"}',{status:403});
  return new Response(JSON.stringify({urls:{[m[1]]:'https://signed.example/audio/'+m[1]+'.mp3?token=t'},ttl:300}),{status:200})}})();"""


@pytest.fixture
def pg(browser):
    made = []

    def _open(sbk):
        c = browser.new_context(viewport={'width': 390, 'height': 844})
        made.append(c)
        c.add_init_script('window.__SBK=%s;' % json.dumps(sbk))
        c.add_init_script(AUD)
        c.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB))
        p = c.new_page()
        p.goto(TEST_PAGE.as_uri())
        p.wait_for_function('window.__t&&window.__t.S')
        p.evaluate(SIGNED)
        p.wait_for_timeout(400)
        return p
    yield _open
    for c in made:
        c.close()


def test_paid_member_gets_short_lived_url_never_public_file(pg):
    p = pg({'paid': True})
    h = LIST[0]
    p.evaluate("h=>__t.speakPaid('x',h)", h)
    p.wait_for_timeout(300)
    log = p.evaluate("()=>window.__aud.map(x=>(typeof x.set==='string'?x.set:typeof x.play==='string'?x.play:typeof x.__src==='string'?x.__src:''))")
    assert any(s.startswith('https://signed.example/audio/' + h) for s in log)
    assert not any(s.startswith('audio/') for s in log), '不會改用公開檔'
    assert p.evaluate("()=>window.__audreq") == 1


def test_free_or_logged_out_user_falls_back_to_device_voice_without_public_file(pg):
    for sbk in ({'paid': False}, {'user': None}):
        p = pg(sbk)
        p.evaluate("h=>__t.speakPaid('hello paid text',h)", LIST[1])
        p.wait_for_timeout(300)
        log = p.evaluate("()=>window.__aud.map(x=>(typeof x.set==='string'?x.set:typeof x.play==='string'?x.play:typeof x.__src==='string'?x.__src:''))")
        assert not any(s.startswith('audio/') or s.startswith('https://') for s in log)
        assert p.evaluate("()=>window.__tts") == ['hello paid text']


def test_logout_clears_cached_urls(pg):
    p = pg({'paid': True})
    p.evaluate("h=>__t.speakPaid('x',h)", LIST[2])
    p.wait_for_timeout(300)
    p.evaluate("()=>__t.clearPaidPlan()")
    p.evaluate("()=>{window.__SBK.paid=false;__t.S.paid=false}")
    p.evaluate("h=>__t.speakPaid('again',h)", LIST[2])
    p.wait_for_timeout(300)
    assert p.evaluate("()=>window.__audreq") == 1, '沒有沿用舊網址、也沒有再發出（沒有資格就不申請）'
    assert p.evaluate("()=>window.__tts")[-1] == 'again'


def test_public_audio_still_used_for_non_paid_text(pg):
    p = pg({'paid': False})
    p.evaluate("()=>__t.speak('Hello world')")
    p.wait_for_timeout(200)
    log = p.evaluate("()=>window.__aud.map(x=>(typeof x.__src==='string'?x.__src:typeof x.set==='string'?x.set:typeof x.play==='string'?x.play:''))")
    assert any(s.startswith('audio/') and s.endswith('.mp3') for s in log)
