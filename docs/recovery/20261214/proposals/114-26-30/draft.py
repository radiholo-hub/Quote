# 114 年第 26–30 題文意選填錯選詳解提案 v1：26F、26I、27F、29E 沿用 12/03 定稿原文，36 則新撰；不寫入題庫
import json
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
ANS={'A':22,'B':23,'C':26,'D':25,'E':27,'F':24,'G':28,'H':30,'I':21,'J':29}
tail=lambda L:f'（{L} 是第 {ANS[L]} 題的正解。）'
V='“the cathedral’s voice.”'
NEW=[
 # 第 26 題：a ___ part of life in Paris（正解 C familiar）
 (26,'A','語意不合',['part of life in Paris','“the cathedral’s voice.”'],
  'reference 是名詞「參考、提及」。名詞有時可以放在另一個名詞前面當修飾語（例如 a reference book 參考書），但 a reference part of life in Paris 說不出合理的意思。後面說這些鐘在巴黎被稱為「大教堂的聲音」（the cathedral’s voice），還用來報時、召喚人禱告、示警，可見鐘聲已經融入日常生活，是大家很「熟悉」的一部分，所以用 familiar。'),
 (26,'B','語意不合',['part of life in Paris','They have been used to mark the hours of the day'],
  'bearing 可以是 bear（帶有、承受）的現在分詞，也可以當名詞（軸承；舉止）。bear 作「帶有」解時需要受詞，a bearing part of life 沒有說帶有什麼；當名詞看，也說不出合理的意思。下一句說鐘聲被用來報時、召喚人禱告、示警（They have been used to mark the hours of the day …），這句是在說鐘聲成了巴黎生活中大家很「熟悉」的一部分，所以用 familiar。'),
 (26,'D','語意不合',['Over centuries','part of life in Paris','“the cathedral’s voice.”'],
  'retained 是 retain（保留）的過去分詞，可以放在名詞前面當形容詞，a retained part of life 文法上可以，意思是「被保留下來的一部分」。但這一段在說幾百年來（Over centuries）鐘聲在巴黎生活中扮演的角色：被稱為「大教堂的聲音」，用來報時、召喚人禱告、示警，重點是大家都很熟悉它，不是它被保留下來。「保留」是第 25 題講 Emmanuel 保住好音色的事。所以用 familiar（熟悉的）。'),
 (26,'G','語意不合',['part of life in Paris','“the cathedral’s voice.”'],
  'celebration 是名詞「慶祝」。名詞有時可以放在名詞前面當修飾語（例如 a celebration dinner 慶祝晚宴），但 a celebration part of life in Paris 說不出合理的意思；而且下一句列出的鐘聲用途有報時、禱告、示警，也有喪禮，不只是慶祝。這句在說鐘聲成為巴黎人生活中「熟悉的」一部分，被稱為「大教堂的聲音」，所以用 familiar。'),
 (26,'H','語意不合',['part of life in Paris','“the cathedral’s voice.”'],
  'restoration 是名詞「修復」。名詞有時可以放在名詞前面當修飾語（例如 restoration work 修復工程），但 a restoration part of life in Paris 說不出合理的意思；修復也是第 4 段大火之後的事。這一段說幾百年來鐘聲被稱為「大教堂的聲音」，用來報時、召喚人禱告、示警，是巴黎人生活中很「熟悉」的一部分，所以用 familiar。'),
 (26,'J','語意不合',['part of life in Paris','“the cathedral’s voice.”','They have been used to mark the hours of the day'],
  'silent 是形容詞「沉默的」，a silent part of life 文法上可以。但後面說這些鐘被稱為「大教堂的聲音」（the cathedral’s voice），還用來報時、召喚人禱告、示警，鐘聲一直在響，和「沉默」正好相反；鐘聲沉寂是第 4 段大火之後的事。這句說鐘聲成為巴黎生活中大家很「熟悉」的一部分，所以用 familiar。'),
 # 第 27 題：to call the ___ to prayer（正解 E faithful）
 (27,'A','語意不合',['to call the','to prayer'],
  'reference 是名詞「參考、提及」，放在 the 後面當 call 的受詞，文法位置上可以，但「召喚參考資料來禱告」說不通。call … to prayer 是「召喚……來禱告」，空格要填被召喚的人；「the + 形容詞」可以表示一群人，the faithful 就是「虔誠的信徒」，正是被鐘聲召喚去禱告的人，所以用 faithful。'),
 (27,'B','語意不合',['to call the','to prayer'],
  'bearing 當名詞是「舉止、方位」或「軸承」，放在 the 後面文法位置上可以，但 call the bearing to prayer（召喚舉止來禱告）說不通。call … to prayer 是「召喚……來禱告」，空格要填被召喚的人；「the + 形容詞」可以表示一群人，the faithful 就是「虔誠的信徒」，所以用 faithful。'),
 (27,'D','語意不合',['to call the','to prayer'],
  'retained 是 retain（保留）的過去分詞。「the + 形容詞或分詞」可以指一群人（例如 the injured 傷者），但 the retained 一般不這樣用；「召喚被保留的人來禱告」也說不通。call … to prayer 是「召喚……來禱告」，鐘聲召喚的是信徒，the faithful 就是「虔誠的信徒」，所以用 faithful。'),
 (27,'G','語意不合',['to call the','to prayer'],
  'celebration 是名詞「慶祝」，放在 the 後面文法位置上可以，但「召喚慶祝來禱告」說不通。call … to prayer 是「召喚……來禱告」，空格要填被召喚的人；「the + 形容詞」可以表示一群人，the faithful 就是「虔誠的信徒」，正是被鐘聲召喚去禱告的人，所以用 faithful。'),
 (27,'H','語意不合',['to call the','to prayer'],
  'restoration 是名詞「修復」，放在 the 後面文法位置上可以，但「召喚修復來禱告」說不通。call … to prayer 是「召喚……來禱告」，空格要填被召喚的人；「the + 形容詞」可以表示一群人，the faithful 就是「虔誠的信徒」，所以用 faithful。'),
 (27,'I','語意不合',['to call the','to prayer'],
  'noted 是形容詞「著名的」。「the + 形容詞」可以指一群人，但 the noted 一般不用來表示「名人」；而且鐘聲召喚人去禱告，對象是信徒，不是有名的人。call … to prayer 是「召喚……來禱告」，the faithful 就是「虔誠的信徒」，所以用 faithful。'),
 (27,'J','語意不合',['to call the','to prayer'],
  'silent 是形容詞「沉默的」。「the + 形容詞」可以指一群人，the silent 文法上可以理解為「沉默的人」，但鐘聲召喚去禱告的對象是信徒，不是沉默的人。call … to prayer 是「召喚……來禱告」，the faithful 就是「虔誠的信徒」，所以用 faithful。'),
 # 第 28 題：in times of ___ and of mourning（正解 G celebration）
 (28,'A','語意不合',['and of mourning','royal weddings and coronations of kings'],
  'reference 是名詞「參考、提及」，放在 of 後面文法位置上可以，但 in times of reference（在參考的時候）說不出合理的意思。空格和 of mourning（哀悼）並列；後面舉的例子，皇室婚禮和國王加冕（royal weddings and coronations of kings）是喜慶場合，元首喪禮則對應哀悼，所以空格要填和哀悼相對的「慶祝」，用 celebration。'),
 (28,'B','語意不合',['and of mourning','royal weddings and coronations of kings'],
  'bearing 當名詞是「舉止、方位」或「軸承」，放在 of 後面文法位置上可以，但 in times of bearing 說不出合理的意思。空格和 of mourning（哀悼）並列；後面舉的皇室婚禮和國王加冕（royal weddings and coronations of kings）是喜慶場合，所以要填和哀悼相對的「慶祝」，用 celebration。'),
 (28,'C','詞性不合',['in times of','and of mourning'],
  'familiar 是形容詞「熟悉的」。in times of ___ 中，介系詞 of 後面要接名詞，而且要和 of mourning（哀悼）並列，familiar 放進來文法不通。後面舉的皇室婚禮和國王加冕是喜慶場合，元首喪禮對應哀悼，所以用名詞 celebration（慶祝）。'),
 (28,'D','詞性不合',['in times of','and of mourning'],
  'retained 是 retain（保留）的過去式或過去分詞，不是名詞。介系詞 of 後面要接名詞，並且和 of mourning（哀悼）並列，in times of retained 文法不通。後面舉的皇室婚禮和國王加冕是喜慶場合，所以用名詞 celebration（慶祝）。'),
 (28,'E','詞性不合',['in times of','and of mourning'],
  'faithful 是形容詞「忠實的」；the faithful 雖然可以表示「信徒」，但要和 the 連用，而且「信徒的時候」也說不通。介系詞 of 後面要接名詞，和 of mourning（哀悼）並列；後面舉的皇室婚禮和國王加冕是喜慶場合，所以用 celebration（慶祝）。'),
 (28,'F','詞性不合',['in times of','and of mourning'],
  'survived 是 survive 的過去式或過去分詞，不是名詞。介系詞 of 後面要接名詞，in times of survived 文法不通（要表示「生存」，名詞是 survival）。空格和 of mourning（哀悼）並列，後面舉的皇室婚禮和國王加冕是喜慶場合，所以用 celebration（慶祝）。'),
 (28,'I','詞性不合',['in times of','and of mourning'],
  'noted 是形容詞「著名的」，也可以是 note 的過去式或過去分詞，但都不是名詞。介系詞 of 後面要接名詞，並且和 of mourning（哀悼）並列，in times of noted 文法不通。後面舉的皇室婚禮和國王加冕是喜慶場合，所以用 celebration（慶祝）。'),
 (28,'J','詞性不合',['in times of','and of mourning'],
  'silent 是形容詞「沉默的」。介系詞 of 後面要接名詞，in times of silent 文法不通（名詞是 silence）。而且這句說鐘在這些時候「響起」（They have also rung），空格和 of mourning（哀悼）並列，後面舉的皇室婚禮和國王加冕是喜慶場合，所以用 celebration（慶祝）。'),
 # 第 29 題：the bells fell ___（正解 J silent）
 (29,'A','詞性不合',['the bells fell','once again filled the air in Paris'],
  'reference 是名詞「參考、提及」。fall 作「變得」解時，後面接形容詞（例如 fall silent、fall asleep），the bells fell reference 文法不通。前面說 2019 年大火毀損了教堂，後面說鐘聲「再次」響徹巴黎（once again filled the air in Paris），可見中間有一段時間鐘聲停了，所以用 fell silent（沉寂下來）。'),
 (29,'B','文法不合',['the bells fell','once again filled the air in Paris'],
  'bearing 是 bear（帶有、承受）的現在分詞。fall 作「變得」解時，後面接形容詞，而且多半是固定搭配（例如 fall silent、fall asleep、fall ill）；fell bearing 不是這種用法，bear 作「帶有」解時也缺少受詞。後面說鐘聲「再次」響徹巴黎（once again filled the air in Paris），可見大火後鐘聲曾經停止，所以用 fell silent（沉寂下來）。'),
 (29,'D','搭配不當',['the bells fell','once again filled the air in Paris'],
  'retained 是 retain（保留）的過去分詞。fall 作「變得」解時，後面接形容詞，而且多半是固定搭配（例如 fall silent、fall asleep、fall ill），一般不說 fell retained；「大火後鐘變得被保留」意思也不通。後面說鐘聲「再次」響徹巴黎，可見中間有一段時間鐘聲停了，所以用 fell silent（沉寂下來）。'),
 (29,'F','搭配不當',['the bells fell','once again filled the air in Paris'],
  'survived 是 survive 的過去式或過去分詞。fall 作「變得」解時，後面接形容詞，多半是固定搭配（例如 fall silent、fall asleep、fall ill），fell survived 不是這種用法。文中確實說教堂受損，但這句講的不是鐘有沒有倖存，而是鐘聲停了；後面說鐘聲「再次」響徹巴黎（once again filled the air in Paris），所以用 fell silent（沉寂下來）。'),
 (29,'G','詞性不合',['the bells fell','once again filled the air in Paris'],
  'celebration 是名詞「慶祝」。fall 作「變得」解時，後面接形容詞（例如 fall silent、fall asleep），the bells fell celebration 文法不通；大火之後也不是慶祝的時候。後面說鐘聲「再次」響徹巴黎，可見中間有一段時間鐘聲停了，所以用 fell silent（沉寂下來）。'),
 (29,'H','詞性不合',['the bells fell','The building went through a complex and time-consuming process of'],
  'restoration 是名詞「修復」。fall 作「變得」解時，後面接形容詞（例如 fall silent、fall asleep），the bells fell restoration 文法不通。修復要等到下一句才出現（The building went through a complex and time-consuming process of …），這句說的是大火之後鐘聲停了，所以用 fell silent（沉寂下來）。'),
 (29,'I','搭配不當',['the bells fell','once again filled the air in Paris'],
  'noted 是形容詞「著名的」。fall 後面接形容詞表示「變得……」時，多半是固定搭配（例如 fall silent、fall asleep、fall ill），一般不說 fall noted；「大火之後鐘變得有名」意思也和上下文不合。後面說鐘聲「再次」響徹巴黎（once again filled the air in Paris），可見中間鐘聲曾經停止，所以用 fell silent（沉寂下來）。'),
 # 第 30 題：process of ___（正解 H restoration）
 (30,'A','語意不合',['a complex and time-consuming process of','was finally reopened'],
  'reference 是名詞「參考、提及」，放在 process of 後面文法位置上可以，但「經歷一段複雜又耗時的參考過程」說不出合理的意思。前面說 2019 年大火毀損了教堂，後面說它終於重新開放（was finally reopened），中間這段又複雜又耗時的過程，就是「修復」，所以用 restoration。'),
 (30,'B','語意不合',['a complex and time-consuming process of','was finally reopened'],
  'bearing 可以當名詞（舉止、方位、軸承），也可以是動名詞（帶有、承受），放在 process of 後面文法位置上可以；但當動名詞時 bear 缺少受詞，當名詞時「舉止的過程」也說不通。前面說大火毀損了教堂，後面說它終於重新開放（was finally reopened），中間是一段複雜又耗時的「修復」，所以用 restoration。'),
 (30,'C','詞性不合',['a complex and time-consuming process of','was finally reopened'],
  'familiar 是形容詞「熟悉的」。process of 的介系詞 of 後面要接名詞或動名詞，process of familiar 文法不通。前面說大火毀損了教堂，後面說它終於重新開放，中間是一段複雜又耗時的「修復」，所以用名詞 restoration。'),
 (30,'D','詞性不合',['a complex and time-consuming process of','was finally reopened'],
  'retained 是 retain（保留）的過去式或過去分詞。介系詞 of 後面要接名詞或動名詞（例如 retaining），process of retained 文法不通。前面說大火毀損了教堂，後面說它終於重新開放（was finally reopened），中間這段複雜又耗時的過程是「修復」，所以用 restoration。'),
 (30,'E','詞性不合',['a complex and time-consuming process of','was finally reopened'],
  'faithful 是形容詞「忠實的」。介系詞 of 後面要接名詞或動名詞，process of faithful 文法不通。前面說大火毀損了教堂，後面說它終於重新開放，中間這段又複雜又耗時的過程是「修復」，所以用名詞 restoration。'),
 (30,'F','詞性不合',['a complex and time-consuming process of','was finally reopened'],
  'survived 是 survive 的過去式或過去分詞。介系詞 of 後面要接名詞或動名詞，process of survived 文法不通。教堂在大火中受損後，經過一段複雜又耗時的過程才終於重新開放（was finally reopened），這段過程是「修復」，所以用 restoration。'),
 (30,'I','詞性不合',['a complex and time-consuming process of','was finally reopened'],
  'noted 是形容詞「著名的」，也可以是 note 的過去式或過去分詞，但都不是名詞或動名詞，process of noted 文法不通。前面說大火毀損了教堂，後面說它終於重新開放，中間這段複雜又耗時的過程是「修復」，所以用名詞 restoration。'),
 (30,'J','詞性不合',['a complex and time-consuming process of','was finally reopened'],
  'silent 是形容詞「沉默的」。介系詞 of 後面要接名詞或動名詞，process of silent 文法不通（名詞是 silence）。前面說大火毀損了教堂，後面說它終於重新開放（was finally reopened），中間這段複雜又耗時的過程是「修復」，所以用 restoration。'),
]
KEEP={(26,'F'):'12/13 未決問題對照 U-7：核對 surviving 作前置形容詞是常規用法，建議維持',
      (26,'I'):'12/13 未決問題對照 U-4：標「待確認」，建議維持，請老師確認；決定結果未找到',
      (27,'F'):'12/13 未決問題對照 U-7：核對 the survived 罕見，建議維持',
      (29,'E'):'12/13 未決問題對照 U-7：核對 fall + 形容詞只限少數形容詞，建議維持'}
X=json.load(open(W+'exam-en/explain/114.json',encoding='utf-8'))
entries=[]
for (n,L),doubt in KEEP.items():
    entries.append(dict(n=n,L=L,kind='（沿用定稿，無分類欄）',clues=[],say=X[str(n)]['opts'][L],doubt=doubt,
        status='12/03 定稿（12/13 學生頁逐字救回，第二批已恢復為資料）：保留原文作為核准來源'))
for n,L,kind,clues,say in NEW:
    entries.append(dict(n=n,L=L,kind=kind,clues=clues,say=say+tail(L),doubt='',status='新撰，待教師審查'))
entries.sort(key=lambda e:(e['n'],e['L']))
P=dict(notice='教師審查提案，尚未核准，禁止直接套用題庫',year='114',questions=list(range(26,31)),version='v1',
       status='v1 教師審查提案：4 則沿用 12/03 定稿原文、36 則新撰',approved=False,
       target_if_approved='exam-en/explain/114.json opts（Q26–30 新撰 36 則）；學生顯示依第五批另行開放，本批不改 app.js',
       bank=dict(zip('ABCDEFGHIJ',["reference","bearing","familiar","retained","faithful","survived","celebration","restoration","noted","silent"])),
       answers={'26':'C','27':'E','28':'G','29':'J','30':'H'},entries=entries)
json.dump(P,open('b114-3-proposal.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(entries))
