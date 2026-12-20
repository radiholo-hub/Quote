# 第七批 B v1：114 年第 11–34 題既有易錯說明 24 則的教師審查提案（只讀題庫，產生提案 JSON）
# 用法：python3 draft.py <repo root>
import json,sys,subprocess,re
R=sys.argv[1]
DATA=json.loads(subprocess.run(['node','-e',"const vm=require('vm'),fs=require('fs');const c={window:{}};vm.createContext(c);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);process.stdout.write(JSON.stringify(c.window.DATA))",R+'/exam-en/data.js'],capture_output=True,text=True).stdout)
D=json.load(open(R+'/exam-en/detail/114.json',encoding='utf-8'))['q']
G={};Q={}
for e in DATA:
    if str(e['year'])!='114':continue
    for s in e['sections']:
        for g in s['groups']:
            for q in g['questions']:
                if 11<=q['n']<=34:Q[q['n']]=q;G[q['n']]=(s['type'],g)
K='核准保留';T='只改文字';C='只改分類';B='分類與文字皆改'
# 每則：(建議, 新分類或 None, 新說明或 None, 審查理由)
P={
11:(K,None,None,'had spread（過去完成式）表示事情發生在過去某時之前；但 P1 說他們 were about to create（即將創造）這個創新，當時還沒誕生。說明正確，分類「時態不合」恰當。'),
12:(K,None,None,'引用 Unfortunately 下大雨、被迫擠進客廳的上下文，說明計畫是被打亂而非被促成，正確具體。'),
13:(K,None,None,'換桌是為了讓想法在各桌之間交流，和「留在原處保存」相反，說明正確。'),
14:(K,None,None,'先承認「彌補被雨打亂的計畫」的聯想，再以受詞 a new form of collective effort 是新產生的東西排除，符合先承認誘因再排除的寫法。'),
15:(K,None,None,'also 需要前面有另一件同類的事；本句是在說前段經過帶出的結果（thus），說明正確。'),
16:(T,None,'burst 是「爆裂、突然爆發」，常見用法如 a pipe burst（水管爆裂）、burst into tears（突然大哭）。這裡的主詞 It 指 motion sickness（暈動症），要表達的是不適「突然來襲、發作」，英文常用 strike（疾病、災難突然來襲）；burst 沒有這種病症發作的常見用法。後面 progressing from a feeling of uneasiness to a cold sweat 描述的也是病症發作的過程，所以不能選 burst。',
  '原文「不用 burst 來表示疾病或不適突然發作」是缺乏依據的絕對說法。修訂為先說明 burst 的常見用法，再以主詞 It（motion sickness）與 strike 的用法排除；分類「搭配不當」不變。'),
17:(K,None,None,'以後一句 conflicting information 說明重點是訊號互相矛盾，不是不規律，正確。'),
18:(B,'語意不合','aren’t 是 be 動詞的否定。前面 that 子句裡有 is moving，所以 the other parts aren’t 在文法上可以解讀成「其他部位沒有在動」；但這句要對比的是各部位偵測到什麼：One part of your balance-sensing system detects that your body is moving, but the other parts ___，後面應該是「其他部位沒有偵測到」，也就是省略重複的 detect，用助動詞 don’t 代替。前一句也說這些部位 send conflicting information（傳來互相衝突的訊息），重點在偵測結果不一致，不是部位本身動不動，所以不能選 aren’t。',
  '原文說「不能用 be 動詞」並歸為「文法不合」，但 aren’t 可以承接 that 子句裡的 is moving，文法上成立，只是意思不合。依「文法成立但語意不合不可說成文法錯誤」的原則，分類改為「語意不合」，文字改為先承認文法可能、再以對比結構與 conflicting information 排除。'),
19:(T,None,'potential risks 是「潛在風險」。take risks 是常見說法，但意思是「冒險」，和這句的目的不合：You can take some ___ to help avoid the discomfort（採取一些＿＿來幫助避免不適）。後面列出的選晃動最小的座位、看遠方、事先吃藥，都是事先預防的做法，所以要選 preventive measures（預防措施），不能選 potential risks。',
  '原文「風險不是可以『採取』的東西」忽略了 take risks（冒險）是常見搭配。修訂為承認此搭配，再以 to help avoid the discomfort 與後文列舉的預防做法排除；分類「語意不合」不變。'),
20:(K,None,None,'說明 at least 是退一步說、本句是並列補充另一個方法，正確。'),
21:(K,None,None,'be familiar with / to 與 be noted for 的搭配對比清楚，分類「搭配不當」恰當。'),
22:(T,None,'bearing 當名詞時，常見的意思是「舉止、方位」，或用在 have a bearing on（和…有關）。documented ___ to the ringing of bells 要表達的是「文獻中有提到鐘聲」，也就是 reference to（提及…）；bearing 沒有「提及、記載」的意思，所以不能選。bearing 是第 23 題的答案（each bearing a name）。',
  '原文「不接 to」屬絕對說法，也沒有說明 bearing 的常見字義。修訂為說明字義與 have a bearing on，再以 reference to 的意思排除，並指出 bearing 是第 23 題的答案；分類「搭配不當」不變。'),
23:(T,None,'這句只是在介紹每口鐘各有一個名字（The 10 bells vary in size, each ___ a name），沒有「保留」的意思。從結構看，retained 若當過去式，each retained a name 會變成另一個完整的句子，只用逗號和前面的 The 10 bells vary in size 相接，缺少連接詞；若當過去分詞，each retained 表示「每一口被保留」，後面不能再接受詞 a name。所以不能選 retained；retained 是第 25 題的答案（which retained its renowned, excellent sound）。',
  '原文只以語意排除。修訂保留語意理由並放在最前面，再補上結構理由（逗號不能直接連接兩個完整句子；過去分詞表被動、不能再接受詞），不以時態不同作為理由。分類「語意不合」暫不變；若老師認為結構理由為主，可改為「文法不合」。'),
24:(K,None,None,'retain the French Revolution 說不通、熬過事件用 survive，正確。'),
25:(K,None,None,'先承認 survived 可以接受詞，再以 survived its sound 說不通排除，正確。'),
26:(K,None,None,'a faithful part of life 不自然，並指出 faithful 屬第 27 題，說明可接受。'),
27:(T,None,'the + 形容詞可以表示一類人（the poor、the faithful），但 the familiar 通常指「熟悉的事物」，不是一群人。鐘聲 call the ___ to prayer，被召喚去禱告的是信徒，所以要用 the faithful，不能選 familiar；familiar 是第 26 題的答案（a familiar part of life）。',
  '原文只說 the familiar 不是一群人，沒有說明 the + 形容詞的用法與 the familiar 的實際意思。修訂補上這兩點，並指出 familiar 屬第 26 題；分類「語意不合」不變。'),
28:(K,None,None,'空格與 mourning 對照、後文舉的是喜事，restoration 屬第 30 題，說明正確。'),
29:(K,None,None,'先說明 fall + 形容詞的常見搭配（fall silent、fall asleep），再以前文語意排除，用語有分寸。'),
30:(K,None,None,'「複雜又耗時的慶祝過程」說不通、和大火後的情況不合，正確。'),
31:(K,None,None,'先承認 A 也在講改變，再指出創新要到第三段才展開、第一段在介紹定義和起源，正確。'),
32:(K,None,None,'先承認前一句的 plastic 容易接 B 的 thin plastic walls，再以段落是中性描述、段末正面總結排除，正確。'),
33:(K,None,None,'以後一句 Instead of the traditional… 需要「改變、創新」的主題句排除 D，正確。'),
34:(K,None,None,'以第四段開頭 may not be suitable for everyone、後面列缺點排除中性的構造描述，正確。'),
}
def ctx(n):
    typ,g=G[n];tag=f'【{n}】'
    para=[i for i,p in enumerate(g['passage']) if tag in p][0]
    return para+1,g['passage'][para]
E=[]
for n in range(11,35):
    q=Q[n];typ,g=G[n];tr=D[str(n)]['traps'];assert len(tr)==1;t=tr[0]
    opts=g.get('bank') or q['opts'];L='ABCDEFGHIJ'
    rec,nk,ns,why=P[n];pn,pt=ctx(n)
    E.append(dict(key=f"{n}{t['opt']}",n=n,opt=t['opt'],section=typ,option_text=opts[L.index(t['opt'])],answer=q['ans'],answer_text=opts[L.index(q['ans'])],
        paragraph=pn,context=pt,target=f"detail/114.json q.{n}.traps[0]",current_kind=t['kind'],current_say=t['say'],
        recommendation=rec,proposed_kind=nk or t['kind'],proposed_say=ns or t['say'],reason=why,
        status='建議核准保留，待教師審查' if rec==K else '修訂提案，待教師審查'))
import collections
rc=collections.Counter(e['recommendation'] for e in E)
out=dict(notice='教師審查提案，尚未核准，禁止直接套用題庫',year=114,questions='11–34（每題一則既有易錯說明）',version='v1',approved=False,base_commit=sys.argv[2],
  status='第七批 B v1：24 則易錯說明逐則審查；'+'、'.join(f'{k} {rc[k]}' for k in (K,C,T,B)),
  display_note='這 24 則易錯說明目前都已在學生頁顯示：學生選了該選項時顯示在「你選擇」（只顯示說明、不顯示分類）；選其他選項或答對時，顯示在「易錯選項」清單（分類＋說明）。核准修改寫入後，學生頁會立即顯示新文字或新分類。',
  level_note='24 則目前均為 B 級；依方案甲，須待教師確認且題庫現值與核准版本逐字一致後才升 A，本提案不提前升級。',
  kind_note='易錯說明的分類會顯示在學生頁的易錯清單。Q31–34 的易錯分類「表面同主題但接不起來」也用於 111、112、113、115 年（共 12 則），與 114 年 Q31–34 錯選說明使用的「段落主題不合／銜接線索不足」不同；本提案建議維持，請老師確認。',
  entries=E)
json.dump(out,open('b114-7b-proposal.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print(len(E),out['status'])
