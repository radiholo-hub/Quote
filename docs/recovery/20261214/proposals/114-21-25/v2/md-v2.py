# 產生 v2 教師確認稿 Markdown
import json
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
P=json.load(open('b114-2-proposal-v2.json',encoding='utf-8'));DF=json.load(open('v1-v2-diff.json',encoding='utf-8'))
D=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q'];B=P['bank']
SENT={21:'Located at the heart of Paris, this medieval cathedral is 【21】 for its intricate architecture, stunning stained glass windows, and, above all, its bells.',
 22:'In fact, there is documented 【22】 to the ringing of bells even before the cathedral’s construction was completed, dating as far back as the 12th century.',
 23:'The 10 bells vary in size, each 【23】 a name.',
 24:'It is the only one of the whole group that 【24】 the French Revolution, while the rest were melted down for weapons.',
 25:'But due to their poor acoustic quality, all of the bells were replaced in 2013—except for Emmanuel, which 【25】 its renowned, excellent sound.'}
g=lambda s:"、".join(f"{e['n']}{e['L']}" for e in P['entries'] if e['status'].startswith(s))
o=[f'''# 114 年第 21–25 題 文意選填 錯選詳解提案 v2（教師確認稿）

> **教師審查提案，尚未核准，禁止直接套用題庫**

2026-12-15．v2．依據 v1（commit e099d6c，v1 檔案保留不動）．未寫入 `exam-en/`、未改 `app.js`、未合併、未部署．JSON 維持 `approved: false`

## 選項庫

{"　".join(f"({k}) {v}" for k,v in B.items())}

## 狀態

| 類別 | 數量 | 項目 |
|---|---|---|
| 核准 v1 原文 | 27 | {g("新撰，教師核准")} |
| 依教師審查實質修訂（文字逐字採用教師稿） | 5 | {g("依教師審查")} |
| 依教師指示只修正術語 | 6 | {g("依教師指示")} |
| 12/03 定稿，維持不變 | 2 | 21B、22G |
| 既有易錯說明（不改） | 5 | 21C、22B、23D、24D、25F |

- **分類統計（新撰 38 則）**：詞性不合 23、文法不合 8、語意不合 4、搭配不當 3。
- **分類變更只有 3 則**：
  - 21A：詞性不合 → 文法不合
  - 21F：語意不合 → 搭配不當
  - 22H：語意不合 → 搭配不當
- **術語修正（23A、C、E、G、H、J）**：把「逗號後的分詞構句」改成「獨立主格結構，each 是明示的主詞，空格後直接接 a name，在目前選項中需要能直接帶受詞的現在分詞」。其餘文字和 v1 逐字相同，已由 `integrity-check-v2.json` 逐則核對。
- **完整性檢查**：260 項全部通過。內容包括：
  - 選項庫、正解、易錯說明
  - 40 則無重複
  - 原文線索逐字在原文中
  - 每則結尾的正解對應
  - 撇號
  - 分類統計
  - v1 檔案未被覆蓋

## 一、11 則 v1／v2 新舊對照
''']
for d in DF:
    n=int(d['key'][:2]);l=d['key'][2];a=P['answers'][str(n)]
    kk=d['kind_v1'] if d['kind_v1']==d['kind_v2'] else f"{d['kind_v1']} → {d['kind_v2']}"
    o.append(f"### {d['key']}　{B[l]}（{d['type']}；第 {n} 題正解 ({a}) {B[a]}）\n\n- **分類**：{kk}\n\n- **v1**：{d['v1']}\n\n- **v2**：{d['v2']}\n")
o.append('## 二、40 則全文（v2）\n')
for n in range(21,26):
    t=D[str(n)]['traps'][0];a=P['answers'][str(n)]
    o.append(f"### 第 {n} 題\n\n- **原句**：{SENT[n]}\n- **正解**：({a}) {B[a]}\n- **既有易錯（不改）**：({t['opt']}) {B[t['opt']]}｜{t['kind']}｜{t['say']}\n\n| 選項 | 分類 | 狀態 | 說明 |\n|---|---|---|---|")
    for e in [e for e in P['entries'] if e['n']==n]:
        o.append(f"| ({e['L']}) {B[e['L']]} | {e['kind']} | {e['status']} | {e['say']} |")
    o.append('')
o.append('## 三、請老師最後確認\n\n1. 38 則新撰是否核准為定稿：27 則 v1 原文、5 則依教師修訂、6 則術語修正。\n2. 6 則術語修正的措辭是否同意。\n')
open('學測英文-114第21-25題文意選填錯選詳解提案-v2-20261215.md','w',encoding='utf-8').write('\n'.join(o))
