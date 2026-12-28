"""12/26 Lo 核准的修正：學習紀錄依帳號隔離（第一優先）與付費會員介面（第二優先），以及 Day 30 重測的抽題容量。

假伺服器沿用 conftest.STUB，另外加上：
  - progress 表：window.__SBK.cloud = {帳號id: 進度}，讀取依查詢的帳號回傳；upsert 會寫入並記錄在 window.__ups。
    progressDelay（毫秒）可讓讀取晚到，用來測試同步途中切換帳號。
  - entitlements 表：window.__SBK.ents = [...]（自己帳號的權益紀錄），用來分辨到期與退款。
"""
import json
from datetime import datetime, timedelta, timezone

import pytest

from conftest import STUB, SB_TOKEN_KEY, TEST_PAGE, SYN_PLAN_JS

KEY = 'scoreRescue.v2'

STUB2 = STUB.replace(
    "p.maybeSingle=async()=>fail(t)?{data:null,error:{message:'fail'}}:{data:null,error:null};return p};",
    "let eqv=null;p.eq=function(c,v){if(c==='user_id')eqv=v;return this};"
    "p.maybeSingle=async()=>{const d0=t==='progress'?(K().progressDelay||0):0;if(d0)await new Promise(ok=>setTimeout(ok,d0));"
    "if(fail(t))return {data:null,error:{message:'fail'}};"
    "if(t==='progress'){const c=(K().cloud||{})[eqv];return {data:c?{data:c}:null,error:null}}return {data:null,error:null}};return p};"
).replace(
    "t==='products'?(K().products||LEGACY_PRODUCTS):[]",
    "t==='products'?(K().products||LEGACY_PRODUCTS):t==='entitlements'?(K().ents||[]):[]"
).replace(
    "upsert:async()=>fail(t)?{error:{message:'fail'}}:{error:null}",
    "upsert:async row=>{if(fail(t))return {error:{message:'fail'}};window.__ups=window.__ups||[];window.__ups.push(row);"
    "if(t==='progress'){const k=window.__SBK||(window.__SBK={});k.cloud=k.cloud||{};k.cloud[row.user_id]=row.data}return {error:null}}"
)
assert STUB2.count('progressDelay') == 1 and STUB2.count("K().ents") == 1 and STUB2.count('window.__ups.push') == 1

# 12/27：progress 改為「只新增、不覆蓋」寫入（insert）。假伺服器照資料庫主鍵的行為：該帳號已有雲端紀錄就回 23505，不覆蓋；
# 寫入成功同樣記在 window.__ups 與 cloud。raceCloud：模擬另一台裝置剛好在這次寫入前先存入（用來測同時寫入）。
STUB2 = STUB2.replace(
    "insert:async row=>{console.log('__ins:'+(row&&row.name));return {error:null}}",
    "insert:async row=>{if(t==='progress'){if(fail(t))return {error:{message:'fail'}};const k=window.__SBK||(window.__SBK={});k.cloud=k.cloud||{};"
    "if(k.raceCloud&&!k.cloud[row.user_id]){k.cloud[row.user_id]=k.raceCloud;window.__raced=(window.__raced||0)+1}"
    "if(k.cloud[row.user_id])return {error:{code:'23505',message:'duplicate key'},status:409};"
    "window.__ups=window.__ups||[];window.__ups.push(row);k.cloud[row.user_id]=row.data;return {error:null,status:201}}"
    "console.log('__ins:'+(row&&row.name));return {error:null}}"
).replace(
    "getSession:async()=>{const u=user();",
    "getSession:async()=>{if(K().sessDelay)await new Promise(ok=>setTimeout(ok,K().sessDelay));const u=user();"
).replace(
    "const body=(k.files||{})[f];return body==null",
    "if(k.examDelay)await new Promise(ok=>setTimeout(ok,k.examDelay));const body=(k.files||{})[f];return body==null"
)
assert STUB2.count("k.raceCloud") == 2 and STUB2.count('sessDelay') == 2 and STUB2.count('examDelay') == 2

LB_PLANS = [{'code': 'toeic_90', 'kind': 'period', 'title': 'Score Rescue 多益救分計畫', 'price': 499, 'days': 90, 'sort': 10}]
A = {'email': 'a@b.c', 'id': '1'}
B = {'email': 'b@b.c', 'id': '2'}
C = {'email': 'c@b.c', 'id': '3'}


def _iso(days=0):
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


@pytest.fixture
def opn(browser):
    made = []

    def _open(sbk=None, ctx=None, init=None, width=390):
        c = ctx
        if c is None:
            c = browser.new_context(viewport={'width': width, 'height': 844})
            made.append(c)
            c.add_init_script('window.__SBK=window.__SBK||%s;' % json.dumps(sbk if sbk is not None else {}))
            if init:
                c.add_init_script(init)
            c.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB2))
        p = c.new_page()
        p.errors = []
        p.on('pageerror', lambda e: p.errors.append(str(e)))
        p.on('dialog', lambda d: d.accept())
        p.goto(TEST_PAGE.as_uri())
        p.wait_for_function('window.__t&&window.__t.S')
        p.wait_for_timeout(400)
        return p
    yield _open
    for c in made:
        c.close()


def days(p):
    return p.evaluate('()=>Object.keys(__t.S.daysDone||{}).sort((a,b)=>a-b).map(Number)')


RES_JS = """()=>{const t=__t,S=t.S;if(S.res)return;const qs=t.PBANK.filter((q,i)=>i%15===0).slice(0,30);
  S.diag={qs:qs,ans:qs.map(q=>(q.a+1)%4),times:qs.map(()=>20),unsure:[],level:2};S.res=t.analyze(S.diag);S.res.at=1;S.planOrder=S.res.ranked.map(x=>x.t)}"""


def mark(p, ds):
    """建立診斷結果（網站只在有診斷結果時讀回完成天數）並標記完成的天數後存檔。"""
    p.evaluate(RES_JS)
    p.evaluate("ds=>{ds.forEach(d=>{__t.S.daysDone[d]=true});__t.save()}", ds)


def stored(p, key):
    return p.evaluate("k=>JSON.parse(localStorage.getItem(k)||'null')", key)


def login(p, u):
    p.evaluate("u=>{window.__SBK.user=u;window.__sbEmit('SIGNED_IN',{user:u})}", u)
    p.wait_for_timeout(250)


def logout(p):
    p.evaluate("()=>{window.__SBK.user=null;window.__sbEmit('SIGNED_OUT',null)}")
    p.wait_for_timeout(250)


def uploads(p):
    return p.evaluate("()=>(window.__ups||[]).map(r=>({u:r.user_id,d:Object.keys((r.data&&r.data.daysDone)||{}).map(Number)}))")


# ---------------- 第一優先：學習紀錄隔離 ----------------

def test_a_b_a_each_account_keeps_only_its_own_records(opn):
    """A→B→A：每個帳號只看到自己的紀錄；切換不清空別的帳號；本機各存一份。"""
    p = opn({'user': A})
    mark(p, [1, 2])
    login(p, B)
    assert days(p) == []                                     # B 看不到 A 的紀錄
    mark(p, [1])
    login(p, A)
    assert days(p) == [1, 2]                                 # 回到 A：A 的紀錄完整
    assert sorted(map(int, stored(p, KEY + '.u.1')['daysDone'])) == [1, 2]
    assert sorted(map(int, stored(p, KEY + '.u.2')['daysDone'])) == [1]
    assert stored(p, KEY + '.u.1')['owner'] == '1' and stored(p, KEY + '.u.2')['owner'] == '2'
    assert not p.errors


def test_previous_account_is_never_uploaded_to_new_account(opn):
    """前一個帳號的紀錄不會自動上傳到新帳號（新帳號雲端沒有紀錄時也一樣）。"""
    p = opn({'user': A})
    mark(p, [1, 2, 3])
    p.wait_for_timeout(1800)                                  # A 的進度照常同步到 A
    login(p, B)
    p.wait_for_timeout(1800)
    ups = uploads(p)
    assert all(u['u'] == '1' for u in ups if u['d']), ups     # 有內容的上傳都只到 A
    assert not any(u['u'] == '2' for u in ups), ups           # B 沒有任何上傳
    assert p.evaluate("()=>document.getElementById('adoptBox').hidden")   # 也不會把 A 的紀錄當成訪客紀錄來詢問


def test_logout_shows_guest_records_and_member_records_come_back(opn):
    """登出：畫面換成訪客紀錄（不帶走會員紀錄），會員紀錄留在帳號；重新登入接回。"""
    p = opn({'user': None})
    mark(p, [1])                                              # 訪客自己的紀錄
    login(p, C)
    p.click('[data-act="adoptNo"]')                           # 不是 C 的：不存
    assert days(p) == []
    mark(p, [1, 2, 3, 4])
    logout(p)
    assert days(p) == [1]                                     # 回到訪客紀錄，不是 C 的 4 天
    login(p, C)
    assert days(p) == [1, 2, 3, 4]
    assert not p.errors


def test_reload_keeps_the_logged_in_accounts_records(opn):
    """重新整理：直接讀目前登入帳號自己的紀錄。"""
    p = opn({'user': A})
    mark(p, [1, 2])
    p.reload()
    p.wait_for_function('window.__t&&window.__t.S')
    p.wait_for_timeout(400)
    assert days(p) == [1, 2] and p.evaluate('__t.storeKey()') == KEY + '.u.1'


def test_guest_records_are_saved_to_account_only_after_confirmation(opn):
    """訪客登入：雲端確定沒有紀錄才詢問；確認後才存入並上傳，訪客紀錄移走。"""
    p = opn({'user': None})
    mark(p, [1, 2])
    login(p, C)
    p.wait_for_selector('#adoptBox:not([hidden])')
    assert '完成 2 天' in p.inner_text('#adoptBox') and 'c@b.c' in p.inner_text('#adoptBox')
    assert days(p) == [] and not any(u['u'] == '3' for u in uploads(p))   # 確認前沒有存入、沒有上傳
    p.click('[data-act="adoptYes"]')
    p.wait_for_timeout(400)
    assert days(p) == [1, 2]
    assert stored(p, KEY) is None                                          # 訪客紀錄已移到帳號
    assert any(u['u'] == '3' and u['d'] == [1, 2] for u in uploads(p))
    logout(p)
    assert days(p) == []                                                   # 之後的訪客畫面不再看到這份紀錄


def test_guest_records_never_overwrite_existing_cloud_progress(opn):
    """帳號雲端已有進度：不詢問、不覆蓋，以雲端為準；訪客紀錄保留在訪客。"""
    cloud = {'3': {'v': 1, 'savedAt': 5, 'daysDone': {'1': True, '2': True, '3': True, '4': True, '5': True}}}
    p = opn({'user': None, 'cloud': cloud})
    mark(p, [1])
    login(p, C)
    p.wait_for_timeout(400)
    assert p.evaluate("()=>document.getElementById('adoptBox').hidden")
    assert days(p) == [1, 2, 3, 4, 5]
    assert not any(u['u'] == '3' for u in uploads(p))
    assert sorted(map(int, stored(p, KEY)['daysDone'])) == [1]


def test_declined_guest_records_are_not_asked_again_for_that_account(opn):
    p = opn({'user': None})
    mark(p, [1])
    login(p, C)
    p.click('[data-act="adoptNo"]')
    logout(p)
    login(p, C)
    p.wait_for_timeout(300)
    assert p.evaluate("()=>document.getElementById('adoptBox').hidden") and days(p) == []


def _real_blob(opn, ds):
    """在訪客頁用網站本身產生一份真實格式的紀錄（含診斷結果）。"""
    g = opn({'user': None})
    mark(g, ds)
    return stored(g, KEY)


def test_legacy_records_of_a_logged_in_member_are_kept_once(opn):
    """升級前（紀錄未分帳號）登入中的會員：舊紀錄移到該帳號，不清空其他 localStorage。"""
    blob = _real_blob(opn, [1, 2])
    blob.pop('owner', None)                                    # 升級前的紀錄沒有 owner
    init = ("if(!sessionStorage.getItem('__s')){sessionStorage.setItem('__s','1');localStorage.setItem('%s',%s);"
            "localStorage.setItem('%s',JSON.stringify({user:{id:'1',email:'a@b.c'}}));localStorage.setItem('sr_pos_done_1','1')}"
            % (KEY, json.dumps(json.dumps(blob)), SB_TOKEN_KEY))
    p = opn({'user': A}, init=init)
    assert days(p) == [1, 2]
    assert stored(p, KEY) is None and stored(p, KEY + '.u.1')['owner'] == '1'
    assert p.evaluate("localStorage.getItem('sr_pos_done_1')") == '1'
    login(p, B)
    assert days(p) == []                                      # 換成別的帳號不會拿到這份舊紀錄


def test_new_style_guest_records_are_never_claimed_automatically(opn):
    blob = _real_blob(opn, [1])
    assert blob['owner'] == 'guest'
    init = ("if(!sessionStorage.getItem('__s')){sessionStorage.setItem('__s','1');localStorage.setItem('%s',%s);"
            "localStorage.setItem('%s',JSON.stringify({user:{id:'1',email:'a@b.c'}}))}" % (KEY, json.dumps(json.dumps(blob)), SB_TOKEN_KEY))
    p = opn({'user': A}, init=init)
    assert days(p) == [] and stored(p, KEY)['owner'] == 'guest'


def test_switch_during_sync_never_writes_old_accounts_cloud_into_new_account(opn):
    """同步途中切換帳號：前一個帳號晚到的雲端進度丟棄，不寫進新帳號。"""
    blob = {'v': 1, 'savedAt': 9e12, 'diag': None, 'res': None, 'daysDone': {str(d): True for d in range(1, 11)}}
    p = opn({'user': None})
    p.evaluate(RES_JS)
    res = p.evaluate("()=>({diag:__t.S.diag,res:__t.S.res})")
    blob.update(res)
    p.evaluate("()=>{__t.S.diag=null;__t.S.res=null}")
    p.evaluate("b=>{window.__SBK.cloud={'1':b};window.__SBK.progressDelay=1500}", blob)
    login(p, A)                                               # A 的雲端進度 1.5 秒後才到
    login(p, B)                                               # 還沒到就換成 B
    p.wait_for_timeout(2200)
    assert days(p) == [] and stored(p, KEY + '.u.2') is None
    login(p, A)
    p.wait_for_timeout(2000)
    assert days(p) == list(range(1, 11))                      # 回到 A 才接上 A 的雲端進度


def test_other_tab_switching_account_switches_records_here(opn, browser):
    """多分頁：另一個分頁換成別的帳號，這個分頁跟著換成那個帳號的紀錄。"""
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    ctx.add_init_script('window.__SBK=window.__SBK||%s;' % json.dumps({'user': A}))
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB2))
    try:
        a, b = opn(ctx=ctx), opn(ctx=ctx)
        mark(b, [1, 2])
        b.evaluate("u=>{window.__SBK.user=u}", B)
        a.evaluate("([k,u])=>{window.__SBK.user=u;localStorage.setItem(k,JSON.stringify({user:u}))}", [SB_TOKEN_KEY, B])
        b.wait_for_function("__t.storeKey()==='%s.u.2'" % KEY, timeout=5000)
        assert days(b) == []
        a.evaluate("([k,u])=>{window.__SBK.user=u;localStorage.setItem(k,JSON.stringify({user:u}))}", [SB_TOKEN_KEY, A])
        b.evaluate("u=>{window.__SBK.user=u}", A)
        b.wait_for_function("__t.storeKey()==='%s.u.1'" % KEY, timeout=5000)
        assert days(b) == [1, 2]
    finally:
        ctx.close()


def test_same_account_other_tab_progress_shows_here(opn, browser):
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    ctx.add_init_script('window.__SBK=window.__SBK||%s;' % json.dumps({'user': A}))
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB2))
    try:
        a, b = opn(ctx=ctx), opn(ctx=ctx)
        mark(a, [1, 2, 3])
        b.wait_for_function("Object.keys(__t.S.daysDone).length===3", timeout=5000)
    finally:
        ctx.close()


def test_offline_reload_reads_own_account_records(opn, browser):
    """離線（登入程式載入不到）重新整理：依這台裝置保存的登入帳號讀那個帳號的紀錄，不讀訪客紀錄。"""
    mine = _real_blob(opn, [1, 2])
    mine['owner'] = '1'
    guest = _real_blob(opn, [1])
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    ctx.add_init_script("if(!sessionStorage.getItem('__s')){sessionStorage.setItem('__s','1');"
                        "localStorage.setItem('%s',JSON.stringify({user:{id:'1',email:'a@b.c'}}));"
                        "localStorage.setItem('%s.u.1',%s);localStorage.setItem('%s',%s)}"
                        % (SB_TOKEN_KEY, KEY, json.dumps(json.dumps(mine)), KEY, json.dumps(json.dumps(guest))))
    ctx.route('**/supabase-js@2*', lambda r: r.abort())
    try:
        p = ctx.new_page()
        p.goto(TEST_PAGE.as_uri())
        p.wait_for_function('window.__t&&window.__t.S')
        p.wait_for_timeout(500)
        assert sorted(map(int, p.evaluate('Object.keys(__t.S.daysDone)'))) == [1, 2]
    finally:
        ctx.close()


def test_quiz_in_progress_is_dropped_when_account_changes(opn):
    p = opn({'user': A})
    _result(p)
    p.evaluate("()=>{__t.startPlanDay(1,true)}")
    p.wait_for_timeout(300)
    login(p, B)
    assert p.evaluate("()=>__t.getR()") is None and not p.evaluate("()=>document.getElementById('view-home').hidden")
    assert days(p) == [] and stored(p, KEY + '.u.2') is None


# ---------------- 第二優先：付費會員介面 ----------------

def _paid(ends_days=None, permanent=False, **k):
    d = {'user': A, 'paid': True, 'products': LB_PLANS,
         'paidRow': {'email': 'a@b.c', 'permanent': permanent, 'ends_at': None if permanent else _iso(ends_days)}}
    d.update(k)
    return d


def test_period_member_no_first_purchase_button_and_sees_expiry(opn):
    p = opn(_paid(60))
    p.wait_for_selector('#memberBar:not([hidden])')
    t = p.inner_text('#memberBar')
    assert 'Score Rescue 多益救分計畫' in t and '使用到' in t and '剩 60 天' in t
    assert p.is_hidden('#planBuyBtn') and p.is_hidden('#entBanner')


def test_renewal_button_only_within_7_days(opn):
    # 12/28 Lo 有條件核准 C：付費首頁不再放方案卡；續購在首頁上方提示（#entBanner）與「我的」，兩處狀態一致。
    # 保留剩 7 天內出現、8 天不出現、永久會員不出現（見下一個測試）與「天數接在到期日之後」的驗證。
    for d in (5, 6.99):                                       # 剩 5 天、剩 7 天
        p = opn(_paid(d))
        p.wait_for_selector('#memberBar:not([hidden])')
        assert p.is_visible('#entBanner [data-modal="renew"]')
        p.click('#tabbar [data-tab="mine"]')
        btn = p.locator('#mineBody [data-modal="renew"]')
        assert btn.is_visible() and btn.inner_text() == '續購（天數接在到期日之後）'
        assert btn.get_attribute('data-modal') == 'renew'
        btn.click()
        p.wait_for_selector('#modal:not([hidden])')
        assert p.is_visible('#payRenewNote') and '續購的天數會接在這天之後' in p.inner_text('#payRenewNote')
    q = opn(_paid(8))
    q.wait_for_selector('#memberBar:not([hidden])')
    assert q.is_hidden('#planBuyBtn') and q.is_hidden('#entBanner')
    q.click('#tabbar [data-tab="mine"]')
    assert q.locator('#mineBody [data-modal="renew"]').count() == 0


def test_permanent_member_no_purchase_or_renewal(opn):
    p = opn(_paid(permanent=True))
    p.wait_for_selector('#memberBar:not([hidden])')
    assert '永久會員' in p.inner_text('#memberBar')
    assert p.is_hidden('#planBuyBtn') and p.is_hidden('#entBanner') and p.is_hidden('#planNote')


def test_unpaid_member_still_sees_purchase_button(opn):
    p = opn({'user': A, 'paid': False, 'products': LB_PLANS})
    p.wait_for_timeout(300)
    assert p.is_visible('#planBuyBtn') and p.is_hidden('#memberBar')


def _result(p):
    p.evaluate("""()=>{const t=__t,S=t.S;const qs=t.PBANK.filter((q,i)=>i%15===0).slice(0,30);
      S.diag={qs:qs,ans:qs.map(q=>(q.a+1)%4),times:qs.map(()=>20),unsure:[],level:2};S.res=t.analyze(S.diag);S.res.at=1;
      S.planOrder=S.res.ranked.map(x=>x.t);t.renderResult();t.show('result')}""")


def test_result_page_for_paid_member_has_no_lock_or_upsell(opn):
    p = opn(_paid(60))
    p.wait_for_function('__t.S.paid===true')
    _result(p)
    road = p.inner_text('#resRoad')
    assert '已解鎖全部 30 天' in road and '看我的 30 天路線' in road
    assert p.locator('#resRoad li.lock').count() == 0 and p.locator('#resPlanBtn').count() == 0
    assert '了解完整方案' not in road and 'NT$' not in road


def test_result_page_for_free_member_unchanged(opn):
    p = opn({'user': A, 'paid': False, 'products': LB_PLANS})
    p.wait_for_timeout(300)
    _result(p)
    assert p.locator('#resRoad li.lock').count() == 1 and p.locator('#resPlanBtn').count() == 1


def test_result_page_updates_when_paid_status_arrives_late(opn):
    p = opn({'user': A, 'paid': False, 'products': LB_PLANS})
    p.wait_for_timeout(300)
    _result(p)
    p.evaluate("()=>{Object.assign(window.__SBK,{paid:true,paidRow:{email:'a@b.c',permanent:true,ends_at:null}})}")
    p.wait_for_timeout(15500)                                 # 重新確認的最短間隔 15 秒（網站既有規則）
    p.evaluate("()=>document.dispatchEvent(new Event('visibilitychange'))")   # 回到前景時重新確認
    p.wait_for_function("document.querySelectorAll('#resRoad li.lock').length===0")
    assert p.locator('#resPlanBtn').count() == 0


def test_expired_and_refunded_members_see_different_messages(opn):
    exp = opn({'user': A, 'paid': False, 'products': LB_PLANS,
               'ents': [{'family': 'toeic', 'kind': 'period', 'ends_at': _iso(-3), 'revoked_at': None, 'revoke_reason': None}]})
    exp.wait_for_selector('#memberBar:not([hidden])')
    assert '到期' in exp.inner_text('#memberBar') and '退款' not in exp.inner_text('#memberBar')
    _result(exp)
    exp.evaluate("()=>{__t.renderPlan();__t.show('plan')}")
    t = exp.inner_text('#view-plan')
    assert '到期，所以 Day 8–30 鎖回' in t and '還不在付費名單裡' not in t
    ref = opn({'user': A, 'paid': False, 'products': LB_PLANS,
               'ents': [{'family': 'toeic', 'kind': 'period', 'ends_at': _iso(80), 'revoked_at': _iso(-1), 'revoke_reason': 'refund:X1'}]})
    ref.wait_for_selector('#memberBar:not([hidden])')
    assert '已退款' in ref.inner_text('#memberBar') and '到期' not in ref.inner_text('#memberBar')
    _result(ref)
    ref.evaluate("()=>{__t.renderPlan();__t.show('plan')}")
    t = ref.inner_text('#view-plan')
    assert '訂單已退款' in t and '還不在付費名單裡' not in t
    never = opn({'user': A, 'paid': False, 'products': LB_PLANS})
    never.wait_for_timeout(400)
    assert never.is_hidden('#memberBar')


def test_products_failure_offers_retry(opn):
    p = opn({'user': None, 'fail': ['products']})
    p.wait_for_function("document.querySelector('#promoDesc').textContent.includes('讀不到')")
    assert p.is_visible('[data-act="plansRetry"]')
    p.evaluate("()=>{window.__SBK.fail=[];window.__SBK.products=%s}" % json.dumps(LB_PLANS))
    p.click('[data-act="plansRetry"]')
    p.wait_for_function("document.querySelector('#pricing [data-price]').textContent==='NT$499'", timeout=8000)


def test_products_never_stuck_loading_when_login_library_fails(browser):
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    ctx.route('**/supabase-js@2*', lambda r: r.abort())
    try:
        p = ctx.new_page()
        p.goto(TEST_PAGE.as_uri())
        p.wait_for_function("document.querySelector('#promoDesc').textContent.includes('讀不到')", timeout=15000)
        assert p.locator('[data-act="plansRetry"]').count() == 1
    finally:
        ctx.close()


# ---------------- 補充：Day 30 重測抽題容量 ----------------

@pytest.mark.parametrize('level', [1, 1.5, 2, 2.5, 3])
def test_day14_and_day30_retests_are_all_private_reserved_items(opn, level):
    """146 題保留題的容量：Day 14 與 Day 30 各 30 題，全部用同分類同難度、沒做過的保留題，不用公開題補足（每種程度各抽 20 次）。"""
    p = opn({'user': A})
    p.evaluate(SYN_PLAN_JS)
    r = p.evaluate("""lv=>{const t=__t,S=t.S,out=[];
      for(let k=0;k<20;k++){
        S.seen={};const mix=t.diagSlots(lv).map(([tg,l])=>[tg,l]);
        const d14=t.drawDiag(lv,null,mix,true);d14.forEach(q=>S.seen[q.id]=Date.now());
        const d30=t.drawDiag(lv,null,mix,true);
        const ids=new Set(d14.concat(d30).map(q=>q.id));
        out.push({n14:d14.length,n30:d30.length,rs14:d14.filter(q=>t.BANK[q.id].rs).length,rs30:d30.filter(q=>t.BANK[q.id].rs).length,uniq:ids.size});
      }return out}""", level)
    for x in r:
        assert x == {'n14': 30, 'n30': 30, 'rs14': 30, 'rs30': 30, 'uniq': 60}, x
