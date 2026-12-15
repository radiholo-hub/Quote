# 由 b114-4-proposal.json 產生教師審查用 Markdown
import json
P=json.load(open('b114-4-proposal.json',encoding='utf-8'));C=json.load(open('integrity-check.json',encoding='utf-8'))
E={f"{e['n']}{e['L']}":e for e in P['entries']};Q=P['q38_decisions']
SENT={31:'Originated in Japan, these hotels were initially meant for business professionals to stay close to populated business districts without spending a lot. 【31】（第 1 段結尾；第 2 段以 A typical room of a capsule hotel … 開頭）',
32:'The walls of each capsule may be made of wood, metal or any rigid material, but are often fiberglass or plastic. 【32】 Each capsule is equipped with a comfortable mattress, a small light, and sometimes a television or other entertainment options.',
33:'Pod hotels are also seen in Europe and North America, especially in big cities like New York, London, and Paris. 【33】 Instead of the traditional bare pod-sized style, new chains now feature interior design that appeals to digitally connected travelers from around the world.',
34:'Some hotels may not provide air conditioning in the capsules, leading to poor air flow. 【34】 Also, you may have to share common facilities (such as bathrooms) with other guests.'}
o=['# 學測英文 114 年第 31–34 題（篇章結構）＋第 38 題 錯選詳解提案 v1','','> **教師審查提案，尚未核准，禁止直接套用題庫。**','',
'- 日期：2026-12-15','- 題庫基準：commit 538839b（第 26–30 題寫入及第 23 題正解理由修訂之後）',
'- 範圍：第 31–34 題 8 則新撰（31B、31C、32A、32D、33B、33C、34A、34D）；第 38 題 38A 易錯（12/13 逐字救回）、38D 新撰；第 38 題正解理由與易錯 B 列為教師決定事項',
'- 本提案未寫入 `exam-en/`，未修改 `app.js`。',f"- 完整性檢查：{C['passed']}/{C['total']} 通過（`integrity-check.json`）",'',
'## 顯示範圍提醒','',f"- {P['display_note']}",'',
'## 選項庫（第 31–34 題）','','| 代號 | 句子 | 正解題號 |','|---|---|---|']
for L,s in P['bank'].items(): o.append(f"| {L} | {s} | {[k for k,v in P['answers'].items() if v==L and k!='38'][0]} |")
o+=['','## 撰寫標準','','- 篇章結構以段落主題、前後句銜接、指涉詞（The room’s、The chambers、Today、Also、Instead of）判斷。',
'- 看似可以接上的選項（例如 33C 可以接 Instead of the traditional …）先說明為什麼看起來可以，再說明為什麼不是最佳；不寫成「矛盾」或絕對規則。',
'- 第 31–34 題每則結尾標示「（X 是第 N 題的正解。）」；撇號一律用 ’。','',
'## 請老師特別確認的地方','',
'1. **33C**：C 描述傳統膠囊的排列，看起來可以接後一句的 Instead of the traditional bare pod-sized style。說明承認這一點，排除理由放在「前一句講城市、後一句講新連鎖店的新設計，中間需要帶出創新的主題句」。舊簡解「與 Instead of 矛盾」不採用。',
'2. **分類標籤**：第 31–34 題的錯選說明寫入 `explain` 的 opts，不儲存分類；提案中的「段落主題不合」只供審查參考，不會出現在學生頁。',
'3. **38A**：沿用 12/13 學生頁逐字救回的易錯說明（分類「銜接線索不足」），寫入位置是 `detail/114.json` 第 38 題 traps 新增 A。12/13 未決問題對照 U-8 建議維持，教師決定紀錄未找到，請老師確認。',
'4. **38D**：新撰，寫入位置是 `explain/114.json` 38 opts D。',
'5. **第 38 題正解理由**：現行文字是 11/30 版本（12/03 v2 遺失），末句「紅黃綠三色燈至今各地都在用」屬文章以外的常識。另附只依原文線索的提案，請老師選擇維持或改用。',
'6. **第 38 題易錯 B**：維持現行文字，不修改，請老師確認。',
'7. **顯示**：第 38 題寫入後學生頁立即顯示（既有顯示範圍）；第 31–34 題要到第五批才顯示。','']
for n in [31,32,33,34]:
    a=P['answers'][str(n)];t=P['existing_traps'][str(n)][0]
    o+=[f'## 第 {n} 題','',f'> {SENT[n]}','',f'- 正解：({a}) {P["bank"][a]}',f'- 既有易錯（不改）：({t["opt"]}) {t["kind"]}｜{t["say"]}','']
    for L in 'ABCD':
        k=f'{n}{L}'
        if k in E:
            e=E[k];o+=[f'### {k}｜新撰｜{e["kind"]}','','- 原文線索：'+'；'.join(e['clues']),f'- 目前：{e["current"] or "（無）"}（{e["current_note"]}）','',f'> {e["say"]}','']
o+=['## 第 38 題','','> Here is a sentence: “This design was adopted in later traffic light designs across the world.” Which paragraph is most suitable to have it as the final sentence?（A Paragraph 1；B Paragraph 2；C Paragraph 3；D Paragraph 4）','',
'- 正解：(C) Paragraph 3',f"- 既有易錯（不改）：(B) {P['existing_traps']['38'][0]['kind']}｜{P['existing_traps']['38'][0]['say']}",'']
for k in ['38A','38D']:
    e=E[k];o+=[f'### {k}｜{"沿用 12/13 逐字" if k=="38A" else "新撰"}｜{e["kind"]}','',f'- 寫入位置：{e["target"]}','- 原文線索：'+'；'.join(e['clues']),f'- 目前：{e["current_note"]}','',f'> {e["say"]}','']
o+=['### 第 38 題正解理由（教師決定）','','| 版本 | 全文 |','|---|---|',f"| 現行（11/30） | {Q['why_current']} |",f"| 提案 | {Q['why_proposed']} |",'',f"- 說明：{Q['why_reason']}",'',
'### 第 38 題易錯 B（教師決定）','',f"- 現行：{Q['trapB_current']}",f"- 提案：{Q['trapB_proposal']}",'',
'## 一覽','','| 欄位 | 寫入位置 | 類型 | 分類 |','|---|---|---|---|']
for k,e in E.items(): o.append(f"| {k} | {e['target']} | {'沿用 12/13 逐字' if k=='38A' else '新撰'} | {e['kind']} |")
open('學測英文-114第31-34題與第38題錯選詳解提案-20261215.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
