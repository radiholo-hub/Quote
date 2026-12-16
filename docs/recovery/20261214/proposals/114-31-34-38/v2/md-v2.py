# 由 b114-4-proposal-v2.json 產生 v2 教師確認稿 Markdown
import json
P=json.load(open('b114-4-proposal-v2.json',encoding='utf-8'));C=json.load(open('integrity-check-v2.json',encoding='utf-8'));DF=json.load(open('v1-v2-diff.json',encoding='utf-8'))
E={f"{e['n']}{e['L']}":e for e in P['entries']};Q=P['q38_decisions']
SENT={31:'Originated in Japan, these hotels were initially meant for business professionals to stay close to populated business districts without spending a lot. 【31】（第 1 段結尾；第 2 段以 A typical room of a capsule hotel … 開頭）',
32:'The walls of each capsule may be made of wood, metal or any rigid material, but are often fiberglass or plastic. 【32】 Each capsule is equipped with a comfortable mattress, a small light, and sometimes a television or other entertainment options.',
33:'Pod hotels are also seen in Europe and North America, especially in big cities like New York, London, and Paris. 【33】 Instead of the traditional bare pod-sized style, new chains now feature interior design that appeals to digitally connected travelers from around the world.',
34:'Some hotels may not provide air conditioning in the capsules, leading to poor air flow. 【34】 Also, you may have to share common facilities (such as bathrooms) with other guests.'}
tag=lambda e:'教師修訂' if e['status'].startswith('教師修訂') else ('沿用 12/13 逐字' if e['n']==38 and e['L']=='A' else '核准 v1 原文')
o=['# 學測英文 114 年第 31–34 題（篇章結構）＋第 38 題 錯選詳解提案 v2（教師確認稿）','','> **教師審查提案，尚未核准寫入，禁止直接套用題庫。**','',
'- 日期：2026-12-16','- 來源：v1 commit 3e58bc3；題庫基準 commit 538839b',
'- 狀態：文字已由教師核准，尚未寫入、尚未顯示；JSON 維持 `approved: false`',f"- 完整性檢查：{C['passed']}/{C['total']} 通過（`integrity-check-v2.json`）",
'- Q31–34 分類：'+'、'.join(f'{k} {v}' for k,v in C['kinds_v2'].items()),'',
'## 教師審查決定（2026-12-16）','',
'- Q31–34：31B、31C、32D、33B、34D 核准 v1 原文（文字、分類、線索不變）；32A、33C、34A 改用教師修訂全文，34A 分類由「與上下文相反」改為「段落主題不合」。',
'- 38A：核准沿用 12/13 逐字恢復的說明（銜接線索不足），不修改；**U-8 正式結案**。',
'- 38D：改用教師修訂全文，分類維持「語意不合」。',
'- Q38 正解理由：改用 v1 提出的原文證據版，取代含「紅黃綠三色燈至今各地都在用」的說明。',
'- Q38 易錯 B：維持目前原文，不修改。','',
'## 顯示範圍','',f"- {P['display_note']}",'',
'## v1 → v2 逐字差異（4 則修訂）','']
for d in DF:
    if d['field']=='38why': continue
    o+=[f"### {d['field']}（分類：{d['kind_v1']} → {d['kind_v2']}）" if d['kind_v1']!=d['kind_v2'] else f"### {d['field']}（分類不變：{d['kind_v2']}）",'','| 版本 | 全文 |','|---|---|',f"| v1 | {d['v1']} |",f"| v2（教師修訂，逐字採用） | {d['v2']} |",'']
o+=['## 第 38 題正解理由 新舊對照','','| 版本 | 全文 |','|---|---|',f"| 現行（11/30，將被取代） | {Q['why_current']} |",f"| v2（教師核准，原文證據版） | {Q['why_v2']} |",'',
'## 第 38 題易錯 B 保留紀錄','',f"- 現行文字（不修改）：{Q['trapB_current']}",f"- 決定：{Q['trapB_decision']}",'',
'## 選項庫（第 31–34 題）','','| 代號 | 句子 | 正解題號 |','|---|---|---|']
for L,s in P['bank'].items(): o.append(f"| {L} | {s} | {[k for k,v in P['answers'].items() if v==L and k!='38'][0]} |")
o.append('')
for n in [31,32,33,34]:
    a=P['answers'][str(n)];t=P['existing_traps'][str(n)][0]
    o+=[f'## 第 {n} 題','',f'> {SENT[n]}','',f'- 正解：({a}) {P["bank"][a]}',f'- 既有易錯（不改）：({t["opt"]}) {t["kind"]}｜{t["say"]}','']
    for L in 'ABCD':
        k=f'{n}{L}'
        if k in E:
            e=E[k];o+=[f'### {k}｜{tag(e)}｜{e["kind"]}','',f'- 寫入位置：{e["target"]}（{"替換舊簡解" if e["current"] else "新增"}）','- 原文線索：'+'；'.join(e['clues']),'',f'> {e["say"]}','']
o+=['## 第 38 題','','> Here is a sentence: “This design was adopted in later traffic light designs across the world.” Which paragraph is most suitable to have it as the final sentence?（A Paragraph 1；B Paragraph 2；C Paragraph 3；D Paragraph 4）','',
'- 正解：(C) Paragraph 3',f"- 既有易錯 B（不改）：{P['existing_traps']['38'][0]['kind']}｜{P['existing_traps']['38'][0]['say']}",'']
for k in ['38A','38D']:
    e=E[k];o+=[f'### {k}｜{tag(e)}｜{e["kind"]}','',f'- 寫入位置：{e["target"]}','- 原文線索：'+'；'.join(e['clues']),'',f'> {e["say"]}','']
o+=['## 一覽','','| 欄位 | 寫入位置 | 類型 | 分類 |','|---|---|---|---|']
for k,e in E.items(): o.append(f"| {k} | {e['target']} | {tag(e)} | {e['kind']} |")
o.append('| 38 why | detail/114.json q.38.why | 教師核准（原文證據版） | — |')
open('學測英文-114第31-34題與第38題錯選詳解提案-v2-20261216.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
