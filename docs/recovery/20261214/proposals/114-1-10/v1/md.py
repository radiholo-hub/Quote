# 由 b114-7a-proposal.json 產生第七批 A v1 審查稿 Markdown
import json,collections
P=json.load(open('b114-7a-proposal.json',encoding='utf-8'));C=json.load(open('integrity-check.json',encoding='utf-8'))
E=P['entries'];ZH={1:'如果你在漏水的水龍頭下放一個＿＿，你會對 24 小時內收集到的水量感到驚訝。',2:'當地的農夫市集很受歡迎，因為它為社區居民提供各式各樣新鮮的當季＿＿。',
3:'隨著歲月流逝，我的許多童年記憶已經＿＿；我再也無法清楚回想起當時發生的事。',4:'種族歧視的言論本質上就是＿＿且傷人的，在任何場合都應該避免。',
5:'Mary 不滿意作文的第一＿＿，在交給老師之前修改了好幾次。',6:'被＿＿多年，這間廢棄的房子積滿厚厚的灰塵，還散發著潮濕舊木頭的氣味。',
7:'那位高中生幫助老先生逃離火場時，展現了＿＿的勇氣。',8:'在經濟困難時期，政府出資的工程常因缺乏資源而被＿＿或延後。',
9:'儘管行程忙碌，總統仍以親自出席和一場溫馨的演說＿＿學校的畢業典禮。',10:'這家公司的經理因為＿＿辱罵同事、說他們是「無可救藥的魯蛇」而被告。'}
rc=C['recommendations'];kc=C['kinds']
o=['# 學測英文 114 年第 1–10 題（詞彙）錯選說明 教師審查提案 v1（第七批 A）','','> **教師審查提案，尚未核准，禁止直接套用題庫。**','',
'- 日期：2026-12-17',f"- 題庫基準：commit {P['base_commit'][:7]}（第六批寫入之後）",f"- 完整性檢查：{C['passed']}/{C['total']} 通過（`integrity-check.json`）",
f"- 建議：保留原文 {rc.get('保留',0)} 則、修訂 {rc.get('修訂',0)} 則",'- 分類參考：'+'、'.join(f'{k} {v}' for k,v in sorted(kc.items(),key=lambda x:-x[1])),
'- 本提案未修改 `exam-en/`、`app.js`。','',
'## 一、審查範圍與狀態','',f"- {P['display_note']}",f"- {P['kind_note']}",f"- {P['level_note']}",
'- 每則列出：題號、選項與正解、完整題幹與中文語意、題庫原文、11/15 草稿（參考）、建議、排除理由、修訂全文（如有）。','',
'## 二、撰寫標準','',
'- 先說明選項本身的字義（含常見的其他詞性或用法），再用題幹線索說明為什麼不能選。',
'- 選項在文法上能放進空格、只是意思不合時，寫成語意問題，不說成文法錯誤。',
'- 不寫「不會用來形容…」「不形容…」這類缺乏依據的絕對說法；用法示例（例如 a stubborn stain）只用來說明字義範圍。',
'- 同一題的三個錯選項各有自己的排除理由。','- 撇號用 ’；新撰文字用全形標點。舊文字保留原樣（半形標點），本批不調整。','',
'## 三、請老師特別確認的地方','',
'1. **2D trend**：原文說 trend「不能被新鮮、當季修飾」，但 seasonal trends 是常見說法，所以建議修訂。',
'2. **4B furious、4D stubborn、2B fashion**：原文有「不說／不形容／不會用 fresh 形容」等絕對說法，建議改成先承認其他用法，再用題意排除。',
'3. **3C draining、3D glaring**：drain 有不及物「流掉、逐漸消失」的用法，glaring 也可以是動詞 glare 的現在分詞（與 are 構成進行式），兩種讀法都納入排除。',
'4. **9D credited**：credit A with B 也能接 with，是本題主要誘因之一，原文沒有處理。',
'5. **5D plot**：原文「作文沒有第一個情節」太武斷（敘事作文可能有情節），改用 revised it 的 it 指整篇作文來排除。',
'6. 建議保留的 9 則（1B、5A、6C、7A、7C、8D、9A、9C、10C）都已具體說明排除理由；保留時維持題庫原文的半形標點，不重新寫入。','']
for n in range(1,11):
    es=[e for e in E if e['n']==n];e0=es[0]
    o+=[f'## 第 {n} 題',f'> {e0["stem"]}',f'- 中文語意：{ZH[n]}','- 選項：'+'　'.join(f"({L}) {w}" for L,w in zip('ABCD',e0['options'])),f"- 正解：({e0['answer']}) {e0['answer_word']}",'']
    for e in es:
        o+=[f"### {e['key']}｜{e['option']}｜建議{e['recommendation']}｜{e['kind']}",'',f"- 題庫原文：{e['current']}",f"- 11/15 草稿（參考）：{e['draft_1115']}",f"- 理由：{e['reason']}",'']
        o+=([f"> 修訂全文：{e['proposed']}",''] if e['recommendation']=='修訂' else ['> 保留原文（不重新寫入）',''])
o+=['## 四、建議清單','','| 欄位 | 選項 | 建議 | 分類 |','|---|---|---|---|']
for e in E:o.append(f"| {e['key']} | {e['option']} | {e['recommendation']} | {e['kind']} |")
o+=['','## 五、分類統計','','| 分類 | 保留 | 修訂 | 合計 |','|---|---|---|---|']
for k in sorted(kc,key=lambda x:-kc[x]):o.append(f"| {k} | {C['kinds_by_recommendation'].get('保留',{}).get(k,0)} | {C['kinds_by_recommendation'].get('修訂',{}).get(k,0)} | {kc[k]} |")
open('學測英文-114第1-10題-錯選說明審查提案-v1-20261217.md','w',encoding='utf-8').write('\n'.join(o)+'\n')
