# 由 b114-7b-proposal.json 產生第七批 B v1 審查稿 Markdown
import json
P=json.load(open('b114-7b-proposal.json',encoding='utf-8'));C=json.load(open('integrity-check.json',encoding='utf-8'))
E=P['entries'];rc=C['recommendations']
SEC={'cloze':'綜合測驗','bank':'文意選填','structure':'篇章結構'}
o=['# 學測英文 114 年第 11–34 題 既有易錯說明 教師審查提案 v1（第七批 B）','','> **教師審查提案，尚未核准，禁止直接套用題庫。**','',
'- 日期：2026-12-20',f"- 題庫基準：commit {P['base_commit'][:7]}（第七批 A 寫入之後）",f"- 完整性檢查：{C['passed']}/{C['total']} 通過（`integrity-check.json`）",
'- 建議：'+'、'.join(f'{k} {rc.get(k,0)}' for k in ('核准保留','只改分類','只改文字','分類與文字皆改')),'- 本提案未修改 `exam-en/`、`app.js`。','',
'## 一、審查範圍與狀態','',f"- {P['display_note']}",f"- {P['level_note']}",f"- {P['kind_note']}",
'- 每則列出：題號、選項與正解、空格所在段落原文、題庫現行分類與說明、建議、審查理由、修訂全文（如有）。','- 學生頁現行文字已用第七批 A 驗收時的全站掃描核對，24 則「你選擇」都和題庫說明逐字相同。','',
'## 二、請老師特別確認的地方','',
'1. **18A aren’t（分類與文字皆改）**：原文說「不能用 be 動詞」、分類「文法不合」。但 aren’t 可以承接 that 子句裡的 is moving，文法上成立，只是意思不合。建議改為「語意不合」並重寫說明。',
'2. **23D retained（只改文字）**：補上結構理由（逗號不能直接連接兩個完整句子；過去分詞表被動、不能再接受詞），語意理由放最前面，不以時態作理由。分類暫維持「語意不合」；若老師認為結構理由為主，可改「文法不合」。',
'3. **16C burst、22B bearing（只改文字）**：原文「不用 burst 來表示…」「不接 to」屬絕對說法，建議改寫。',
'4. **19C potential risks（只改文字）**：take risks（冒險）是常見搭配，原文說「風險不是可以採取的東西」不夠精確。',
'5. **27C the familiar（只改文字）**：補上 the + 形容詞的用法與 the familiar 的實際意思。',
'6. **Q31–34 分類「表面同主題但接不起來」**：其他年度也使用這個分類（共 12 則），建議維持；如果老師希望和 114 年 Q31–34 錯選說明的「段落主題不合／銜接線索不足」一致，可另外指示。',
'7. 其餘 18 則建議核准保留原文；保留時不重新寫入、不調整標點（舊文字為半形標點）。','']
cur=None
for e in E:
    if e['section']!=cur:cur=e['section'];o+=[f"## {SEC.get(cur,cur)}（第 {min(x['n'] for x in E if x['section']==cur)}–{max(x['n'] for x in E if x['section']==cur)} 題）",'']
    o+=[f"### 第 {e['n']} 題｜易錯 {e['opt']}｜建議：{e['recommendation']}",'',f"> 第 {e['paragraph']} 段：{e['context']}",'',
        f"- 易錯選項：({e['opt']}) {e['option_text']}",f"- 正解：({e['answer']}) {e['answer_text']}",f"- 現行分類：{e['current_kind']}",f"- 現行說明：{e['current_say']}",f"- 審查理由：{e['reason']}",'']
    if e['proposed_kind']!=e['current_kind']:o.append(f"- **建議分類**：{e['current_kind']} → {e['proposed_kind']}")
    if e['proposed_say']!=e['current_say']:o+=['',f"> 修訂全文：{e['proposed_say']}"]
    o.append('')
o+=['## 建議清單','','| 欄位 | 選項 | 建議 | 現行分類 | 建議分類 |','|---|---|---|---|---|']
for e in E:o.append(f"| {e['key']} | {e['option_text'][:40]} | {e['recommendation']} | {e['current_kind']} | {e['proposed_kind']} |")
o+=['','## 分類統計','','| 分類 | 現行 | 建議 |','|---|---|---|']
for k in sorted(set(C['kinds_current'])|set(C['kinds_proposed'])):o.append(f"| {k} | {C['kinds_current'].get(k,0)} | {C['kinds_proposed'].get(k,0)} |")
open('學測英文-114第11-34題-易錯說明審查提案-v1-20261220.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
