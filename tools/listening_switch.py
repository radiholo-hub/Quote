"""聽力模考開關：依「這次部署有沒有聽力模考」決定網站上的聽力文案。

  python3 tools/listening_switch.py _site

- 啟用：_site/score-rescue/listening/index.html 存在（Deploy site 在 LISTENING_REF 有設定時放進去）。
  原始檔已是啟用文案，只檢查每段文案都在、聽力連結指向的頁面存在，不修改。
- 停用：沒有聽力頁（LISTENING_REF 未設定或清空、PR 乾跑、Cloudflare Pages）。
  把每段聽力文案換回上線前的文字：首頁不出現聽力連結，方案不承諾聽力內容。
- 任何一段文案找不到（原始檔被改過、對不上）就失敗，部署會停止，不會發布半套。
- 最後再檢查一次：停用時整個 score-rescue/ 不得出現「聽力模考」或 ./listening/ 連結。
"""
import sys
from pathlib import Path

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


def apply(site: Path) -> str:
    enabled = (site / 'score-rescue' / 'listening' / 'index.html').is_file()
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
            # 略過隱藏檔（本機測試暫存的 .test-index*.html，正式部署的乾淨 checkout 不會有）
            if p.suffix in ('.html', '.js') and p.is_file() and not p.name.startswith('.'):
                s = p.read_text(encoding='utf-8', errors='ignore')
                if '聽力模考' in s or 'listening/' in s:
                    raise SystemExit(f'::error::聽力未部署，但 {p.relative_to(site)} 仍有聽力模考文字或連結')
    return 'enabled' if enabled else 'disabled'


if __name__ == '__main__':
    mode = apply(Path(sys.argv[1] if len(sys.argv) > 1 else '_site'))
    print(f'聽力模考：{"啟用（文案與連結保留）" if mode == "enabled" else "停用（聽力文案已換回上線前文字、沒有聽力連結）"}')
