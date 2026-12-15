# v2：28 則 v1 原文不變；12 則依教師 2026-12-14 審查文字逐字替換
import json
V1='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/docs/recovery/20261214/proposals/111-21-25/b111-2-proposal.json'
P=json.load(open(V1,encoding='utf-8'));E=P['entries']
KEEP={21:"BDEFGHIJ",22:"ACEGH",23:"AEGH",24:"ABCFIJ",25:"BCFIJ"}
R={
("22","B"):("語意不合","sensation 是名詞「感覺、轟動」，詞性符合 out of 後面接名詞的基本要求，但 out of sensation 並不是本句自然的原因表達。後文說早期演員自己拍危險場面，直到開始受傷，才需要有人代替他們執行特技。因此特技工作是因實際需要而逐漸產生的，使用固定搭配 out of necessity（出於需要）最符合上下文。（B 是第 30 題的正解。）"),
("22","F"):("文法不合","professional 可以當形容詞「專業的」，也可以當可數名詞「專業人士」。但本句是 out of ___，如果把 professional 當單數可數名詞使用，通常需要冠詞，直接寫 out of professional 不符合這裡的名詞結構。即使改成 out of a professional，意思也不是文章要表達的原因。後文說早期演員受傷，才需要有人代替他們做危險動作，因此特技工作是 out of necessity（出於需要）產生的。（F 是第 23 題的正解。）"),
("22","J"):("文法不合","career 是可數名詞「職業、生涯」，單數使用時通常需要冠詞或其他限定詞，out of career 不是本句自然、完整的搭配。意思也不符合：文章在解釋特技工作為什麼出現，而不是從某種職業中產生。後文提到演員受傷，因而需要有人代做危險動作，所以正解是 out of necessity（出於需要）。（J 是第 27 題的正解。）"),
("23","B"):("搭配不當","sensation 是名詞「轟動、感覺」。英文雖然可以使用名詞修飾另一個名詞，但 sensation crew members 並不是這裡自然的搭配，也無法表達文章需要的意思。後文說製片雇用的人沒有受過特技訓練（These people were not trained to perform stunts），所以當時缺少的是 professional crew members（專業的工作人員）。（B 是第 30 題的正解。）"),
("23","C"):("語意不合","risky 是形容詞「有風險的」，可以修飾人或事物。risky crew members 可以讓人理解成「雇用他們可能帶來風險的工作人員」，但並不能直接表示「願意冒險的特技演員」。下一句說製片會雇用任何夠瘋狂或走投無路、願意表演危險動作的人，因此問題不是找不到願意冒險的人，而是當時缺少受過專業訓練的工作人員。後文 These people were not trained to perform stunts 就是關鍵線索，所以用 professional。（C 是第 21 題的正解。）"),
("23","D"):("搭配不當","cost 可以當名詞「成本、代價」，也可以當動詞。雖然英文允許名詞修飾名詞，但 cost crew members 在這個情境中不是自然的表達，也不能表示專業的特技工作人員。後文說這些人沒有受過特技訓練，因此需要的是 professional（專業的），不是 cost。（D 是第 25 題的正解。）"),
("23","I"):("搭配不當","necessity 是名詞「必要、需要」。英文名詞有時可以放在另一個名詞前作修飾語，但 necessity crew members 在本句沒有自然的意義，也不能表達「受過專業訓練的人員」。後文指出製片雇用的人 were not trained to perform stunts，強調他們缺乏專業訓練，因此選 professional。（I 是第 22 題的正解。）"),
("24","D"):("語意不合","cost 可以當動詞，過去式也是 cost。它除了表示「使某人付出代價」，也可以表示「估算某物的成本」。放進 they often cost things for the first time，動詞形式本身可以成立，但意思會偏向「第一次估算東西的成本」，不是特技演員在正式拍攝時親自試做危險動作。前面說這些人沒有接受訓練，下一句又說他們必須從自己的錯誤中學習，可見這裡強調的是第一次實際嘗試，所以選 tried out。（D 是第 25 題的正解。）"),
("24","E"):("語意不合","witnessed 是 witness（目睹、見證）的過去式。they often witnessed things for the first time 在文法上可以成立，表示他們第一次目睹某些事情。但 witness 強調看到或見證事件，不等於自己親手試做。本文說這些人被雇來執行危險動作，而且沒有接受訓練；後面 They had to learn from their own mistakes 也說明他們是在實際操作中犯錯、學習。所以用 tried out（親自嘗試）更符合原文。（E 是第 28 題的正解。）"),
("25","A"):("詞性不合","possible 是形容詞「可能的」。which ___ some their lives 中，空格需要動詞，possible 不能直接填入。這裡的 which 最自然是承接前面的 their own mistakes（他們犯的錯誤），表示這些錯誤使部分人失去了生命。空格後的 some 是「部分人」，their lives 是「他們的生命」，需要 cost + 人 + 東西 的句型，表示「使某人失去某物」。（A 是第 29 題的正解。）"),
("25","G"):("文法不合","called for 是 call for（需要、要求）的過去式，雖然可以放在動詞位置，但不能直接使用本句的 cost + 人 + 東西 雙受詞結構。填入後變成 which called for some their lives，其中 some 和 their lives 不能這樣直接接在 called for 後面。文章說有些人因為錯誤而喪命，不是在說這些錯誤「要求」人的生命，因此應選 cost（使某人付出代價）。（G 是第 26 題的正解。）"),
("25","H"):("文法不合","tried out 是 try out（試做、試驗）的過去式，雖然可以放在動詞位置，但不能直接套用 cost + 人 + 東西 的雙受詞句型。填入後變成 which tried out some their lives，句法無法成立，也不能表達「錯誤使一些人付出生命」的意思。這裡需要 cost + 人 + their lives，表示有些人因為所犯的錯誤而喪命。（H 是第 24 題的正解。）"),
}
out=[];diff=[]
for e in E:
    k=(str(e['n']),e['L']);x=dict(e)
    if k in R:
        assert e['L'] not in KEEP[e['n']]
        kind,say=R[k];diff.append(dict(n=e['n'],L=e['L'],kind_v1=e['kind'],kind_v2=kind,say_v1=e['say'],say_v2=say))
        x.update(kind=kind,say=say,doubt='',status='教師修訂（待最後確認）')
    else:
        assert e['L'] in KEEP[e['n']],k; x['status']='教師核准 v1 原文'
    out.append(x)
assert len(diff)==12 and len(out)==40
P2=dict(P);P2['version']='v2';P2['status']='v2 教師確認稿：28 則核准 v1 原文、12 則依教師審查修訂，待最後確認';P2['approved']=False;P2['entries']=out
json.dump(P2,open('/tmp/claude-0/s/760847939579/scratchpad/rec/b111-2v2/b111-2-proposal-v2.json','w'),ensure_ascii=False,indent=1)
json.dump(diff,open('/tmp/claude-0/s/760847939579/scratchpad/rec/b111-2v2/v1-v2-diff.json','w'),ensure_ascii=False,indent=1)
print('ok',len(out),len(diff))
