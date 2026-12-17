# 114 年第 35–46 題（閱讀測驗）品質盤點與修改提案 v1：C 級 21 則重寫提案；B 級 13 則審查意見；不寫入題庫
import json,csv
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
NEW=[
 (35,'D','範圍太大',['the railway movable-arm signal','A major breakthrough was the yellow light','traffic signals are no longer necessary'],
  'D 說的是「現代交通運輸的發展」，範圍比文章大。全文只談交通號誌：從 Knight 參考鐵路可動手臂設計的號誌、美國出現的各種版本和 Potts 的三色燈，一直到自駕車出現後號誌可能不再需要；文中沒有談汽車、鐵路等交通工具本身怎麼發展，自駕車也只是用來說明號誌未來可能消失。所以主旨是交通號誌系統的演變（A）。'),
 (36,'A','與原文不符',['based on the railway movable-arm signal','Arms extending horizontally commanded drivers to stop','Red and green gas lamps were added to the signal for use at night'],
  '圖 A 是頂端立著人像的燈箱，只有燈，看不到可以平舉或下垂的手臂。原文說 Knight 的號誌是依照鐵路的可動手臂設計的：手臂平舉表示停，下垂到 45 度表示可以走；紅綠瓦斯燈是另外加上去、晚上使用的。圖 A 少了最主要的手臂，不符合描述。四張圖中只有圖 C 同時有兩支手臂和燈。'),
 (36,'D','與原文不符',['Arms extending horizontally commanded drivers to stop','arms lowered to a 45-degree angle told drivers to move on','Red and green gas lamps were added to the signal for use at night'],
  '圖 D 是寫著 STOP 和 GO 字樣的方形箱子，靠文字告訴駕駛停或走，看不到可以平舉或下垂的手臂，也看不到燈。原文說 Knight 的號誌用手臂的角度指揮：手臂平舉表示停，下垂到 45 度表示可以走，晚上再加上紅綠瓦斯燈。圖 D 和這些描述都對不上。四張圖中只有圖 C 同時有兩支手臂和燈。'),
 (37,'B','與原文相反',['versions of the British traffic lights appeared in big cities in America','A major breakthrough was the yellow light','Installed in Detroit in 1920'],
  '第 3 段說，1900 年代初期，英國號誌的各種版本已經出現在美國大城市：芝加哥流行可動手臂式，舊金山採用紅綠燈。Potts 的三色燈到 1920 年才裝在底特律，是在這些號誌之後出現的「重大突破」（A major breakthrough），不是美國第一個紅綠燈。'),
 (37,'C','偷換概念',['based on the railway movable-arm signal','resembling a traffic director’s gestures'],
  '第 1 段說 Knight 的號誌是根據鐵路的可動手臂信號設計的（based on the railway movable-arm signal）。resembling a traffic director’s gestures 只是說手臂的動作看起來像交通指揮員的手勢，是外觀上的相似，不是構想的來源。所以第一個號誌源自鐵路信號，不是交通指揮員。'),
 (39,'B','偷換概念',['learning vicariously','release bottled-up emotions','People who are more sensitive to anxiety can panic'],
  '文中雖然提到觀眾會從劇情中「學到」應付威脅的方法（learning vicariously），但研究關心的是觀眾的恐懼、焦慮、情緒釋放、創傷和睡眠受影響，以及兒童成年後的焦慮，都是心理和情緒上的反應，不是教學或學校教育。所以最可能屬於心理學（A）。'),
 (39,'C','原文沒提',['People who are more sensitive to anxiety can panic','Children under 14 who watch horror movies have a greater chance of developing anxiety'],
  '文中的研究用觀眾的反應說明恐怖片的影響，例如容易焦慮的人看完可能恐慌、14 歲以下的兒童成年後較容易焦慮，談的是心理和情緒反應；文中沒有探討存在、道德或知識本質等哲學問題。所以最可能屬於心理學（A）。'),
 (40,'A','原文沒提',['take the perspective of the characters','rehearse the plot unconsciously','picking up tips on how to handle threats'],
  'A 是「毫無保留地發問」。原文說觀眾把自己代入角色（take the perspective of the characters）、不知不覺在心裡預演劇情，從中學到應付威脅的方法，完全沒有提到發問。learning vicariously 是透過觀察別人的經歷來學習，所以選 B。'),
 (40,'C','語意不合',['take the perspective of the characters','picking up tips on how to handle threats'],
  'C 是「透過面對面互動獲得見解」。但觀眾是在看電影時把自己代入角色、在心裡預演劇情，並沒有和任何人面對面互動。learning vicariously 是透過觀察劇中角色的經歷來學習，所以選 B。'),
 (41,'B','原文沒提',['One benefit of horror movies','However, researchers also find that horror movies can have negative effects'],
  '第 2 段列出恐怖片的好處，第 3 段用 However 列出壞處，兩邊都有說明，但作者沒有比較哪一邊比較多，更沒有說好處「遠多於」（far more）壞處。這個結論無法從文中推得。'),
 (41,'C','偷換概念',['during the COVID-19 pandemic, horror and pandemic thrillers were the most-watched movies'],
  '第 2 段說，COVID-19 疫情期間，恐怖片和疫情驚悚片是數位電影平台上觀看次數最多的電影，用來說明看恐怖片可以釋放情緒。這說的是疫情期間「看」恐怖片的人多，不是疫情成為拍攝恐怖片的靈感來源。'),
 (42,'A','範圍太小',['the concept of so-called “safe fear.”','However, researchers also find that horror movies can have negative effects'],
  '第 2 段雖然解釋了 safe fear 這個概念，但那只是恐怖片的好處之一。全文第 2 段講好處，第 3 段用 However 轉到壞處，是把一件事的正反兩面並列，不是以定義並舉例說明一個概念為主軸。所以選 B。'),
 (42,'D','原文沒提',['Given the variations in preferences','new studies have started to untangle the benefits and risks of horror movies'],
  '第 1 段雖然提到大家對恐怖片的喜好不同（variations in preferences），但這不是需要解決的爭議；作者也沒有提出任何解決分歧的步驟，只是分別說明恐怖片的好處和壞處。所以選 B。'),
 (43,'A','範圍太大',['The consumption of alcoholic beverages was unusual in ancient Russia','drinking is almost an inherent trait of the Russian people'],
  '第 2 段談的是古代「俄國」的飲酒情況：基督教傳入以前沒有葡萄園，人們只喝低酒精的飲料，伏特加也是從法國傳入的。段落中雖然提到酒精含量，但對象是俄國，不是古代歐洲；目的則是反駁第 1 段「俄國人天生愛喝酒」的說法。所以選 C。'),
 (43,'D','偷換概念',['Before the adoption of Christianity in Russia (10th century), there were no vineyards and therefore no wine','introduced from France in the late 14th century'],
  '第 2 段說，基督教傳入（10 世紀）以前，俄國沒有葡萄園，也就沒有葡萄酒；這裡說的是葡萄酒，不是伏特加，伏特加要到 14 世紀末才從法國傳入。提到基督教只是說明古代俄國很少喝酒的背景，不是要把伏特加的消費和基督教連結起來。整段的目的是反駁俄國人天生愛喝酒（C）。'),
 (44,'C','偷換概念',['The heaviest drinkers in medieval Europe were actually Germans'],
  '第 3 段說中世紀歐洲喝酒喝得最兇的其實是德國人（The heaviest drinkers in medieval Europe were actually Germans），講的是飲酒量，不是伏特加的生產；文中沒有提到德國生產伏特加。'),
 (44,'D','與原文相反',['only the government was permitted to produce the alcohol','it also encouraged vodka consumption'],
  '第 4 段說，19 世紀皇帝建立國家專賣，只准政府生產（only the government was permitted to produce the alcohol），原因之一正是非法製造的劣質伏特加增加。人民不但沒有被鼓勵自己釀酒，反而被禁止生產。文中說受到鼓勵的是伏特加的「消費」（encouraged vodka consumption），不是生產。'),
 (45,'A','指涉對不上',['establish a state monopoly','only the government was permitted to produce the alcohol','filled the state treasury with huge revenues'],
  'This 後面說它很快讓國庫有了大筆收入（filled the state treasury with huge revenues），也助長了伏特加的消費。前文能帶來這兩個結果的，是皇帝建立、只准政府生產的國家專賣制度；酒本身不會讓國庫充滿收入，要透過專賣才變成國家的收入。所以 This 指 the state monopoly（D）。'),
 (45,'B','指涉對不上',['only the government was permitted to produce the alcohol','filled the state treasury with huge revenues'],
  '前一句的主詞雖然是 the government（only the government was permitted to produce the alcohol），把 This 理解成政府，文法上可以；但「政府讓國庫有大筆收入、又鼓勵伏特加消費」說不通。帶來收入並助長消費的，是「只准政府生產」這項安排，也就是皇帝建立的國家專賣制度。所以 This 指 the state monopoly（D）。'),
 (46,'B','語意不合',['a powerful anti-alcohol movement started in the 19th century','the problem remains','it is still close to the top'],
  '最後一段說 19 世紀開始有強大的反酒運動，政府制定政策、成立組織，但問題仍在，俄國的人均飲酒量至今仍接近前段班。這些都是新的事實，沒有回頭整理前面各段的重點（古代很少喝酒、伏特加的來源、國家專賣的影響）。所以是提供更多事實（A）。'),
 (46,'C','語意不合',['the most alcohol-dependent country in the world','the problem remains'],
  '最後一段說的酗酒問題並不是新問題：第 1 段就說俄國被視為最依賴酒精的國家，第 4 段也講到伏特加消費增加。最後說 the problem remains，是指這個問題仍然存在，不是提出新的問題。作者是補充反酒運動和目前的飲酒量等事實，所以選 A。'),
]
REVIEW={
 '35B':('建議維持','分類「範圍太小」與說明一致。'),
 '35C':('建議維持，請老師確認','錯選說明（explain opts），文字比 11/15 草稿完整，但找不到核准紀錄。內容正確：承認文中有介紹號誌意思，排除理由是只屬細節。'),
 '36B':('文字建議維持；分類請老師確認','說明正確（圖 B 只有手臂、沒有燈）。分類「範圍太小」可理解為「只符合部分描述」，若老師認為「與原文不符」更貼切，可另行調整。'),
 '37A':('建議維持','引用 injuring the policeman operating it，正確。'),
 '38B':('建議維持','第 38 題審查時已決定不修改（2026-12-16）。列在這裡只為完整。'),
 '39D':('建議維持','「電影是傳播媒介」先承認誘因，再指出研究的是心理反應。'),
 '40D':('建議維持','引用 rather than under the threat of any real danger，正確。'),
 '41A':('建議維持','指出原文只說「兒童」，分類「範圍太大」一致。'),
 '42C':('建議維持','說明清楚。'),
 '43B':('建議維持','承認段中提到法國，排除理由是段落目的。'),
 '44B':('建議維持','引用 grape alcohol，正確。'),
 '45C':('建議維持','「非法製酒不會讓國庫有收入」屬合理推論；如老師希望只用原文，可改為「This 帶來國庫收入，前文能帶來收入的是專賣，不是非法製酒」。'),
 '46D':('建議維持','說明正確。'),
}
X=json.load(open(W+'exam-en/explain/114.json',encoding='utf-8'));D=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q']
CE=json.load(open('/tmp/claude-0/s/760847939579/scratchpad/rec/gap/ce/114.json',encoding='utf-8'))
G={x['key']:x for x in csv.DictReader(open('/tmp/claude-0/s/760847939579/scratchpad/rec/b5w/gap/out/gap-rows.csv',encoding='utf-8-sig')) if x['year']=='114'}
entries=[]
for n,L,kind,clues,say in NEW:
    k=f'114-{n}{L}';assert G[k]['evidence_level'][0]=='C' and X[str(n)]['opts'][L]==CE[str(n)]['opts'][L]
    entries.append(dict(n=n,L=L,level='C',kind=kind,clues=clues,current=X[str(n)]['opts'][L],say=say,target=f'explain/114.json /{n}/opts/{L}',status='新撰，待教師審查'))
review=[]
for k,(dec,note) in REVIEW.items():
    n,L=k[:2],k[2];tr=[t for t in D[n]['traps'] if t['opt']==L]
    cur=tr[0] if tr else dict(opt=L,kind='',say=X[n]['opts'][L])
    assert G['114-'+k]['evidence_level'][0]=='B'
    review.append(dict(key=k,level='B',type='易錯說明' if tr else '錯選說明（explain opts）',kind=cur['kind'],current=cur['say'],suggestion=dec,note=note))
P=dict(notice='教師審查提案，尚未核准，禁止直接套用題庫',year='114',questions=list(range(35,47)),version='v1',approved=False,
  status='第六批 v1：C 級 21 則重寫提案；B 級 13 則審查意見（不改寫）',
  display_note='114 年第 35–46 題在既有學生顯示範圍內；寫入後學生頁會立即顯示新文字。',
  kind_note='錯選說明寫入 explain opts，不儲存分類；提案中的分類只供審查參考。',
  answers={str(n):D[str(n)]['ans'] for n in range(35,47)},entries=entries,b_review=review,
  pending_b_other=dict(count=54,breakdown={'Q1–10 詞彙':30,'Q11–34 易錯':24},note='保留未決品質狀態，後續另行安排審查'))
json.dump(P,open('b114-6-proposal.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(entries),len(review))
