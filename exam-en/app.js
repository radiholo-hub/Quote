(function(){
"use strict";
var DATA=window.DATA||[],app=document.getElementById("app");
var LS="gsatEn.",L="ABCDEFGHIJ",LIMIT=100*60;
/* 支持網站維護(隨喜贊助):填入綠界「實況主收款」的專屬網址(必須是 https://)。留空時公開版不顯示卡片,只有本機預覽(localhost)顯示提示 */
var DONATE_URL="";
function load(k,d){try{var v=localStorage.getItem(LS+k);return v?JSON.parse(v):d}catch(e){return d}}
function save(k,v){try{localStorage.setItem(LS+k,JSON.stringify(v));return true}catch(e){return false}}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function img(p){return "img/"+p.split("/").pop()}
function fmt(s){s=Math.max(0,s);return Math.floor(s/60)+":"+("0"+Math.floor(s%60)).slice(-2)}

/* ---------- 題庫 ---------- */
function paper(year){return DATA.filter(function(e){return e.year===year})[0]}
function groupsOf(year){
  var out=[],e=paper(year);if(!e)return out;
  e.sections.forEach(function(s){s.groups.forEach(function(g){out.push({year:year,type:s.type,name:s.name,passage:g.passage,bank:g.bank,qs:g.questions})})});
  return out;
}
function allQs(groups){var a=[];groups.forEach(function(g){g.qs.forEach(function(q){a.push({g:g,q:q,id:g.year+"-"+q.n})})});return a}
/* 官方配分:106–110 第 1–40 題各 1 分、第 41–56 題各 2 分(72 分);111–115 第 1–30 題各 1 分、第 31–46 題各 2 分(62 分) */
function weight(year,n){return +year<=110?(n<=40?1:2):(n<=30?1:2)}
function scoreInfo(year){return +year<=110?{max:72,txt:"第 1–40 題各 1 分、第 41–56 題各 2 分"}:{max:62,txt:"第 1–30 題各 1 分、第 31–46 題各 2 分"}}

/* ---------- 狀態 ---------- */
var S=null;      // 作答中 {year,ans,t0,limit,locked}
var V=null;      // 目前畫面 {groups,review,qs}
var timer=null,modalEl=null;
function validSession(s){return !!(s&&typeof s==="object"&&paper(s.year)&&typeof s.t0==="number"&&isFinite(s.t0)&&s.t0>0&&s.ans&&typeof s.ans==="object")}
function loadSession(){var s=load("session",null);if(!s)return null;
  if(s.opts&&!s.year)s={year:s.opts.year,ans:s.ans||{},t0:s.t0,limit:LIMIT,locked:!!s.locked};
  return validSession(s)?s:null}
/* 瀏覽器儲存狀態:"blocked"=不能讀寫;"corrupt"=有一筆未完成作答但內容讀不出來;""=正常。讀不出來時不重建考試時間,只提示 */
function storeIssue(){
  try{var k=LS+"__probe";localStorage.setItem(k,"1");if(localStorage.getItem(k)!=="1")return "blocked";localStorage.removeItem(k);
    var v=localStorage.getItem(LS+"session");if(!v||v==="null")return "";
    var o;try{o=JSON.parse(v)}catch(e){return "corrupt"}
    if(o&&o.opts&&!o.year)o={year:o.opts.year,ans:o.ans||{},t0:o.t0};
    return validSession(o)?"":"corrupt";
  }catch(e){return "blocked"}
}
function storeNote(){var i=storeIssue();
  return i==="blocked"?'<div class="card stwarn"><b>這個瀏覽器目前無法儲存資料</b><p>可能是無痕模式、儲存空間已滿,或已停用網站資料。作答的時間與答案無法保留,重新整理或關閉頁面後會消失。</p></div>'
    :i==="corrupt"?'<div class="card stwarn"><b>有一份未完成的作答紀錄讀不出來</b><p>網站不會自動幫它重新計時。如果要作答,請重新開始一份新的試卷;開始時會再問你一次是否覆蓋這份紀錄。</p></div>':''}
/* 作答紀錄每次變動都立刻存檔(整筆不到 1 KB);存不進去時提醒學生,8 秒內不重複提醒 */
var saveWarnAt=0;
function persist(){
  if(save("session",S))return true;
  var n=Date.now();if(n-saveWarnAt>8000){saveWarnAt=n;notify("無法儲存作答:這個瀏覽器目前不能保存資料(可能是無痕模式或儲存空間已滿)。重新整理或關閉頁面後,剛才的作答會消失。")}
  return false;
}
function expired(){return !!(S&&S.limit&&Date.now()>=S.t0+S.limit*1000)}

/* ---------- 對話框與提示(Artifact 內不能用 confirm/alert) ---------- */
function closeModal(){if(modalEl){modalEl.remove();modalEl=null;document.removeEventListener("keydown",onKey)}}
function onKey(e){if(e.key==="Escape")closeModal()}
function ask(msg,okText,onOk){
  closeModal();
  modalEl=document.createElement("div");modalEl.className="modal";modalEl.setAttribute("role","dialog");modalEl.setAttribute("aria-modal","true");
  modalEl.innerHTML='<div class="box"><p>'+esc(msg)+'</p><div class="row"><button class="btn" data-m="no">取消</button><button class="btn primary" data-m="ok">'+esc(okText||"確認")+'</button></div></div>';
  modalEl.onclick=function(ev){var b=ev.target.closest("[data-m]");if(b){var ok=b.dataset.m==="ok";closeModal();if(ok)onOk()}else if(ev.target===modalEl)closeModal()};
  document.body.appendChild(modalEl);document.addEventListener("keydown",onKey);
  modalEl.querySelector('[data-m="no"]').focus();
}
function notify(msg){
  var b=document.getElementById("toast");if(!b){b=document.createElement("div");b.id="toast";b.setAttribute("role","status");document.body.appendChild(b)}
  b.textContent=msg;clearTimeout(b.t);b.t=setTimeout(function(){b.remove()},6000);
}

/* ---------- 隨喜贊助卡片(只放首頁底部與成績頁底部,作答與計時畫面不顯示) ---------- */
function donateHtml(){
  if(/^https:\/\//.test(DONATE_URL))
    return '<div class="card donate"><b>支持網站維護</b><p>歷屆試題與檢討都可以免費使用。如果這個網站對你有幫助,歡迎隨喜支持後續維護與更新。</p><a class="btn" href="'+esc(DONATE_URL)+'" target="_blank" rel="noopener noreferrer">隨喜支持</a><small class="mute donate-via">透過綠界付款,可選 ATM 轉帳或超商代碼。</small></div>';
  /* 沒填網址:公開版整張隱藏;只有本機預覽(localhost)顯示提示 */
  if(!/^(localhost|127\.0\.0\.1)$/.test(location.hostname))return '';
  return '<div class="card donate"><b>支持網站維護</b><p>歷屆試題與檢討都可以免費使用。如果這個網站對你有幫助,歡迎隨喜支持後續維護與更新。</p><span class="btn disabled" aria-disabled="true">贊助連結尚未設定(僅本機預覽顯示)</span></div>';
}
/* ---------- 首頁(2026-11 改版):先選年度,再選練習方式;說明、最近成績、關於本站收合 ---------- */
var homeHelp=false;
function homeYear(last){var ys=DATA.map(function(e){return e.year}),y=load("homeYear","");
  if(ys.indexOf(y)<0)y=(S&&S.year)||(last&&last.year)||"";
  return ys.indexOf(y)<0?ys[ys.length-1]:y}
function home(){
  var h=load("history",[]),best={},last=lastRec(),y=homeYear(last),hasFull=!!(FP[y]&&FP[y].verified),hasW=!!(window.WRITING||{})[y],n=allQs(groupsOf(y)).length;
  h.forEach(function(r){if(r.year&&r.raw!=null&&(!best[r.year]||r.raw>best[r.year]))best[r.year]=r.raw});
  var lg=last?grade(last):null;
  app.innerHTML='<div class="hmtop"><h1>學測英文考古題</h1><button class="btn hmhelpbtn" id="hmhelp" aria-expanded="'+homeHelp+'">說明</button></div>'+
  (homeHelp?'<div class="card hmhelp"><b>本站操作說明</b><ul>'+
    '<li><b>單選題練習</b>:第壹部分單選題,計時 100 分鐘;時間到會鎖住作答、只能交卷。交卷後才顯示答案與詳解。111 學年度起,這個模式不含第貳部分混合題。</li>'+
    '<li><b>完整原卷</b>(111–115 學年度):另含第貳部分混合題(可複選的第 49 題、填充與簡答),全卷共用 100 分鐘。</li>'+
    '<li><b>中譯英、英文作文</b>:紙筆作答,網站不計分。中譯英交卷後可看本站參考譯文;作文僅提供原題。也可以從「專項練習」單獨計時練習。</li>'+
    '<li>成績與作答只存在這個瀏覽器,換裝置或清除網站資料後不會保留。</li></ul></div>':'')+
  storeNote()+(S?'<div class="card hmrow"><div><b>未完成:'+S.year+' 學年度'+(isFull(S)?'(完整原卷)':'')+'</b><p class="mute">已答 '+Object.keys(S.ans).length+' 題'+(S.locked||expired()?'(時間已到,請交卷)':'')+'</p></div><button class="btn primary" id="resume">繼續作答</button></div>':'')+
  (last?'<div class="card hmrow hmlast"><div><b>上次交卷:'+last.year+' 學年度'+(isFull(last)?' 完整原卷':' 單選題練習')+'</b><p class="mute">單選原始分數 '+lg.raw+' / '+lg.max+(lg.wrong?'・答錯 '+lg.wrong+' 題':'')+(last.date?'・'+esc(last.date.slice(0,10)):'')+'</p></div><a class="btn" href="#result">'+(lg.wrong?'繼續檢討':'看成績')+'</a></div>':'')+
  '<h2 class="hmstep"><span>1</span>選年度</h2><div class="hmyears" role="group" aria-label="選擇學年度">'+
    DATA.slice().reverse().map(function(e){return '<button class="hmyr'+(e.year===y?' on':'')+'" data-year="'+e.year+'" aria-pressed="'+(e.year===y)+'">'+e.year+'</button>'}).join('')+'</div>'+
  '<h2 class="hmstep"><span>2</span>選練習方式 <small>'+y+' 學年度</small></h2>'+
  (hasFull?'<div class="card hmmode"><div><b>完整原卷</b><p class="mute">單選 '+n+' 題+混合題・100 分鐘</p></div><button class="btn primary fullbtn" data-full="'+y+'">開始</button></div>':'')+
  '<div class="card hmmode"><div><b>單選題練習</b><p class="mute">第 1–'+n+' 題・100 分鐘'+(best[y]!=null?'・最高 '+best[y]+' 分':'')+'</p></div><button class="btn'+(hasFull?'':' primary')+' paper" data-y="'+y+'">開始</button></div>'+
  (hasW?'<details class="card hmfold"><summary><b>專項練習</b> <span class="mute">中譯英、英文作文(紙筆,各自計時)</span></summary>'+
    '<p class="mute">只有原題與倒數計時,紙筆作答。中譯英預設 10 分鐘,作文預設 30 分鐘,開始前可調整。</p>'+
    '<div class="row"><a class="btn" href="#wt-'+y+'">'+y+' 中譯英</a><a class="btn" href="#we-'+y+'">'+y+' 英文作文</a></div></details>':'')+
  '<p class="hmdraft">試用版本:詳解與翻譯是草稿,待老師審核,內容可能調整。</p>'+
  (h.length?'<details class="card hmfold"><summary><b>最近成績</b> <span class="mute">'+Math.min(h.length,8)+' 筆</span></summary>'+h.slice(0,8).map(function(r){return '<div class="mute">'+esc(r.year||"")+' 學年度:答對 '+r.score+' / '+r.n+' 題'+(r.mode==="full"?'(完整原卷)':'')+(r.raw!=null?',單選原始分數 '+r.raw+' / '+r.max:'')+(r.mixed!=null?',混合題已計分 '+r.mixed:'')+'('+esc(r.date)+')</div>'}).join('')+'</details>':'')+
  '<details class="card hmfold"><summary><b>關於本站</b> <span class="mute">試題來源、內容狀態</span></summary>'+
    '<p>試題來源:大學入學考試中心 106–115 學年度學科能力測驗英文考科。試題中的文章、照片、地圖與附圖可能另有原作者或其他權利人。</p>'+
    '<p>詳解、中文翻譯與中譯英參考譯文是本站自寫的草稿,待老師審核,不是官方內容;正式題目與答案以大考中心公布的為準。</p>'+
    '<p class="mute">成績與作答只存在這個瀏覽器,換裝置或清除網站資料後不會保留。</p>'+donateHtml()+'</details>';
  app.onclick=function(ev){
    var yb=ev.target.closest(".hmyr");if(yb){save("homeYear",yb.dataset.year);var sy=window.scrollY;home();window.scrollTo(0,sy);var nb=app.querySelector('.hmyr.on');if(nb)nb.focus({preventScroll:true});return}
    if(ev.target.closest("#hmhelp")){homeHelp=!homeHelp;home();return}
    var f=ev.target.closest(".fullbtn"),b=f||ev.target.closest(".paper");if(!b)return;
    var yy=f?f.dataset.full:b.dataset.y;
    location.hash="#start-"+(f?"full":"mc")+"-"+yy};   // 只進入開始前確認;按「開始作答」才建立作答與計時
  var r=document.getElementById("resume");if(r)r.onclick=function(ev){ev.stopPropagation();location.hash="#quiz"};
}

/* ---------- 語音(只在交卷後):使用裝置內建的英文語音 ---------- */
var TTS="speechSynthesis" in window,spk={};
function clean(t){return String(t).replace(/\s*→\s*/g,", then ").replace(/【\d+】/g," blank ").replace(/_{2,}/g," blank ").replace(/\s+/g," ").trim()}
function stopSpeak(){if(TTS)speechSynthesis.cancel();[].forEach.call(document.querySelectorAll(".sp.on"),function(b){b.classList.remove("on")})}
/* 挑選聲音:優先自然/神經網路/高品質聲音,避開 Apple 的趣味聲音與 Eloquence 合成聲 */
var BAD_VOICE=/eloquence|fred|albert|bad news|bahh|bells|boing|bubbles|cellos|zarvox|whisper|trinoids|organ|jester|junior|ralph|kathy|superstar|wobble|grandma|grandpa|rocko|shelley|sandy|flo\b|reed|eddy|good news|hysterical|pipe/i;
function voiceScore(v){var n=v.name||"",s=0;
  if(/^en[-_]US/i.test(v.lang))s+=30;else if(/^en[-_](GB|AU|CA|IE|NZ)/i.test(v.lang))s+=20;else if(/^en/i.test(v.lang))s+=10;else return -1;
  if(/natural|neural/i.test(n))s+=12;if(/online/i.test(n))s+=4;if(/premium|enhanced|高品質|增強/i.test(n))s+=10;if(/google/i.test(n))s+=8;
  if(/samantha|ava|allison|susan|zoe|evan|nathan|aria|jenny|guy|libby|sonia|serena|daniel|karen|moira|tessa/i.test(n))s+=4;
  if(BAD_VOICE.test(n))s-=60;return s}
function enVoices(){if(!TTS)return [];return speechSynthesis.getVoices().filter(function(v){return voiceScore(v)>=0}).sort(function(a,b){return voiceScore(b)-voiceScore(a)})}
function pickVoice(){var vs=enVoices(),want=load("voice","");return vs.filter(function(v){return v.voiceURI===want})[0]||vs[0]||null}
function rateFactor(){var r=+load("rate",1);return r>=0.6&&r<=1.4?r:1}
function chunks(t){   // 依句子切段再合併到約 180 字,太碎會斷斷續續、太長部分瀏覽器會中途停掉
  var parts=t.match(/[^.!?]+[.!?]+["”’)]*\s*|[^.!?]+$/g)||[t],out=[],cur="";
  parts.forEach(function(p){if((cur+p).length>180&&cur){out.push(cur.trim());cur=p}else cur+=p});
  if(cur.trim())out.push(cur.trim());return out;
}
function speak(text,rate,btn){
  if(!TTS){notify("這個瀏覽器不支援語音朗讀");return}
  var was=btn&&btn.classList.contains("on");stopSpeak();if(was)return;
  var v=pickVoice(),parts=chunks(clean(text)),r=Math.min(1.5,(rate||0.95)*rateFactor());
  if(btn)btn.classList.add("on");
  parts.forEach(function(p,i){var u=new SpeechSynthesisUtterance(p);u.lang=v?v.lang:"en-US";u.rate=r;u.pitch=1;if(v)u.voice=v;
    if(i===parts.length-1)u.onend=u.onerror=function(){if(btn)btn.classList.remove("on")};speechSynthesis.speak(u)});
}
/* 朗讀設定(檢討頁、單字表):選聲音、語速、試聽;設定存在這台裝置 */
function voiceBarHtml(){
  if(!TTS)return '<p class="mute">這個瀏覽器不支援語音朗讀。</p>';
  return '<div class="voicebar"><span class="vg vg-voice"><label for="vsel">朗讀聲音</label><select id="vsel"></select></span>'+
    '<span class="vg"><label for="vrate">語速</label><select id="vrate"><option value="0.8">慢</option><option value="1">標準</option><option value="1.15">快</option></select>'+
    '<button type="button" class="sp" id="vtry">🔊 試聽</button></span></div>';
}
function initVoiceBar(){
  var sel=document.getElementById("vsel"),rs=document.getElementById("vrate");if(!sel)return;
  function fill(){var vs=enVoices(),cur=pickVoice();
    sel.innerHTML=vs.length?vs.map(function(v){return '<option value="'+esc(v.voiceURI)+'"'+(cur&&v.voiceURI===cur.voiceURI?' selected':'')+'>'+esc(v.name)+' ('+esc(v.lang)+')</option>'}).join(''):'<option value="">(裝置沒有英文聲音)</option>'}
  fill();if(TTS&&!enVoices().length){try{if(speechSynthesis.addEventListener)speechSynthesis.addEventListener("voiceschanged",fill,{once:true});else speechSynthesis.onvoiceschanged=fill}catch(e){}}   // 舊版瀏覽器沒有 addEventListener 時改用 onvoiceschanged
  rs.value=String(rateFactor()===1?1:rateFactor());if(!rs.value)rs.value="1";
  sel.onchange=function(){save("voice",sel.value);stopSpeak()};
  rs.onchange=function(){save("rate",+rs.value);stopSpeak()};
  document.getElementById("vtry").onclick=function(ev){ev.stopPropagation();speak("Hello. This is how the English questions will sound. Please listen carefully.",0.95,this)};
}
function spBtn(key,text,label,rate){spk[key]=[text,rate||0.95];return '<button class="sp" data-sp="'+key+'" aria-label="朗讀">🔊'+(label?' '+label:'')+'</button>'}
function speechClick(ev){
  var sp=ev.target.closest("[data-sp]");if(sp){var t=spk[sp.dataset.sp];if(t)speak(t[0],t[1],sp);return true}
  var w=ev.target.closest("[data-w]");if(w){speak(w.dataset.w,0.85,w);return true}
  return false;
}


function optText(g,q,i){return g.bank?g.bank[i]:(q.opts&&!q.optImgs?q.opts[i]:"")}
function isPlaceholder(q){return !!q.optImgs||(q.opts||[]).some(function(o){return /[\u4e00-\u9fff]/.test(o)})}   // 選項是圖或「圖 A」之類占位字
function filledPassage(g){
  var orig=groupsOf(g.year).filter(function(x){return x.passage===g.passage})[0]||g,m={};
  orig.qs.forEach(function(q){m[q.n]=optText(orig,q,L.indexOf(q.ans))});
  return g.passage.join(" ").replace(/【(\d+)】/g,function(_,n){return m[n]||" blank "});
}

/* ---------- 中文翻譯(只在檢討頁,點開才顯示) ---------- */
function trOf(year){return (window.TRANS||{})[year]||null}
function origGroup(g){return groupsOf(g.year).filter(function(x){return x.passage?x.passage===g.passage:x.qs[0]===g.qs[0]})[0]||g}
function trSummary(t){return '<summary>'+t+' <span class="draft">草稿・待老師審核</span></summary>'}
function passageTrHtml(g){
  var t=trOf(g.year);if(!t||!g.passage)return "";
  var key=String(origGroup(g).qs[0].n),p=(t.passage||{})[key],bk=(t.bank||{})[key];if(!p&&!bk)return "";
  return '<details class="tr">'+trSummary('全文中文翻譯')+
    (p?p.map(function(x){return '<p>'+esc(x).replace(/【(\d+)】/g,'<span class="blank set">$1</span>')+'</p>'}).join(''):'')+
    (bk?'<p class="mute">選項中譯:</p><ul class="trbank">'+bk.map(function(x,i){return '<li><b>('+L[i]+')</b> '+esc(x)+'</li>'}).join('')+'</ul>':'')+'</details>';
}
function qTrHtml(g,q){
  var t=trOf(g.year),e=t&&(t.q||{})[q.n];if(!e||(!e.stem&&!(e.opts||[]).length))return "";
  return '<details class="tr">'+trSummary('中文翻譯')+(e.stem?'<p>'+esc(e.stem)+'</p>':'')+
    ((e.opts||[]).length?'<ul class="tropts">'+e.opts.map(function(x,i){return '<li><b>('+L[i]+')</b> '+esc(x)+'</li>'}).join('')+'</ul>':'')+'</details>';
}
/* ---------- 題目畫面(作答與檢討共用) ---------- */
/* ---------- 閱讀測驗答案出處:檢討時在文章中標出每題依據的句子(資料 evidence.js,草稿) ---------- */
function evOf(y,n){var e=(window.EVIDENCE||{})[y];return e&&e[String(n)]}
function evOn(g){return g.type==="reading"&&g.qs.some(function(q){return evOf(g.year,q.n)})}
function evHidden(){return load("evhide",false)===true}
function evPara(g,p,pi){   // 把這一段裡各題的出處片段包成 <mark>,片段開頭加題號;片段重疊時切成小段,各段標上所屬題號
  var rs=[];g.qs.forEach(function(q){var e=evOf(g.year,q.n);if(e)e.p.forEach(function(x){if(x[0]!==pi)return;var a=p.indexOf(x[1]);if(a>=0)rs.push({a:a,b:a+x[1].length,n:q.n})})});
  var cs=clueRanges(g,p,"p"+(pi+1));   // 有分步驟詳解的題組:線索片語另包 <span class="clue">,按「看原文線索」才標亮
  if(!rs.length&&!cs.length)return esc(p);
  var cut=[0,p.length];rs.concat(cs).forEach(function(r){cut.push(r.a,r.b)});cut=cut.filter(function(v,i,arr){return arr.indexOf(v)===i}).sort(function(x,y){return x-y});
  var h="";for(var i=0;i<cut.length-1;i++){var a=cut[i],b=cut[i+1],seg=esc(p.slice(a,b));if(!seg)continue;
    var on=rs.filter(function(r){return r.a<=a&&r.b>=b}),st=rs.filter(function(r){return r.a===a}).map(function(r){return r.n});
    var con=cs.filter(function(r){return r.a<=a&&r.b>=b});if(con.length)seg='<span class="clue" data-clue="'+con.map(function(r){return r.id}).join(' ')+'">'+seg+'</span>';
    if(!on.length){h+=seg;continue}
    h+='<mark class="ev" data-evq="'+on.map(function(r){return g.year+'-'+r.n}).join(' ')+'">'+st.map(function(n){return '<sup class="evtag">'+n+'</sup>'}).join('')+seg+'</mark>'}
  return h;
}
function evLine(g,q){
  var e=evOf(g.year,q.n);if(!e)return "";
  var ps=[];e.p.forEach(function(x){if(ps.indexOf(x[0])<0)ps.push(x[0])});
  var where=e.s==="whole"?'全文':'<button class="evgo" type="button" data-evgo="'+g.year+'-'+q.n+'">第 '+ps.map(function(x){return x+1}).join('、')+' 段 ↑</button>';
  return '<p class="evline">答案出處:'+where+(e.note?'<span class="mute">('+esc(e.note)+')</span>':'')+'</p>';
}
function evClick(ev){
  var t=ev.target.closest(".evtoggle");
  if(t){var hide=!evHidden();save("evhide",hide);document.body.classList.toggle("noev",hide);
    [].forEach.call(document.querySelectorAll(".evtoggle"),function(b){b.textContent=(hide?'顯示':'隱藏')+'答案出處標示';b.setAttribute("aria-pressed",String(!hide))});return true}
  var go=ev.target.closest(".evgo");if(!go)return false;
  document.body.classList.remove("cluefocus");   // 改看答案出處時恢復底色
  if(evHidden()){save("evhide",false);document.body.classList.remove("noev");[].forEach.call(document.querySelectorAll(".evtoggle"),function(b){b.textContent='隱藏答案出處標示';b.setAttribute("aria-pressed","true")})}
  var id=go.dataset.evgo,ms=[].filter.call(document.querySelectorAll("mark.ev"),function(m){return (" "+m.dataset.evq+" ").indexOf(" "+id+" ")>=0});
  if(!ms.length)return true;
  ms.forEach(function(m){var d=m.closest("details.fullpass");if(d)d.open=true});
  ms[0].scrollIntoView({behavior:"smooth",block:"center"});
  ms.forEach(function(m){m.classList.remove("flash");void m.offsetWidth;m.classList.add("flash")});
  setTimeout(function(){ms.forEach(function(m){m.classList.remove("flash")})},2200);
  return true;
}
/* ---------- 分步驟詳解(試作,目前只有 111 篇章結構 31–34):資料 detail.js,只在交卷後的檢討頁顯示 ---------- */
function blanks(g,h){return h.replace(/【(\d+)】/g,function(_,n){return '<span class="blank" data-b="'+g.year+'-'+n+'">'+n+'</span>'})}
function dxOf(y,n){var d=(window.DETAIL||{})[y];return d&&d.q[String(n)]}
function dxOn(g){return groupsOf(g.year).some(function(o){return o.passage===g.passage&&o.qs.some(function(q){return dxOf(g.year,q.n)})})}
function clueRanges(g,t,at,only){   // 這段文字(段落 p1… 或選項 opt:X)裡各題要標亮的線索位置;only 只取某一題
  var rs=[];g.qs.forEach(function(q){if(only&&q.n!==only)return;var e=dxOf(g.year,q.n);if(e)hiClues(e).forEach(function(c){if(c.at!==at)return;var a=t.indexOf(c.text);if(a>=0)rs.push({a:a,b:a+c.text.length,id:g.year+'-'+q.n})})});
  return rs;
}
function clueOpt(g,q,o,l){   // 單選題選項裡的線索(只取該題自己的線索)
  var rs=clueRanges(g,o,"opt:"+l,q.n);if(!rs.length)return esc(o);
  var r=rs[0];return esc(o.slice(0,r.a))+'<span class="clue" data-clue="'+r.id+'">'+esc(o.slice(r.a,r.b))+'</span>'+esc(o.slice(r.b));
}
function hiClues(e){var h=e.clues.filter(function(c){return c.hi});return h.length?h:e.clues}   // 有標 hi 的題目只標亮這幾條,其餘線索留在展開詳解
function clueSeg(g,t,at){   // 把各題的線索包成 <span class="clue">(平常不顯示樣式),按「看原文線索」才把該題的線索標亮
  var rs=[];groupsOf(g.year).filter(function(o){return o.passage===g.passage})[0].qs.forEach(function(q){var e=dxOf(g.year,q.n);if(e)hiClues(e).forEach(function(c){if(c.at!==at)return;var a=t.indexOf(c.text);if(a>=0)rs.push({a:a,b:a+c.text.length,id:g.year+'-'+q.n})})});
  if(!rs.length)return blanks(g,esc(t));
  var cut=[0,t.length];rs.forEach(function(r){cut.push(r.a,r.b)});cut=cut.filter(function(v,i,arr){return arr.indexOf(v)===i}).sort(function(x,y){return x-y});
  var h="";for(var i=0;i<cut.length-1;i++){var a=cut[i],b=cut[i+1],seg=blanks(g,esc(t.slice(a,b)));if(!seg)continue;
    var on=rs.filter(function(r){return r.a<=a&&r.b>=b});
    h+=on.length?'<span class="clue" data-clue="'+on.map(function(r){return r.id}).join(' ')+'">'+seg+'</span>':seg}
  return h;
}
/* 答錯時:分步驟詳解沒解釋學生選的選項,就依序補上:易錯選項說明 → 舊簡解裡該選項的說明(111–115 第 35–46 題、115 第 11–34 題)
   → 115 文意選填/篇章結構:選項題組共用,只依官方答案說明「這個選項是第幾題的正解」或「是多出的選項」,不另寫理由 */
function mineOpt(p){var a=V&&V.review&&V.ans[p.join("-")],e=dxOf(p[0],p[1]);return a&&e&&a!==e.ans?a:""}
function bankWhy(y,n,a){
  var g=groupsOf(y).filter(function(o){return o.qs.some(function(q){return q.n===n})})[0];if(!g||(g.type!=="bank"&&g.type!=="structure"))return "";
  var o=g.qs.filter(function(q){return q.n!==n&&q.ans===a})[0];
  if(o)return '這個選項是第 '+o.n+' 題的正解;本格的判斷請看上方正解理由。';
  return g.type==="structure"?'這個選項是本題組多出的選項,四個空格的正解都不是它;本格的判斷請看上方正解理由。':"";
}
function wrongSay(ys,n,a,x){   // 選錯 a 時學生看到的說明(分步驟詳解題);mineWhy 與檢討頁審核狀態核對共用
  var y=+ys,e=dxOf(ys,n),tr=(e.traps||[]).filter(function(t){return t.opt===a})[0],t=tr?tr.say:"";
  if(!t&&((y>=111&&y<=115&&n>=35&&n<=46)||(y===115&&n>=11&&n<=34)||(y===114&&n>=11&&n<=34)||(y===110&&n>=16&&n<=56)||(y===111&&((n>=11&&n<=30)||(n>=31&&n<=34))))&&x&&x.opts&&x.opts[a])t=x.opts[a];
  if(!t&&y===115&&n>=21&&n<=34)t=bankWhy(ys,n,a);
  return t;
}
function mineWhy(p,q,x){
  var a=mineOpt(p);if(!a)return "";
  var t=wrongSay(p[0],+p[1],a,x);
  return t?'<p class="dxmine"><b>你選擇 ('+a+'):</b>'+esc(t)+'</p>':"";
}
/* 檢討頁上方提示:該年度每個錯選項,學生看到的說明(易錯選項另含分類)都與 approved.js 的教師核准版本逐字一致,才顯示審核狀態;
   缺漏、不一致、approved.js 沒載入或核對出錯,一律顯示原有草稿提示 */
function wrongAudit(y){
  try{
    var A=(window.APPROVED||{})[y],X=(window.EXPLAIN||{})[y]||{},it=A&&A.items,c=0,ok=true;if(!it)return 0;
    groupsOf(y).forEach(function(g){g.qs.forEach(function(q){(g.bank||q.opts||[]).forEach(function(_,i){
      var L="ABCDEFGHIJ".charAt(i);if(!ok||L===q.ans)return;c++;
      var a=it[q.n+L],x=X[q.n],e=dxOf(y,q.n),tr=e?(e.traps||[]).filter(function(t){return t.opt===L}):[],s=e?wrongSay(y,q.n,L,x):(x&&x.opts&&x.opts[L]);
      if(!a||typeof a.say!=="string"||!s||s!==a.say||tr.length>1||(tr.length?a.kind!==tr[0].kind:a.kind!==undefined))ok=false})})});
    return ok&&c>0&&c===Object.keys(it).length?c:0;
  }catch(err){return 0}
}
function rvNote(y){var c=wrongAudit(y);return c?esc(y)+' 年錯選項說明已完成教師審核（'+c+'／'+c+' 則）。正解理由、原文線索、中文翻譯及其他補充內容尚未完成整體審核，內容仍可能調整。':'詳解與翻譯是草稿・待老師審核'}
/* 閱讀題:把線索片語放回它所在的整句原文(句子取自已核對的題組本文),片語加粗;找不到就只列片語 */
function sentSpan(t,c){var a=t?t.indexOf(c):-1;if(a<0)return null;var b=a+c.length,re=/[.!?]["”’)]*\s+(?=["“‘(]?[A-Z0-9])/g,m,st=0,en=t.length;
  while((m=re.exec(t))){var z=m.index+m[0].length;if(z<=a)st=z;else{var pe=m.index+m[0].replace(/\s+$/,"").length;if(pe>=b){en=pe;break}}}
  return {t:t,st:st,en:en,r:[[a,b]]}}
function sentHtml(x){   // 同一句裡可能有好幾段片語,依序加粗(重疊的合併)
  var r=x.r.slice().sort(function(p,q){return p[0]-q[0]}),h='',i=x.st;
  r.forEach(function(z){var a=Math.max(z[0],i);if(z[1]<=i)return;h+=esc(x.t.slice(i,a))+'<b>'+esc(x.t.slice(a,z[1]))+'</b>';i=z[1]});
  return '<q lang="en" class="dxsent">'+h+esc(x.t.slice(i,x.en))+'</q>'}
/* 閱讀題線索清單:同段同一句的線索合成一條,句子只列一次 */
function rdClues(e,rg){var out=[];e.clues.forEach(function(c){var po=c.at.indexOf("opt:")===0,sp=!po&&rg?sentSpan(rg.passage[+c.at.slice(1)-1],c.text):null,say=c.say.replace(/^第\s*\d+\s*段[::]\s*/,""),l=out[out.length-1];
  if(sp&&l&&l.sp&&l.at===c.at&&l.sp.st===sp.st){l.sp.r.push(sp.r[0]);l.says.push(say);return}
  out.push({at:c.at,po:po,sp:sp,text:c.text,says:[say]})});
  return out.map(function(o){return '<li><small class="dxat">'+(o.po?'選項 ('+o.at.slice(4)+')':'第 '+o.at.slice(1)+' 段')+'</small>'+(o.sp?sentHtml(o.sp):'<q lang="en">'+esc(o.text)+'</q>')+
    o.says.map(function(t){return '<span><b class="dxsay">這句支持:</b>'+esc(t)+'</span>'}).join('')+'</li>'}).join('')}
function dxHtml(y,n,mine){
  var e=dxOf(y,n),id=y+'-'+n,mo=mine?mineOpt([y,n]):"",traps=(e.traps||[]).filter(function(t){return t.opt!==mo}),rg=groupsOf(y).filter(function(o){return o.type==="reading"&&o.qs.some(function(q){return q.n===+n})})[0],rd=!!rg,ev=evOf(y,+n),whole=!!(ev&&ev.s==="whole"),wide=window.matchMedia&&matchMedia("(min-width:900px)").matches;
  var h='<div class="dx"><p class="dxans"><b>正解 ('+e.ans+')</b> '+esc(e.why)+'</p>'+(mine||''),
    clist='<ol class="dxclues">'+(rd?rdClues(e,rg):e.clues.map(function(c){return '<li><q lang="en">'+esc(c.text)+'</q><span>'+esc(c.say)+'</span></li>'}).join(''))+'</ol>',
    more=(traps.length?'<h4>'+(mo&&traps.length<(e.traps||[]).length?'其他易錯選項':'易錯選項')+'</h4><ul class="dxtraps">'+traps.map(function(t){return '<li><b>('+t.opt+')</b> <span class="dxkind">'+esc(t.kind)+'</span> '+esc(t.say)+'</li>'}).join('')+'</ul>':'')+
      (e.syntax?'<h4>句型說明</h4><p class="dxtip">'+esc(e.syntax)+'</p>':'')+
      (e.tip?'<h4>下次遇到怎麼做</h4><p class="dxtip">'+esc(e.tip)+'</p>':''),
    btn='<button class="cluego" type="button" data-clue="'+id+'">看原文線索 ↑</button>';
  if(rd){   // 閱讀題:原文依據(段落 → 英文原句 → 這句支持什麼)直接放在正解理由下方,不收合;詳解步驟只留易錯選項與提示
    h+='<div class="dxsrc"><h4>'+(whole?'全文代表句':'原文依據')+'</h4>'+(whole?'<p class="mute">答案要綜合全文判斷,以下是代表句,不是只看某一句。</p>':'')+clist+btn.replace('看原文線索','看原文依據')+'</div>';
    return h+(more?'<details class="dxmore"'+(wide?' open':'')+'><summary>詳解步驟 <span class="draft">草稿・待老師審核</span></summary>'+more+'</details>':'')+'</div>';
  }
  h+=(e.pair?'<div class="dxpair">'+e.clues.filter(function(c){return c.hi}).map(function(c){return '<div><small>'+(c.at.indexOf("opt:")===0?'選項 ('+c.at.slice(4)+')':'第 '+c.at.slice(1)+' 段')+'</small><q lang="en">'+esc(c.text)+'</q></div>'}).join('')+'</div>':'')+   // 手機看不到兩處標亮時,卡內並列短片語
    btn+'<details class="dxmore"'+(wide?' open':'')+'><summary>詳解步驟 <span class="draft">草稿・待老師審核</span></summary><h4>空格前後的關鍵線索</h4>'+clist+more;
  return h+'</details></div>';
}
function s5sep(a){return (a||[]).some(function(s){return s[5]})?'<br>':'、'}
function dxVocabHtml(g){
  var d=(window.DETAIL||{})[g.year],k=String(groupsOf(g.year).filter(function(o){return o.passage===g.passage})[0].qs[0].n),v=d&&d.g&&d.g[k];
  if(!v)return "";
  return '<details class="dxvocab"><summary>本組單字與搭配('+v.vocab.length+' 個) <span class="draft">草稿・待老師審核</span></summary><ul>'+v.vocab.map(function(w){
    var seen=(w.seen||[]).map(function(s){var at=s[3]==="passage"?'題組本文':s[3]==="stem"?'題幹':s[3].indexOf("opt:")===0?' ('+s[3].slice(4)+') 選項':'';
      return esc(s[0]+' 年第 '+s[1].replace('-','–')+' 題'+at)+(s[4]?'|'+esc(s[4]):'')+(s[5]?'<br><small>'+esc(s[5])+'</small>':'')}).join(s5sep(w.seen));
    return '<li><b lang="en">'+esc(w.w)+'</b><div>'+esc(w.sense)+'</div><div class="mute">常用搭配:<span lang="en">'+esc(w.col)+'</span></div><div class="dxex"><span lang="en">'+esc(w.ex)+'</span><br>'+esc(w.exZh)+'</div>'+(seen?'<div class="mute">歷屆出現:'+seen+'</div>':'')+'</li>'}).join('')+'</ul></details>';
}
/* 標亮捲到「上方工具列」與「底部返回鈕」之間:放得下就整組置中,放不下(分散在不同段)就讓第一條貼在工具列下方 */
function clueScroll(hs){
  var bar=document.querySelector(".bar"),top=(bar?bar.getBoundingClientRect().bottom:0)+12,bot=innerHeight-84,y=scrollY;
  var a=Infinity,b=-Infinity;hs.forEach(function(x){var r=x.getBoundingClientRect();if(r.top<a)a=r.top;if(r.bottom>b)b=r.bottom});
  var t=b-a<=bot-top?y+a-top-((bot-top)-(b-a))/2:y+hs[0].getBoundingClientRect().top-top;
  window.scrollTo({top:Math.max(0,t),behavior:"smooth"});
}
function clueClick(ev){
  var b=ev.target.closest(".cluego"),back=ev.target.closest(".clueback");
  if(back){var q=document.getElementById("mj"+back.dataset.q)||document.getElementById("q"+back.dataset.q)||document.getElementById("q"+back.dataset.q.replace(/[A-Z]$/,""));back.remove();document.body.classList.remove("hasback","cluefocus");if(q){q.scrollIntoView({behavior:"smooth",block:"start"})}return true}
  if(!b)return false;
  var id=b.dataset.clue;
  [].forEach.call(document.querySelectorAll(".clue.on"),function(x){x.classList.remove("on")});   // 換題時先清掉上一題的標亮
  var hs=[].filter.call(document.querySelectorAll(".clue"),function(x){return (" "+x.dataset.clue+" ").indexOf(" "+id+" ")>=0});
  hs.forEach(function(x){x.classList.add("on")});
  [].forEach.call(document.querySelectorAll(".cluego"),function(x){x.setAttribute("aria-pressed",String(x===b))});
  if(!hs.length)return true;
  hs.forEach(function(x){var d=x.closest("details.fullpass");if(d)d.open=true});   // 文章收合時先展開再捲過去
  clueScroll(hs);
  document.body.classList.add("hasback","cluefocus");   // cluefocus:跳回文章時暫時收起其他題的答案出處底色,只標亮這一題的關鍵片語   // 底部留白,讓頁尾的標亮也能捲到返回鈕上方
  var old=document.querySelector(".clueback");if(old)old.remove();
  var bk=document.createElement("button");bk.type="button";bk.className="clueback";bk.dataset.q=id;bk.textContent="回到第 "+id.split("-")[1].replace(/[A-Z]$/,"")+" 題 ↓";document.body.appendChild(bk);
  return true;
}
/* ---------- 檢討頁「答錯/未作答」檢視的文章節錄(2026-11):只改預設顯示,文章原文與線索資料不動 ----------
   綜合測驗、文意選填、篇章結構:空格所在句+前後各一句(相鄰句太短就再多帶一句)+這一題所有線索所在的句子(可跨句、跨段)。
   找不到空格或線索、或沒有線索資料的題目不節錄,整篇文章維持展開。閱讀測驗的原文依據已直接列在題目下方,文章收成「展開全文」。 */
var CTX_ABBR=/(?:\b(?:Mr|Mrs|Ms|Dr|Prof|St|Jr|Sr|vs|etc|No|Inc|Ltd|Co|Mt|Gen|Col|Lt|Sgt|Capt|U\.S|U\.K|U\.N|a\.m|p\.m|e\.g|i\.e)|\b[A-Z])\.$/;
var CTX_LINK=/^["“‘(]?(?:As a result|For example|For instance|However|But|Therefore|Thus|So|Then|Instead|Meanwhile|Also|In addition|Moreover|Furthermore|On the other hand|In fact|Still|Yet|Otherwise|Consequently|Hence|Finally|Later|After that|Since then|That is|In other words|Similarly|Likewise|This|These|Those|That|Such|It|They|He|She|Their|Its|His|Her|The same|Both|Others)\b/;
var CTX_WHOLE={"115-34":1};   // 115-34 是收攏全文各項因素的總結句,只看前後句不夠
function ctxSents(t){var out=[],st=0,re=/[.!?]["”’)\]]*\s+(?=["“‘(\[]?[A-Z0-9【])/g,m;
  while((m=re.exec(t))){var end=m.index+m[0].length;if(t[m.index]==="."&&CTX_ABBR.test(t.slice(st,m.index+1)))continue;out.push([st,end]);st=end}
  if(st<t.length)out.push([st,t.length]);return out}
function ctxPick(g,q){   // 回傳 null(不能安全節錄)或 {S:[句子],want:[要顯示的句子序號],clues}
  var e=dxOf(g.year,q.n),P=g.passage,S=[],bi=-1,i;if(!e||!e.clues||!e.clues.length||!P)return null;
  P.forEach(function(p,pi){ctxSents(p).forEach(function(r){S.push({p:pi,a:r[0],b:r[1]})})});
  for(i=0;i<S.length;i++)if(P[S[i].p].slice(S[i].a,S[i].b).indexOf("【"+q.n+"】")>=0){bi=i;break}
  if(bi<0)return null;
  var want={},len=function(k){return S[k].b-S[k].a};want[bi]=1;
  if(bi>0){want[bi-1]=1;if(len(bi-1)<40&&bi>1)want[bi-2]=1}
  if(bi<S.length-1){want[bi+1]=1;if(len(bi+1)<40&&bi<S.length-2)want[bi+2]=1}
  for(var k=0;k<e.clues.length;k++){var c=e.clues[k];if(c.at.indexOf("opt:")===0)continue;
    var pi=+c.at.slice(1)-1,para=P[pi],a=para?para.indexOf(c.text):-1;if(a<0)return null;
    var b=a+c.text.length;for(i=0;i<S.length;i++)if(S[i].p===pi&&S[i].a<b&&S[i].b>a){want[i]=1;
      // 線索句以承接語或指示詞開頭(As a result、For example、Then、Such…)時,把同段的前一句一起帶出,避免少了前提或先後順序
      if(i>0&&S[i-1].p===pi&&CTX_LINK.test(para.slice(S[i].a,S[i].b)))want[i-1]=1}}
  if(CTX_WHOLE[g.year+"-"+q.n])for(i=0;i<S.length;i++)want[i]=1;   // 人工複核後認定要看整篇脈絡的題目:節錄區直接顯示全文
  return {S:S,want:Object.keys(want).map(Number).sort(function(x,y){return x-y}),clues:e.clues,whole:!!CTX_WHOLE[g.year+"-"+q.n]};
}
function ctxHtml(g,q,fp){
  var r=ctxPick(g,q);if(!r)return "";
  var P=g.passage,byP={},h="";r.want.forEach(function(i){(byP[r.S[i].p]=byP[r.S[i].p]||[]).push(i)});
  Object.keys(byP).map(Number).sort(function(x,y){return x-y}).forEach(function(pi){
    var ids=byP[pi],first=r.S.filter(function(x){return x.p===pi})[0],lastOfP=r.S.filter(function(x){return x.p===pi}).pop(),t="",prev=-2;
    ids.forEach(function(i){var x=r.S[i],seg=esc(P[pi].slice(x.a,x.b));
      r.clues.forEach(function(c){if(c.at==="p"+(pi+1)){var ct=esc(c.text),at=seg.indexOf(ct);if(at>=0)seg=seg.slice(0,at)+'<mark class="ctxk">'+ct+'</mark>'+seg.slice(at+ct.length)}});
      seg=seg.replace(/【(\d+)】/g,function(_,n){return '<span class="blank'+(+n===+q.n?' cur':'')+'" data-n="'+n+'">'+n+'</span>'});
      seg='<span class="ctxs" data-p="'+pi+'" data-a="'+x.a+'" data-z="'+x.b+'">'+seg+'</span>';   // 每一句記下在原段落的字元範圍,原卷格式(format.js)才能套到節錄上
      t+=(i!==prev+1?(prev===-2&&x===first?'':'<span class="ctxgap">…</span> '):'')+seg;prev=i});
    if(r.S[ids[ids.length-1]]!==lastOfP)t+=' <span class="ctxgap">…</span>';
    h+='<p><small>第 '+(pi+1)+' 段</small>'+t+'</p>'});
  return '<div class="ctx" data-fmtc="'+fmtKey(g)+'"><div class="ctxhead"><span>'+(r.whole?'這一題要看整篇文章的脈絡,以下是全文':'文章節錄:空格前後與線索所在的句子')+'</span>'+(r.whole?'':'<button type="button" class="ctxfull" data-fp="'+fp+'">展開全文</button>')+'</div>'+h+'</div>';
}
/* 原卷文字格式(粗體、斜體):資料在 format.js,每筆是精確的字元位置。只改顯示,不改題庫;與答案出處、線索標亮、文章節錄分開處理。
   套用前先核對畫面上的文字與題庫原文逐字相同,而且該位置的文字與 format.js 記錄的相同,否則不套用。 */
var FMT=window.FORMAT||{},FMTY={},fmtFail=0;
function fmtWrap(el,raw,at,text,f){
  if(!el||raw.substr(at,text.length)!==text){fmtFail++;return false}
  el._fmt=el._fmt||{};var key=at+":"+f;if(el._fmt[key])return true;
  var segs=[],pos=0,bad=false;
  (function walk(n){for(var c=n.firstChild;c&&!bad;c=c.nextSibling){
    if(c.nodeType===3){var v=c.nodeValue;if(raw.substr(pos,v.length)!==v){bad=true;return}segs.push({n:c,a:pos,b:pos+v.length});pos+=v.length}
    else if(c.nodeType===1){
      if(c.classList.contains("evtag")||c.classList.contains("no")||c.classList.contains("otag")||c.tagName==="IMG")continue;
      if(c.classList.contains("blank")){var tk="【"+(c.dataset.b?c.dataset.b.split("-")[1]:c.dataset.n)+"】";if(raw.substr(pos,tk.length)!==tk){bad=true;return}pos+=tk.length;continue}
      walk(c)}}})(el);
  if(bad||pos!==raw.length){fmtFail++;return false}
  var end=at+text.length;
  for(var i=segs.length-1;i>=0;i--){var s=segs[i];if(s.b<=at||s.a>=end)continue;
    var r=document.createRange();r.setStart(s.n,Math.max(at,s.a)-s.a);r.setEnd(s.n,Math.min(end,s.b)-s.a);
    var w=document.createElement("span");w.className=f==="i"?"ofi":f==="br"?"ofbr":"ofb";r.surroundContents(w)}
  el._fmt[key]=1;return true;
}
function applyFormats(){
  Object.keys(FMTY).forEach(function(y){(FMT[y]||[]).forEach(function(e){
    if(e[0]==="p"){[].forEach.call(document.querySelectorAll('.passage[data-fmt="'+y+'-'+e[1]+'"]'),function(box){
        var g=groupsOf(y).filter(function(o){return o.qs[0].n===e[1]})[0];if(g)fmtWrap(box.querySelectorAll(":scope>p")[e[2]],g.passage[e[2]],e[3],e[4],e[5])});
      // 文章節錄:同一筆格式資料,套到涵蓋這個位置的那一句(節錄的每一句都記了它在原段落的字元範圍)
      [].forEach.call(document.querySelectorAll('.ctx[data-fmtc="'+y+'-'+e[1]+'"] .ctxs[data-p="'+e[2]+'"]'),function(sp){
        var a=+sp.dataset.a,z=+sp.dataset.z,g=groupsOf(y).filter(function(o){return o.qs[0].n===e[1]})[0];
        if(g&&a<=e[3]&&e[3]+e[4].length<=z)fmtWrap(sp,g.passage[e[2]].slice(a,z),e[3]-a,e[4],e[5])})}
    else if(e[0]==="b"){[].forEach.call(document.querySelectorAll('.bank[data-fmtb="'+y+'-'+e[1]+'"]'),function(box){
        var g=groupsOf(y).filter(function(o){return o.qs[0].n===e[1]})[0];if(g&&g.bank)fmtWrap(box.querySelectorAll(":scope>div>.bkt")[e[2]],g.bank[e[2]],e[3],e[4],e[5])})}
    else{var box=document.getElementById("q"+y+"-"+e[1]);if(!box)return;var q=null;groupsOf(y).forEach(function(o){o.qs.forEach(function(x){if(x.n===e[1])q=x})});if(!q)return;
      if(e[0]==="q")fmtWrap(box.querySelector("p.stem"),q.stem,e[2],e[3],e[4]);
      else{var bt=box.querySelector('button.opt[data-l="'+e[2]+'"]');fmtWrap(bt&&bt.querySelector(":scope>span"),q.opts[L.indexOf(e[2])],e[3],e[4],e[5])}}})});
}
function fmtKey(g){   // 題組第一題的題號(篩選檢視的 g.qs 可能只有部分題目,要找完整題組)
  var all=groupsOf(g.year).filter(function(o){return o.passage===g.passage})[0];return g.year+"-"+(all||g).qs[0].n}
function paperHtml(groups,review,p1,brief){
  var h="",lastKey="";if(groups[0])FMTY[groups[0].year]=1;setTimeout(applyFormats,0);
  if(p1)h+='<div class="sec p1title" id="p1">'+groups[0].year+' · '+esc(p1.title)+'</div>';
  groups.forEach(function(g,gi){
    var key=g.year+g.type;
    if(key!==lastKey){var o=p1&&p1.sections[g.type];
      h+=o?'<div class="sec">'+esc(o.title)+'</div><p class="secnote">'+esc(o.note)+'</p>':'<div class="sec">'+g.year+' · '+g.name+'</div>';lastKey=key}
    if(g.passage&&review)h+='<div class="spbar">'+spBtn('p'+gi,g.passage.join(' '),'朗讀文章')+spBtn('ps'+gi,g.passage.join(' '),'慢速',0.7)+(g.bank||g.type==="cloze"?spBtn('pf'+gi,filledPassage(g),'填入答案朗讀'):'')+'</div>';
    var fold=brief&&review&&g.passage,fp="fp"+gi,safe=fold&&g.qs.every(function(q){return g.type==="reading"?!!dxOf(g.year,q.n):!!ctxPick(g,q)});
    if(fold){g._fp=fp;g._ctx=safe&&g.type!=="reading";h+='<details class="fullpass" id="'+fp+'"'+(safe?'':' open')+'><summary><span class="fpo">展開全文</span><span class="fpc">收合全文</span><span class="mute">(共 '+g.passage.length+' 段)</span></summary>'}
    if(g.passage)h+=(review&&evOn(g)?'<div class="evbar"><button class="evtoggle" type="button" aria-pressed="'+!evHidden()+'">'+(evHidden()?'顯示':'隱藏')+'答案出處標示</button><span class="draft">草稿・待老師審核</span></div>':'')+
      '<div class="passage" data-fmt="'+fmtKey(g)+'">'+g.passage.map(function(p,pi){return '<p>'+(review&&evOn(g)?evPara(g,p,pi):review&&dxOn(g)?clueSeg(g,p,"p"+(pi+1)):blanks(g,esc(p)))+'</p>'}).join('')+'</div>'+(fold?'</details>':'');
    if(g.bank){var sent=g.type==="structure";
      h+='<div class="bank'+(sent?' sent':'')+'" data-fmtb="'+fmtKey(g)+'">'+g.bank.map(function(w,i){return '<div><b>('+L[i]+')</b> <span class="bkt">'+(review&&dxOn(g)?clueSeg(g,w,"opt:"+L[i]):esc(w))+'</span>'+(review?' '+spBtn('b'+gi+L[i],w,'',0.9).replace('class="sp"','class="sp w"'):'')+'</div>'}).join('')+'</div>'}
    if(review&&g.passage)h+=passageTrHtml(g);
    g.qs.forEach(function(q){h+=qHtml(g,q,review)});
    if(review&&dxOn(g))h+=dxVocabHtml(g);
  });
  return h;
}
function qHtml(g,q,review){
  var id=g.year+"-"+q.n,h='<div class="q" id="q'+id+'"><p class="stem"><span class="no">'+q.n+'</span>'+(q.stem?esc(q.stem):'')+'</p>';
  if(review&&q.stem)h+='<div class="spbar">'+spBtn('q'+id,q.stem,'朗讀題目')+'</div>';   // 只唸題目,不唸答案;沒有題幹的題型(綜合測驗、文意選填、篇章結構)不顯示
  if(q.img)h+='<img src="'+img(q.img)+'" alt="題目附圖">';
  if(g.bank){h+='<div class="letters">'+g.bank.map(function(_,i){return '<button class="opt" data-id="'+id+'" data-l="'+L[i]+'"><b>'+L[i]+'</b></button>'}).join('')+'</div>'}
  else{h+='<div class="opts">'+q.opts.map(function(o,i){
    var btn='<button class="opt" data-id="'+id+'" data-l="'+L[i]+'"><b>('+L[i]+')</b><span>'+(q.optImgs?'<img src="'+img(q.optImgs[i])+'" alt="選項 '+L[i]+' 的圖">':review&&dxOf(g.year,q.n)?clueOpt(g,q,o,L[i]):esc(o))+'</span></button>';
    return review&&!isPlaceholder(q)?'<div class="optrow">'+btn+spBtn('o'+id+L[i],o,'',0.9).replace('class="sp"','class="sp side"').replace('aria-label="朗讀"','aria-label="朗讀選項 '+L[i]+'"')+'</div>':btn}).join('')+'</div>'}
  return h+'<div class="fb" id="fb'+id+'"></div>'+(review&&evOn(g)?evLine(g,q):'')+'<div id="ex'+id+'"></div>'+(review?qTrHtml(g,q):'')+'</div>';   // 檢討:先判定與理由,中文翻譯收在後面
}
/* ---------- 非選擇題(中譯英、英文作文):只有題目,不提供答案,由老師批改 ---------- */
var PAPER_NOTE='紙筆作答,網站未評分:請寫在紙上。本站不提供答案、詳解、範文或評分。';
function noteHtml(t){return esc(t).replace(/\n/g,'<br>')}
/* 中譯英紙筆作答,網站不設作答欄、不記錄、不評分;交卷後(refs 有值)每題下方可展開本站參考譯文,拿紙本自行對照 */
function transBlock(w,refs){return '<div class="card wcard" id="trans"><h3>'+esc(w.transTitle)+'</h3><p class="mute">'+noteHtml(w.transNote)+'</p>'+(refs?'<p class="trpaper">請拿出寫在紙上的譯文,展開每題的「看參考譯文」逐項對照自查重點。網站沒有記錄你的譯文。</p>':'')+'<ol>'+w.trans.map(function(t,i){return '<li>'+esc(t)+(refs&&refs[i]?trRefHtml(refs[i]):'')+'</li>'}).join('')+'</ol></div>'}
function trOfYear(y){var d=(window.DETAIL||{})[y];return d&&d.tr}
function trRefHtml(r){   // 交卷後才出現;本站自寫,不是官方答案
  return '<details class="trref"><summary>看參考譯文 <span class="draft">本站參考譯文・草稿・待老師審核</span></summary>'+
    '<p class="trsent" lang="en">'+esc(r.ref)+'</p>'+
    (r.alts&&r.alts.length?'<p class="exh">也可以這樣寫</p>'+r.alts.map(function(a){return '<p class="trsent" lang="en">'+esc(a.en)+'</p>'+(a.note?'<p class="mute">'+esc(a.note)+'</p>':'')}).join(''):'')+
    '<p class="exh">自查重點</p><ul>'+r.checks.map(function(c){return '<li>'+esc(c)+'</li>'}).join('')+'</ul>'+
    '<p class="mute">表達正確即可,不必與範例逐字相同。</p></details>'}
function essayBlock(w,year){return '<div class="card wcard"><h3>'+esc(w.essayTitle)+'</h3><p class="mute">'+noteHtml(w.essayNote)+'</p><p><b>提示：</b>'+esc(w.essay)+'</p>'+(w.img?'<img src="'+w.img+'" alt="'+year+' 學年度英文作文附圖">':'')+'</div>'}
/* 非選擇題(中譯英、英文作文):紙筆作答,網站不評分;中譯英交卷後可對照本站參考譯文 */
function writingHtml(year,full,live){
  var w=(window.WRITING||{})[year];if(!w)return "";
  return '<section class="writing" id="writing"><div class="sec">'+year+' · '+esc(w.partTitle)+'</div><p class="mute">'+esc(w.partNote)+'</p>'+
    '<p class="papernote">'+(trOfYear(year)?'紙筆作答,網站未評分:請寫在紙上。中譯英交卷後可看本站參考譯文(草稿);作文不提供範文或評分。':PAPER_NOTE)+(+year>=111&&!full?'(此模式未收錄第貳部分混合題。)':'')+'</p>'+(live?swHtml():'')+transBlock(w,live?null:trOfYear(year))+essayBlock(w,year)+'</section>';
}
/* ---------- 非選擇題碼錶:往上計時,可暫停;只供參考,不影響整卷 100 分鐘倒數 ---------- */
function swHtml(){return '<div class="swbar" id="swbar"><div class="swhead"><span class="swlabel">非選擇題碼錶</span><span class="swtime" id="swtime">0:00</span></div>'+
  '<div class="swbtns"><button type="button" class="btn" id="swgo">開始</button><button type="button" class="btn" id="swpause">暫停</button><button type="button" class="btn" id="swreset">歸零</button></div>'+
  '<p class="mute swnote">只記錄你寫中譯英、作文花的時間,不影響整卷 100 分鐘倒數,也不限制作答時間。</p></div>'}
function swEnd(){return S?Math.min(Date.now(),S.t0+S.limit*1000):Date.now()}   // 整卷到期後不再累加
function swElapsed(){var w=(S&&S.sw)||{acc:0,start:null};return w.acc+(w.start?Math.max(0,swEnd()-w.start):0)}
function swDraw(){
  var t=document.getElementById("swtime");if(!t||!S)return;var w=S.sw||{acc:0,start:null},e=swElapsed(),off=S.locked||expired();
  t.textContent=fmt(e/1000);t.className="swtime"+(w.start&&!off?" run":"");
  var go=document.getElementById("swgo"),pa=document.getElementById("swpause"),re=document.getElementById("swreset");
  go.textContent=w.acc>0&&!w.start?"繼續":"開始";go.disabled=!!w.start||off;pa.disabled=!w.start||off;re.disabled=e===0||off;
}
function swPause(){if(S&&S.sw&&S.sw.start){S.sw.acc+=Math.max(0,swEnd()-S.sw.start);S.sw.start=null}}
function swBind(){
  if(!document.getElementById("swbar"))return;
  document.getElementById("swgo").onclick=function(){if(!S||S.locked||expired())return;S.sw=S.sw||{acc:0,start:null};if(!S.sw.start){S.sw.start=Date.now();persist()}swDraw()};
  document.getElementById("swpause").onclick=function(){swPause();persist();swDraw()};
  document.getElementById("swreset").onclick=function(){ask("碼錶要歸零嗎?(不影響整卷倒數)","歸零",function(){S.sw={acc:0,start:null};persist();swDraw()})};
  swDraw();
}
function findQ(id){for(var i=0;i<V.qs.length;i++)if(V.qs[i].id===id)return V.qs[i].q}


/* ---------- 完整原卷模式(111、115):混合題、中譯英、作文都可作答 ---------- */
var FP=window.FULLPAPER||{};
function isFull(r){return !!(r&&r.mode==="full"&&FP[r.year])}
var FMT_MIX=window.FORMAT_MIX||{};
function md(t){if(FMT_MIX[t])t=FMT_MIX[t];return esc(t).replace(/\*\*(.+?)\*\*/g,'<b><u>$1</u></b>').replace(/##(.+?)##/g,'<b>$1</b>').replace(/\n/g,'<br>')}   // **粗體加底線**、##粗體##(照原卷)
function normAns(t){return String(t||"").toLowerCase().replace(/[‘’]/g,"'").replace(/\s+/g," ").replace(/^[\s.,!?;:"'“”]+|[\s.,!?;:"'“”]+$/g,"").trim()}
function itemAnchors(it){return it.n.split("-")}
/* 計分:填充/簡答符合參考答案(含 pairs、alsoFull)或已核對的判分案例(partial)才自動計分;空白依評分原則 0 分;其他非空白答案列待評。多選依封面規則。 */
function gradeFull(rec){
  var p=FP[rec.year].part2,res=[],scored=0,scoredMax=0,pend=[];
  p.items.forEach(function(it){
    if(it.type==="multi"){
      var sel=((rec.multi||{})[it.n]||[]).slice().sort(),n=it.options.length,k=0,detail=[];
      for(var i=0;i<n;i++){var l=L[i],a=sel.indexOf(l)>=0,b=it.key.indexOf(l)>=0;if(a!==b)k++;detail.push({l:l,sel:a,key:b})}
      var sc=sel.length?Math.max(0,it.points*(n-2*k)/n):0;sc=Math.round(sc*100)/100;
      res.push({it:it,id:it.n,label:"第 "+it.n+" 題(多選)",points:it.points,score:sc,status:sel.length?"multi":"blank",sel:sel,k:k,detail:detail});
      scored+=sc;scoredMax+=it.points;
    }else it.blanks.forEach(function(b,bi){
      var a=(rec.fill||{})[b.id]||"",n=normAns(a),st,sc=null;
      function part(o,v){var pp=(o.partial||{})[v];return pp||null}
      function eff(o,v){var pp=part(o,v);return pp&&pp.as?normAns(pp.as):v}   // 官方部分給分的字形,成對比對時視同原字
      function pairOK(v){return it.pairs.some(function(combo){if(normAns(combo[bi])!==v)return false;
        return it.blanks.every(function(o,oi){if(oi===bi)return true;var w=eff(o,normAns((rec.fill||{})[o.id]));return !w||w===normAns(combo[oi])||o.answers.map(normAns).indexOf(w)<0})})}   // 例:兩格都填 health 互相衝突 → 待評
      var ok=b.answers.concat(b.alsoFull||[]).map(normAns).indexOf(n)>=0;if(ok&&it.pairs)ok=pairOK(n);
      var pp=!ok&&n?part(b,n):null;if(pp&&it.pairs&&!pairOK(eff(b,n)))pp=null;
      if(!n){st="blank";sc=0}else if(ok){st="ok";sc=b.points}else if(pp){st="partial";sc=pp.points}else st="pending";
      var r={it:it,b:b,why:pp?pp.why:"",id:b.id,label:"第 "+(it.blanks.length>1&&it.n.indexOf("-")<0?it.n+" 題"+b.label:b.id+" 題")+(it.type==="short"?"(簡答)":"(填充)"),points:b.points,score:sc,status:st,ans:a};
      res.push(r);if(sc!==null){scored+=sc;scoredMax+=b.points}else pend.push(r);
    });
  });
  return {items:res,scored:Math.round(scored*100)/100,scoredMax:scoredMax,pending:pend,pendingPts:pend.reduce(function(a,x){return a+x.points},0)};
}
function blankHtml(year,b,rv){
  if(!rv){var cur=(S&&S.fill&&S.fill[b.id])||"";
    return '<span class="blk"><span class="bl">'+esc(b.label)+'</span><input class="fin" data-f="'+b.id+'" value="'+esc(cur)+'" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" aria-label="第 '+esc(b.id)+' 格作答"></span>'}
  var a=(rv.fill||{})[b.id]||"";return '<span class="blk rv"><span class="bl">'+esc(b.label)+'</span><span class="fans">'+(a?esc(a):'(空白)')+'</span></span>';
}
function judgeHtml(year,it,r){   // 判定區:你的答案、參考答案、判定放在一起(分數沿用 gradeFull,不另判)
  var refs=it.pairs?it.pairs.map(function(c){return c[it.blanks.indexOf(r.b)]}).map(esc).join(" / ")+'<span class="mute">(與另一格成對:'+it.pairs.map(function(c){return c.join("/")}).join(" 或 ")+')</span>':r.b.answers.map(esc).join(" / ")+(r.b.alsoFull?'<span class="mute">(另依大考中心判分案例給滿分:'+r.b.alsoFull.map(esc).join("、")+')</span>':''),
    v=r.status==="ok"?['ok','✔ 正確,'+r.score+' / '+r.points+' 分']:r.status==="partial"?['pend','部分得分,'+r.score+' / '+r.points+' 分(大考中心判分案例:'+esc(r.why)+')']:
      r.status==="blank"?['bad','空白,0 / '+r.points+' 分(評分原則:空白得 0 分)']:['pend','待評(滿分 '+r.points+' 分):和滿分參考答案不同,不直接判錯;字形或拼字錯誤可能得 1 分,需老師判定。'];
  return '<div class="mxjudge '+v[0]+'" id="mj'+year+'-'+r.b.id+'"><p class="mjh">'+esc(r.label)+'</p><dl><dt>你的答案</dt><dd lang="en">'+(r.ans&&normAns(r.ans)?esc(r.ans):'<span class="mute">(空白)</span>')+'</dd><dt>參考答案</dt><dd lang="en">'+refs+'</dd><dt>判定</dt><dd class="mjv">'+v[1]+'</dd></dl></div>';
}
function mixState(r){   // 成績頁、檢討頁共用的狀態字
  if(r.score===null)return ['pend','待評'];if(r.status==="blank")return ['bad','空白'];if(r.score===r.points)return ['ok','正確'];
  if(r.it.type==="multi")return r.score>0?['pend','部分得分'+(r.k?'(錯 '+r.k+' 個選項)':'')]:['bad','未得分(錯 '+r.k+' 個選項)'];
  return r.score>0?['pend','部分得分']:['bad','0 分'];
}
function mixScore(r){return r.score===null?'— / '+r.points+'(不列入分母)':r.score+' / '+r.points}
function itemHtml(year,it,rv,g){
  var ids=itemAnchors(it),h='<div class="q mq" id="q'+year+'-'+ids[0]+'">'+(ids[1]?'<span id="q'+year+'-'+ids[1]+'"></span>':'')+'<p class="stem"><span class="no">'+esc(it.n)+'</span>'+md(it.instr)+'</p>';
  var mine=g?g.items.filter(function(r){return r.it===it}):[];
  if(it.type==="fill"){
    h+=it.lines.map(function(line){return '<p class="fline">'+esc(line).replace(/\{(\w+)\}/g,function(_,id){var b=it.blanks.filter(function(x){return x.id===id})[0];return blankHtml(year,b,rv)})+'</p>'}).join('');
  }else if(it.type==="short"){
    var b=it.blanks[0];
    h+=rv?''
         :'<input class="fin wide" data-f="'+b.id+'" value="'+esc((S&&S.fill&&S.fill[b.id])||"")+'" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" aria-label="第 '+esc(it.n)+' 題作答">';
  }else{
    var sel=rv?(((rv.multi||{})[it.n])||[]):((S&&S.multi&&S.multi[it.n])||[]);
    h+='<div class="opts">'+it.options.map(function(o,i){var l=L[i],on=sel.indexOf(l)>=0,cls="opt mopt";
      if(rv){var k=it.key.indexOf(l)>=0;cls+=on&&k?" ok":on&&!k?" bad":!on&&k?" miss":""}else if(on)cls+=" sel";
      return '<button class="'+cls+'" data-m="'+it.n+'" data-l="'+l+'" aria-pressed="'+on+'"'+(rv?' disabled':'')+'><b>('+l+')</b><span>'+esc(o)+'</span>'+(rv?'<em class="mtag">'+(on&&k?'✔ 選對':on&&!k?'✘ 多選':!on&&k?'✘ 漏選':'')+'</em>':'')+'</button>'}).join('')+'</div>'+
      (rv?'':'<p class="ophint">可複選,點一下勾選,再點一下取消。</p>');
  }
  if(rv&&g){
    mine.forEach(function(r){
      if(r.it.type==="multi")h+=m9Judge(year,it,r)+m9Html(year,it,r.sel||[])
      else h+=judgeHtml(year,it,r)+mxHtml(year,r.b.id)
    });
  }
  return h+'</div>';
}
function mxOf(y){var d=(window.DETAIL||{})[y];return d&&d.mx}
/* 第 49 題判定區:你的選擇、正確選項、漏選、多選、得分(分數沿用 gradeFull,公式不變) */
function m9Judge(year,it,r){
  var key=it.key.split(""),sel=r.sel||[],miss=key.filter(function(l){return sel.indexOf(l)<0}),extra=sel.filter(function(l){return key.indexOf(l)<0}),ms=mixState(r),n=it.options.length,
    ls=function(a,c){return a.length?a.map(function(l){return '<span class="m9tag '+c+'">('+l+')</span>'}).join(' '):'<span class="mute">無</span>'};
  return '<div class="mxjudge m9judge '+ms[0]+'" id="mj'+year+'-'+it.n+'"><p class="mjh">第 '+esc(it.n)+' 題(多選)判定</p><dl>'+
    '<dt>你的選擇</dt><dd>'+(sel.length?sel.map(function(l){return '<span class="m9tag '+(key.indexOf(l)>=0?'ok':'extra')+'">('+l+')</span>'}).join(' '):'<span class="mute">(全未作答)</span>')+'</dd>'+
    '<dt>正確選項</dt><dd>'+ls(key,'key')+'</dd>'+
    '<dt>漏選</dt><dd>'+ls(miss,'miss')+'</dd>'+
    '<dt>多選</dt><dd>'+ls(extra,'extra')+'</dd>'+
    '<dt>本題得分</dt><dd class="mjv">'+ms[1]+','+r.score+' / '+r.points+' 分</dd></dl>'+
    '<p class="mute">'+(r.status==="blank"?'所有選項均未作答,該題以零分計算。':'答錯 '+r.k+' 個選項(漏選 '+miss.length+'、多選 '+extra.length+'),得 '+r.points+'×('+n+'−2×'+r.k+')/'+n+' = '+r.score+' 分。')+'</p>'+
    '<p class="mute">計分規則(試卷封面):'+esc(it.rule)+'</p></div>';
}
function m9Of(y){var d=(window.DETAIL||{})[y];return d&&d.m9}
/* 第 49 題逐選項解析(交卷後):判斷條件 → 每個選項「要選/不選」、你的作答、一句理由、原文位置,可跳回原文標亮 */
function m9Html(year,it,sel){
  var m=m9Of(year);if(!m)return "";var p=FP[year].part2;var wide9=window.matchMedia&&matchMedia("(min-width:900px)").matches;
  var where=function(at){var k=at.split(":");if(k[0]==="intro")return '前言';if(k[0]==="col")return (m.colNames?m.colNames[+k[1]-1]+' 欄':'第 '+k[1]+' 欄')+'第 '+k[2]+' 段';
    var b=(p.boxes||[]).filter(function(x){return (x[0].match(/^\(?([A-Z])[.)]/)||[])[1]===k[1]})[0];return b?b[0].replace(/^\(?([A-Z])[.)]\s*/,'($1) '):'方框 '+k[1]};
  return '<div class="dx mixdx m9"><p class="dxans"><b>第 '+esc(it.n)+' 題逐選項解析</b> <span class="draft">本站說明・草稿・待老師審核</span></p>'+
    '<p class="mixwhy"><b>判斷條件:</b>'+esc(m.cond)+'</p><ol class="m9list">'+it.options.map(function(o,i){var l=L[i],o9=m.opts[l],k=it.key.indexOf(l)>=0,on=sel.indexOf(l)>=0;
      var stc=on&&k?'ok':k?'miss':on?'extra':'skip',stt={ok:'✔ 選對',miss:'✘ 漏選',extra:'✘ 多選',skip:'✔ 正確未選'}[stc];
      return '<li class="'+(k?'pick':'nopick')+' st-'+stc+'" id="mj'+year+'-'+it.n+l+'"><p class="m9head"><b>('+l+') '+esc(o)+'</b> <span class="m9v">'+(k?'正確選項':'錯誤選項')+'</span> <span class="m9tag '+stc+'">'+stt+'</span></p>'+
        '<p class="m9say">'+esc(o9.say)+'</p>'+(o9.infer?'<details class="m9inf"'+(wide9?' open':'')+'><summary class="exh">推論過程('+o9.infer.length+' 步)</summary><ol>'+o9.infer.map(function(t){return '<li>'+esc(t)+'</li>'}).join('')+'</ol></details>':'')+
        (o9.clues.length?'<ul class="m9clues">'+o9.clues.map(function(c){return '<li><small class="dxat">'+esc(where(c.at))+'</small> <q lang="en">'+esc(c.text)+'</q></li>'}).join('')+'</ul><button class="cluego" type="button" data-clue="'+year+'-'+it.n+l+'">看原文依據 ↑</button>':'')+'</li>'}).join('')+'</ol></div>';
}
function mxSeg(year,at,t,render){   // 把原文依據包成 <span class="clue">,按「看原文依據」才標亮
  var mx=mxOf(year),m9=m9Of(year),rs=[],add=function(c,id){if(c.at!==at)return;var a=t.indexOf(c.text);if(a>=0)rs.push({a:a,b:a+c.text.length,id:year+'-'+id})};
  if(mx)Object.keys(mx).forEach(function(id){mx[id].clues.forEach(function(c){add(c,id)})});
  if(m9)Object.keys(m9.opts).forEach(function(l){m9.opts[l].clues.forEach(function(c){add(c,'49'+l)})});   // 第 49 題每個選項的依據,id 例:115-49A
  if(!rs.length)return render(t);
  var cut=[0,t.length];rs.forEach(function(r){cut.push(r.a,r.b)});cut=cut.filter(function(v,i,arr){return arr.indexOf(v)===i}).sort(function(x,y){return x-y});
  var h="";for(var i=0;i<cut.length-1;i++){var a=cut[i],b=cut[i+1],seg=render(t.slice(a,b));if(!seg)continue;
    var on=rs.filter(function(r){return r.a<=a&&r.b>=b});h+=on.length?'<span class="clue" data-clue="'+on.map(function(r){return r.id}).join(' ')+'">'+seg+'</span>':seg}
  return h;
}
function mxHtml(year,id){   // 參考答案 → 看原文依據 → 一句話說明
  var m=(mxOf(year)||{})[id];if(!m)return "";
  var where=function(at){var k=at.split(":");return k[0]==="intro"?'前言':k[0]==="col"?'第 '+k[1]+' 欄第 '+k[2]+' 段':'方框 '+k[1]};
  return '<div class="dx mixdx"><p class="dxans"><b>第 '+esc(id)+' 格的原文依據</b> <span class="draft">本站說明・草稿・待老師審核</span></p>'+
    '<button class="cluego" type="button" data-clue="'+year+'-'+id+'">看原文依據 ↑</button>'+
    '<p class="mixwhy">'+esc(m.why)+'</p>'+
    (m.direct?'<p class="mixform"><b>可直接取自原文</b></p>':'<div class="mixform">'+m.forms.map(function(f){return '<p>'+(f.from===f.to?'可直接取自原文 <b lang="en">'+esc(f.to)+'</b>':'原文怎麼寫 <q lang="en">'+esc(f.from)+'</q> → 答案怎麼寫 <b lang="en">'+esc(f.to)+'</b>')+(f.note?'<span class="mute">('+esc(f.note)+')</span>':'')+'</p>'}).join('')+'</div>')+
    '<ol class="dxclues">'+m.clues.map(function(c){return '<li><small class="dxat">'+where(c.at)+'</small><q lang="en">'+esc(c.text)+'</q><span>'+esc(c.say)+'</span></li>'}).join('')+'</ol></div>';
}
function mixSumHtml(year,g){return '<div class="card mixsum"><b>混合題作答狀態</b>'+g.items.map(function(r){var s=mixState(r);
  return '<div class="mrow"><a href="#" class="mxgo" data-q="'+year+'-'+r.id+'">'+esc(r.label)+'</a><span class="'+s[0]+'">'+s[1]+' · '+mixScore(r)+'</span></div>'}).join('')+'<p class="mute">待評:和滿分參考答案不同,需老師判定,不是答錯。點題號可直接前往。</p></div>'}
function part2Html(year,rv,g){
  var p=FP[year].part2,h='<section class="fullp" id="part2"><div class="sec">'+year+' · '+esc(p.title)+'</div>'+(rv&&g?mixSumHtml(year,g):'')+'<p class="mute">'+esc(p.note)+'</p>'+(p.group?'<p class="glabel"><u>'+esc(p.group)+'</u></p>':'');   // 原卷沒有題組標記的年度(如 112)不顯示
  h+='<div class="passage">'+(p.introImg?'<img class="logo" src="'+p.introImg+'" alt="Refugee Olympic Team 標誌">':'')+p.intro.map(function(x,xi){return '<p>'+(rv?mxSeg(year,'intro:'+(xi+1),x,md):md(x))+'</p>'}).join('')+'</div>';
  if(p.columns)h+='<div class="cols">'+p.columns.map(function(c,ci){return '<div class="passage">'+(p.colImgs?'<img class="colimg" src="'+p.colImgs[ci]+'" alt="'+esc((p.colImgAlts||[])[ci]||"")+'">':'')+c.map(function(x,xi){return '<p>'+(rv?mxSeg(year,'col:'+(ci+1)+':'+(xi+1),x,esc):esc(x))+'</p>'}).join('')+'</div>'}).join('')+'</div>';
  if(p.img)h+='<img class="fig" src="'+p.img+'" alt="'+year+' 學年度混合題附圖(商店位置圖)">';
  var bx=function(b){return rv?mxSeg(year,'box:'+(b[0].match(/^\(?([A-Z])[.)]/)||[])[1],b[1],esc):esc(b[1])};   // 方框代號:A. 或 (A)
  if(p.boxes)h+='<div class="boxes">'+p.boxes.map(function(b){return p.boxLabel==="outside"?'<div><div class="boxlabel">'+esc(b[0])+'</div><div class="passage box"><p>'+bx(b)+'</p></div></div>':'<div class="passage box"><b>'+esc(b[0])+'</b><p>'+bx(b)+'</p></div>'}).join('')+'</div>';
  p.items.forEach(function(it){h+=itemHtml(year,it,rv,g)});
  return h+'</section>';
}
/* ---------- 封面作答注意事項(紙本原文)與網站操作方式(分開顯示) ---------- */
function fracify(t){return esc(t).replace("{FRAC}",'<span class="frac" aria-label="(n−2k)/n"><span>n−2k</span><span>n</span></span>')}
function coverPaper(year){   // 試題本封面:依正式試題本轉錄(核對紀錄見 src-data/fullpaper-checklist.md,來源見 fullpaper.json 的 cover.source)
  var c=(FP[year]||{}).cover;if(!c)return "";
  return '<div class="card papercover"><p class="covtag">紙本試題本封面(依正式試題本轉錄)</p>'+
    '<div class="covhead"><div>'+esc(c.org)+'</div><div>'+esc(c.exam)+'</div><div class="covsub">'+esc(c.subject)+'</div></div>'+
    (c.signature?'<p class="covsign">'+esc(c.signature)+'</p>':'')+
    '<div class="covbox"><p class="covtitle">─作答注意事項─</p><p>'+esc(c.time)+'</p><p>'+esc(c.methodTitle)+'</p><ul>'+c.method.map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ul>'+
    '<p>'+esc(c.scoringTitle)+'</p><ul>'+c.scoring.map(function(x){return '<li>'+fracify(x)+'</li>'}).join('')+'</ul></div></div>';
}
function coverSite(){
  return '<div class="card webnote"><p class="covtag">網站操作方式(本站說明,不是試題本內容)</p><ul>'+
    '<li>全卷共用一個 100 分鐘倒數,時間到會鎖住作答,只能交卷。</li>'+
    '<li>選擇題直接點選選項;第 49 題可複選。填充、簡答在作答欄輸入。</li>'+
    '<li>中譯英與英文作文請寫在紙上,網站不評分;中譯英交卷後可對照本站參考譯文。</li>'+
    '<li>交卷前不顯示答案、翻譯或詳解。</li></ul></div>';
}
function coverHtml(year){   // 作答頁:封面與說明收合,不擋在第 1 題前面;內容不變
  var c=coverPaper(year);if(!c)return "";
  return '<details class="cover covfold" id="cover"><summary>試題本封面與作答注意事項、網站操作方式</summary>'+c+coverSite()+'</details>';
}
/* ---------- 開始前確認(2026-11):進入這一頁不計時、不建立作答;按「開始作答」才寫入開始時間 ---------- */
function mixRange(year){var ns=[];FP[year].part2.items.forEach(function(it){String(it.n).split("-").forEach(function(x){ns.push(+x)})});return [Math.min.apply(null,ns),Math.max.apply(null,ns)]}
function beginExam(mode,year){
  var go=function(){
    var s={year:year,mode:mode,ans:{},fill:{},multi:{},t0:Date.now(),limit:LIMIT,locked:false};
    save("session",s);var back=load("session",null);
    if(back&&back.t0===s.t0&&back.year===year){S=s;location.hash="#quiz";return}
    ask("這個瀏覽器目前無法儲存作答(可能是無痕模式、儲存空間已滿或已停用網站資料)。現在開始的話,重新整理或關閉頁面後,時間與答案都無法接續。仍要開始嗎?","仍要開始",function(){S=s;location.hash="#quiz"});
  };
  var cur=S||loadSession(),issue=storeIssue();
  if(cur)ask("目前有未完成的作答("+cur.year+" 學年度"+(isFull(cur)?"完整原卷":"單選題練習")+"),開始新考卷會捨棄它。確定要開始新考卷嗎?","捨棄並開始",go);
  else if(issue==="corrupt")ask("這個瀏覽器裡有一份未完成的作答紀錄,但內容讀不出來。開始新考卷會覆蓋它。確定要開始嗎?","覆蓋並開始",go);
  else go();
}
function startPage(mode,year){
  var full=mode==="full";
  if(!paper(year)||(full&&!(FP[year]&&FP[year].verified))){location.hash="#home";return}
  var n=allQs(groupsOf(year)).length,hasW=!!(window.WRITING||{})[year],cur=S||loadSession(),mr=full?mixRange(year):null,cover=full?coverPaper(year):"";
  app.innerHTML='<div class="bar"><a class="btn" href="#home">‹ 返回</a><span class="mute">開始前確認</span><span></span></div>'+
    '<h1>'+year+' 學年度 '+(full?'完整原卷':'單選題練習')+'</h1>'+storeNote()+
    (cur?'<div class="card hmrow"><div><b>你有一份未完成的作答:'+cur.year+' 學年度'+(isFull(cur)?' 完整原卷':' 單選題練習')+'</b><p class="mute">已答 '+Object.keys(cur.ans).length+' 題。開始新的試卷會捨棄它。</p></div><a class="btn" href="#quiz">繼續作答</a></div>':'')+
    '<div class="card"><dl class="stfacts"><dt>學年度</dt><dd>'+year+' 學年度學科能力測驗 英文考科</dd>'+
      '<dt>練習模式</dt><dd>'+(full?'完整原卷':'單選題練習')+'</dd>'+
      '<dt>題數</dt><dd>單選 '+n+' 題(第 1–'+n+' 題)'+(full?'+混合題(第 '+mr[0]+'–'+mr[1]+' 題)':'')+'</dd>'+
      '<dt>考試時間</dt><dd>100 分鐘</dd>'+
      (hasW?'<dt>紙筆</dt><dd>中譯英、英文作文寫在紙上,網站不計分</dd>':'')+'</dl></div>'+
    '<div class="card webnote"><p class="covtag">本站操作說明(不是試題本內容)</p><ul>'+
      '<li>按下「開始作答」才開始倒數 100 分鐘。開始後離開、重新整理或關閉頁面,時間仍會繼續;回來時接續剩下的時間和已作答的內容。</li>'+
      '<li>時間到會鎖住作答,只能交卷。</li>'+
      '<li>交卷前不顯示答案、翻譯或詳解。</li>'+
      (full?'<li>選擇題直接點選選項;第 49 題可複選。填充、簡答在作答欄輸入。</li>':'')+
      (hasW?'<li>中譯英與英文作文請寫在紙上;中譯英交卷後可對照本站參考譯文。</li>':'')+
      '<li>作答只存在這個瀏覽器,請不要用無痕模式。</li></ul></div>'+
    (cover?'<details class="card stfold"><summary><b>試題本封面與作答注意事項</b></summary><p class="mute stsrc">依大考中心正式試題本轉錄。</p>'+cover+'</details>'
      :'<p class="mute stnone">'+(full?'':+year>=111?'單選題練習不是完整的試題本,這裡不顯示試題本封面;可從「完整原卷」查看。':'這一年度的試題本封面與作答注意事項尚未收錄,這裡不顯示。')+'</p>')+
    '<button class="btn primary stgo" id="begin">開始作答</button>'+
    '<p class="mute stnone">還沒有開始計時。</p>';
  window.scrollTo(0,0);
  document.getElementById("begin").onclick=function(){beginExam(mode,year)};
}
/* ---------- 作答 ---------- */
function quiz(){
  if(!S){location.hash="#home";return}
  var groups=groupsOf(S.year);V={groups:groups,review:false,qs:allQs(groups)};
  var full=isFull(S);
  document.body.classList.add("quizmode");quizCur=null;
  app.innerHTML='<div class="bar qbar"><span class="qpos"><b id="qcur"></b><small id="prog"></small></span><span id="clock" class="mute"></span><button class="btn primary" id="submit">交卷</button><i class="qprog"><i id="qprogbar"></i></i></div><h1>'+S.year+' 學年度 英文考科'+(full?'(完整原卷)':'')+'</h1>'+
    (full?coverHtml(S.year):'')+paperHtml(groups,false,full?FP[S.year].part1:null)+(full?part2Html(S.year,null)+writingHtml(S.year,true,true):writingHtml(S.year,false,true))+
    '<div class="qdock"><button class="btn" id="qnumbtn" aria-haspopup="dialog">題號</button><span class="qleft mute" id="qleft"></span><span class="qsp"></span><button class="btn qprev" id="qprev">‹ 上一題</button><button class="btn qnext" id="qnext">下一題 ›</button></div>';
  app.onclick=function(ev){
    if(ev.target.closest("#qnumbtn")){qPanel(true);return}
    if(ev.target.closest("#qnext")){qStep(1);return}
    if(ev.target.closest("#qprev")){qStep(-1);return}
    var m=ev.target.closest(".mopt");if(m){if(!m.disabled)toggleMulti(m.dataset.m,m.dataset.l);return}
    var b=ev.target.closest(".opt");if(!b||b.disabled)return;pick(b.dataset.id,b.dataset.l)};
  app.oninput=function(ev){var el=ev.target;if(!el.matches||!el.matches(".fin"))return;
    if(expired()||S.locked){lock();el.value=(S.fill||{})[el.dataset.f]||"";return}   // 到期後不能再改
    S.fill=S.fill||{};S.fill[el.dataset.f]=el.value;persist();prog()};   // 每次輸入立刻存檔,不再等 0.3 秒
  document.getElementById("submit").onclick=submit;
  V.qs.forEach(function(x){refresh(x.id)});prog();tick();
  swBind();
  window.addEventListener("scroll",qOnScroll,{passive:true});qTrack();
  clearInterval(timer);timer=setInterval(tick,1000);
}
function toggleMulti(n,l){
  if(!S||V.review)return;
  if(expired()||S.locked){lock();return}
  S.multi=S.multi||{};var a=S.multi[n]||[],i=a.indexOf(l);if(i>=0)a.splice(i,1);else a.push(l);a.sort();S.multi[n]=a;persist();prog();
  [].forEach.call(document.querySelectorAll('.mopt[data-m="'+n+'"]'),function(b){var on=a.indexOf(b.dataset.l)>=0;b.classList.toggle("sel",on);b.setAttribute("aria-pressed",on)});
}
function pick(id,l){
  if(!S||V.review)return;
  if(expired()||S.locked){lock();return}   // 選答案前重新判斷是否到期
  S.ans[id]=l;persist();refresh(id);quizCur=id;prog();
}
function submit(){
  if(expired())lock();
  var un=V.qs.length-Object.keys(S.ans).length,msg=un>0?"還有 "+un+" 題單選沒作答":"";
  if(isFull(S)){var e=0;FP[S.year].part2.items.forEach(function(it){if(it.type==="multi"){if(!((S.multi||{})[it.n]||[]).length)e++}else it.blanks.forEach(function(b){if(!normAns((S.fill||{})[b.id]))e++})});
    if(e){msg+=(msg?",":"還有 ")+e+" 處混合題空白";un+=e}}
  if(un>0&&!S.locked)ask(msg+",確定要交卷嗎?交卷後不能再修改答案。","確認交卷",finish);
  else if(S.locked)finish();
  else ask("確定要交卷嗎?交卷後不能再修改答案。","確認交卷",finish);
}
function tick(){
  if(!S||!V||V.review)return;
  var c=document.getElementById("clock");if(!c)return;
  if(expired()){lock();return}
  var left=S.t0+S.limit*1000-Date.now();c.textContent="剩 "+fmt(left/1000);swDraw();
}
function lock(){
  var first=!S.locked;swPause();S.locked=true;persist();swDraw();
  var c=document.getElementById("clock");if(c)c.textContent="時間到";
  [].forEach.call(document.querySelectorAll(".opt"),function(b){b.disabled=true});
  [].forEach.call(document.querySelectorAll(".fin"),function(b){b.readOnly=true});
  if(first)notify("時間到!作答已鎖定,請按「交卷」。");
}
function finish(){
  if(!S)return;
  clearInterval(timer);
  var tEnd=Math.min(Date.now(),S.t0+S.limit*1000);   // 用時不超過 100 分鐘
  swPause();
  var rec={sw:(S.sw&&S.sw.acc)||0,year:S.year,mode:S.mode||"mc",fill:S.fill||{},multi:S.multi||{},ans:S.ans,t0:S.t0,tEnd:tEnd,locked:!!(S.locked||expired()),date:new Date().toISOString().slice(0,16).replace("T"," ")};
  var g=grade(rec);
  var hist=load("history",[]);var gf=isFull(rec)?gradeFull(rec):null;hist.unshift({year:rec.year,mode:rec.mode,score:g.right,n:g.n,raw:g.raw,max:g.max,mixed:gf?gf.scored:null,date:rec.date.slice(0,10)});save("history",hist.slice(0,30));
  save("last",rec);save("session",null);S=null;
  location.hash="#result";   // 由 hashchange 觸發 route(),只畫一次
}

/* ---------- 沒有可檢討的紀錄 ---------- */
function lastRec(){var r=load("last",null);return r&&r.ans&&typeof r.ans==="object"&&paper(r.year)?r:null}
function noRecord(){
  var old=load("history",[]).length>0;
  app.innerHTML='<h1>沒有可檢討的作答紀錄</h1><div class="card"><p>'+(old
    ?'這台裝置只有舊版留下的分數,沒有逐題作答,所以不能檢討、朗讀答案或看單字表。請重新作答一份試卷,交卷後就能檢討。'
    :'這個瀏覽器還沒有交卷紀錄。作答並交卷一份試卷後,才能看成績、檢討與單字表。')+
    '</p><p class="mute">成績與作答只存在這個瀏覽器,換裝置或清除網站資料後不會保留。</p><a class="btn primary" href="#home">選擇試卷</a></div>';
}
/* ---------- 計分 ---------- */
function grade(rec){
  var groups=groupsOf(rec.year),r={right:0,wrong:0,blank:0,raw:0,n:0,max:scoreInfo(rec.year).max,by:{},wrongIds:[],blankIds:[]};
  groups.forEach(function(g){var t=r.by[g.name]||(r.by[g.name]={right:0,n:0});
    g.qs.forEach(function(q){var id=g.year+"-"+q.n,a=rec.ans[id];r.n++;t.n++;
      if(!a){r.blank++;r.blankIds.push(id)}
      else if(a===q.ans){r.right++;t.right++;r.raw+=weight(g.year,q.n)}
      else{r.wrong++;r.wrongIds.push(id)}})});
  return r;
}
/* 成績頁(2026-11 改版):單選原始分數為主;單選、混合題、中譯英與作文分開呈現;計分細節與合計收在「分數怎麼算」 */
function paperNote(){return '紙筆作答,網站不計分,也不算 0 分'}
function mixBrief(f){var c={};f.items.forEach(function(r){var s=mixState(r)[1].replace(/\(.*$/,"");c[s]=(c[s]||0)+1});
  return ["正確","部分得分","未得分","0 分","待評","空白"].filter(function(k){return c[k]}).map(function(k){return k+' '+c[k]}).join('・')}
function resultParts(rec,g,f){   // 三個部分各一列,各自標明計分狀態;不加總
  var hasTr=!!(window.WRITING||{})[rec.year],h='<div class="card rsparts"><div class="rsp"><b>單選題<span class="rstag ok">已計分</span></b><span class="rsv">'+g.raw+' / '+g.max+'</span></div>';
  if(f){var np=f.pending.length,ns=f.items.length-np;
    h+='<div class="rsp"><b>混合題'+(ns?'<span class="rstag ok">已計分 '+ns+' 題</span>':'')+(np?'<span class="rstag pend">待評 '+np+' 題</span>':'')+'</b><span class="rsv">'+(ns?f.scored+' / '+f.scoredMax:'—')+'</span>'+
      '<span class="rsd">'+(np?'待評:'+f.pending.map(function(x){return esc(x.label)}).join('、')+',滿分合計 '+f.pendingPts+' 分,還沒有計分,也不在這一列的分母裡;需要老師判定。 ':'')+
      '<a href="#review-all" id="gomix">看混合題('+mixBrief(f)+') ›</a></span></div>';
  }else if(+rec.year>=111)h+='<div class="rsp"><b>混合題<span class="rstag none">此模式未收錄</span></b><span class="rsv mute">—</span><span class="rsd">單選題練習不含第貳部分混合題;要作答請從首頁選「完整原卷」。</span></div>';
  h+='<div class="rsp"><b>中譯英、作文<span class="rstag none">未計分</span></b><span class="rsv mute">—</span><span class="rsd">'+paperNote()+'。'+(hasTr?' <a href="#review-all" id="gotrans">對照中譯英參考譯文 ›</a>':'')+'</span></div>';
  return h+'</div>';
}
function resultHow(rec,g,f,si,used){   // 收合區:配分、混合題逐題得分與規則、紙筆項目、已判定部分的得分、用時
  var h='<details class="card rshow"><summary>分數怎麼算</summary>'+
    '<h4>單選題</h4><p>依官方配分的單選題原始分數('+si.txt+'),滿分 '+g.max+' 分。</p>';
  if(f){h+='<h4>第貳部分 混合題(10 分)</h4>';
    f.items.forEach(function(r){var s=mixState(r);h+='<div class="mrow"><span>'+esc(r.label)+'</span><span><span class="'+s[0]+'">'+s[1]+'</span> · '+mixScore(r)+'</span></div>'});
    h+='<p class="mute">填充、簡答:符合參考答案或已核對的判分案例,會自動計分。空白依評分原則 0 分;其他非空白答案列為待評。第 49 題的算式在檢討頁該題的判定區。</p>';
    if(f.pending.length)h+='<p><b>待人工評閱:'+f.pending.length+' 題,滿分合計 '+f.pendingPts+' 分(尚未計分)</b></p>'+f.pending.map(function(p){return '<div class="mrow"><span>'+esc(p.label)+'(你的答案:'+esc(p.ans)+')</span><span class="pend">滿分 '+p.points+' 分・待評</span></div>'}).join('')+'<p class="mute">這裡列的是題目滿分,不是你已得到的分數;待評題不列入分母。</p>';
  }else if(+rec.year>=111)h+='<h4>混合題</h4><p>此模式未收錄第貳部分混合題。</p>';
  h+='<h4>中譯英、英文作文</h4><div class="mrow"><span>中譯英(8 分)</span><span class="pend">紙筆作答,網站不計分;可對照參考譯文</span></div><div class="mrow"><span>英文作文(20 分)</span><span class="pend">紙筆作答,網站未評分</span></div><p class="mute">不列入網站分數,也不算 0 分。</p>';
  if(f)h+='<div class="rssum"><div class="mrow total"><span>網站已判定部分的得分</span><span>'+(Math.round((g.raw+f.scored)*100)/100)+' / '+(g.max+f.scoredMax)+'</span></div>'+
    '<p class="mute">= 單選 '+g.raw+' / '+g.max+' + 混合題已判定的部分 '+f.scored+' / '+f.scoredMax+'。這只是網站已判定部分的得分,不是整卷總分,也不是學測級分;'+(f.pending.length?'待評題、':'')+'中譯英與作文都沒有算進去。</p></div>';
  else h+='<p class="mute">網站只顯示已計分部分(單選題)的得分與滿分,不是整卷總分,也不是學測級分。</p>';
  return h+'<p class="mute">用時 '+fmt(used)+(rec.locked?'(時間到,作答已鎖定)':'')+(rec.sw?' · 非選擇題碼錶 '+fmt(rec.sw/1000)+'(只供參考)':'')+'</p></details>';
}
function result(){
  var rec=lastRec();if(!rec){noRecord();return}
  var g=grade(rec),si=scoreInfo(rec.year),used=(rec.tEnd-rec.t0)/1000,full=isFull(rec),f=full?gradeFull(rec):null,one=full?'單選':'';
  var cta=g.wrong?'<a class="btn primary rscta" href="#review-wrong">檢討'+one+'答錯的 '+g.wrong+' 題</a>'
    :g.blank?'<a class="btn primary rscta" href="#review-blank">看'+one+'未作答的 '+g.blank+' 題</a>'
    :'<a class="btn primary rscta" href="#review-all">檢討全部題目</a>';
  var h='<h1>'+rec.year+' 學年度 成績'+(full?'(完整原卷)':'')+'</h1>'+
    '<div class="card rshero"><div class="rslab">單選原始分數</div><div class="rsscore">'+g.raw+'<small> / '+g.max+' 分</small></div>'+
    '<div class="rschips"><span class="ok">答對 '+g.right+' / '+g.n+' 題</span><span class="bad">答錯 '+g.wrong+'</span><span>未作答 '+g.blank+'</span></div>'+
    '<p class="mute">只含單選題,不是整卷分數,也不是級分。</p></div>'+cta+
    resultParts(rec,g,f)+
    '<div class="card rssecs"><b>單選各大題</b>'+Object.keys(g.by).map(function(k){var t=g.by[k];return '<div class="rsbar"><span>'+k+'</span><span class="rstrack"><i style="width:'+(t.n?Math.round(t.right*100/t.n):0)+'%"></i></span><span>'+t.right+' / '+t.n+'</span></div>'}).join('')+'</div>'+
    resultHow(rec,g,f,si,used)+
    '<div class="card rslinks">'+
    (g.wrong&&g.blank?'<a href="#review-blank"><span>'+one+'未作答的 '+g.blank+' 題</span><span>›</span></a>':'')+
    (g.wrong&&g.blank?'<a href="#review-miss"><span>'+one+'答錯與未作答一起看('+(g.wrong+g.blank)+' 題)</span><span>›</span></a>':'')+
    (g.wrong||g.blank?'<a href="#review-all"><span>全部題目</span><span>›</span></a>':'')+
    '<a href="#vocab"><span>本卷單字表</span><span>›</span></a><a href="#home"><span>回首頁</span><span>›</span></a></div>';
  app.innerHTML=h+donateHtml();window.scrollTo(0,0);
  var gt=document.getElementById("gotrans");if(gt)gt.onclick=function(){pendingSec="trans"};
  var gm=document.getElementById("gomix");if(gm)gm.onclick=function(){pendingSec="part2"};   // 沿用「檢討全部題目」,進去後捲到該段
}

/* ---------- 檢討 ---------- */
var FILTERS={"review-all":"全部題目","review-wrong":"答錯","review-blank":"未作答","review-miss":"答錯與未作答"};
function review(name){
  var rec=lastRec();if(!rec){noRecord();return}
  var g=grade(rec),keep=null;
  if(name==="review-wrong")keep=g.wrongIds;else if(name==="review-blank")keep=g.blankIds;else if(name==="review-miss")keep=g.wrongIds.concat(g.blankIds);
  var set={};if(keep)keep.forEach(function(i){set[i]=1});
  var groups=groupsOf(rec.year).map(function(x){return Object.assign({},x,{qs:x.qs.filter(function(q){return !keep||set[x.year+"-"+q.n]})})}).filter(function(x){return x.qs.length});
  S=null;V={groups:groups,review:true,qs:allQs(groups),ans:rec.ans};
  var total=g.n,mx=0;groupsOf(rec.year).forEach(function(x){x.qs.forEach(function(q){if(q.n>mx)mx=q.n})});
  if(isFull(rec))FP[rec.year].part2.items.forEach(function(it){itemAnchors(it).forEach(function(n){if(+n>mx)mx=+n})});
  var full=isFull(rec),sp=full?'單選':'',hasTr=!!(window.WRITING||{})[rec.year];
  var tab=function(h,t,n){var on=h===name;return '<a class="chip rvtab'+(on?' on':'')+'" href="#'+h+'" aria-current="'+(on?'page':'false')+'">'+t+(n===''?'':' '+n)+'</a>'};
  var tabs=tab("review-wrong",sp+"答錯",g.wrong)+tab("review-blank",sp+"未作答",g.blank)+
    (name==="review-miss"?tab("review-miss",sp+"答錯與未作答",g.wrong+g.blank):'')+
    (full?'<button type="button" class="chip rvtab" data-sec="part2">混合題</button>':'')+
    (hasTr?'<button type="button" class="chip rvtab" data-sec="trans">中譯英</button>':'')+
    tab("review-all","全部",'');
  document.body.classList.add("rvmode");document.body.classList.toggle("rvfilter",!!keep);
  app.innerHTML='<div class="bar"><a class="btn" href="#result">‹ 成績</a><span class="mute">'+rec.year+' 學年度 檢討</span><button type="button" class="btn" id="rvtools" aria-haspopup="dialog">工具</button></div>'+
    '<nav class="rvtabs" aria-label="檢討範圍">'+tabs+'</nav>'+
    '<p class="rvdraft">'+rvNote(rec.year)+'</p>'+
    '<div class="rvpanel" id="rvpanel" role="dialog" aria-modal="true" aria-label="工具"><div class="rvsheet rtools">'+
      '<div class="qshead"><b>工具</b><span class="mute"></span><button type="button" class="btn" data-rvclose="1">關閉</button></div>'+
      '<h3>朗讀設定</h3>'+voiceBarHtml()+
      '<h3>跳到題號</h3><form id="jump" class="jump" novalidate><label for="jumpn" class="vh">題號</label><input id="jumpn" type="text" inputmode="numeric" autocomplete="off" maxlength="4" placeholder="1–'+mx+'"><button class="btn" type="submit">前往</button></form>'+
      '<h3>其他</h3><div class="row">'+
        (full?'<button type="button" class="btn" data-sec="p1">單選題開頭</button>':'')+
        (g.wrong&&g.blank?'<a class="btn" href="#review-miss">'+sp+'答錯與未作答一起看('+(g.wrong+g.blank)+')</a>':'')+
        '<a class="btn" href="#vocab">本卷單字表</a><a class="btn" href="#home">回首頁</a></div></div></div>'+
    (V.qs.length?paperHtml(groups,true,isFull(rec)?FP[rec.year].part1:null,!!keep):'<p class="mute">這個篩選沒有題目('+FILTERS[name]+' 0 題)。</p>')+(name==="review-all"?(isFull(rec)?part2Html(rec.year,rec,gradeFull(rec))+writingHtml(rec.year,true,false):writingHtml(rec.year,false,false)):'');
  if(keep)V.qs.forEach(function(x,i){var box=document.getElementById("q"+x.id);if(box&&x.g._ctx)box.insertAdjacentHTML("afterbegin",ctxHtml(x.g,x.q,x.g._fp));if(box)box.insertAdjacentHTML("afterbegin",'<div class="rvmeta"><span>'+esc(x.g.name)+'</span><span>'+(i+1)+' / '+V.qs.length+'</span></div>')});
  var rvPanel=function(open){var pn=document.getElementById("rvpanel");if(!pn)return;pn.classList.toggle("open",open);
    if(open){document.addEventListener("keydown",rvKey);var c=pn.querySelector("[data-rvclose]");if(c)c.focus({preventScroll:true})}
    else{document.removeEventListener("keydown",rvKey);var tb=document.getElementById("rvtools");if(tb)tb.focus({preventScroll:true})}};
  rvKey.close=function(){rvPanel(false)};
  document.body.classList.toggle("noev",evHidden());
  app.onclick=function(ev){var ns=ev.target.closest("[data-sec]"),mg=ev.target.closest(".mxgo"),pn=document.getElementById("rvpanel");
    if(ev.target.closest("#rvtools")){rvPanel(true);return}
    var cf=ev.target.closest(".ctxfull");if(cf){var fpd=document.getElementById(cf.dataset.fp);if(fpd){fpd.open=true;fpd.scrollIntoView({block:"start"})}return}
    if(ev.target.closest("[data-rvclose]")||ev.target===pn){rvPanel(false);return}
    if(pn&&pn.classList.contains("open")&&ns)rvPanel(false);
    if(ns||mg){ev.preventDefault();var k=ns?ns.dataset.sec:null,el=ns?document.getElementById(k):document.getElementById("mj"+mg.dataset.q)||document.getElementById("q"+mg.dataset.q);
      if(el){el.scrollIntoView({block:"start"});if(mg){el.classList.add("flash");setTimeout(function(){el.classList.remove("flash")},1800)}}else if(ns){pendingSec=k;location.hash="#review-all"}return}   // 不在目前篩選的區塊:切到全部再捲過去
    if(evClick(ev)||clueClick(ev))return;speechClick(ev)};
  document.body.onclick=function(ev){if(ev.target.closest(".clueback"))clueClick(ev)};   // 「回到第 N 題」按鈕放在 body 上
  document.getElementById("jump").onsubmit=function(ev){
    ev.preventDefault();var raw=document.getElementById("jumpn").value.trim().replace(/[０-９]/g,function(c){return String.fromCharCode(c.charCodeAt(0)-65248)}),n=/^\d+$/.test(raw)?Number(raw):NaN;   // 只接受純數字,小數、科學記號、正負號、空白都擋下
    if(!(n>=1&&n<=mx)){notify("請輸入 1 到 "+mx+" 的整數題號");return}
    var id=rec.year+"-"+n;
    rvPanel(false);
    if(document.getElementById("q"+id))goQ(id);
    else{pendingJump=id;notify("第 "+n+" 題不在目前的篩選中,已切換到全部");location.hash="#review-all"}
  };
  try{initVoiceBar()}catch(e){}
  V.qs.forEach(function(x){refresh(x.id)});
  window.scrollTo(0,0);   // 從成績頁或篩選切換進來,一律從檢討頁首開始,不沿用前一頁的捲動位置
  if(pendingJump){var pj=pendingJump;pendingJump=null;goQ(pj)}
  if(pendingSec){var ps=document.getElementById(pendingSec);pendingSec=null;if(ps){ps.scrollIntoView({block:"start"});setTimeout(function(){ps.scrollIntoView({block:"start"})},400)}}   // 圖片載入後版面可能下移,再對一次
}
var pendingJump=null,pendingSec=null;
function rvKey(e){if(e.key==="Escape"&&rvKey.close)rvKey.close()}
function goQ(id){var el=document.getElementById("q"+id);if(!el)return;el.scrollIntoView({block:"start",behavior:"auto"});el.classList.add("flash");setTimeout(function(){el.classList.remove("flash")},1800)}
function refresh(id){
  var q=findQ(id),a=(V.review?V.ans:S.ans)[id],box=document.getElementById("q"+id);
  if(!box)return;
  [].forEach.call(box.querySelectorAll(".opt"),function(b){
    var l=b.dataset.l;b.className="opt"+(!V.review&&a===l?" sel":"")+(V.review&&l===q.ans?" ok":"")+(V.review&&a===l&&l!==q.ans?" bad":"");
    b.disabled=V.review||!!(S&&S.locked);
    if(V.review){var t=l===q.ans&&a===l?"你的答案・正確":l===q.ans?"正確答案":a===l?"你的答案":"",o=b.querySelector(".otag");if(o)o.remove();
      if(t){if(b.parentNode.classList.contains("letters")){b.title=t;b.setAttribute("aria-label","選項 "+l+","+t)}else{b.insertAdjacentHTML("beforeend",'<em class="otag">'+t+'</em>');if(b.querySelector("img"))b.classList.add("imgopt")}}}});   // 圖片選項:標籤另起一行,不擠壓圖片
  if(V.review){
    var ex=document.getElementById("ex"+id);if(ex&&!ex.innerHTML)ex.innerHTML=exHtml(id,q);
    var fb=document.getElementById("fb"+id);
    fb.className="fb "+(a===q.ans?"ok":"bad");
    fb.textContent=a===q.ans?"✔ 答對了":"✘ "+(a?"你選 "+a+",":"未作答,")+"正確答案 "+q.ans;
  }
  var bl=document.querySelector('.blank[data-b="'+id+'"]');
  if(bl){bl.textContent=a||q.n;bl.className="blank"+(a?" set":"")}
}
/* ---------- 作答頁:題目清單、進度、目前題號、題號面板(2026-11)。只讀作答狀態,不含答案或對錯 ---------- */
var quizCur=null,qRaf=0,qNav=null;   // qNav:按鈕跳題進行中,捲動途中不改目前題號
function quizItems(){   // 單選每題一項;混合題每個題號一項(111 年第 47 題的 A、B 兩格合成一項)
  var a=V.qs.map(function(x){return {id:x.id,n:String(x.q.n),mix:false,st:S.ans[x.id]?"done":"none"}});
  if(isFull(S))FP[S.year].part2.items.forEach(function(it){
    if(it.type==="multi"){a.push({id:S.year+"-"+it.n,n:String(it.n),mix:true,st:((S.multi||{})[it.n]||[]).length?"done":"none"});return}
    var by={},order=[];it.blanks.forEach(function(b){var n=String(parseInt(b.id,10));if(!by[n]){by[n]=[];order.push(n)}by[n].push(normAns((S.fill||{})[b.id])?1:0)});
    order.forEach(function(n){var f=by[n].reduce(function(x,y){return x+y},0);a.push({id:S.year+"-"+n,n:n,mix:true,st:f===by[n].length?"done":f?"part":"none"})})});
  return a;
}
function prog(){
  var e=document.getElementById("prog");if(!e||!S||!V||V.review)return;
  var it=quizItems(),done=it.filter(function(x){return x.st==="done"}).length,bar=document.getElementById("qprogbar"),left=document.getElementById("qleft");
  e.textContent="已答 "+done+" / "+it.length;
  if(bar)bar.style.width=(it.length?Math.round(done*100/it.length):0)+"%";
  if(left)left.textContent=done<it.length?"未答 "+(it.length-done)+" 題":"都作答了";
  qShowCur(it);if(document.querySelector(".qpanel"))qPanel(true);
}
function qShowCur(it){var c=document.getElementById("qcur");if(!c)return;it=it||quizItems();var x=it.filter(function(i){return i.id===quizCur})[0]||it[0];if(x){quizCur=x.id;c.textContent="第 "+x.n+" 題"}}
function qCard(id){var el=document.getElementById("q"+id);return el?(el.closest(".q")||el):null}
function qTrack(){   // 目前題號=工具列下方第一個還看得到的題目;同一張卡片裡的題號(例如第 47、48 題)不互相覆蓋
  qRaf=0;if(!S||!V||V.review)return;
  var bar=document.querySelector(".qbar"),top=(bar?bar.getBoundingClientRect().bottom:0)+8;
  if(qNav){var t=document.getElementById("q"+qNav.id),y=t?t.getBoundingClientRect().top:0;
    if(t&&Math.abs(y-top)>90&&Date.now()-qNav.at<1500){qRaf=requestAnimationFrame(qTrack);return}
    qNav=null}
  var it=quizItems(),cur=null;
  for(var i=0;i<it.length;i++){var c=qCard(it[i].id);if(c&&c.getBoundingClientRect().bottom>top){cur=it[i].id;break}}
  if(cur&&cur!==quizCur&&qCard(cur)!==qCard(quizCur)){quizCur=cur;qShowCur(it);if(document.querySelector(".qpanel"))qPanel(true)}
}
function qOnScroll(){if(!qRaf)qRaf=requestAnimationFrame(qTrack)}
function qGo(id,smooth){var el=document.getElementById("q"+id);if(!el)return;quizCur=id;qNav={id:id,at:Date.now()};qShowCur();
  el.scrollIntoView({block:"start",behavior:smooth&&!(window.matchMedia&&matchMedia("(prefers-reduced-motion:reduce)").matches)?"smooth":"auto"});qOnScroll()}
function qStep(d){var it=quizItems(),i=0;for(var k=0;k<it.length;k++)if(it[k].id===quizCur)i=k;
  i=Math.max(0,Math.min(it.length-1,i+d));qGo(it[i].id,true)}
function qPanelKey(e){if(e.key==="Escape")qPanel(false)}
function qPanel(open){
  var old=document.querySelector(".qpanel"),was=!!old;if(old)old.remove();document.removeEventListener("keydown",qPanelKey);
  if(!open||!S||!V||V.review){if(was){var nb=document.getElementById("qnumbtn");if(nb)nb.focus({preventScroll:true})}return}
  var it=quizItems(),mc=it.filter(function(x){return !x.mix}),mx=it.filter(function(x){return x.mix}),done=it.filter(function(x){return x.st==="done"}).length,part=it.filter(function(x){return x.st==="part"}).length;
  var cell=function(x){return '<button class="gq '+x.st+(x.id===quizCur?' cur':'')+'" data-go="'+x.id+'" aria-label="第 '+x.n+' 題,'+(x.st==="done"?'已作答':x.st==="part"?'部分作答':'未作答')+(x.id===quizCur?',目前題號':'')+'">'+x.n+'</button>'};
  var p=document.createElement("div");p.className="qpanel";p.setAttribute("role","dialog");p.setAttribute("aria-modal","true");p.setAttribute("aria-label","題號");
  p.innerHTML='<div class="qsheet"><div class="qshead"><b>題號</b><span class="mute">已作答 '+done+'・未作答 '+(it.length-done-part)+(part?'・部分作答 '+part:'')+'</span><button class="btn qclose" data-close="1" aria-label="關閉題號面板">關閉</button></div>'+
    '<p class="gh">'+(mx.length?'單選 第 1–'+mc.length+' 題':'第 1–'+mc.length+' 題')+'</p><div class="grid">'+mc.map(cell).join('')+'</div>'+
    (mx.length?'<p class="gh">混合題 第 '+mx[0].n+'–'+mx[mx.length-1].n+' 題</p><div class="grid">'+mx.map(cell).join('')+'</div>':'')+
    '<div class="glegend"><span><i class="done"></i>已作答</span><span><i></i>未作答</span>'+(mx.length?'<span><i class="part"></i>部分作答</span>':'')+'<span><i class="cur"></i>目前題號</span></div>'+
    '<p class="mute gnote">點題號可跳到那一題。這裡只顯示有沒有作答,交卷後才會看到對錯。</p>'+
    (document.getElementById("cover")?'<button class="btn ginfo" data-info="1">試題本封面與作答說明</button>':'')+'</div>';
  p.onclick=function(ev){
    if(ev.target===p||ev.target.closest("[data-close]")){qPanel(false);return}
    if(ev.target.closest("[data-info]")){qPanel(false);var c=document.getElementById("cover");if(c){c.open=true;c.scrollIntoView({block:"start"})}return}
    var g=ev.target.closest("[data-go]");if(g){var id=g.dataset.go;qPanel(false);qGo(id)}};
  document.body.appendChild(p);document.addEventListener("keydown",qPanelKey);
  if(!was){var f=p.querySelector(".gq.cur")||p.querySelector(".qclose");if(f)f.focus({preventScroll:true})}
}
function exHtml(id,q){
  var p=id.split("-"),e=(window.EXPLAIN||{})[p[0]],x=e&&e[p[1]];
  var vocab=function(){return x&&x.vocab&&x.vocab.length?'<p class="mute">'+x.vocab.map(function(v){return '<button class="sp w" data-w="'+esc(v[0])+'">🔊 <b>'+esc(v[0])+'</b></button> '+esc(v[1])}).join(' ・ ')+'</p>':''};
  if(dxOf(p[0],p[1])){var K=(window.DETAIL[p[0]]||{}).kv,kv=(K===1||(K&&K.indexOf&&K.indexOf(+p[1])>=0))&&vocab();   // 有分步驟詳解:原簡解的單字表收合放在下方
    return dxHtml(p[0],p[1],mineWhy(p,q,x))+(kv?'<details class="ex dxwords"><summary>本題單字</summary>'+kv+'</details>':'')}
  if(!x)return '<div class="mute">此題詳解尚未提供</div>';
  var mine=V&&V.review&&V.ans[id],mo=mine&&mine!==q.ans&&x.opts&&x.opts[mine]?mine:"",keys=x.opts?Object.keys(x.opts).filter(function(k){return k!==mo}):[];
  var h='<div class="dx exlead"><div class="dxans"><b>正解 ('+esc(q.ans)+')</b>'+String(x.key).split("\n").map(function(t){return '<span>'+esc(t)+'</span>'}).join('')+'</div>'+
    (mo?'<p class="dxmine"><b>你選擇 ('+mo+'):</b>'+esc(x.opts[mo])+'</p>':'')+'</div>'+
    '<details class="ex"><summary>'+(mo?'其他選項與補充':'各選項與補充')+' <span class="draft">草稿・待老師審核</span></summary>';
  if(keys.length)h+='<ul>'+keys.map(function(k){return '<li><b>'+k+(k===q.ans?' ✔':'')+'</b> '+esc(x.opts[k])+'</li>'}).join('')+'</ul>';
  if(x.patterns&&x.patterns.length)h+='<p class="exh">句型</p>'+x.patterns.map(function(t){return '<p class="exblk">'+esc(t)+'</p>'}).join('');
  if(x.grammar)h+='<p class="exh">文法說明</p><p class="exblk">'+esc(x.grammar)+'</p>';
  if(x.zh)h+='<p class="exh">全句中譯</p><p>'+esc(x.zh)+'</p>';
  h+=vocab();
  return h+'</details>';
}

/* ---------- 中譯英/作文 單項練習:獨立倒數,紙筆作答 ---------- */
var WT=null;   // 計時器
function wtKey(y,k){return y+"-"+k}
function wtState(key,def){var all=load("wtimer",{});return all[key]||{min:def,start:null,done:null}}
function wtSave(key,st){var all=load("wtimer",{});all[key]=st;save("wtimer",all)}
function practicePage(kind,year){
  var w=(window.WRITING||{})[year];if(!w){location.hash="#home";return}
  var def=kind==="t"?10:30,key=wtKey(year,kind),name=kind==="t"?"中譯英":"英文作文";
  app.innerHTML='<p><a class="btn" href="#home">回首頁</a></p><h1>'+year+' 學年度 '+name+' 單項練習</h1>'+
    '<div class="card timerbox"><div class="wtclock" id="wtclock" aria-live="polite"></div>'+
    '<div class="row wtctl"><label for="wmin">練習時間</label><input id="wmin" type="number" inputmode="numeric" min="1" max="180" step="1"> 分鐘'+
    '<button class="btn primary" id="wstart">開始計時</button><button class="btn" id="wdone">完成練習</button><button class="btn" id="wreset">重新計時</button></div></div>'+
    '<p class="papernote">'+PAPER_NOTE+'</p><div class="sec">'+year+' · '+esc(w.partTitle)+'</div>'+(kind==="t"?transBlock(w):essayBlock(w,year));
  var minEl=document.getElementById("wmin"),warned=false;
  function draw(){
    var st=wtState(key,def),c=document.getElementById("wtclock");if(!c)return;
    minEl.value=st.min;minEl.disabled=!!st.start;
    document.getElementById("wstart").disabled=!!st.start;document.getElementById("wdone").disabled=!st.start||!!st.done;document.getElementById("wreset").disabled=!st.start;
    if(!st.start){c.textContent="尚未開始 · "+st.min+" 分鐘";c.className="wtclock"}
    else if(st.done){c.textContent="已完成 · 用時 "+fmt(Math.min(st.done-st.start,st.min*60000)/1000);c.className="wtclock done"}
    else{var left=st.start+st.min*60000-Date.now();
      if(left>0){c.textContent="剩 "+fmt(left/1000);c.className="wtclock run"}
      else{c.textContent="時間到";c.className="wtclock up";if(!warned){warned=true;notify("時間到!")}}}
  }
  minEl.onchange=function(){var st=wtState(key,def);if(st.start)return;var v=parseInt(minEl.value,10);if(!(v>=1&&v<=180)){notify("請輸入 1 到 180 分鐘");minEl.value=st.min;return}st.min=v;wtSave(key,st);draw()};
  document.getElementById("wstart").onclick=function(){var st=wtState(key,def);if(st.start)return;minEl.onchange();st=wtState(key,def);st.start=Date.now();st.done=null;wtSave(key,st);warned=false;draw()};
  document.getElementById("wdone").onclick=function(){var st=wtState(key,def);if(!st.start||st.done)return;st.done=Date.now();wtSave(key,st);draw()};
  document.getElementById("wreset").onclick=function(){ask("重新計時會清除這次的倒數,確定嗎?","重新計時",function(){var st=wtState(key,def);st.start=null;st.done=null;wtSave(key,st);warned=false;draw()})};
  draw();clearInterval(WT);WT=setInterval(draw,1000);practicePage.draw=draw;
}

/* ---------- 單字表 ---------- */
function vocabPage(){
  var rec=lastRec();if(!rec){noRecord();return}
  var ex=(window.EXPLAIN||{})[rec.year]||{},seen={},rows=[];
  Object.keys(ex).sort(function(a,b){return a-b}).forEach(function(n){(ex[n].vocab||[]).forEach(function(v){var k=v[0].toLowerCase()+"|"+v[1];if(!seen[k]){seen[k]=1;rows.push([v[0],v[1],n])}})});
  app.innerHTML='<h1>'+rec.year+' 學年度 單字表</h1><p class="mute">共 '+rows.length+' 個(草稿・待老師審核),點 🔊 聽發音。</p><p><a class="btn" href="#result">返回成績</a></p>'+voiceBarHtml()+'<div class="card vocab">'+
    rows.map(function(r){return '<div class="vrow"><button class="sp w" data-w="'+esc(r[0])+'">🔊</button><b>'+esc(r[0])+'</b><span>'+esc(r[1])+'</span><small class="mute">第 '+r[2]+' 題</small></div>'}).join('')+'</div>';
  try{initVoiceBar()}catch(e){}
  app.onclick=function(ev){speechClick(ev)};
}

/* ---------- 路由 ---------- */
function route(){
  var tt=document.getElementById("toast");if(tt)tt.remove();   // 上一頁的提示不帶到下一頁
  var cb=document.querySelector(".clueback");if(cb)cb.remove();document.body.classList.remove("hasback","cluefocus");document.body.onclick=null;
  stopSpeak();closeModal();clearInterval(timer);clearInterval(WT);practicePage.draw=null;app.onclick=null;app.oninput=null;V=null;
  document.body.classList.remove("quizmode","rvmode","rvfilter");document.removeEventListener("keydown",rvKey);window.removeEventListener("scroll",qOnScroll);var qp=document.querySelector(".qpanel");if(qp)qp.remove();document.removeEventListener("keydown",qPanelKey);
  var hs=location.hash.replace(/^#\/?/,"");
  if(hs==="quiz"){S=S||loadSession();quiz()}
  else if(hs==="result")result();
  else if(FILTERS[hs])review(hs);
  else if(hs==="vocab")vocabPage();
  else if(/^w[te]-\d{3}$/.test(hs))practicePage(hs[1],hs.slice(3));
  else if(/^start-(mc|full)-\d{3}$/.test(hs)){S=loadSession();startPage(hs.split("-")[1],hs.split("-")[2])}
  else{S=loadSession();home()}
}
["visibilitychange","focus","pageshow"].forEach(function(ev){(ev==="visibilitychange"?document:window).addEventListener(ev,function(){if(V&&!V.review)tick();if(practicePage.draw)practicePage.draw()})});
window.addEventListener("hashchange",route);
S=loadSession();route();
})();
