# 由 b114-7b-proposal-v2.json 產生第七批 B v2 教師確認稿與教師決定紀錄
import json
P=json.load(open('b114-7b-proposal-v2.json',encoding='utf-8'));C=json.load(open('integrity-check-v2.json',encoding='utf-8'))
DF=json.load(open('v1-v2-diff.json',encoding='utf-8'));R=json.load(open('retained-verbatim-v2.json',encoding='utf-8'))
E=P['entries'];by=lambda d:[e['key'] for e in E if e['decision']==d];ws=P['write_scope']
o=['# 學測英文 114 年第 11–34 題易錯說明 v2（第七批 B 教師確認稿）','','> **教師審查提案，尚未核准寫入，禁止直接套用題庫。**','',
'- 日期：2026-12-20','- 來源：v1 commit b2b1fa5（`../v1/`，保留不改）；題庫基準 commit c0b5ec3（之後 exam-en 未變動）',
'- 狀態：文字與分類已由教師核准，尚未寫入；JSON 維持 `approved: false`',f"- 完整性檢查：{C['passed']}/{C['total']} 通過（`integrity-check-v2.json`）",
f"- 寫入目標：`exam-en/detail/114.json` 的 `q.<題號>.traps[0]`；說明 {len(ws['say'])} 則、分類 {len(ws['kind'])} 則，共 {ws['leaves']} 個葉節點",'',
'## 教師審查決定（2026-12-20）','',
f"- 核准保留題庫原文及分類（逐字，不重新寫入、不調整標點）{len(by('核准保留'))} 則：{'、'.join(by('核准保留'))}",
f"- 採用 v1 修訂全文、分類不變 {len(by('只改文字'))} 則：{'、'.join(by('只改文字'))}",
'- 13D：逐字採用教師修訂全文；分類「與上下文相反」改為「語意不合」（v1 原建議保留）。',
'- 18A：v1 修訂全文逐字維持；分類「文法不合」改為「語意不合」。','- 23D：v1 修訂全文逐字維持；分類「語意不合」改為「文法不合」。',
f"- {P['q31_34_kind_decision']}",'- 正解、題幹、選項全部不修改。','',
'## 分類變更理由（3 則）','']
for d in DF:
    if d['kind_current']!=d['kind_v2']:
        o+=[f"### {d['field']} {d['option']}：{d['kind_current']} → {d['kind_v2']}",'',f"- {d['kind_change_reason']}",'']
o+=['## 新舊對照（7 則需寫入）','']
for d in DF:
    o+=[f"### {d['field']} {d['option']}（{d['decision']}；說明來源：{d['say_source']}）",'','| 版本 | 分類 | 說明全文 |','|---|---|---|',
        f"| 題庫現行 | {d['kind_current']} | {d['say_current']} |",f"| v1 提案 | {d['kind_v1']} | {d['say_v1']} |",f"| v2 定稿 | {d['kind_v2']} | {d['say_v2']} |",'']
o+=['## 17 則保留項目逐字比對',f"- 比對時點 commit：`{R['checked_at_commit']}`；題庫檔 `{R['bank_file']}` sha256 `{R['bank_sha256']}`",
f"- 結果：{R['equal']}/{R['total']} 分類與說明皆與核准版本逐字一致（`retained-verbatim-v2.json`）",
'- 依方案甲，正式升級仍須在寫入前、提交前與推送後重新比對實際題庫文字，不以本檔標記代替。','','| 欄位 | 分類 | 說明 sha256（前 12 碼） | 逐字一致 |','|---|---|---|---|']
for r in R['items']:o.append(f"| {r['key']} | {r['kind']} | {r['bank_say_sha256'][:12]} | {'是' if r['kind_equal'] and r['say_equal'] else '否'} |")
o.append('')
for e in E:
    o+=[f"## {e['key']}｜({e['opt']}) {e['option_text']}｜{e['decision']}",'',f"- 正解：({e['answer']}) {e['answer_text']}",f"- 原文第 {e['paragraph']} 段：{e['context']}",f"- 教師決定：{e['teacher_decision']}"]
    if e['decision']=='核准保留':o+=[f"- 分類：{e['final_kind']}",f"- 說明（題庫原文，不重新寫入）：{e['final_say']}",'']
    else:o+=[f"- 題庫現行：〔{e['current_kind']}〕{e['current_say']}",'',f"> 定稿〔{e['final_kind']}〕：{e['final_say']}",'']
o+=['## 一覽','','| 欄位 | 選項 | 決定 | 現行分類 | 定稿分類 | 寫入 |','|---|---|---|---|---|---|']
for e in E:
    w='不寫入（保留）' if e['decision']=='核准保留' else ('說明＋分類' if e['final_kind']!=e['current_kind'] else '說明')
    o.append(f"| {e['key']} | {e['option_text']} | {e['decision']} | {e['current_kind']} | {e['final_kind']} | {w} |")
open('學測英文-114第11-34題-易錯說明-v2-20261220.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
r=['# 教師決定紀錄：114 年第 11–34 題第七批 B v1 審查（2026-12-20）','','- 審查對象：v1 提案（commit b2b1fa5，`../v1/b114-7b-proposal.json`）',
'- 本紀錄只記錄教師決定；題庫尚未寫入，JSON 維持 `approved: false`，正式寫入另行授權。','','| 欄位 | 選項 | 決定 | 定稿分類 |','|---|---|---|---|']
for e in E:r.append(f"| {e['key']} | {e['option_text']} | {e['teacher_decision']} | {e['final_kind']} |")
r+=['','- 統計：核准保留 17、只改文字 4、分類與文字皆改 3；需寫入 7 則＝10 個葉節點（說明 7、分類 3）。',
'- 13D 教師修訂全文、18A 與 23D 的改分類理由逐字見 `teacher-texts.json`（13D 未另寫改分類理由，`13D_reason_note` 為整理說明，非教師原文）。',
f"- {P['q31_34_kind_decision']}",'- 依方案甲，保留 17 則須於正式寫入驗收時再核對題庫現值與核准文字逐字一致，才升 A；教師確認稿本身不改變分級。',
'- 本輪不修改 `exam-en/`、`app.js`、正式網站、多益或 Score Rescue；不合併、不部署；不全站移除草稿標籤。']
open('教師決定紀錄-20261220-114第11-34題v1審查.md','w',encoding='utf-8').write('\n'.join(r)+'\n')
