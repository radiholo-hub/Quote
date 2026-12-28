"""Score Rescue 瀏覽器測試的共用設定。

做法：把 index.html 複製成 .test-index.html，並在主程式最後掛上 window.__t，
讓測試能直接讀寫內部狀態（S、題庫、抽題與計分函式）。Supabase 由假伺服器代替，
查詢方式和真實 Supabase 相同（select().eq().maybeSingle()），付費與否由測試指定。
"""
import os
import pathlib
import re

import pytest
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]          # score-rescue/
SRC = ROOT / 'index.html'
TEST_PAGE = ROOT / '.test-index.html'                      # 放在同一層，音檔等相對路徑才找得到

# 12/28：需要「同一個瀏覽器、多個分頁共用 localStorage」的測試改用本機 HTTP 網址開頁。
# 原因（12/28 查證）：用 file:// 開頁時，Chromium 在機器忙碌時，前一頁寫入的 localStorage 有時下一頁讀不到
# （單一 CPU 重現 12 次失敗 5 次；同樣步驟改用 http://127.0.0.1 12 次全過），造成假伺服器設定讀不到、測試卡住。
# 正式網站是 https，跨分頁共用 localStorage 和這裡的 http 行為相同。只在本機 127.0.0.1 提供 score-rescue/，不連外。
_HTTP = {}


def http_url(path):
    """回傳 score-rescue/ 底下檔案的本機 HTTP 網址（第一次呼叫時啟動伺服器，整個測試期間共用）。"""
    if 'base' not in _HTTP:
        import functools
        import http.server
        import threading
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
        handler.log_message = lambda *a: None
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        _HTTP['base'] = 'http://127.0.0.1:%d/' % srv.server_address[1]
    return _HTTP['base'] + pathlib.Path(path).resolve().relative_to(ROOT).as_posix()
AUDIO_TOOL = ROOT.parent / 'tools' / 'make_score_rescue_audio.py'

EXPOSE = [
    'S', 'BANK', 'PBANK', 'TBANK', 'RBANK', 'TAGS', 'LET', 'EXAM_STEMS',
    'readingItem', 'srHash', 'analyze', 'prep', 'pickFor', 'seenReviewList', 'wrongReviewList',
    'drawDiag', 'retestMix', 'finishDiag', 'tagState', 'tagLevel', 'freshLeft', 'chFreshList',
    'canChallenge', 'startPlanDay', 'startMore', 'startMoreReview',
    'startChallenge', 'startFreeMore', 'showScore', 'renderPlan', 'planRanked', 'doneCount',
    'runQuiz', 'applyBlob', 'backupBlob', 'fetchPaid', 'fallbackUntil', 'refreshPrices', 'save', 'show', 'go', 'examAllowed', 'coveredDays', 'LV_V0',
    'examBegin', 'examSubmit', 'examRenderCurrent', 'examStartScreen', 'examRenderReview', 'examFull', 'loadPaidExams', 'EXAM1_P5_TEXTS', 'EXAM1_P6', 'EXAM1_P7', 'EXAM2_P5_TEXTS', 'EXAM2_P7',
    # 第二批（12/26）：30 天路線付費題目
    'PLAN_PH_BANK', 'PLAN_PH_RB', 'mergePaidPlan', 'clearPaidPlan', 'loadPaidPlan', 'planReady', 'rbOk', 'pickReadingFor', 'readingPlanList',
    'hasWrongToReview', 'recheckPaid', 'startPlanDay', 'coveredDays',
    # 12/26 學習紀錄隔離與付費會員介面
    'openModal', 'diagSlots', 'renderResult', 'storeKey', 'retestMix',
    # 12/27 第四階段修正
    'clearPaidExams', 'unlockRecheck', 'insertProgress', 'speak', 'speakPaid', 'clearPaidAudio',
]

# 第二批（12/26）：30 天路線付費題目的測試用內容（不是正式題目）：依公開頁佔位的題號、分類、難度、閱讀技巧產生，
# 合併方式與網站下載 plan.json 後相同（mergePaidPlan），並標記為已載入。正式題目只在私有 plan.json，不進公開 GitHub。
SYN_PLAN_JS = """()=>{const t=__t,d={v:1,rows:{},reading:{}};
  Object.keys(t.PLAN_PH_BANK).forEach(i=>{const p=t.PLAN_PH_BANK[i];
    d.rows[i]=[p.tag,'Reserved item '+i+' takes the ___ option.',['right'+i,'other'+i+'a','other'+i+'b','other'+i+'c'],0,null,'測試詳解 '+i,p.lv,'測試中譯',null,null,null,null,1]});
  Object.keys(t.PLAN_PH_RB).forEach(i=>{const p=t.PLAN_PH_RB[i];
    d.reading[i]={skill:p.skill,passages:[{heading:'Notice',body:'Test passage '+i+'. Staff will meet at noon.',translation:'測試文章'}],q:'Test question '+i+'?',o:['A'+i,'B'+i,'C'+i,'D'+i],a:0,explain:'測試詳解',ev:[]}});
  t.mergePaidPlan(d);t.setPaidPlanOk();return d}"""

# 假 Supabase：登入中的使用者 a@b.c；window.__SB_PAID 決定付費名單裡有沒有他。
# 另可在 STUB 前面加上 window.__SBK={...} 指定（test_paid_fallback.py 每次載入時由 Python 寫入）：
#   paid（覆蓋 __SB_PAID）、paidUsers（付費帳號 id 清單，依查詢送出當下的登入帳號判斷）、
#   delays（付費查詢依序延遲的毫秒數，用完為止）、fail（查詢失敗的資料表，例如 ["paid_users"]）、user（null 表示沒有登入；或 {id,email}）、
#   paidRow（付費時 paid_users 回傳的那一列，例如 {email, permanent:false, ends_at}）、products（上架商品清單）。
#   回應內容在查詢送出當下決定，延遲只影響抵達時間。
# 和真實的登入程式一樣，登入資料存在 localStorage 的 sb-…-auth-token；登出時刪除並通知 SIGNED_OUT。
SB_TOKEN_KEY = 'sb-uzesrnvtbplloqqgmhcl-auth-token'
STUB = """window.supabase={createClient:()=>{
  const K=()=>window.__SBK||{};
  const fail=t=>(K().fail||[]).indexOf(t)>=0;
  const user=()=>{const k=K();return 'user' in k?k.user:{email:'a@b.c',id:'1'}};
  let cur=null;
  const paid=()=>{const k=K();return 'paidUsers' in k?k.paidUsers.indexOf(cur&&cur.id)>=0:'paid' in k?k.paid:!!window.__SB_PAID};
  // 預設商品＝正式環境現況（只有永久方案上架）；測試可用 products 覆寫
  const LEGACY_PRODUCTS=[{code:'toeic_full',kind:'permanent',title:'英文助攻隊 多益完整方案',price:499,days:null,sort:30}];
  const q=t=>{const v=fail(t)?{data:null,error:{message:'fail'}}:({data:t==='paid_users'?(paid()?[K().paidRow||{email:'a@b.c'}]:[]):t==='products'?(K().products||LEGACY_PRODUCTS):[],error:null});
    const d=t==='paid_users'?((K().delays||[]).shift()||0):t==='products'?(K().productsDelay||0):0;   // productsDelay：模擬商品資料讀取很慢
    const p=d?new Promise(ok=>setTimeout(()=>ok(v),d)):Promise.resolve(v);p.eq=function(){return this};
    p.maybeSingle=async()=>fail(t)?{data:null,error:{message:'fail'}}:{data:null,error:null};return p};
  let cb=null;
  return{auth:{getSession:async()=>{const u=user();cur=u;if(u)localStorage.setItem('%s',JSON.stringify({user:u}));return {data:{session:u?{user:u,access_token:'test-token'}:null}}},
    onAuthStateChange:f=>{cb=f;window.__sbEmit=(ev,s)=>{cur=(s&&s.user)||null;cb&&cb(ev,s)};return {data:{subscription:{unsubscribe(){}}}}},
    signInWithOtp:async()=>({}),signOut:async()=>{localStorage.removeItem('%s');cur=null;cb&&cb('SIGNED_OUT',null);return {}}},
    storage:{from:b=>({download:async p=>{const f=(K().files||{})[p];console.log('__dl:'+b+'/'+p);
      return (cur&&paid()&&b==='lessons'&&f!=null)?{data:new Blob([f]),error:null}:{data:null,error:{message:'not allowed'}}}})},
    from:t=>({select:()=>q(t),insert:async row=>{console.log('__ins:'+(row&&row.name));return {error:null}},upsert:async()=>fail(t)?{error:{message:'fail'}}:{error:null}})}}};
(function(){const of=window.fetch.bind(window);window.fetch=async(u,o)=>{const m=String(u).match(/[/]functions[/]v1[/]paid-content[?]f=([^&]+)/);if(!m)return of(u,o);
  const K=()=>window.__SBK||{};const f=decodeURIComponent(m[1]);console.log('__dl:paid-content/'+f);
  const auth=((o||{}).headers||{}).Authorization||'';const k=K();const u0='user' in k?k.user:{email:'a@b.c',id:'1'};
  const paid='paidUsers' in k?k.paidUsers.indexOf(u0&&u0.id)>=0:'paid' in k?k.paid:!!window.__SB_PAID;
  const h={'Content-Type':'application/json','Cache-Control':'private, no-store'};
  if(!u0||!/^Bearer /.test(auth))return new Response('{"error":"login_required"}',{status:401,headers:h});
  if(!paid)return new Response('{"error":"not_paid"}',{status:403,headers:h});
  const body=(k.files||{})[f];return body==null?new Response('{"error":"unavailable"}',{status:404,headers:h}):new Response(body,{status:200,headers:h})}})();""" % (SB_TOKEN_KEY, SB_TOKEN_KEY)



# 測試與驗收截圖一律使用虛構的銀行資料，不在測試頁、截圖與執行紀錄出現真實帳號（12/26 Lo 指示 A3）
FAKE_BANK, FAKE_ACCT = '000　測試銀行（虛構）', '000000123456'
_PAY_RE = re.compile(r"(bank:')([^']*)(',\s*acct:')(\d+)(')")


def fake_pay_info(s):
    """把頁面 PAY_INFO 的銀行與帳號換成虛構值；找不到 PAY_INFO 時原樣回傳。"""
    return _PAY_RE.sub(lambda m: m.group(1) + FAKE_BANK + m.group(3) + FAKE_ACCT + m.group(5), s, count=1)


def real_acct():
    m = _PAY_RE.search(SRC.read_text(encoding='utf-8'))
    return m.group(4) if m else None


def _build_test_page():
    s = fake_pay_info(SRC.read_text(encoding='utf-8'))
    i = s.rindex('})();\n</script>')
    hook = 'window.__t={' + ','.join(sorted(set(EXPOSE), key=EXPOSE.index)) + ',getR:()=>R,setR:v=>{R=v},getEX:()=>EX,paidExamsState:()=>paidExams,paidPlanState:()=>paidPlan,setPaidPlanOk:()=>{paidPlan=\'ok\'},paidUntilV:()=>paidUntil,paidViaV:()=>paidVia};\n'
    TEST_PAGE.write_text(s[:i] + hook + s[i:], encoding='utf-8')


@pytest.fixture(scope='session')
def browser():
    _build_test_page()
    exe = os.environ.get('CHROMIUM_PATH') or ('/opt/pw-browsers/chromium' if os.path.exists('/opt/pw-browsers/chromium') else None)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        yield b
        b.close()
    TEST_PAGE.unlink(missing_ok=True)


class App:
    """一個已載入網站的分頁，附常用操作。"""

    def __init__(self, page):
        self.page = page
        self.errors = []
        page.on('pageerror', lambda e: self.errors.append(str(e)))

    def js(self, expr, arg=None):
        return self.page.evaluate(expr, arg) if arg is not None else self.page.evaluate(expr)

    def setup(self, level=2, paid=False, wrongs=True, days_done=None, diag_skip_tag=None):
        """建立一份診斷結果與乾淨的學習紀錄。wrongs=True 時診斷題全錯（會有錯題可回顧）。"""
        self.js("""([level,paid,wrongs,dd,skip])=>{const t=__t,S=t.S;
          S.level=level;S.seen={};S.plog=[];S.extra={};S.readSeen={};S.freeMore=null;S.retests={};S.bonusReview=false;
          const qs=t.PBANK.filter((q,i)=>i%15===0&&q.tag!==skip).slice(0,30);
          S.diag={qs:qs,ans:qs.map(q=>wrongs?(q.a+1)%4:q.a),times:qs.map(()=>20),unsure:[],level:level};
          S.res=t.analyze(S.diag);S.res.at=1;S.planOrder=S.res.ranked.map(x=>x.t);S.first={x:1};
          S.daysDone=dd||{};S.paid=paid}""", [level, paid, wrongs, {str(k): v for k, v in (days_done or {}).items()}, diag_skip_tag])
        if paid:   # 第二批（12/26）：付費會員的網站會載入 30 天路線付費題目（plan.json）；測試用佔位的分類與難度產生的測試題目，等同載入成功
            self.js(SYN_PLAN_JS)

    def mark_seen(self, tag, lv, keep):
        """把某類某難度的日常題，除了前 keep 題以外都標為做過。"""
        self.js("([t,lv,k])=>__t.PBANK.filter(q=>q.tag===t&&q.lv===lv).slice(k).forEach(q=>__t.S.seen[q.id]=1)", [tag, lv, keep])

    def quiz(self):
        return self.js("()=>{const R=__t.getR();return R?{title:R.title,ids:R.list.map(q=>q.id),lv:R.list.map(q=>__t.BANK[q.id]?__t.BANK[q.id].lv:0),"
                       "tags:R.list.map(q=>q.tag),seen:R.list.map(q=>!!__t.S.seen[q.id]),n:R.list.length}:null}")

    def play(self, n_right=None, count=None):
        """實際點選作答：前 n_right 題答對、其餘答錯；count 指定只做幾題（模擬中途離開）。"""
        total = self.js("__t.getR().list.length")
        for i in range(total if count is None else count):
            a = self.js("()=>{const R=__t.getR();return R.list[R.i].a}")
            right = n_right is None or i < n_right
            self.page.locator('#qOpts .opt').nth(a if right else (a + 1) % 4).click()
            self.page.click('#nextBtn')

    def finish_direct(self, correct=True):
        """不經畫面，直接以全對（或全錯）結束目前的練習。"""
        self.js("c=>{const r=__t.getR();r.list.forEach(q=>__t.S.seen[q.id]=Date.now());r.ans=r.list.map(q=>c?q.a:(q.a+1)%4);__t.setR(null);r.onDone(r)}", correct)

    def score(self, tag, day, label='完成'):
        self.js("([t,d,l])=>__t.showScore({list:[],ans:[]},l,{tag:t,day:d})", [tag, day, label])

    def box(self):
        loc = self.page.locator('.sc-more')
        return loc.inner_text() if loc.count() else ''

    def count(self, sel):
        return self.page.locator(sel).count()

    def text(self, sel):
        return self.page.locator(sel).inner_text()

    def progress(self):
        return self.js("()=>JSON.stringify({dd:__t.S.daysDone,dayDone:__t.S.dayDone,done:__t.doneCount(),ret:__t.S.retests,first:__t.S.first,resAt:__t.S.res.at})")


@pytest.fixture
def open_app(browser):
    """open_app(paid=False, width=390)：開一個新分頁並載入網站。paid 決定假伺服器回覆的付費狀態。"""
    pages = []

    def _open(paid=False, width=390, height=900, init=None):
        ctx = browser.new_context(viewport={'width': width, 'height': height})
        ctx.add_init_script('window.__SB_PAID=%s;' % ('true' if paid else 'false'))
        if init:
            ctx.add_init_script(init)
        ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB))
        page = ctx.new_page()
        app = App(page)
        page.goto(TEST_PAGE.as_uri())
        page.wait_for_function('window.__t&&window.__t.S')
        page.wait_for_timeout(300)
        pages.append((ctx, app))
        return app

    yield _open
    for ctx, app in pages:
        errs = list(app.errors)
        ctx.close()
        assert not errs, '頁面錯誤：%s' % errs


@pytest.fixture
def app(open_app):
    return open_app()


# ---------- 完整方案課程（第 4～7 課）：登入＋付費＋私有儲存空間的假伺服器 ----------
# 課程內容不在公開儲存庫，測試從 score-rescue/private/lN.js 讀（由 tools/split_paid.py 產生；沒有就略過內容測試）。
# window.__GATE = {user: {email,id} 或 null, paid: true/false, files: {'l4.js': '…'}}
#   - paid_users 查詢：付費才回傳自己那一列（和 RLS 一樣）
#   - storage 下載／限時網址：沒付費就回錯誤（和儲存桶規則一樣）
PRIVATE = ROOT / 'private'
GATE_STUB = r"""window.__ins=window.__ins||[];window.__gateLog=[];window.supabase={createClient:function(){
  var G=function(){return window.__GATE||{}};
  var user=function(){var g=G();return 'user' in g?g.user:{email:'paid@example.com',id:'u1'}};
  var cb=null;
  return {
    from:function(t){return {
      insert:function(row){window.__ins.push([t,row.name]);return Promise.resolve({error:null})},
      select:function(){window.__gateLog.push('select:'+t);var u=user();
        return Promise.resolve({data:(t==='paid_users'&&u&&G().paid)?[{email:u.email}]:[],error:null})}}},
    auth:{
      getSession:function(){var u=user();return Promise.resolve({data:{session:u?{user:u,access_token:'test-token'}:null}})},
      onAuthStateChange:function(f){cb=f;window.__gateEmit=function(ev,s){if(s)window.__GATE.user=s.user;cb&&cb(ev,s)};return {data:{subscription:{unsubscribe:function(){}}}}},
      signInWithOtp:function(o){window.__gateLog.push('otp:'+o.email+'>'+o.options.emailRedirectTo);return Promise.resolve({error:null})},
      signOut:function(){window.__GATE.user=null;window.__gateLog.push('signout');return Promise.resolve({error:null})}},
    storage:{from:function(b){return {
      download:function(p){window.__gateLog.push('download:'+b+'/'+p);var u=user(),f=(G().files||{})[p];
        if(!u||!G().paid||b!=='lessons')return Promise.resolve({data:null,error:{message:'not allowed'}});
        if(f==null)return Promise.resolve({data:null,error:{message:'not found'}});
        return Promise.resolve({data:new Blob([f]),error:null})},
      createSignedUrl:function(p){window.__gateLog.push('sign:'+b+'/'+p);var u=user();
        if(!u||!G().paid)return Promise.resolve({data:null,error:{message:'not allowed'}});
        return Promise.resolve({data:{signedUrl:'https://signed.test/'+b+'/'+p+'?token=t'},error:null})}}}}
  };
}};
/* 付費內容改由 Edge Function paid-content 提供：伺服器每次即時判定（沒登入 401、沒付費 403） */
(function(){var of=window.fetch.bind(window);window.fetch=function(u,o){var m=String(u).match(/[/]functions[/]v1[/]paid-content[?]f=([^&]+)(&mode=ticket)?/);if(!m)return of(u,o);
  var G=window.__GATE||{},f=decodeURIComponent(m[1]),ticket=!!m[2],u0='user' in G?G.user:{email:'paid@example.com',id:'u1'};
  window.__gateLog.push((ticket?'ticket:':'download:')+'paid-content/'+f);
  var h={'Content-Type':'application/json','Cache-Control':'private, no-store'};
  var auth=((o||{}).headers||{}).Authorization||'';
  if(!u0||!/^Bearer /.test(auth))return Promise.resolve(new Response('{"error":"login_required"}',{status:401,headers:h}));
  if(!G.paid)return Promise.resolve(new Response('{"error":"not_paid"}',{status:403,headers:h}));
  if(ticket)return Promise.resolve(new Response(JSON.stringify({url:'https://fn.test/paid-content?f='+f+'&t=x'}),{status:200,headers:h}));
  var body=(G.files||{})[f];
  return Promise.resolve(body==null?new Response('{"error":"unavailable"}',{status:404,headers:h}):new Response(body,{status:200,headers:h}))}})();"""


def private_files():
    return {p.name: p.read_text(encoding='utf-8') for p in PRIVATE.glob('l[4-7].js')}


def gate_init(user='paid', paid=True, files=None):
    """add_init_script 用：設定 window.__GATE。user='paid' 表示預設的登入帳號；None 表示沒登入。"""
    import json
    u = {'email': 'paid@example.com', 'id': 'u1'} if user == 'paid' else user
    return 'window.__GATE=%s;' % json.dumps({'user': u, 'paid': paid, 'files': private_files() if files is None else files})


need_private = pytest.mark.skipif(not (PRIVATE / 'l7.js').exists(),
                                  reason='沒有 private/ 課程內容（公開儲存庫不含第 4～7 課，請先執行 tools/split_paid.py）')


# ---------- 事件只在正式站寫入（EV_HOST）----------
# 測試用 file:// 開頁面，預設把每個瀏覽器環境標成測試（window.__EV_TEST=true），事件照常送到假的 Supabase；
# 要測「非正式站不寫入」時，在之後的 init script 設 window.__EV_TEST=false。
from playwright.sync_api import Browser as _Browser
_orig_new_context = _Browser.new_context


def _new_context_ev(self, *a, **k):
    ctx = _orig_new_context(self, *a, **k)
    ctx.add_init_script('if(window.__EV_TEST===undefined)window.__EV_TEST=true;')
    return ctx


_Browser.new_context = _new_context_ev
