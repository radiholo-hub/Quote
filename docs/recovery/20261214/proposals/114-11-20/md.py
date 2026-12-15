# 由 b114-1-proposal.json 產生教師審查 Markdown
import json, subprocess
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
P=json.load(open('b114-1-proposal.json',encoding='utf-8'))
D=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q']
X=json.load(open(W+'exam-en/explain/114.json',encoding='utf-8'))
data=subprocess.run(['node','-e',"""const vm=require('vm'),fs=require('fs');const W={};W.window=W;vm.createContext(W);vm.runInContext(fs.readFileSync('%sexam-en/data.js','utf8'),W);
const d=W.DATA.find(d=>d.year==='114');const o={};for(const s of d.sections)if(s.type==='cloze')for(const g of s.groups)for(const q of g.questions){const p=g.passage.find(t=>t.includes('【'+q.n+'】'));const m=p.split(/(?<=[.!?])\\s+/).filter(x=>x.includes('【'+q.n+'】'))[0];o[q.n]={opts:q.opts,ans:q.ans,sent:m}}console.log(JSON.stringify(o))"""%W],capture_output=True,text=True).stdout
Q=json.loads(data);L='ABCD'
new=[e for e in P['entries'] if e['status'].startswith('新撰')];keep=[e for e in P['entries'] if not e['status'].startswith('新撰')]
from collections import Counter
kc=Counter(e['kind'] for e in new)
o=[f'''# 114 年第 11–20 題 綜合測驗 錯選詳解提案 v1（教師審查稿）

> **教師審查提案，尚未核准，禁止直接套用題庫**

2026-12-15．v1．未寫入 `exam-en/`、未改 `app.js`、未合併、未部署．JSON 維持 `approved: false`

## 狀態

| 類別 | 數量 | 項目 |
|---|---|---|
| 新撰（待審查） | 15 | {"、".join(f"{e['n']}{e['L']}" for e in new)} |
| 沿用 12/03 定稿原文（不改） | 5 | {"、".join(f"{e['n']}{e['L']}" for e in keep)} |
| 既有易錯說明（不改，不在本提案） | 10 | {"、".join(f"{n}{D[str(n)]['traps'][0]['opt']}" for n in range(11,21))} |

- 新撰分類統計：{"、".join(f"{k} {v} 則" for k,v in kc.most_common())}。
- 撰寫原則：
  - 文法上可以成立、只是語意或上下文不合的選項，說明會先寫明「文法上可以」，再說明語意或上下文為什麼不合，不寫成文法錯誤。
  - 用法敘述用「通常、一般」，不寫成絕對規則。
  - 引用原文一律逐字，經 `integrity-check.json` 核對。
- 15 則新撰目前在題庫裡都是未審舊稿（盤點等級 C），學生頁看不到；本提案通過後才取代。
- 學生顯示依第五批另行開放，本批不改 `app.js`。

## 請老師決定

1. 15 則新撰：逐則回覆「核准／修訂為……」。
2. 15A（U-5）：12/13 時標「待教師確認」，另附約 170 字的精簡稿，老師的決定沒有找到。本提案照您的指示保留原文；如果要改用精簡稿，請另外指示。
3. 11D（U-7）：12/13 曾提出可選擇微調為「在這一句裡，would have + 過去分詞會被讀成『本來會……（但實際上沒有）』」，決定結果也沒有找到。本提案保留原文。
4. 18B（U-6）：12/13 標「請老師過目」，建議維持。本提案保留原文。

'''
]
for n in range(11,21):
    q=Q[str(n)];t=D[str(n)]['traps'][0]
    o.append(f"## 第 {n} 題\n\n- **原句**：{q['sent']}\n- **選項**：{'　'.join(f'({L[i]}) {x}' for i,x in enumerate(q['opts']))}\n- **正解**：({q['ans']}) {q['opts'][L.index(q['ans'])]}\n- **既有易錯（不改）**：({t['opt']}) {t['kind']}｜{t['say']}\n")
    for e in [e for e in P['entries'] if e['n']==n]:
        opt=q['opts'][L.index(e['L'])]
        if e['status'].startswith('新撰'):
            o.append(f"### {n}{e['L']}　{opt}（新撰）\n\n- **分類**：{e['kind']}\n- **原文線索**：{'；'.join(e['clues'])}\n- **說明**：{e['say']}\n- **目前題庫舊稿（學生看不到）**：{X[str(n)]['opts'][e['L']]}\n")
        else:
            o.append(f"### {n}{e['L']}　{opt}（沿用 12/03 定稿原文）\n\n- **說明**：{e['say']}\n- **備註**：{e['doubt']}\n")
open('學測英文-114第11-20題綜合測驗錯選詳解提案-20261215.md','w',encoding='utf-8').write('\n'.join(o))
