# 由 b114-3-proposal.json 產生教師審查用 Markdown
import json
P=json.load(open('b114-3-proposal.json',encoding='utf-8'));C=json.load(open('integrity-check.json',encoding='utf-8'))
X=json.load(open('/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/exam-en/explain/114.json',encoding='utf-8'))
B=P['bank'];TRAP={26:'E',27:'C',28:'H',29:'C',30:'G'}
SENT={26:'Over centuries, the bells have become a 【26】 part of life in Paris, where they are known as “the cathedral’s voice.”',
27:'They have been used to mark the hours of the day, to call the 【27】 to prayer, and to signal emergency situations such as fires and invasions.',
28:'They have also rung in times of 【28】 and of mourning, announcing such events as royal weddings and coronations of kings, as well as funerals of heads of state.',
29:'However, after the devastating fire that damaged the cathedral in 2019, the bells fell 【29】 .',
30:'The building went through a complex and time-consuming process of 【30】 , and the famous monument was finally reopened on December 8, 2024.'}
o=['# 學測英文 114 年第 26–30 題 文意選填 錯選詳解提案 v1','','> **教師審查提案，尚未核准，禁止直接套用題庫。**','',
'- 日期：2026-12-15','- 來源 commit：578f07c（114 年第 21–25 題寫入後）',
'- 範圍：40 則＝新撰 36 則＋沿用 12/03 定稿原文 4 則（26F、26I、27F、29E）',
'- 本提案未寫入 `exam-en/`，未修改 `app.js`；114 年第 11–34 題學生顯示依第五批另行開放。',
f"- 完整性檢查：{C['passed']}/{C['total']} 通過（`integrity-check.json`）",
'- 新撰分類統計：'+'、'.join(f'{k} {v}' for k,v in sorted(C['kinds'].items(),key=lambda x:-x[1])),'',
'## 選項庫','','| 代號 | 單字 | 詞性／形式 | 正解題號 |','|---|---|---|---|']
POS={'A':'名詞','B':'現在分詞／動名詞／名詞','C':'形容詞','D':'過去式／過去分詞','E':'形容詞（the faithful＝信徒）','F':'過去式／過去分詞','G':'名詞','H':'名詞','I':'形容詞／過去式／過去分詞','J':'形容詞'}
OWN={'A':22,'B':23,'C':26,'D':25,'E':27,'F':24,'G':28,'H':30,'I':21,'J':29}
for L,w in B.items(): o.append(f'| {L} | {w} | {POS[L]} | {OWN[L]} |')
o+=['','## 撰寫標準（沿用第 21–25 題 v2 核准標準）','',
'- 先判斷空格需要的詞性與動詞形式，再看固定搭配，最後看上下文語意。',
'- 文法上可以成立、只是語意不合的選項，寫「文法上可以」，不說成文法錯誤。',
'- 不寫絕對化規則；用「一般」「多半」等限定說法。',
'- 每則結尾標示「（X 是第 N 題的正解。）」；撇號一律用 ’。','',
'## 請老師特別確認的地方','',
'1. **26I（沿用定稿）**：12/13 未決問題對照列為 U-4「待確認：排除理由是否足夠」，建議維持；本次未找到老師對 U-4 的決定紀錄。文字未改，請老師確認是否結案。',
'2. **第 29 題分類**：fall + 形容詞屬少數固定搭配。29D retained、29F survived、29I noted 分類為「搭配不當」；29B bearing 另有 bear 缺受詞的問題，分類為「文法不合」；29A、29G、29H 是名詞，分類為「詞性不合」。',
'3. **第 27 題「the + 形容詞」**：27D、27I、27J 用「the + 形容詞可以指一群人，但……」說明；27J 寫成「the silent 文法上可以理解為『沉默的人』」，避免硬說成文法錯誤。',
'4. **名詞放在名詞前當修飾語**：26A、26G、26H 承認名詞可以修飾名詞（舉 a reference book、a celebration dinner、restoration work），排除理由放在語意，分類為「語意不合」。',
'5. **28E faithful**：同時說明 the faithful 可以指信徒，但必須和 the 連用，分類為「詞性不合」。',
'6. **26D、26J**：retained、silent 放在 a ___ part 文法上可以，排除理由分別是「本段重點在熟悉而非保留」和「與 the cathedral’s voice 相反」，都分類為「語意不合」。','']
for n in range(26,31):
    a=P['answers'][str(n)]
    o+=[f'## 第 {n} 題','',f'> {SENT[n]}','',f'- 正解：({a}) {B[a]}',f'- 既有易錯（不改）：({TRAP[n]}) {B[TRAP[n]]}',f'- 既有正解說明（不改）','']
    for e in [e for e in P['entries'] if e['n']==n]:
        L=e['L']
        if e['status'].startswith('12/03'):
            o+=[f'### {n}{L} {B[L]}｜沿用 12/03 定稿（不改）','',f'> {e["say"]}','',f'- 核對：與題庫現值、12/13 學生頁逐字救回文字完全相同。',f'- 備註：{e["doubt"]}','']
        else:
            o+=[f'### {n}{L} {B[L]}｜新撰｜{e["kind"]}','','- 原文線索：'+'；'.join(e['clues']),'',f'> {e["say"]}','']
o+=['## 新撰 36 則一覽','','| 欄位 | 選項 | 分類 |','|---|---|---|']
for e in P['entries']:
    if not e['status'].startswith('12/03'): o.append(f"| {e['n']}{e['L']} | {B[e['L']]} | {e['kind']} |")
open('學測英文-114第26-30題文意選填錯選詳解提案-20261215.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
