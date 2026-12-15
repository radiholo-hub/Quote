# 由 b114-2-proposal.json 產生教師審查 Markdown
import json
from collections import Counter
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
P=json.load(open('b114-2-proposal.json',encoding='utf-8'))
D=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q']
SENT={21:'Located at the heart of Paris, this medieval cathedral is 【21】 for its intricate architecture, stunning stained glass windows, and, above all, its bells.',
 22:'In fact, there is documented 【22】 to the ringing of bells even before the cathedral’s construction was completed, dating as far back as the 12th century.',
 23:'The 10 bells vary in size, each 【23】 a name.',
 24:'It is the only one of the whole group that 【24】 the French Revolution, while the rest were melted down for weapons.',
 25:'But due to their poor acoustic quality, all of the bells were replaced in 2013—except for Emmanuel, which 【25】 its renowned, excellent sound.'}
B=P['bank'];new=[e for e in P['entries'] if e['status'].startswith('新撰')];keep=[e for e in P['entries'] if not e['status'].startswith('新撰')]
kc=Counter(e['kind'] for e in new)
o=[f'''# 114 年第 21–25 題 文意選填 錯選詳解提案 v1（教師審查稿）

> **教師審查提案，尚未核准，禁止直接套用題庫**

2026-12-15．v1．未寫入 `exam-en/`、未改 `app.js`、未合併、未部署．JSON 維持 `approved: false`

## 選項庫

{"　".join(f"({k}) {v}" for k,v in B.items())}

- 各字是哪一題的正解：21 (I) noted、22 (A) reference、23 (B) bearing、24 (F) survived、25 (D) retained、26 (C) familiar、27 (E) faithful、28 (G) celebration、29 (J) silent、30 (H) restoration

## 狀態

| 類別 | 數量 | 項目 |
|---|---|---|
| 新撰（待審查） | 38 | {"、".join(f"{e['n']}{e['L']}" for e in new)} |
| 沿用 12/03 定稿原文（不改） | 2 | 21B、22G |
| 既有易錯說明（不改，不在本提案） | 5 | {"、".join(f"{n}{D[str(n)]['traps'][0]['opt']}" for n in range(21,26))} |

- 新撰分類統計：{"、".join(f"{k} {v} 則" for k,v in kc.most_common())}。
- 38 則新撰在題庫裡目前完全沒有說明（盤點等級 D）。
- 撰寫原則：
  - **詞性不合**：選項的詞性放不進空格的位置，例如需要名詞卻是形容詞。
  - **文法不合**：詞性可能對，但形式不合，例如原形動詞和單數主詞不一致、現在分詞單獨當動詞，或過去分詞放在分詞構句裡又接受詞。說明會寫出可能的讀法，再說明哪裡不合。
  - **語意不合、搭配不當**：文法上可以放的選項，先寫明「文法上可以」，再用上下文排除，不寫成文法錯誤。
  - 每則最後註明這個字是第幾題的正解，沿用 21B、22G 定稿的格式。
  - 撇號一律用 ’。引用原文逐字，經 `integrity-check.json` 核對（302 項全部通過）。
- 學生顯示依第五批另行開放，本批不改 `app.js`。

## 請老師決定

1. 38 則新撰：逐則回覆「核准／修訂為……」。
2. 分類界線：同樣是放不進空格的選項，「詞性不合」和「文法不合」的分法是否同意（見上方撰寫原則）。
3. 21B、22G 沿用 12/03 定稿原文。12/13 的 U-7 對這兩則的核對結論是建議維持，本提案不改字。
''']
for n in range(21,26):
    t=D[str(n)]['traps'][0];a=P['answers'][str(n)]
    o.append(f"## 第 {n} 題\n\n- **原句**：{SENT[n]}\n- **正解**：({a}) {B[a]}\n- **既有易錯（不改）**：({t['opt']}) {B[t['opt']]}｜{t['kind']}｜{t['say']}\n")
    for e in [e for e in P['entries'] if e['n']==n]:
        if e['status'].startswith('新撰'):
            o.append(f"### {n}{e['L']}　{B[e['L']]}（新撰）\n\n- **分類**：{e['kind']}\n- **原文線索**：{'；'.join(e['clues'])}\n- **說明**：{e['say']}\n")
        else:
            o.append(f"### {n}{e['L']}　{B[e['L']]}（沿用 12/03 定稿原文）\n\n- **說明**：{e['say']}\n- **備註**：{e['doubt']}\n")
open('學測英文-114第21-25題文意選填錯選詳解提案-20261215.md','w',encoding='utf-8').write('\n'.join(o))
