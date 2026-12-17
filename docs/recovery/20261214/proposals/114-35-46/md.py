# 由 b114-6-proposal.json 產生第六批品質盤點與修改提案 Markdown
import json,collections
P=json.load(open('b114-6-proposal.json',encoding='utf-8'));C=json.load(open('integrity-check.json',encoding='utf-8'))
STEM={35:'What is this passage mainly about?',36:'Which of the following pictures shows Knight’s proposed traffic signal?',37:'Which of the following statements is true, according to the passage?',
39:'What field of study does the research mentioned in the passage most likely belong to?',40:'What does the author mean by “learning vicariously” in the second paragraph?',41:'Which of the following statements about horror movies can be inferred from the passage?',
42:'How does the author develop the ideas in this passage?',43:'What is the main purpose of the second paragraph in the passage?',44:'Which of the following is true about vodka production?',45:'What does “This” in the fourth paragraph refer to?',46:'How does the author conclude the passage in the last paragraph?'}
E=P['entries'];R=P['b_review'];kc=collections.Counter(e['kind'] for e in E)
o=['# 學測英文 114 年第 35–46 題（閱讀測驗）品質盤點與修改提案 v1（第六批）','','> **教師審查提案，尚未核准，禁止直接套用題庫。**','',
'- 日期：2026-12-17','- 題庫基準：commit dc0b2f3（第五批開放 114 年 Q11–34 顯示之後）',f"- 完整性檢查：{C['passed']}/{C['total']} 通過（`integrity-check.json`）",'- 本提案未修改 `exam-en/`、`app.js`。','',
'## 一、品質盤點','','114 年 Q35–46 共 36 個錯選項：','','| 分級 | 則數 | 內容 | 本批處理 |','|---|---|---|---|',
'| A | 2 | 38A 易錯、38D 錯選說明（2026-12-16 寫入） | 不動 |','| B | 13 | 12 則易錯說明＋35C 錯選說明 | 逐則審查意見（不改寫），請老師確認 |','| C | 21 | 與 11/15 草稿相同的短簡解，學生目前看得到 | **重寫提案** |','',
'- C 級 21 則多為 10 字左右的片語（例如「範圍過大」「Education 教育,不合」），沒有說明排除理由與原文依據。',
f"- 新撰分類參考：{'、'.join(f'{k} {v}' for k,v in kc.most_common())}。{P['kind_note']}",f"- **顯示提醒**：{P['display_note']}",'',
'## 二、撰寫標準','','- 先說明選項錯在哪裡，再引用原文線索；選項看似有依據時，先承認誘因再排除。',
'- 第 37、41、44 題問「何者正確／可推論」，比照既有易錯說明，只駁斥該敘述；其他題目最後指出正解。','- 第 36 題（看圖）只描述圖中看得到的特徵，不補充文章以外的歷史資訊。','- 撇號一律用 ’；不寫絕對化規則。','',
'## 三、請老師特別確認的地方','',
'1. **45B**：現行文字是 11/15 草稿中較完整的一則。提案保留「文法上可以」的判斷，補上原文依據與結論。',
'2. **36A、36D**：舊簡解「為後來電燈式號誌」「非 Knight 設計」屬文章以外的判斷，提案改為只比對原文描述（手臂角度、晚上加燈）。',
'3. **36B 易錯分類**：「範圍太小」是否保留，請老師決定（文字建議維持）。',
'4. **45C 易錯**：「非法製酒不會讓國庫有收入」屬合理推論；附一個只依原文的替代寫法供參考。','5. 其餘 B 級 11 則建議維持。','']
for n in sorted({e['n'] for e in E}|{int(r['key'][:2]) for r in R}):
    if n==38: continue
    o+=[f'## 第 {n} 題',f'> {STEM[n]}',f'- 正解：({P["answers"][str(n)]})','']
    for e in [e for e in E if e['n']==n]:
        o+=[f"### {n}{e['L']}｜C 級重寫｜{e['kind']}",'',f"- 目前（11/15 舊簡解）：{e['current']}",'- 原文線索：'+'；'.join(e['clues']),'',f"> {e['say']}",'']
    for r in [r for r in R if int(r['key'][:2])==n]:
        o+=[f"### {r['key']}｜B 級審查｜{r['type']}{('｜'+r['kind']) if r['kind'] else ''}",'',f"- 現行：{r['current']}",f"- 建議：{r['suggestion']}",f"- 說明：{r['note']}",'']
r38=[r for r in R if r['key']=='38B'][0]
o+=['## 第 38 題','',f"- 38B（B 級易錯）：{r38['suggestion']}。{r38['note']}",'- 38A、38D：A 級，不動。','',
'## 四、其他 B 級 54 則（保留未決）','',f"- {P['pending_b_other']['breakdown']}",f"- {P['pending_b_other']['note']}；本批不處理。",'',
'## 五、一覽（C 級重寫 21 則）','','| 欄位 | 分類 | 目前 |','|---|---|---|']
for e in E: o.append(f"| {e['n']}{e['L']} | {e['kind']} | {e['current']} |")
open('學測英文-114第35-46題-品質盤點與修改提案-20261217.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
