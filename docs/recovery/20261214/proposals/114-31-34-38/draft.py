# 114 年第 31–34 題（篇章結構）＋第 38 題 錯選詳解提案 v1：不寫入題庫
import json
W='/tmp/claude-0/s/760847939579/scratchpad/wt-recovery/'
BANK={'A':'In response to rising demands, these hotels are embracing a wave of innovation.',
 'B':'The room’s thin plastic walls easily transmit the sound of snoring made by neighboring guests.',
 'C':'The chambers are stacked side-by-side, two units high, with the upper rooms reached by a ladder.',
 'D':'Today, they provide low-budget, overnight lodging in commerce centers in large cities worldwide.'}
OWN={'A':33,'B':34,'C':32,'D':31}
tail=lambda L:f'（{L} 是第 {OWN[L]} 題的正解。）'
NEW=[
 (31,'B','段落主題不合',['initially meant for business professionals','A typical room of a capsule hotel','may not be suitable for everyone'],
  'B 說房間的薄塑膠牆會傳來隔壁房客的打鼾聲，講的是住膠囊旅館的缺點。但第 1 段還在介紹膠囊旅館是什麼、最初為誰設計（initially meant for business professionals），還沒開始談房間的構造，The room’s 也還沒有房間可以指；缺點要到第 4 段 may not be suitable for everyone 之後才列出。這裡用 D 的 Today 接前一句的 initially，說明膠囊旅館從「最初」給日本商務人士住，到「現在」遍及全球大城市的商業中心，最能收束第 1 段。'),
 (31,'C','段落主題不合',['initially meant for business professionals','A typical room of a capsule hotel'],
  'C 說膠囊房並排、上下兩層、上層要爬梯子，描述的是房間怎麼排列。但第 1 段在介紹膠囊旅館的定義和起源，還沒談到房間構造；第 2 段才用 A typical room of a capsule hotel 開始描述房間，C 放在第 1 段結尾，等於在介紹房間之前就先講房間怎麼堆疊。這裡用 D 的 Today 接前一句的 initially，從「最初」的用途接到「現在」遍及全球大城市，最能收束第 1 段。'),
 (32,'A','段落主題不合',['often fiberglass or plastic','Each capsule is equipped with','Such minimalist design'],
  'A 說為了回應增加的需求，這些旅館正掀起一波創新。但第 2 段在描述單間膠囊的構造：大小、牆的材質、床墊和燈，段末還用 Such minimalist design（這種極簡設計）總結；這裡插入「創新」，和「極簡、只提供必要設施」的描述不一致，前文也還沒提到需求增加。創新要到第 3 段講膠囊旅館擴散到世界各地之後才接得上。（A 是第 33 題的正解。）'),
 (32,'D','段落主題不合',['often fiberglass or plastic','Each capsule is equipped with'],
  'D 用 Today 說膠囊旅館現在遍及全球大城市的商業中心，談的是分布和用途。但第 32 題前一句講膠囊的牆用什麼材料，後一句講每個膠囊配有床墊和燈，前後都在描述房間構造；中間插入「現在開在哪裡」，會打斷描述。D 的 Today 也是要和第 1 段的 initially 對照，所以放在第 1 段結尾。（D 是第 31 題的正解。）'),
 (33,'B','段落主題不合',['New York, London, and Paris','Instead of the traditional bare pod-sized style, new chains now feature','may not be suitable for everyone'],
  'B 說薄塑膠牆會傳來鄰居的打鼾聲，是膠囊旅館的缺點。但第 3 段前面在講膠囊旅館擴散到世界各地的大城市，後一句 Instead of the traditional bare pod-sized style, new chains now feature … 說新的連鎖店改用新設計；中間需要一句帶出「改變、創新」，B 只講缺點，接不上後一句。缺點要到第 4 段 may not be suitable for everyone 之後才列出。（B 是第 34 題的正解。）'),
 (33,'C','銜接線索不足',['New York, London, and Paris','Instead of the traditional bare pod-sized style, new chains now feature','A typical room of a capsule hotel'],
  'C 說膠囊房並排、上下兩層、上層要爬梯子，描述的是傳統膠囊的排列方式，看起來好像可以接後一句的 Instead of the traditional bare pod-sized style。但前一句還在講膠囊旅館出現在紐約、倫敦、巴黎等大城市，C 突然回到房間構造，前後接不上；後一句說 new chains now feature（新的連鎖店現在主打）新設計，需要先有一句說明旅館正在改變、創新。A 的 embracing a wave of innovation 正好帶出這個轉變。房間構造屬於第 2 段的描述。（C 是第 32 題的正解。）'),
 (34,'A','與上下文相反',['may not be suitable for everyone','leading to poor air flow','Also, you may have to share common facilities'],
  'A 說這些旅館為了回應需求掀起一波創新，是正面的發展。但第 4 段開頭說膠囊旅館 may not be suitable for everyone（不一定適合每個人），接著逐項列出缺點：通風差（leading to poor air flow）、Also 要和別人共用浴室、怕幽閉空間的人要三思；在缺點中間插入「創新」，和段落語氣相反，後面的 Also 也接不上。（A 是第 33 題的正解。）'),
 (34,'D','段落主題不合',['may not be suitable for everyone','leading to poor air flow','Also, you may have to share common facilities'],
  'D 說膠囊旅館現在遍及全球大城市的商業中心，是中性的現況介紹，不是缺點。第 4 段在列舉膠囊旅館不適合某些人的原因：前一句講通風差，後一句用 Also 再補充要共用浴室，中間需要另一項缺點；D 放進來，Also 前面就不是缺點了。D 的 Today 是要和第 1 段的 initially 對照。（D 是第 31 題的正解。）'),
]
R={i['id']:i for i in json.load(open(W+'docs/recovery/20261214/recovered/114-12題-1213學生頁逐字-recovered.json',encoding='utf-8'))['items']}
D=json.load(open(W+'exam-en/detail/114.json',encoding='utf-8'))['q']; X=json.load(open(W+'exam-en/explain/114.json',encoding='utf-8'))
entries=[]
for n,L,kind,clues,say in NEW:
    e=dict(n=n,L=L,kind=kind,clues=clues,say=say if say.endswith('正解。）') else say+tail(L),target=f'explain/114.json /{n}/opts/{L}',
           current=X[str(n)]['opts'].get(L,''),status='新撰，待教師審查')
    e['current_note']='舊簡解（與 11/15 草稿相同，學生頁目前看不到），將被取代' if e['current'] else '目前無文字'
    entries.append(e)
# 第 38 題
r=R['114-38A']
entries.append(dict(n=38,L='A',kind=r['kind1213'],clues=['A police officer was stationed by the side to operate the system.','the project was immediately dropped','A major breakthrough was the yellow light'],
  say=r['text1213'],target='detail/114.json q.38.traps 新增 opt A',current='',status='12/13 學生頁逐字救回（12/03 寫入後的學生可見文字）：保留原文，請老師確認寫入',
  current_note='目前無；U-8 建議維持，教師決定紀錄未找到'))
entries.append(dict(n=38,L='D',kind='語意不合',clues=['self-driving cars','traffic signals are no longer necessary','In the near future, we may experience a brand new form of traffic management!'],
  say='第 4 段談的是未來：自駕車出現後，研究人員認為紅綠燈可能不再需要（traffic signals are no longer necessary），最後一句說我們不久後可能會體驗全新的交通管理方式。This design was adopted in later traffic light designs 是用過去式說某個設計「已經」被後來的紅綠燈設計採用；放在第 4 段最後，This design 只能指還沒出現、甚至不再需要紅綠燈的新方式，時間和內容都對不上。第 3 段最後一句介紹 Potts 的三色系統，前一句還稱黃燈是「重大突破」，接這一句最直接。',
  target='explain/114.json /38/opts/D',current=X['38']['opts'].get('D',''),status='新撰，待教師審查',current_note='目前無文字'))
P=dict(notice='教師審查提案，尚未核准，禁止直接套用題庫',year='114',questions=[31,32,33,34,38],version='v1',approved=False,
  status='v1 教師審查提案：第 31–34 題 8 則新撰（其中 33C、34D 取代舊簡解）；第 38 題 38A 易錯沿用 12/13 逐字、38D 新撰；Q38 正解理由與易錯 B 另列教師決定',
  bank=BANK,answers={'31':'D','32':'C','33':'A','34':'B','38':'C'},
  existing_traps={n:D[n]['traps'] for n in ['31','32','33','34','38']},
  q38_decisions=dict(
    why_current=D['38']['why'],
    why_proposed='This design 要回指一個具體、後來被世界各地沿用的設計。第 3 段最後一句介紹 Potts 的三色號誌系統，前一句還稱他發明的黃燈是「重大突破」（A major breakthrough）；把這句放在第 3 段最後，This design 就是 Potts 的三色系統，「後來被各地的紅綠燈設計採用」也和「重大突破」相呼應。',
    why_reason='現行文字是 11/30 版本（12/03 v2 遺失）；末句「紅黃綠三色燈至今各地都在用」屬文章以外的常識，改以原文線索支持。請老師選擇維持或改用提案。',
    trapB_current=D['38']['traps'][0]['say'],trapB_proposal='維持現行文字，不修改（請老師確認）'),
  display_note='114 年第 31–34 題不在學生顯示規則內，寫入後要到第五批才顯示；第 38 題在 111–115 年閱讀第 35–46 題的既有顯示範圍內，38A 易錯與 38D 寫入後學生頁會立即顯示。',
  entries=entries)
json.dump(P,open('b114-4-proposal.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(entries))
