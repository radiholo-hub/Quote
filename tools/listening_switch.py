"""聽力模考開關：依「這次部署有沒有聽力模考」決定網站上的聽力文案。

  python3 tools/listening_switch.py _site

- 啟用：_site/score-rescue/listening/index.html 存在（Deploy site 在 LISTENING_REF 有設定時放進去）。
  原始檔已是啟用文案，只檢查每段文案都在、聽力連結指向的頁面存在，不修改。
- 停用：沒有聽力頁（LISTENING_REF 未設定或清空、PR 乾跑、Cloudflare Pages）。
  把每段聽力文案換回上線前的文字：首頁不出現聽力連結，方案不承諾聽力內容。
- 任何一段文案找不到（原始檔被改過、對不上）就失敗，部署會停止，不會發布半套。
- 最後再檢查一次：停用時整個 score-rescue/ 不得出現「聽力模考」或 ./listening/ 連結。
- 啟用時另做完整性檢查（verify_listening）：首頁有效且指向正式 Supabase、公開題庫可解析且 33 題結構完整、
  42 段音檔都存在且是有效 MP3、大小與 SHA-256 和題庫紀錄一致、題庫引用的音檔全部存在、
  沒有付費詳解或付費欄位、沒有多餘檔案。任何一項不符合就停止部署。
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

# 正式環境設定（publishable key 本來就公開在網頁裡，不是秘密）
PROD_URL = 'https://uzesrnvtbplloqqgmhcl.supabase.co'
PROD_KEY = 'sb_publishable_jrTIfxDHkliZJ8ySXIZyYg_jjKuA5I5'
TEST_REF = 'qxjrhqylsfuvdayazcfy'
PLAN_LINE = "var PLAN_URL='../#pricing',HOME_URL='../';"
PAID_FIELDS = ('explanation', 'conversation', 'conversation_zh', 'transcript', 'evidence', 'explanation_zh', 'tips')
N_ITEMS, N_P2, N_AUDIO, N_SETS = 33, 15, 42, 6
PINS_FILE = Path(__file__).resolve().parent / 'listening_audio_pins.json'
DUR_TOL = 0.25            # 解碼長度與紀錄長度允許的誤差（秒）


def expected_flow():
    """正式播放流程：聲音測試 → Part 2 說明 → 第 1～15 題 → Part 3 說明 → 6 個題組（每組 3 題、各自的對話音檔）。"""
    f = [('soundcheck', None, 'sys/soundcheck.mp3'), ('directions', 2, 'p2/dir.mp3')]
    f += [('p2', n, None) for n in range(1, N_P2 + 1)]
    f += [('directions', 3, 'p3/dir.mp3')]
    f += [('p3set', f's{i}', f'p3/s{i}_conv.mp3') for i in range(1, N_SETS + 1)]
    return f


def set_questions(i):
    return [N_P2 + 3 * i - 2, N_P2 + 3 * i - 1, N_P2 + 3 * i]


def item_audio(n):
    return f'p2/q{n:02d}.mp3' if n <= N_P2 else f'p3/q{n}.mp3'


def find_ffmpeg():
    exe = os.environ.get('LISTENING_FFMPEG') or shutil.which('ffmpeg')
    if not exe:
        try:
            import imageio_ffmpeg  # 測試環境可用 pip 安裝的 FFmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            exe = None
    return exe


def decoded_seconds(ffmpeg, path):
    """用 FFmpeg 實際解碼整個檔案（-xerror：遇到任何解碼錯誤就失敗），回傳解碼出的秒數；無法解碼回傳 None。"""
    r = subprocess.run([ffmpeg, '-v', 'error', '-xerror', '-i', str(path), '-vn', '-ac', '1', '-ar', '8000', '-f', 's16le', '-'],
                       capture_output=True)
    if r.returncode != 0 or r.stderr.strip() or not r.stdout:
        return None
    return len(r.stdout) / 16000.0

LESSON = ('完整方案包含詞性小課第 4～7 課、30 天個人化路線、3 回閱讀模考完整詳解和聽力模考完整詳解。',
          '完整方案包含詞性小課第 4～7 課、30 天個人化路線和 3 份模擬試題。')
# (檔案, 啟用文案, 停用文案, 出現次數)
PAIRS = [
    ('score-rescue/index.html', '<li>聽力模考 33 題（Part 2、3）免費作答＋ 3 題示範詳解</li>', '', 1),
    ('score-rescue/index.html', '<li>聽力模考 33 題（Part 2、3）的完整詳解：逐題中譯、聽力原文與答題技巧</li>', '', 1),
    ('score-rescue/index.html', '閱讀 100 題；聽力請做<a href="./listening/">聽力模考</a>（Part 2、3，33 題）。', '閱讀 100 題（聽力製作中）。', 1),
    ('score-rescue/index.html', '（Part 5、6、7；聽力請另做聽力模考）', '（Part 5、6、7；聽力製作中）', 1),
    ('score-rescue/index.html', '聽力測驗（Listening）請另做聽力模考。', '目前還沒有聽力測驗（Listening）。', 1),
] + [(f'score-rescue/pos/l{n}.html', *LESSON, 1) for n in (4, 5, 6, 7)]


def fail(msg):
    raise SystemExit(f'::error::聽力模考完整性檢查未通過：{msg}')


def _is_mp3(b: bytes) -> bool:
    if b[:3] == b'ID3' and len(b) > 10:          # ID3v2 標頭後面接 MPEG 音框
        size = (b[6] << 21) | (b[7] << 14) | (b[8] << 7) | b[9]
        b = b[10 + size:]
    return len(b) > 4 and b[0] == 0xFF and (b[1] & 0xE0) == 0xE0 and (b[1] & 0x06) != 0


def verify_listening(site: Path, pins_file: Path = PINS_FILE):
    """聽力啟用時的部署前完整性檢查；任何一項不符合就停止。"""
    lis = site / 'score-rescue' / 'listening'
    # 1) 聽力首頁：有內容、是聽力模考頁、使用正式環境設定
    page = lis / 'index.html'
    html = page.read_text(encoding='utf-8', errors='replace') if page.is_file() else ''
    if len(html.strip()) < 5000 or '<html' not in html.lower():
        fail('聽力首頁不存在、空白或內容不完整')
    if not re.search(r'<title>[^<]*聽力[^<]*</title>', html):
        fail('聽力首頁不是聽力模考頁（標題不符）')
    if PROD_URL not in html or PROD_KEY not in html:
        fail('聽力首頁沒有使用正式 Supabase 設定')
    if TEST_REF in html or 'pay-test' in html or 'sr-lis-test' in html:
        fail('聽力首頁含測試環境設定')
    if html.count(PLAN_LINE) != 1:
        fail('「看完整方案」連結不是正式設定')
    if 'listening-public.json' not in html or "paidFn:'paid-content'" not in html:
        fail('聽力首頁沒有使用公開題庫或付費詳解通道')
    # 2) 公開題庫：能解析、結構完整
    try:
        pub = json.loads((lis / 'listening-public.json').read_text(encoding='utf-8'))
    except FileNotFoundError:
        fail('缺少 listening-public.json')
    except (ValueError, UnicodeDecodeError) as e:
        fail(f'listening-public.json 無法解析（{e.__class__.__name__}）')
    if not isinstance(pub, dict) or not all(isinstance(pub.get(k), t) for k, t in
                                            (('audio', dict), ('items', dict), ('sets', dict), ('flow', list))):
        fail('listening-public.json 缺少 audio／items／sets／flow')
    items, sets, audio = pub['items'], pub['sets'], pub['audio']
    if sorted(items, key=lambda k: int(k) if k.isdigit() else 0) != [str(i) for i in range(1, N_ITEMS + 1)]:
        fail(f'題庫應為第 1～{N_ITEMS} 題，實際 {len(items)} 題')
    for k, it in items.items():
        n = int(k)
        part = 2 if n <= N_P2 else 3
        letters = ['A', 'B', 'C'] if part == 2 else ['A', 'B', 'C', 'D']
        if not isinstance(it, dict) or it.get('no') != n or it.get('part') != part:
            fail(f'第 {k} 題題號或 Part 不符')
        if it.get('letters') != letters or it.get('answer') not in letters:
            fail(f'第 {k} 題選項或答案不符')
        if it.get('audio') != item_audio(n):
            fail(f'第 {k} 題的音檔應為 {item_audio(n)}，實際 {it.get("audio")!r}（缺少或互換）')
        if part == 3:
            opts = it.get('options') or {}
            if not isinstance(it.get('question'), str) or not it['question'].strip():
                fail(f'第 {k} 題（Part 3）題目空白')
            if sorted(opts) != letters or any(not isinstance(v, str) or not v.strip() for v in opts.values()):
                fail(f'第 {k} 題（Part 3）選項缺少或空白')
            want_set = f's{(n - N_P2 - 1) // 3 + 1}'
            if it.get('set') != want_set:
                fail(f'第 {k} 題應屬於題組 {want_set}，實際 {it.get("set")!r}')
        elif it.get('set') is not None:
            fail(f'第 {k} 題（Part 2）不應屬於題組')
    # 6 個題組：s1～s6，各自正好是連續的 3 題
    if sorted(sets) != [f's{i}' for i in range(1, N_SETS + 1)]:
        fail(f'Part 3 題組應為 s1～s{N_SETS}，實際 {sorted(sets)}')
    for i in range(1, N_SETS + 1):
        if sets[f's{i}'].get('questions') != set_questions(i):
            fail(f'題組 s{i} 應包含第 {set_questions(i)} 題，實際 {sets[f"s{i}"].get("questions")}')
    # 播放流程：33 題完整、依序、不重複，題組與對話音檔對應正確
    flow = pub['flow']
    want = expected_flow()
    if len(flow) != len(want):
        fail(f'播放流程應有 {len(want)} 段，實際 {len(flow)} 段（缺少或重複）')
    for i, (f, (typ, key, aud)) in enumerate(zip(flow, want), 1):
        if not isinstance(f, dict) or f.get('type') != typ:
            fail(f'播放流程第 {i} 段應為 {typ}，實際 {f.get("type") if isinstance(f, dict) else f!r}（順序錯誤或缺少）')
        if typ == 'p2' and f.get('no') != key:
            fail(f'播放流程第 {i} 段應為第 {key} 題，實際第 {f.get("no")} 題（順序錯誤、重複或缺少）')
        if typ == 'directions' and f.get('part') != key:
            fail(f'播放流程第 {i} 段應為 Part {key} 說明')
        if typ == 'p3set':
            n_set = int(key[1:])
            if f.get('set') != key or f.get('questions') != set_questions(n_set):
                fail(f'播放流程第 {i} 段應為題組 {key}（第 {set_questions(n_set)} 題），實際 {f.get("set")} {f.get("questions")}')
            if not isinstance(f.get('preview_sec'), (int, float)) or f['preview_sec'] <= 0:
                fail(f'播放流程第 {i} 段（題組 {key}）缺少預覽秒數')
        if aud is not None and f.get('audio') != aud:
            fail(f'播放流程第 {i} 段音檔應為 {aud}，實際 {f.get("audio")!r}（缺少或互換）')
    # 3) 不含付費內容
    pub_text = json.dumps(pub, ensure_ascii=False)
    for f in PAID_FIELDS:
        if f'"{f}"' in pub_text:
            fail(f'公開題庫含付費欄位 {f}')
    if any(site.rglob('listening-paid.json')):
        fail('部署包含 listening-paid.json')
    # 4) 音檔：42 段、題庫引用的全部存在、內容有效且與紀錄一致
    refs = set()

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == 'audio' and isinstance(v, str):
                    refs.add(v)
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk({k: v for k, v in pub.items() if k != 'audio'})
    if len(audio) != N_AUDIO:
        fail(f'音檔應為 {N_AUDIO} 段，題庫紀錄 {len(audio)} 段')
    if refs - set(audio):
        fail(f'題庫引用了沒有紀錄的音檔：{sorted(refs - set(audio))[:3]}')
    if set(audio) - refs:
        fail(f'有音檔沒有被題庫使用：{sorted(set(audio) - refs)[:3]}')
    # 與固定紀錄（42 段正式 S0 音檔的 SHA-256）逐一比對：題庫紀錄或檔案被換掉、互換都會被發現
    try:
        pins = json.loads(Path(pins_file).read_text(encoding='utf-8'))['files']
    except (OSError, ValueError, KeyError) as e:
        fail(f'無法讀取音檔固定紀錄 {Path(pins_file).name}（{e.__class__.__name__}）')
    if sorted(pins) != sorted(audio):
        fail('題庫的音檔清單與固定紀錄不同')
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        fail('找不到 FFmpeg，無法確認音檔能實際解碼（部署流程會先安裝）')
    base = lis / pub.get('audio_base', 'audio/')
    for k, meta in audio.items():
        pin = pins[k]
        if meta.get('sha256') != pin['sha256'] or meta.get('bytes') != pin['bytes']:
            fail(f'題庫紀錄的音檔 {k} 與固定紀錄不同（音檔被換掉或互換）')
        if '..' in k or k.startswith('/') or not k.endswith('.mp3'):
            fail(f'音檔路徑不正確：{k}')
        p = base / k
        if not p.is_file():
            fail(f'缺少音檔 {k}')
        b = p.read_bytes()
        if not b or len(b) != meta.get('bytes'):
            fail(f'音檔 {k} 是空的或大小與紀錄不同')
        if not _is_mp3(b):
            fail(f'音檔 {k} 不是有效的 MP3')
        if hashlib.sha256(b).hexdigest() != meta.get('sha256'):
            fail(f'音檔 {k} 內容與題庫紀錄的 SHA-256 不同')
        sec = decoded_seconds(ffmpeg, p)
        if sec is None:
            fail(f'音檔 {k} 無法完整解碼（只有標頭或內容損壞）')
        if abs(sec - float(pin['sec'])) > DUR_TOL or abs(sec - float(meta.get('sec', -1))) > DUR_TOL:
            fail(f'音檔 {k} 解碼長度 {sec:.2f} 秒，與紀錄 {pin["sec"]} 秒不符')
    # 5) 沒有多餘檔案（只允許首頁、公開題庫、42 段音檔）
    allowed = {page.resolve(), (lis / 'listening-public.json').resolve()} | {(base / k).resolve() for k in audio}
    extra = [str(p.relative_to(lis)) for p in lis.rglob('*') if p.is_file() and p.resolve() not in allowed]
    if extra:
        fail(f'聽力資料夾有多餘檔案：{extra[:3]}')


def apply(site: Path, pins_file: Path = PINS_FILE) -> str:
    enabled = (site / 'score-rescue' / 'listening').exists()
    if enabled:
        verify_listening(site, pins_file)
    texts = {}
    for rel, on, off, n in PAIRS:
        p = site / rel
        t = texts.setdefault(rel, p.read_text(encoding='utf-8'))
        if t.count(on) != n:
            raise SystemExit(f'::error::{rel} 找不到聽力文案（應出現 {n} 次，實際 {t.count(on)} 次）：{on[:30]}…')
        if not enabled:
            texts[rel] = t.replace(on, off)
    if not enabled:
        for rel, t in texts.items():
            (site / rel).write_text(t, encoding='utf-8')
        for p in (site / 'score-rescue').rglob('*'):
            if p.suffix in ('.html', '.js') and p.is_file():
                s = p.read_text(encoding='utf-8', errors='ignore')
                if '聽力模考' in s or 'listening/' in s:
                    raise SystemExit(f'::error::聽力未部署，但 {p.relative_to(site)} 仍有聽力模考文字或連結')
    return 'enabled' if enabled else 'disabled'


if __name__ == '__main__':
    args = sys.argv[1:]
    pins = PINS_FILE
    if '--pins' in args:                       # 只給測試用的合成資料夾指定固定紀錄；部署流程不帶此參數
        i = args.index('--pins')
        pins = Path(args[i + 1])
        del args[i:i + 2]
    mode = apply(Path(args[0] if args else '_site'), pins)
    print(f'聽力模考：{"啟用（文案與連結保留）" if mode == "enabled" else "停用（聽力文案已換回上線前文字、沒有聽力連結）"}')
