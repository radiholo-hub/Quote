# v2：34 則 v1 原文不變；6 則依教師 2026-12-15 審查文字逐字替換
import json
V1='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/docs/recovery/20261214/proposals/111-26-30/b111-3-proposal.json'
P=json.load(open(V1,encoding='utf-8'));E=P['entries']
KEEP={26:"ABCEFIJ",27:"ABCDEFGH",28:"BCDFIJ",29:"BDEGHJ",30:"ACEGHIJ"}
R={
("26","D"):("語意不合","cost 可以當動詞，過去式也是 cost。填入 which cost the use of dedicated stunt people，動詞位置本身沒有問題，但 cost 主要表達花費、付出代價或使人失去某物，不能自然地表達動作片「需要」特技演員的意思。下一句 Such demand increased（這樣的需求增加了）明確承接前一句的「需求」，可見當時系列動作片需要專職特技演員，所以應選 called for（需要、要求）。（D 是第 25 題的正解。）"),
("28","G"):("語意不合","called for 是 call for（需要、要求）的過去式。The 1960s and ’70s called for the development of most modern stunt technology 在文法上可以成立，表示「1960、1970 年代需要發展大部分現代特技技術」。但「當時有發展需求」不等於「那些技術確實在當時發展出來」。下一句 That technology has continued to evolve into the present 把前一句的技術當作已出現、並持續演進的成果。作者是在回顧特技技術發展的歷史，所以用 witnessed（見證），表示那段時期見證了大部分現代特技技術的發展。（G 是第 26 題的正解。）"),
("28","H"):("語意不合","tried out 是 try out（試做、試用）的過去式，放在動詞位置本身可以，但 try out 通常表示試用某種技術、產品或方法；The 1960s and ’70s tried out the development of most modern stunt technology 把「技術的發展」當成試用對象，搭配不自然，而且讓年代成為試用者，表達也很牽強。本文是在說那個時期出現了大部分現代特技技術，後一句又說這些技術持續演進至今，因此選 witnessed（見證）。（H 是第 24 題的正解。）"),
("29","F"):("語意不合","professional 是形容詞「專業的」。it is now professional to create very lifelike scenes without using real stunt people 在文法結構上可以成立，但意思會變成「現在不使用真人特技演員製作逼真場景，是符合專業的做法」。這是在評價做法是否專業，而本文並沒有討論這件事。前半句說 CGI 已廣泛應用於電影製作，接著是在說它帶來的新能力：現在「可以」不使用真人特技演員，就製作出非常逼真的場景。因此應選 possible（可能的、可以做到的）。（F 是第 23 題的正解。）"),
("29","I"):("詞性不合","necessity 是名詞「必要、需要」，不能直接填入 it is now ___ to create … 這個需要形容詞的句型，it is now necessity to create 不合文法。即使另外加上冠詞，改寫成 it is now a necessity to create …，意思也會變成「現在必須不使用真人特技演員來製作場景」。但文章只是說 CGI 已廣泛用於電影製作，讓不依靠真人特技演員製作逼真場景成為可能，並沒有說這是必要條件。因此應選 possible（可能的）。（I 是第 22 題的正解。）"),
("30","F"):("語意不合","professional 可以當形容詞「專業的」，也可以當名詞「專業人士」。當名詞使用時，thrilling professional 在形式上可以組成名詞片語，但 the realism and thrilling professional of an actual stunt 會把「專業人士」和 realism（真實感）並列，還把它連到一場特技動作，無法表達本文要說的觀眾體驗。這句是在說觀眾仍然渴望真實特技帶來的真實感和刺激感受，所以應選 sensation（感受）。（F 是第 23 題的正解。）"),
}
out=[];diff=[]
for e in E:
    k=(str(e['n']),e['L']);x=dict(e)
    if k in R:
        assert e['L'] not in KEEP[e['n']];kind,say=R[k]
        diff.append(dict(n=e['n'],L=e['L'],kind_v1=e['kind'],kind_v2=kind,say_v1=e['say'],say_v2=say))
        x.update(kind=kind,say=say,doubt='',status='教師修訂（待最後確認）')
    else:
        assert e['L'] in KEEP[e['n']],k; x['status']='教師核准 v1 原文'
    out.append(x)
assert len(diff)==6 and len(out)==40 and sum(len(v) for v in KEEP.values())==34
P2=dict(P);P2['version']='v2';P2['status']='v2 教師確認稿：34 則核准 v1 原文、6 則依教師審查修訂，待最後確認';P2['approved']=False;P2['entries']=out
B='/tmp/claude-0/s/760847939579/scratchpad/rec/b111-3v2/'
json.dump(P2,open(B+'b111-3-proposal-v2.json','w'),ensure_ascii=False,indent=1)
json.dump(diff,open(B+'v1-v2-diff.json','w'),ensure_ascii=False,indent=1)
from collections import Counter;print('ok',len(out),len(diff),Counter(x['kind'] for x in out))
