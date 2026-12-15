# 產生 v2（教師最終核准版）Markdown
import json
V2=json.load(open('b114-1-proposal-v2.json',encoding='utf-8'));D=json.load(open('v1-v2-diff.json',encoding='utf-8'))
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
DT=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q']
OPT={11:["had spread","would spread","had been spreading","would have spread"],12:["facilitated","disrupted","disclosed","fulfilled"],13:["circulate","emphasize","recover","preserve"],14:["made up for","kept track of","gave rise to","looked out for"],15:["still","also","further","thus"],16:["crash","flush","burst","strike"],17:["are not regular","can hardly move","do not match","are rarely cued"],18:["aren’t","won’t","don’t","haven’t"],19:["special opportunities","preventive measures","potential risks","significant advantages"],20:["as well","by far","at least","after all"]}
L='ABCD';op=lambda n,l:OPT[n][L.index(l)]
E=V2['entries'];src=lambda s:[f"{e['n']}{e['L']}" for e in E if e['source'].startswith(s)]
o=[f'''# 114 年第 11–20 題 綜合測驗 錯選詳解 v2（教師最終核准版）

> **教師審查提案，尚未核准，禁止直接套用題庫**
>
> 這是既有流程的標示。20 則**教材文字已經老師核准**（2026-12-15），但**尚未寫入正式題庫**，也**尚未開放學生顯示**。JSON 維持 `approved: false`，避免流程把尚未寫入的提案當成可直接部署的資料。

2026-12-15．v2．依據 v1（commit 676f1ce，v1 檔案保留不動）．未寫入 `exam-en/`、未改 `app.js`、未合併、未部署

## 核准狀態

| 項目 | 狀態 |
|---|---|
| 教材文字 | 已核准（20 則） |
| 正式題庫寫入 | 尚未執行 |
| 學生顯示 | 尚未開放（依第五批另行開放） |

## 20 則來源

| 來源 | 數量 | 項目 |
|---|---|---|
| 新撰，維持 v1 原文 | 12 | {"、".join(src("v1 原文"))} |
| 新撰，依教師修訂文字 | 3 | {"、".join(src("教師審查修訂"))}（18D 只把直式撇號標準化為 ’） |
| 12/03 定稿，第一句依教師核准微調 | 1 | 11D（U-7） |
| 12/03 定稿原文 | 4 | 13B、15A（U-5 結案）、18B（U-6 結案）、20B |

- 分類全部和 v1 相同。
- 既有 10 則易錯說明不改：{"、".join(f"{n}{DT[str(n)]['traps'][0]['opt']}" for n in range(11,21))}。
- 完整性檢查 104 項全部通過，見 `integrity-check-v2.json`。
- **請老師留意：** 11D 的教師核准句用『』標「本來會……（但實際上沒有）」，同一則後面的部分用「」。依指示逐字保留，沒有自行改成「」。

## 一、v1 → v2 新舊對照
''']
for d in D:
    n,l=int(d['key'][:2]),d['key'][2];a=DT[str(n)]['ans']
    o.append(f"### {d['key']}　{op(n,l)}（第 {n} 題正解 ({a}) {op(n,a)}）\n\n- **分類**：{d['kind']}（不變）\n\n- **v1**：{d['v1']}\n\n- **v2**：{d['v2']}\n")
r={x['key']:x for x in V2['resolved']}
e15=[e for e in E if e['n']==15 and e['L']=='A'][0]['say'];e18=[e for e in E if e['n']==18 and e['L']=='B'][0]['say']
o.append(f'''## 二、歷史待確認事項的決定

### 11D（U-7）
- **決定**：{r['11D']['decision']}

### 15A（U-5）
- **決定**：{r['15A']['decision']}
- **理由**：完整版清楚承認 still 在文法上可以成立，再根據前後文解釋為什麼 thus 更恰當。
- **保留的完整版**：{e15}
- **未採用的 12/13 精簡稿**：{r['15A']['rejected_alternative']}

### 18B（U-6）
- **決定**：{r['18B']['decision']}
- **原文**：{e18}

### 13B、20B
- **決定**：維持已恢復的 12/03 定稿，不修改。

## 三、20 則全文（v2 核准文字）

| 題號 | 選項 | 分類 | 來源 | 說明 |
|---|---|---|---|---|''')
for e in E: o.append(f"| {e['n']} | ({e['L']}) {op(e['n'],e['L'])} | {e['kind']} | {e['source']} | {e['say']} |")
open('學測英文-114第11-20題綜合測驗錯選詳解-v2教師核准版-20261215.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
