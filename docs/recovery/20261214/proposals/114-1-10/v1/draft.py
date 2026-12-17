# 第七批 A v1：114 年第 1–10 題（詞彙）30 則錯選說明的教師審查提案（只讀題庫，產生提案 JSON）
# 用法：python3 draft.py <repo root>
import json,sys,subprocess
R=sys.argv[1]
DATA=json.loads(subprocess.run(['node','-e',"const vm=require('vm'),fs=require('fs');const c={window:{}};vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);process.stdout.write(JSON.stringify(c.window.DATA))",R+'/exam-en/data.js'],capture_output=True,text=True).stdout)
X=json.load(open(R+'/exam-en/explain/114.json',encoding='utf-8'))
Q={q['n']:q for e in DATA if str(e['year'])=='114' for s in e['sections'] for g in s['groups'] for q in g['questions'] if q['n']<=10}
K='保留';V='修訂'
# 每則：(建議, 分類參考, 排除理由摘要, 修訂全文或 None)
P={
'1A':(V,'語意不合','空格要放能接住滴水的東西，對應 the amount of water collected；邊界不能盛水。補上詞性與上下文線索。',
 'border 是名詞「邊界、邊緣」，也可當動詞「與…接壤」。空格要放的是放在漏水的水龍頭下面、能把滴下來的水接住的東西，後面才會說到 the amount of water collected（收集到的水量）；邊界或邊緣不能盛水，所以不能選。'),
'1B':(K,'語意不合','先承認誘因（可以計算 24 小時），再指出不能收集水，已具體。',None),
'1D':(V,'語意不合','原文「和接水無關」過短；補上字義與 the amount of water collected 線索。',
 'marker 是「麥克筆、記號筆」，也可指「標記物」。把麥克筆或標記物放在漏水的水龍頭下面，接不住滴下來的水，也就談不上 24 小時後收集到多少水（the amount of water collected），所以不能選。'),
'2B':(V,'語意不合','原文「不會用 fresh 形容」屬絕對化說法；改以農夫市集與 fresh seasonal 的線索排除。',
 'fashion 是「時尚、流行款式」。題目的線索是 farmers’ market（農夫市集）和 fresh seasonal（新鮮、當季的）：農夫市集提供給社區居民的，是剛採收的當季蔬果，不是流行服飾或時尚潮流，所以不能選。'),
'2C':(V,'語意不合','原文只寫「語意不通」，未說明原因；補上品牌與新鮮、當季不合的理由。',
 'brand 是「品牌」，指商品的名稱或標誌。品牌不像蔬果有新鮮度，也不會隨季節採收；農夫市集提供給社區居民的是新鮮的當季農產品（fresh seasonal produce），不是各種品牌，所以不能選。'),
'2D':(V,'語意不合','原文「不能被新鮮、當季修飾」不正確：seasonal trends 是常見說法。改為承認此搭配存在，再以「市集提供的東西」排除。',
 'trend 是「趨勢、潮流」。seasonal trends（季節性的趨勢）這種說法本身存在，但句中說的是市集 offers a variety of fresh seasonal ___ to people in the community，也就是市集擺出來、提供給居民挑選的東西；趨勢不是可以在市集買到的商品，農夫市集提供的是剛採收的當季蔬果，所以不能選。'),
'3B':(V,'語意不合','補上 trim 的常見用法（修剪、削減，通常接受詞），並以分號後的線索排除。',
 'trim 是「修剪（頭髮、樹枝）」或「削減（預算、開支）」，通常要接受詞，指把多餘的部分修掉。分號後說 I can no longer recall clearly what happened back then（再也想不清楚當時的事），表示記憶本身變得不清楚，不是被修剪或削減，所以不能選。'),
'3C':(V,'語意不合','原文只談「排乾」；drain 也有不及物「流掉、逐漸消失（drain away）」的用法，需承認後再以 recall clearly 排除。',
 'drain 是「排乾、使流失、使筋疲力盡」，當不及物動詞時多指液體流掉，drain away 也可指逐漸消失。但分號後說的是 I can no longer recall clearly（想不清楚），重點在記憶變得「不清楚」，不是「流失、被耗盡」；能說明記憶變模糊、想不清楚的是 blurring，所以不能選 draining。'),
'3D':(V,'語意不合','原文只當形容詞；glaring 也是動詞 glare 的現在分詞，可與 are 構成進行式。兩種讀法都需排除。',
 'glare 是動詞「怒目而視；發出刺眼的強光」，glaring 也常當形容詞「刺眼的、明顯的」（a glaring mistake）。不論哪一種，都和分號後 I can no longer recall clearly 的「記不清楚」不合；記憶如果「很明顯」，反而是記得很清楚，意思剛好相反，所以不能選。'),
'4A':(V,'語意不合','補上 excessive 的用法，並以「本質上的性質」及與 hurtful 並列排除。',
 'excessive 是「過度的、過量的」，形容數量或程度超過合理範圍（excessive drinking）。空格和 hurtful（傷人的）用 and 並列，描述種族歧視言論 by nature（本質上）的性質；這種言論的問題不在說得太多，而在冒犯、傷害別人，所以不能選。'),
'4B':(V,'語意不合','原文「不說言論本身 furious」屬絕對化說法：furious 用於事物可指「猛烈的」。改為承認用法，再以本質性質排除。',
 'furious 是「狂怒的」，多半形容人的情緒（He was furious.），用在事物上則指「猛烈的」（a furious storm）。種族歧視言論會讓聽的人憤怒，但題目說的是言論 by nature（本質上）的性質，和 hurtful（傷人的）並列的應該是 offensive（冒犯人的），不是 furious，所以不能選。'),
'4D':(V,'語意不合','原文「不形容言論」過於絕對：stubborn 也可形容事物（a stubborn stain）。改為承認後以題意排除。',
 'stubborn 是「固執的、頑固的」，多形容人的個性，也可形容難以去除或解決的東西（a stubborn stain）。題目說種族歧視言論本質上傷人、在任何場合都應避免，重點是它會冒犯別人，不是固執或難以改變，所以不能選。'),
'5A':(K,'搭配不當','說明 text 沒有「某一版稿子」的意思，並指出 the first text of her essay 不自然，已具體。',None),
'5B':(V,'語意不合','原文「和作文無關」過短；補上詞性與 revised it several times 的線索。',
 'brush 是名詞「刷子、畫筆」，也可當動詞「刷、輕觸」。後半句說 Mary 在交給老師之前修改了好幾次（revised it several times），可見她不滿意的是作文最早寫好的那一版；刷子或畫筆不是文章的一個版本，the first brush of her essay 說不通，所以不能選。'),
'5D':(V,'語意不合','原文「作文沒有第一個情節」過於武斷（敘事作文可能有情節）；改以 revised it 的 it 指整篇作文的版本排除。',
 'plot 是「情節」，多用於小說、電影。就算作文有情節，情節也只是內容的一部分；後面 revised it several times before turning it in 的 it，指的是她要交給老師的整篇作文，所以 the first ___ of her essay 要說的是作文的「第一版」，也就是 first draft（初稿），不是情節，所以不能選。'),
'6A':(V,'語意不合','原文「語意不通」未說明原因；補上 casual 的常見用法與 deserted、灰塵、霉味的線索。',
 'casual 是「隨意的、非正式的」，形容態度或服裝（casual clothes）。Left ___ for years 要說的是房子多年來處於什麼狀態，而句中的 deserted（廢棄的）、a thick coating of dust（厚厚的灰塵）和潮濕舊木頭的味道，都表示房子多年沒人住；「隨意的」說明不了這些情況，所以不能選。'),
'6B':(V,'語意不合','原文只說「不能說明灰塵」；補上 Left ___ for years 表示狀態與結果的關係。',
 'fragile 是「易碎的、脆弱的」。舊房子也許會變得脆弱，但 Left ___ for years 要說的是房子多年來被放在什麼狀態，才會積滿厚厚的灰塵、散發潮濕舊木頭的味道；造成這些結果的是長年沒人住（vacant），不是易碎，所以不能選。'),
'6C':(K,'語意不合','承認 left + 形容詞的結構成立，再以語意排除，符合「文法成立但語意不合」的寫法。',None),
'7A':(K,'搭配不當','說明 gigantic 多形容實體體積、很少形容勇氣，用語有分寸（多半、很少）。',None),
'7B':(V,'語意不合','原文「和勇氣的程度無關」較籠統；補上 exclusive 的常見用法與題目要表達的程度。',
 'exclusive 是「獨家的、專屬的、排外的」（an exclusive interview、an exclusive club）。她幫老先生逃離火場，句子要說的是她展現的勇氣「有多大」；exclusive 不表示程度，exclusive courage 說不通，所以不能選。'),
'7C':(K,'文法不合','以 courage 不可數、multiple 接複數可數名詞排除，屬正確的文法理由。',None),
'8B':(V,'語意不合','補上 hatch 的「策劃」義（看似和工程有關），再以 or delayed 與 a lack of resources 排除。',
 'hatch 是「孵化」，也可指「策劃」（hatch a plan）。但空格和 delayed（被延後）用 or 並列，原因是 a lack of resources（缺乏資源）；缺錢時工程會被延後或中止，而不是被策劃出來，所以不能選。'),
'8C':(V,'語意不合','補上 possess 的被動常見義，並以與 delayed 並列及缺乏資源的因果排除。',
 'possess 是「擁有」，被動的 be possessed 還常指「被（鬼怪）附身」。空格和 delayed（被延後）用 or 並列，說的是工程因為 a lack of resources（缺乏資源）而遇到的結果；「被擁有」不是缺錢造成的結果，和 delayed 並列也說不通，所以不能選。'),
'8D':(K,'語意不合','指出「被加強」和資源不足的情況相反，理由明確。',None),
'9A':(K,'搭配不當','指出 praise sth with one’s presence 不是英文說法，已點出 with 的搭配問題。',None),
'9C':(K,'搭配不當','承認 address the ceremony 可以，再指出不接 with his presence，已具體。',None),
'9D':(V,'語意不合','原文「和出席典禮無關」忽略了 credit A with B 也能接 with 的誘因；補上後以語意排除。',
 'credit 常用 credit A with B（認為 B 是 A 的功勞、把 B 歸於 A），看起來也能接後面的 with。但這樣句子會變成「把他的出席和溫馨的演說歸功於畢業典禮」，意思說不通；題目要說的是總統儘管行程忙碌仍親自蒞臨、為典禮增光，這要用 grace…with one’s presence，所以不能選。'),
'10B':(V,'語意不合','補上 calling them “hopeless losers” 的線索，說明空格要表示辱罵的方式。',
 'dominantly 是「佔優勢地、主要地」。後面 calling them “hopeless losers”（罵他們是「無可救藥的魯蛇」）說明經理是用言語辱罵同事，空格要說明 abusing 的方式；dominantly 不表示用什麼方式辱罵，所以不能選。'),
'10C':(K,'語意不合','指出「合法地」辱罵和被告的情況矛盾，理由明確。',None),
'10D':(V,'語意不合','原文只寫「語意不通」；補上 relevantly 的字義與 hopeless losers 的線索。',
 'relevantly 是「相關地、切題地」，不能說明經理用什麼方式辱罵同事。後面罵人的話 calling them “hopeless losers” 顯示這是言語上的辱罵，所以要選 verbally（用言語地），不能選 relevantly。'),
}
CE=json.load(open('/tmp/claude-0/s/760847939579/scratchpad/rec/gap/ce/114.json',encoding='utf-8'))
E=[]
for n in range(1,11):
    q=Q[n]
    for i,L in enumerate('ABCD'):
        if L==q['ans']:continue
        k=f'{n}{L}';d,kind,why,new=P[k]
        E.append(dict(key=k,n=n,L=L,option=q['opts'][i],answer=q['ans'],answer_word=q['opts']['ABCD'.index(q['ans'])],stem=q['stem'],options=q['opts'],
            target=f'explain/114.json /{n}/opts/{L}',current=X[str(n)]['opts'][L],draft_1115=CE[str(n)]['opts'][L],current_kind='',
            recommendation=d,kind=kind,reason=why,proposed=new if new else X[str(n)]['opts'][L],status='建議保留原文，待教師審查' if d==K else '新撰修訂，待教師審查'))
out=dict(notice='教師審查提案，尚未核准，禁止直接套用題庫',year=114,questions='1–10（詞彙）',version='v1',approved=False,base_commit='7ecfdf3f541ee4614dd41c758da94ed5c1562349',
  status='第七批 A v1：30 則錯選說明逐則審查；建議保留 %d、建議修訂 %d'%(sum(e['recommendation']==K for e in E),sum(e['recommendation']==V for e in E)),
  display_note='114 年第 1–10 題的錯選說明已在學生頁的詳解中顯示（列出全部選項說明，學生選錯時另以「你選擇」標示）；核准寫入後學生頁會立即顯示新文字。',
  kind_note='錯選說明寫入 explain opts，不儲存分類；本提案的分類只供審查與統計參考，現行題庫沒有分類。',
  level_note='30 則目前均為 B 級；依方案甲，須待教師確認且題庫現值與核准文字逐字一致後才升 A，本提案不提前升級。',entries=E)
json.dump(out,open('b114-7a-proposal.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(E),out['status'])
