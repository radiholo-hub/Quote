# 由 b114-6-proposal-v2.json 產生第六批 v2 教師確認稿 Markdown
import json,collections
P=json.load(open('b114-6-proposal-v2.json',encoding='utf-8'));C=json.load(open('integrity-check-v2.json',encoding='utf-8'));DF=json.load(open('v1-v2-diff.json',encoding='utf-8'))
STEM={35:'What is this passage mainly about?',36:'Which of the following pictures shows Knight’s proposed traffic signal?',37:'Which of the following statements is true, according to the passage?',
38:'Which paragraph is most suitable to have “This design was adopted in later traffic light designs across the world.” as the final sentence?',
39:'What field of study does the research mentioned in the passage most likely belong to?',40:'What does the author mean by “learning vicariously” in the second paragraph?',41:'Which of the following statements about horror movies can be inferred from the passage?',
42:'How does the author develop the ideas in this passage?',43:'What is the main purpose of the second paragraph in the passage?',44:'Which of the following is true about vodka production?',45:'What does “This” in the fourth paragraph refer to?',46:'How does the author conclude the passage in the last paragraph?'}
E=P['entries'];R=P['b_review'];kc=collections.Counter(e['kind'] for e in E)
tag=lambda e:'教師修訂' if e['status'].startswith('教師修訂') else '核准 v1 原文'
o=['# 學測英文 114 年第 35–46 題（閱讀測驗）錯選詳解 v2（第六批教師確認稿）','','> **教師審查提案，尚未核准寫入，禁止直接套用題庫。**','',
'- 日期：2026-12-17','- 來源：v1 commit c283735（`../`，保留不改）；題庫基準 commit dc0b2f3',
'- 狀態：文字已由教師核准，尚未寫入；JSON 維持 `approved: false`',f"- 完整性檢查：{C['passed']}/{C['total']} 通過（`integrity-check-v2.json`）",
'- C 級分類：'+'、'.join(f'{k} {v}' for k,v in kc.most_common()),'',
'## 教師審查決定（2026-12-17）','',
'- C 級 21 則：19 則核准 v1 原文（文字、分類、原文線索不變）；45A、45B 逐字採用教師修訂全文，分類「指涉對不上」。',
'- B 級 13 則：35B、35C、37A、38B、39D、40D、41A、42C、43B、44B、46D 核准保留原文；**35C 已正式核准**。',
'- 36B：說明全文不變，分類由「範圍太小」改為「與原文不符」（圖 B 缺少紅綠瓦斯燈這項關鍵特徵，不是範圍問題）。',
'- 45C：分類維持「偷換概念」，說明改用教師修訂全文。','- 詳見 `教師決定紀錄-20261217-114第35-46題v1審查.md`。','',
'## 顯示範圍','',f"- {P['display_note']}",'- 預計影響 23 張錯選卡片：21 張 C 級錯選說明，加上 36B、45C 兩張易錯卡片。','',
'## v1 → v2 修訂對照（4 項）','']
for d in DF:
    h=f"### {d['field']}（{d['change']}；分類："+(f"{d['kind_v1']} → {d['kind_v2']}" if d['kind_v1']!=d['kind_v2'] else f"不變，{d['kind_v2']}")+'）'
    o+=[h,'',f"- 寫入位置：{d['target']}"]
    if d['level']=='C': o+=[f"- 題庫現行（11/15 舊簡解）：{d['current']}",f"- 原文線索：v1 {'；'.join(d['clues_v1'])} → v2 {'；'.join(d['clues_v2'])}"]
    if d.get('reason'): o.append(f"- 教師理由：{d['reason']}")
    o+=['','| 版本 | 全文 |','|---|---|',(f"| v1 提案 | {d['v1']} |" if d['level']=='C' else f"| 題庫現行 | {d['v1']} |"),f"| v2（教師{'決定，文字不變' if d['change']=='只改分類' else '修訂，逐字採用'}） | {d['v2']} |",'']
for n in range(35,47):
    o+=[f'## 第 {n} 題',f'> {STEM[n]}',f'- 正解：({P["answers"][str(n)]})','']
    for e in [e for e in E if e['n']==n]:
        o+=[f"### {n}{e['L']}｜C 級｜{tag(e)}｜{e['kind']}",'',f"- 寫入位置：{e['target']}（替換舊簡解：{e['current']}）",'- 原文線索：'+'；'.join(e['clues']),'',f"> {e['say']}",'']
    for r in [r for r in R if int(r['key'][:2])==n]:
        k=r['kind_v2'] if r['kind_v2']==r['kind'] else f"{r['kind']} → {r['kind_v2']}"
        o+=[f"### {r['key']}｜B 級｜{r['type']}{('｜'+k) if r['kind'] else ''}",'',f"- 決定：{r['decision']}"]
        o+=([f"- 現行：{r['current']}",'',f"> v2：{r['say_v2']}",''] if r['say_v2']!=r['current'] else [f"- 文字：{r['current']}",''])
    if n==38: o+=['- 38A、38D：A 級（2026-12-16 寫入），不動。','']
o+=['## 其他 B 級 54 則（保留未決）','',f"- {P['pending_b_other']['breakdown']}",f"- {P['pending_b_other']['note']}；本批不處理。",'',
'## 一覽','','| 欄位 | 級別 | 寫入位置 | 決定 | 分類 |','|---|---|---|---|---|']
for e in E: o.append(f"| {e['n']}{e['L']} | C | {e['target']} | {tag(e)} | {e['kind']} |")
for r in R:
    w={'36B':'detail q.36 traps B（只改分類）','45C':'detail q.45 traps C（只改文字）'}.get(r['key'],'不寫入')
    o.append(f"| {r['key']} | B | {w} | {'修改' if r['key'] in ('36B','45C') else '保留原文'} | {r['kind_v2'] or '—'} |")
open('學測英文-114第35-46題-錯選詳解-v2-20261217.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
