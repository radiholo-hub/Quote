# 114 年第 11–20 題綜合測驗錯選詳解提案 v1：5 則沿用 12/03 定稿原文，15 則新撰；不寫入題庫
import json, sys, subprocess
W = '/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
NEW = [
 (11,'C','時態不合',['None of them had any idea they were about to create a social innovation','rapidly around the world'],
  'had been spreading 是過去完成進行式，表示到過去某個時間點為止，某件事「已經持續進行了一段時間」。放進來會變成這項創新在 1995 年那時「早就一直在世界各地傳開」；但前面說他們當時 were about to create（即將創造）這項創新，它還沒有誕生，不可能已經在傳播。這裡是站在 1995 年看之後的事，說它「之後會」迅速傳遍世界，所以用 would spread。'),
 (12,'C','語意不合',['Unfortunately, it started pouring.','squeezed into the living room'],
  'disclosed 是 disclose（揭露、公開）的過去分詞。「with + 受詞 + 過去分詞」的結構沒有問題，但 disclose 的對象通常是祕密或資訊，例如 disclose the details；「計畫被雨公開」說不通。前一句說 Unfortunately, it started pouring（不巧下起大雨），後面大家只好擠進客廳（squeezed into the living room），可見原本在花園討論的計畫被雨「打亂」了，所以用 disrupted。'),
 (12,'D','與上下文相反',['The group was supposed to have a large-circle discussion in their beautiful garden.','Unfortunately, it started pouring.'],
  'fulfilled 是 fulfill（實現、完成）的過去分詞。fulfill a plan 是自然的搭配，with their plan fulfilled 文法上也可以，意思是「計畫實現了」。但原本的計畫是在花園裡圍成大圈討論（was supposed to have a large-circle discussion in their beautiful garden），前一句用 Unfortunately 說下起大雨，後面大家被迫擠進客廳，計畫顯然沒有實現，雨也不是幫他們完成計畫的原因。計畫是被雨「打亂」，所以用 disrupted。'),
 (13,'C','語意不合',['periodically stopped their conversations to switch tables','and deepen'],
  'recover 當不及物動詞是「恢復、復原」，例如病人康復，放進來文法上可以。但 recover 的前提是原本受損、失去或變差；文中的見解和想法並沒有先消失或受挫，換桌也不是為了讓它們復原。他們定時停下來換桌（periodically stopped their conversations to switch tables），是讓想法在各桌之間「流通」，再一起加深（and deepen），所以用 circulate。'),
 (14,'B','語意不合',['recording their insights on paper tablecloths','the innovative discussion process','a new form of collective effort'],
  'kept track of 是 keep track of（追蹤、記錄）的過去式，後面接受詞，文法上可以。文中提到大家把想法寫在紙桌布上（recording their insights on paper tablecloths），容易讓人聯想到「記錄」；但這一句的主詞是 the innovative discussion process（創新的討論過程），受詞是 a new form of collective effort（一種新的集體合作形式）。這種合作形式是在那個早上才出現的，討論過程不是在追蹤它，而是「帶出、產生」了它，所以用 gave rise to。'),
 (14,'D','語意不合',['the innovative discussion process','a new form of collective effort that transformed the depth, scope, and quality of their discussion'],
  'looked out for 是 look out for 的過去式，意思是「留意、提防」或「照顧（某人）」，主詞通常是人，例如 look out for each other。這裡的主詞是 the innovative discussion process（創新的討論過程），「討論過程留意（或照顧）了一種新的合作形式」說不通。這一句說的是那個早上的討論方式「產生了」新的集體合作形式，而且這種形式改變了討論的深度、廣度和品質，所以用 gave rise to。'),
 (15,'C','語意不合',['None of them had any idea they were about to create a social innovation','Since that rainy morning in Mill Valley'],
  'further 當副詞是「進一步地」，放在 was 和 created 之間，文法位置上可以，但 was further created 的意思是「被進一步地創造」，好像 World Café 原本已經存在，這時再往前發展。第 1 段說他們當時還不知道自己即將創造出這項創新；這一句說的是 World Café 就在那個早上「誕生」，下一句 Since that rainy morning in Mill Valley 也是從那天算起。這句在總結前面雨天討論的經過帶來的結果，所以用 thus（就這樣、因此）。'),
 (16,'A','搭配不當',['sick to your stomach on a rocking boat or a bumpy car ride','suddenly, progressing from a feeling of uneasiness to a cold sweat'],
  'crash 當不及物動詞是「撞毀、墜毀」，也可以指電腦當機、股市暴跌，通常用在車輛、機器或市場。主詞 It 指前一句的 motion sickness（暈動症），一般不說疾病或不適 crash；文中雖然提到搭車，但會「發作」的是暈動症，不是車子。空格後面說它突然出現，從不安一路變成冒冷汗，講的是症狀「突然發作」；strike 可以用來表示疾病、災難突然來襲，所以用 strike。'),
 (16,'B','搭配不當',['suddenly, progressing from a feeling of uneasiness to a cold sweat'],
  'flush 當不及物動詞是「（臉）發紅」或「（馬桶）沖水」，主詞通常是人或臉，例如 Her face flushed。這裡的主詞 It 是 motion sickness（暈動症），「暈動症突然發紅」說不通。空格後面描述的是不適突然出現並一路加重（progressing from a feeling of uneasiness to a cold sweat），這是在說症狀「突然發作」，所以用 strike。'),
 (17,'B','語意不合',['whether you are stationary or moving','when these parts send conflicting information'],
  'can hardly move 是「幾乎不能動」，接在主詞後面文法上可以。但主詞是 the signals your brain receives（大腦接收到的訊號），訊號不是會不會「動」的東西；文中談到「動」的是身體（whether you are stationary or moving）。下一句說這些部位傳來互相衝突的訊息（send conflicting information），可見暈動症是因為各部位的訊號「彼此對不上」，所以用 do not match。'),
 (17,'D','語意不合',['when these parts send conflicting information','Your brain doesn’t know whether you are stationary or moving'],
  'cue 當動詞是「給（某人）提示、暗示」，例如演員等待上場的提示；are rarely cued 是「很少被提示」。放進來文法上可以，但「訊號很少被提示」說不出合理的意思，文中也沒有談到訊號有沒有被提示。下一句的關鍵是 conflicting information（互相衝突的訊息）：眼睛、耳朵和身體傳來的訊號不一致，大腦才分不清你是靜止還是在動，所以用 do not match。'),
 (18,'D','時態不合',['One part of your balance-sensing system detects that your body is moving','send conflicting information'],
  'haven’t 是現在完成式的否定（have not + 過去分詞），放進來要讀成 the other parts haven’t (detected that …)，意思是「其他部位到目前為止還沒有偵測到」。這樣說強調的是「到現在完成了沒有」，好像其他部位等一下就會偵測到。但前半句用現在簡單式 detects，說的是暈動症發生時的一般情況：同一個時間，一個部位偵測到身體在動，其他部位卻沒有，訊號才會互相衝突。後半句要和前半句一樣用現在簡單式，省略的是一般動詞 detect，主詞 the other parts 是複數，所以用 don’t。'),
 (19,'A','語意不合',['to help avoid the discomfort','reserve seats where motion is felt the least','You can also take medicine before your ride'],
  'special opportunities 是「特別的機會」。take an opportunity（把握機會）是常見說法，所以 take some special opportunities 文法和搭配都說得通。但後面列出的是訂晃動最小的座位、看遠方、搭車前吃藥，這些都是為了避免不適而「採取的做法」，不是可以把握的機會；空格後面的 to help avoid the discomfort 也表示目的是預防。所以用 preventive measures（預防措施），take measures 是「採取措施」的常見搭配。'),
 (19,'D','搭配不當',['to help avoid the discomfort','reserve seats where motion is felt the least'],
  'significant advantages 是「顯著的優點、好處」。take advantage of（利用）是固定說法，advantage 不加 s，後面要接 of 和利用的對象；take some significant advantages 不符合這個用法，也說不出「採取優點」的意思。後面列出的是訂座位、看遠方、事先吃藥等具體做法，目的是避免不適（to help avoid the discomfort），所以用 preventive measures（預防措施）。'),
 (20,'D','語意不合',['reserve seats where motion is felt the least','You can also take medicine before your ride'],
  'after all 放句尾常表示「終究、到頭來（和原本預期的不同）」，例如 It didn’t rain after all；也可以表示「畢竟」，用來補充理由。放在這裡，can help after all 會變成「看遠方終究還是有幫助」，好像前面有人認為它沒用；但前文沒有這樣的預期，這句也不是在說明理由。前一句提出第一個方法（訂晃動最小的座位），這一句再補一個方法，下一句又用 also 補第三個，所以用 as well（也）。'),
]
KEEP = {(11,'D'):'U-7：12/13 建議維持；可選擇微調為「在這一句裡，would have + 過去分詞會被讀成『本來會……（但實際上沒有）』」，當時請老師決定，決定結果未找到',
        (13,'B'):'U-7：12/13 核對 emphasize 為及物動詞，建議維持',
        (15,'A'):'U-5：12/13 標「待教師確認」，建議維持，另附約 170 字精簡稿；老師決定結果未找到',
        (18,'B'):'U-6：12/13 標「請老師過目」，建議維持；老師決定結果未找到',
        (20,'B'):'U-7：12/13 核對 by far 用法，建議維持'}
ANS = {11:('B','would spread'),12:('B','disrupted'),13:('A','circulate'),14:('C','gave rise to'),15:('D','thus'),
       16:('D','strike'),17:('C','do not match'),18:('C','don’t'),19:('B','preventive measures'),20:('A','as well')}
X = json.load(open(W+'exam-en/explain/114.json', encoding='utf-8'))
D = json.load(open(W+'exam-en/detail/114.json', encoding='utf-8'))
entries = []
for (n, L), doubt in KEEP.items():
    entries.append(dict(n=n, L=L, kind='（沿用定稿，無分類欄）', clues=[], say=X[str(n)]['opts'][L], doubt=doubt,
                        status='12/03 定稿（12/13 學生頁逐字救回，第二批已恢復為資料）：保留原文作為核准來源'))
for n, L, kind, clues, say in NEW:
    entries.append(dict(n=n, L=L, kind=kind, clues=clues, say=say, doubt='', status='新撰，待教師審查'))
entries.sort(key=lambda e: (e['n'], e['L']))
P = dict(notice='教師審查提案，尚未核准，禁止直接套用題庫', year='114', questions=list(range(11, 21)), version='v1',
         status='v1 教師審查提案：5 則沿用 12/03 定稿原文、15 則新撰', approved=False,
         target_if_approved='exam-en/explain/114.json opts（Q11–20 新撰 15 則）；學生顯示依第五批另行開放，本批不改 app.js',
         answers={str(k): v[0] for k, v in ANS.items()}, entries=entries)
json.dump(P, open('b114-1-proposal.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(entries))
