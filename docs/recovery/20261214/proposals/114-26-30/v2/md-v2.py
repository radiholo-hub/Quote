# 由 b114-3-proposal-v2.json 產生 v2 教師確認稿 Markdown
import json
P=json.load(open('b114-3-proposal-v2.json',encoding='utf-8'));C=json.load(open('integrity-check-v2.json',encoding='utf-8'));D=json.load(open('v1-v2-diff.json',encoding='utf-8'))
X=json.load(open('/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/exam-en/explain/114.json',encoding='utf-8'))
B=P['bank'];TRAP={26:'E',27:'C',28:'H',29:'C',30:'G'}
SENT={26:'Over centuries, the bells have become a 【26】 part of life in Paris, where they are known as “the cathedral’s voice.”',
27:'They have been used to mark the hours of the day, to call the 【27】 to prayer, and to signal emergency situations such as fires and invasions.',
28:'They have also rung in times of 【28】 and of mourning, announcing such events as royal weddings and coronations of kings, as well as funerals of heads of state.',
29:'However, after the devastating fire that damaged the cathedral in 2019, the bells fell 【29】 .',
30:'The building went through a complex and time-consuming process of 【30】 , and the famous monument was finally reopened on December 8, 2024.'}
o=['# 學測英文 114 年第 26–30 題 文意選填 錯選詳解提案 v2（教師確認稿）','','> **教師審查提案，尚未核准，禁止直接套用題庫。**','',
'- 日期：2026-12-15','- 來源：v1 commit 70190a9；題庫基準 commit 578f07c',
'- 狀態：文字已由教師核准（2026-12-15），尚未寫入、尚未顯示；JSON 維持 `approved: false`',
'- 範圍：40 則＝新撰 36 則（35 則核准 v1 原文、26J 採教師修訂全文）＋沿用 12/03 定稿原文 4 則（26F、26I、27F、29E）',
'- 本提案未寫入 `exam-en/`，未修改 `app.js`；114 年第 11–34 題學生顯示依第五批另行開放。',
f"- 完整性檢查：{C['passed']}/{C['total']} 通過（`integrity-check-v2.json`）",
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
'## 教師審查決定（2026-12-15）','',
'- 36 則新撰：35 則核准 v1 原文與原分類；26J 改用教師修訂全文，分類維持「語意不合」。',
'- 26F、26I、27F、29E 四則 12/03 定稿全部保留，不修改。',
'- **U-4（26I）正式結案**：noted 在 a noted part of life in Paris 中文法上可以成立，但上下文強調鐘聲成為巴黎人熟悉的日常生活一部分，所以 familiar 更貼切；既有說明已充分交代，不需再改。',
'- 第 29 題分類核准：29D、29F、29I 搭配不當；29B 文法不合；29A、29G、29H 詞性不合。',
'- 第 27 題「the + 形容詞」的判斷核准；26A、26G、26H 承認名詞修飾名詞的分析核准；28E 對 the faithful 的說明核准。',
'- 分類統計不變：語意不合 17、詞性不合 15、搭配不當 3、文法不合 1。','',
'## 26J 新舊對照','',
'| 版本 | 全文 |','|---|---|',
'| v1 | '+D[0]['v1']+' |','| v2（教師修訂，逐字採用） | '+D[0]['v2']+' |','',
'- 修訂理由：避免「鐘聲一直在響」被誤解為從未中斷。分類不變（語意不合）。','']
for n in range(26,31):
    a=P['answers'][str(n)]
    o+=[f'## 第 {n} 題','',f'> {SENT[n]}','',f'- 正解：({a}) {B[a]}',f'- 既有易錯（不改）：({TRAP[n]}) {B[TRAP[n]]}',f'- 既有正解說明（不改）','']
    for e in [e for e in P['entries'] if e['n']==n]:
        L=e['L']
        if e['status'].startswith('12/03'):
            o+=[f'### {n}{L} {B[L]}｜沿用 12/03 定稿（不改）','',f'> {e["say"]}','',f'- 核對：與題庫現值、12/13 學生頁逐字救回文字完全相同。',f'- 備註：{e["doubt"]}','']
        else:
            o+=[f'### {n}{L} {B[L]}｜{"教師修訂" if e["status"].startswith("教師修訂") else "新撰（核准 v1 原文）"}｜{e["kind"]}','','- 原文線索：'+'；'.join(e['clues']),'',f'> {e["say"]}','']
o+=['## 新撰 36 則一覽（v2）','','| 欄位 | 選項 | 分類 |','|---|---|---|']
for e in P['entries']:
    if not e['status'].startswith('12/03'): o.append(f"| {e['n']}{e['L']} | {B[e['L']]} | {e['kind']} |")
open('學測英文-114第26-30題文意選填錯選詳解提案-v2-20261215.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
