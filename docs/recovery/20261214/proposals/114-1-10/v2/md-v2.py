# 由 b114-7a-proposal-v2.json 產生第七批 A v2 教師確認稿與教師決定紀錄
import json
P=json.load(open('b114-7a-proposal-v2.json',encoding='utf-8'));C=json.load(open('integrity-check-v2.json',encoding='utf-8'));DF=json.load(open('v1-v2-diff.json',encoding='utf-8'))
E=P['entries'];by=lambda d:[e['key'] for e in E if e['decision']==d]
o=['# 學測英文 114 年第 1–10 題（詞彙）錯選說明 v2（第七批 A 教師確認稿）','','> **教師審查提案，尚未核准寫入，禁止直接套用題庫。**','',
'- 日期：2026-12-17','- 來源：v1 commit ff43141（`../v1/`，保留不改）；題庫基準 commit 7ecfdf3','- 狀態：文字已由教師核准，尚未寫入；JSON 維持 `approved: false`',
f"- 完整性檢查：{C['passed']}/{C['total']} 通過（`integrity-check-v2.json`）",'- 分類（只供審查，不寫入學生端）：語意不合 25、搭配不當 4、文法不合 1','',
'## 教師審查決定（2026-12-17）','',
f"- 核准保留題庫原文（逐字，不重新寫入、不調整標點）{len(by('保留'))} 則：{'、'.join(by('保留'))}",
f"- 核准 v1 新撰全文（分類與原文線索不變）{len(by('採用 v1 新稿'))} 則：{'、'.join(by('採用 v1 新稿'))}",
f"- 逐字採用教師修訂全文（分類維持 v1）{len(by('教師修訂'))} 則：{'、'.join(by('教師修訂'))}",
'- 5A、10C 在 v1 建議保留，教師改為修訂全文。','- 正解、題幹全部不修改。','',
'## v1 → v2 對照（7 則教師修訂）','']
for d in DF:
    o+=[f"### {d['field']} {d['option']}（分類：{d['kind']}；v1 建議：{d['recommendation_v1']}）",'','| 版本 | 全文 |','|---|---|',f"| 題庫現行 | {d['current']} |"]
    if d['recommendation_v1']=='修訂':o.append(f"| v1 提案 | {d['v1']} |")
    o+=[f"| v2（教師修訂，逐字採用） | {d['v2']} |",'']
for n in range(1,11):
    es=[e for e in E if e['n']==n];e0=es[0]
    o+=[f'## 第 {n} 題',f'> {e0["stem"]}','- 選項：'+'　'.join(f"({L}) {w}" for L,w in zip('ABCD',e0['options'])),f"- 正解：({e0['answer']}) {e0['answer_word']}",'']
    for e in es:
        o+=[f"### {e['key']}｜{e['option']}｜{e['decision']}｜{e['kind']}",'',f"- 教師決定：{e['teacher_decision']}"]
        o+=([f"- 文字（題庫原文，不重新寫入）：{e['final']}",''] if e['decision']=='保留' else [f"- 題庫現行：{e['current']}",'',f"> 定稿：{e['final']}",''])
o+=['## 一覽','','| 欄位 | 選項 | 決定 | 分類 | 寫入 |','|---|---|---|---|---|']
for e in E:o.append(f"| {e['key']} | {e['option']} | {e['decision']} | {e['kind']} | {'不寫入（保留）' if e['decision']=='保留' else '替換'} |")
open('學測英文-114第1-10題-錯選說明-v2-20261217.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
r=['# 教師決定紀錄：114 年第 1–10 題第七批 A v1 審查（2026-12-17）','','- 審查對象：v1 提案（commit ff43141，`../v1/b114-7a-proposal.json`）','- 教師已逐則核對原始題幹、選項及語意。',
'- 本紀錄只記錄教師決定；題庫尚未寫入，JSON 維持 `approved: false`，正式寫入另行授權。','','| 欄位 | 選項 | 決定 | 分類 |','|---|---|---|---|']
for e in E:r.append(f"| {e['key']} | {e['option']} | {e['teacher_decision']} | {e['kind']} |")
r+=['','- 統計：保留題庫原文 7、核准 v1 新稿 16、教師修訂 7；分類總數 語意不合 25、搭配不當 4、文法不合 1（分類不寫入學生端）。',
'- 教師修訂 7 則的全文見 `teacher-texts.json`，對照見 v2 完整稿。','- 依方案甲，保留 7 則須在正式寫入驗收時核對題庫現值與核准文字逐字一致，才升 A；教師確認稿本身不改變分級。',
'- 第七批 B（Q11–34 的 24 則易錯）另行審查，不混入本批。','- 本輪不修改 `exam-en/`、`app.js`、正式網站或 Score Rescue；不合併、不部署。']
open('教師決定紀錄-20261217-114第1-10題v1審查.md','w',encoding='utf-8').write('\n'.join(r)+'\n')
