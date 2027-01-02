"""12/27 Lo 核准的第四階段修正（第三階段驗收發現＋外部審查發現）：

  1. 只保留一個 recheckPaid（切回頁面時自動確認）；「重新檢查」按鈕改用 unlockRecheck。
  2. 付費模擬試題開始前一律向伺服器重新確認資格。
  3. 退款（或到期、登出）後，同一頁已下載的第 2、3 回不能再開始，作答中立即關閉。
  4. 課程頁對已退款、已到期的帳號顯示各自的提示。
  5. 從登入連結回來時，新帳號確認前不顯示上一位會員的學習紀錄。
  6. exams.json：登出、退款、換帳號、下載途中身分改變時清除或丟棄。
  7. 訪客紀錄存入雲端失敗時不顯示成功，訪客副本保留並可重試。
  8. 訪客首次存入與第一次上傳改為資料庫端「只新增、不覆蓋」，另一台裝置剛存的雲端紀錄不會被蓋掉。

假伺服器沿用 test_isolation_member_ui.STUB2（progress 表依帳號讀寫、insert 遇到既有紀錄回 23505）。
"""
import json

import pytest

from conftest import ROOT, TEST_PAGE, GATE_STUB, SB_TOKEN_KEY, http_url
from test_isolation_member_ui import STUB2, A, B, C, KEY, LB_PLANS, mark, days, stored, login, logout, uploads, _iso
from test_exam_free import fake_exams

PAGE = (ROOT / 'index.html').read_text(encoding='utf-8')
EXAMS = json.dumps(fake_exams(), ensure_ascii=False)
CFG_PAGE = TEST_PAGE.parent / '.test-cfg.html'   # 空白頁（與測試頁同一個本機 HTTP 來源），只用來先寫入假伺服器設定


@pytest.fixture
def opn(browser):
    made = []

    def _open(sbk=None, ctx=None, hash_='', width=390, wait=400):
        c = ctx
        if c is None:
            c = browser.new_context(viewport={'width': width, 'height': 844})
            made.append(c)
            # 設定放在 localStorage __cfg，讓同一個 context 的下一個分頁可以換成另一個帳號（模擬點開另一個帳號的登入連結）
            c.add_init_script("window.__SBK=window.__SBK||JSON.parse(localStorage.getItem('__cfg')||'{}');")
            c.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB2))
        p = c.new_page()
        p.errors = []
        p.on('pageerror', lambda e: p.errors.append(str(e)))
        p.on('dialog', lambda d: d.accept())
        if sbk is not None:
            CFG_PAGE.write_text('<!doctype html><title>cfg</title>', encoding='utf-8')
            p.goto(http_url(CFG_PAGE))                 # 12/28：改用本機 HTTP 網址（見 conftest.http_url 的說明）
            p.evaluate("c=>{localStorage.clear();localStorage.setItem('__cfg',JSON.stringify(c))}", sbk)
        p.goto(http_url(TEST_PAGE) + hash_)
        if wait:
            p.wait_for_function('window.__t&&window.__t.S')
            p.wait_for_timeout(wait)
        return p
    yield _open
    for c in made:
        for pg in c.pages:
            assert not getattr(pg, 'errors', []), pg.errors
        c.close()


def paid_sbk(**k):
    d = {'user': A, 'paidUsers': ['1'], 'products': LB_PLANS, 'files': {'exams.json': EXAMS},
         'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _iso(60)}}
    d.update(k)
    return d


READY_TRIES, READY_WAIT, READY_TOTAL = 3, 12000, 45   # 最多 3 次（含第一次）、每次等 12 秒、整體上限 45 秒


def ready(p, tries=READY_TRIES, wait_ms=READY_WAIT, total_s=READY_TOTAL):
    """等付費模擬試題下載完成；CI 很忙時第一次付費查詢可能逾時，逾時就請網站再確認一次（與使用者回到頁面時相同）。
    12/28（Lo 核准）：最多 3 次、整體有上限；只接住「等待逾時」，其他錯誤直接拋出；每次失敗記下耗時與狀態，超過上限判定失敗。
    1/3 補強：整體上限也包含重新確認（fetchPaid）的時間：重新確認最多只等剩餘時間，沒等完就記為 still_running，
    接著的等待也只用剩餘時間，所以全部加起來不超過 total_s（另加幾個狀態查詢的往返時間）。"""
    import time
    from playwright.sync_api import TimeoutError as PwTimeout
    t0, log = time.monotonic(), []
    left = lambda: total_s - (time.monotonic() - t0)
    for i in range(tries):
        if left() <= 0:
            break
        try:
            p.wait_for_function("__t.paidExamsState()==='ok'", timeout=max(1, min(wait_ms, left() * 1000)))
            return
        except PwTimeout as e:
            st = p.evaluate("""()=>({paid:!!__t.S.paid,paidVia:__t.paidViaV(),exams:__t.paidExamsState(),
              fakeServer:Object.keys(window.__SBK||{}),paidUsers:(window.__SBK||{}).paidUsers||null})""")
            entry = {'try': i + 1, 'elapsed_s': round(time.monotonic() - t0, 2), 'state': st,
                     'page_errors': list(getattr(p, 'errors', [])), 'error': str(e).splitlines()[0]}
            log.append(entry)
            if i + 1 < tries and left() > 0:
                r0 = time.monotonic()
                entry['recheck'] = p.evaluate("""ms=>Promise.race([__t.fetchPaid().then(()=>'done',e=>'error:'+(e&&e.message||e)),
                  new Promise(ok=>setTimeout(()=>ok('still_running'),ms))])""", max(1, int(left() * 1000)))
                entry['recheck_s'] = round(time.monotonic() - r0, 2)
    pytest.fail('付費模擬試題 %d 次內沒有載入完成（整體上限 %d 秒，實際 %.1f 秒）：%s' % (tries, total_s, time.monotonic() - t0, log))


def test_ready_total_limit_includes_recheck_time(opn):
    """1/3 補強：付費一直沒確認、而且每次重新確認都很慢時，ready() 仍在整體上限內判定失敗，紀錄含重新確認的結果與耗時。"""
    import time
    p = opn({'user': A, 'paidUsers': [], 'products': LB_PLANS, 'delays': [0, 4000, 4000, 4000]})
    t0 = time.monotonic()
    with pytest.raises(pytest.fail.Exception) as ei:
        ready(p, tries=3, wait_ms=1500, total_s=5)
    took = time.monotonic() - t0
    assert took < 5 + 2.5, '整體上限 5 秒（含重新確認），實際 %.1f 秒' % took
    msg = str(ei.value)
    assert "'try': 1" in msg and "'recheck'" in msg and "'recheck_s'" in msg
    assert "still_running" in msg, '重新確認沒等完就停，不會超過上限'


def test_ready_passes_through_other_errors(opn):
    """ready() 只接住「等待逾時」；頁面已關閉之類的其他錯誤直接拋出，不當成重試。"""
    from playwright.sync_api import TimeoutError as PwTimeout
    p = opn(paid_sbk())
    p.close()
    with pytest.raises(Exception) as ei:
        ready(p, tries=3, wait_ms=1500, total_s=5)
    assert not isinstance(ei.value, (pytest.fail.Exception, PwTimeout))


def toast(p):
    return p.evaluate("()=>{const t=document.getElementById('toast');return t?t.textContent:''}")


def free_exam_state(p):
    return p.evaluate("""()=>({e2:__t.EXAM2_P5_TEXTS.length,e2p7:__t.EXAM2_P7.length,
      p6explain:__t.EXAM1_P6.some(x=>x.blanks.some(b=>b.explain==='P6 詳解')),
      fakeInBank:__t.BANK.some(q=>q&&typeof q.q==='string'&&q.q.startsWith('Fake paid')),
      state:__t.paidExamsState(),allowed2:__t.examAllowed(2)})""")


CLEARED = {'e2': 0, 'e2p7': 0, 'p6explain': False, 'fakeInBank': False, 'state': '', 'allowed2': False}


# ---------- 1. 同名函式 ----------

def test_only_one_recheck_paid_and_unlock_button_uses_its_own_function():
    assert PAGE.count('function recheckPaid(') == 1
    assert PAGE.count('async function unlockRecheck(') == 1
    assert "el.dataset.act==='recheckPaid')unlockRecheck()" in PAGE


def test_focus_recheck_is_throttled(opn):
    """切回頁面的自動確認用的是有節流的 recheckPaid：15 秒內不重複查詢（舊版被另一個同名函式蓋掉，每次切回都查）。"""
    p = opn(paid_sbk())
    ready(p)
    assert p.evaluate("()=>__t.paidViaV()") == 'server'
    p.evaluate("()=>{window.__SBK.paidUsers=[];document.dispatchEvent(new Event('visibilitychange'));window.dispatchEvent(new Event('focus'))}")
    p.wait_for_timeout(400)
    assert p.evaluate("()=>__t.S.paid") and p.evaluate("__t.paidExamsState()") == 'ok'


def test_unlock_button_shows_not_found_message(opn):
    p = opn({'user': A, 'paid': False, 'products': LB_PLANS})
    mark(p, [1])
    p.evaluate("()=>{__t.renderPlan();__t.show('plan')}")
    p.locator('[data-act="recheckPaid"]').first.click()
    p.wait_for_selector('#unlockMsg:not([hidden])')
    assert '還沒有找到這個 Email 的付費紀錄' in p.inner_text('#unlockMsg')


# ---------- 2、3. 模擬試題開始前重新確認；退款後同頁不能開始 ----------

def test_paid_exam_start_rechecks_server_and_refuses_after_refund(opn):
    p = opn(paid_sbk())
    ready(p)
    assert p.evaluate("__t.examAllowed(2)")
    p.evaluate("()=>{window.__SBK.paidUsers=[];window.__SBK.ents=[{family:'toeic',kind:'period',ends_at:null,revoked_at:new Date().toISOString(),revoke_reason:'refund:T1'}]}")
    p.evaluate("()=>__t.examBegin(2)")
    p.wait_for_timeout(300)
    assert p.evaluate("__t.getEX()") is None and p.is_hidden('#view-exam'), '伺服器說沒有資格：不開始'
    assert free_exam_state(p) == CLEARED, '已下載的付費題目清除'
    assert not p.evaluate("__t.S.paid")


def test_paid_exam_start_refused_when_server_unreachable(opn):
    p = opn(paid_sbk())
    ready(p)
    p.evaluate("()=>{window.__SBK.fail=['paid_users']}")
    p.evaluate("()=>__t.examBegin(3)")
    p.wait_for_timeout(300)
    assert p.evaluate("__t.getEX()") is None and p.is_hidden('#view-exam')
    assert '無法確認付費資格' in toast(p)


def test_paid_exam_starts_when_server_confirms(opn):
    p = opn(paid_sbk())
    ready(p)
    p.evaluate("()=>__t.examBegin(2)")
    p.wait_for_selector('#view-exam:not([hidden])')
    assert p.evaluate("__t.getEX().examId") == 2


def test_refund_during_exam2_closes_it_on_next_check(opn):
    p = opn(paid_sbk())
    ready(p)
    p.evaluate("()=>__t.examBegin(2)")
    p.wait_for_selector('#view-exam:not([hidden])')
    p.evaluate("()=>{window.__SBK.paidUsers=[]}")
    p.evaluate("()=>__t.fetchPaid()")          # 切回頁面、重新整理或定時確認時都會走這裡
    p.wait_for_timeout(300)
    assert p.evaluate("__t.getEX()") is None and p.is_hidden('#view-exam') and not p.is_hidden('#view-home')
    assert '已關閉' in toast(p)
    assert free_exam_state(p) == CLEARED


def test_exam2_review_closed_after_refund(opn):
    p = opn(paid_sbk())
    ready(p)
    p.evaluate("()=>__t.examBegin(2)")
    p.wait_for_selector('#view-exam:not([hidden])')
    p.evaluate("()=>{const E=__t.getEX();E.ans=E.items.map(it=>it.a)}")
    p.evaluate("()=>__t.examSubmit()")
    p.evaluate("()=>__t.examRenderReview(2)")
    assert not p.is_hidden('#view-exam-review')
    p.evaluate("()=>{window.__SBK.paidUsers=[]}")
    p.evaluate("()=>__t.fetchPaid()")
    p.wait_for_timeout(300)
    assert p.is_hidden('#view-exam-review')
    p.evaluate("()=>__t.examRenderReview(2)")      # 沒有資格時直接叫解析也不顯示
    assert p.is_hidden('#view-exam-review')


def test_expiry_clears_paid_exams(opn):
    p = opn(paid_sbk(paidRow={'email': 'a@b.c', 'permanent': False, 'ends_at': _iso(0.00003)}))   # 約 2.6 秒後到期
    ready(p)
    p.evaluate("()=>{window.__SBK.paidUsers=[]}")
    p.wait_for_timeout(3500)
    assert free_exam_state(p) == CLEARED


# ---------- 6. exams.json 清除 ----------

def test_logout_clears_and_restores_free_exam_content(opn):
    p = opn(paid_sbk())
    from test_exam_free import E1
    before = {'p5': E1['p5']}
    ready(p)
    assert free_exam_state(p)['e2'] == 30 and free_exam_state(p)['fakeInBank']
    logout(p)
    assert free_exam_state(p) == CLEARED
    after = p.evaluate("()=>__t.EXAM1_P5_TEXTS.slice()")
    assert after == before['p5'], '第 1 回還原為免費版'
    assert p.evaluate("()=>[...__t.EXAM_STEMS].every(q=>!q.startsWith('Fake paid'))"), '付費題幹已從題幹集合移除'
    assert p.evaluate("__t.PBANK.every(q=>q.o.length&&!q.q.startsWith('Fake paid'))")


def test_switch_account_clears_exams_and_new_paid_account_reloads(opn):
    p = opn(paid_sbk(paidUsers=['1', '2']))
    ready(p)
    p.evaluate("()=>{window.__SBK.paidUsers=['2']}")
    login(p, B)
    ready(p)
    assert free_exam_state(p)['e2'] == 30
    login(p, C)                                     # C 沒有付費
    p.wait_for_timeout(300)
    assert free_exam_state(p) == CLEARED


@pytest.mark.parametrize('change', ['logout', 'switch'])
def test_identity_change_during_download_discards_response(opn, change):
    """下載途中登出或換帳號：伺服器仍依原帳號回覆內容，但抵達時身分已變，網站丟棄、不合併。"""
    p = opn(paid_sbk(examDelay=900), wait=150)
    p.wait_for_function("window.__t&&__t.paidExamsState()==='loading'")
    if change == 'logout':
        logout(p)
    else:
        login(p, C)
    p.wait_for_timeout(1300)
    assert free_exam_state(p) == CLEARED


# ---------- 4. 課程頁的退款、到期提示 ----------

GATE2 = GATE_STUB.replace(
    "return Promise.resolve({data:(t==='paid_users'&&u&&G().paid)?[{email:u.email}]:[],error:null})}}},",
    "var pr=Promise.resolve({data:t==='entitlements'?(G().ents||[]):(t==='paid_users'&&u&&G().paid)?[{email:u.email}]:[],error:null});pr.eq=function(){return pr};return pr}}},"
)
assert GATE2 != GATE_STUB


@pytest.fixture
def open_pos(browser):
    ctxs = []

    def _open(page, ents):
        ctx = browser.new_context(viewport={'width': 390, 'height': 844})
        ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=GATE2))
        g = {'user': {'email': 'student@example.com', 'id': 'u9'}, 'paid': False, 'files': {}, 'ents': ents}
        ctx.add_init_script('window.__GATE=%s;' % json.dumps(g))
        p = ctx.new_page()
        errs = []
        p.on('pageerror', lambda e: errs.append(str(e)))
        p.goto((ROOT / 'pos' / page).as_uri())
        ctxs.append((ctx, errs))
        return p
    yield _open
    for ctx, errs in ctxs:
        ctx.close()
        assert not errs, errs


PAID_PAGES = ['l4.html', 'l5.html', 'l6.html', 'l7.html', 'final.html']


@pytest.mark.parametrize('page', PAID_PAGES)
def test_lesson_page_refunded_message(open_pos, page):
    p = open_pos(page, [{'family': 'toeic', 'kind': 'period', 'ends_at': _iso(80), 'revoked_at': _iso(-1), 'revoke_reason': 'refund:X1'}])
    p.wait_for_selector('[data-past="refunded"]')
    t = p.inner_text('#app')
    assert '這個帳號的訂單已退款' in t and '還沒開通' not in t and '開通通常在數小時內完成' not in t


@pytest.mark.parametrize('page', PAID_PAGES)
def test_lesson_page_expired_message(open_pos, page):
    p = open_pos(page, [{'family': 'toeic', 'kind': 'period', 'ends_at': '2026-12-16T03:00:00Z', 'revoked_at': None, 'revoke_reason': None}])
    p.wait_for_selector('[data-past="expired"]')
    t = p.inner_text('#app')
    assert '這個帳號的方案已到期' in t and '2026/12/16' in t and '還沒開通' not in t


@pytest.mark.parametrize('page', PAID_PAGES)
def test_lesson_page_never_paid_keeps_general_message(open_pos, page):
    p = open_pos(page, [])
    p.wait_for_selector('#swap')
    p.wait_for_timeout(300)
    assert '這個帳號還沒開通完整方案' in p.inner_text('#app') and p.locator('[data-past]').count() == 0


# ---------- 5. 登入連結換帳號：確認前不顯示上一位會員的紀錄 ----------

def test_login_link_for_other_account_never_shows_previous_records(opn):
    a = opn({'user': A})
    mark(a, [1, 2, 3])
    assert a.evaluate('__t.storeKey()') == KEY + '.u.1'
    ctx = a.context
    a.evaluate("c=>localStorage.setItem('__cfg',JSON.stringify(c))", {'user': B, 'sessDelay': 1500})
    b = opn(ctx=ctx, hash_='#access_token=x&type=magiclink', wait=0)
    b.wait_for_function('window.__t&&window.__t.S')
    b.wait_for_timeout(300)
    early = b.evaluate("()=>({d:Object.keys(__t.S.daysDone||{}).length,res:!!__t.S.res,key:__t.storeKey()})")
    assert early['d'] == 0 and not early['res'] and early['key'] != KEY + '.u.1', '確認前不顯示 A 的紀錄'
    b.wait_for_timeout(1800)
    assert b.evaluate('__t.storeKey()') == KEY + '.u.2' and days(b) == []
    assert sorted(map(int, stored(b, KEY + '.u.1')['daysDone'])) == [1, 2, 3], 'A 的紀錄沒有被動到'


def test_login_link_for_same_account_shows_its_records_after_confirmation(opn):
    a = opn({'user': A})
    mark(a, [1, 2])
    ctx = a.context
    a.evaluate("c=>localStorage.setItem('__cfg',JSON.stringify(c))", {'user': A, 'sessDelay': 600})
    b = opn(ctx=ctx, hash_='#access_token=x&type=magiclink', wait=0)
    b.wait_for_function('window.__t&&window.__t.S')
    b.wait_for_timeout(1200)
    assert b.evaluate('__t.storeKey()') == KEY + '.u.1' and days(b) == [1, 2]


def test_plain_reload_still_shows_own_records_immediately(opn):
    a = opn({'user': A})
    mark(a, [1])
    a.evaluate("c=>localStorage.setItem('__cfg',JSON.stringify(c))", {'user': A, 'sessDelay': 1500})
    b = opn(ctx=a.context, wait=0)
    b.wait_for_function('window.__t&&window.__t.S')
    b.wait_for_timeout(200)
    assert days(b) == [1]


# ---------- 7、8. 訪客紀錄：只新增、不覆蓋；失敗不顯示成功 ----------

def test_guest_adopt_failure_keeps_guest_copy_and_offers_retry(opn):
    p = opn({'user': None})
    mark(p, [1, 2])
    login(p, C)
    p.wait_for_selector('#adoptBox:not([hidden])')
    p.evaluate("()=>{window.__SBK.fail=['progress']}")
    p.click('[data-act="adoptYes"]')
    p.wait_for_timeout(400)
    assert '存入失敗' in p.inner_text('#adoptBox') and not p.is_hidden('#adoptBox')
    assert '已把這台裝置的紀錄存到這個帳號' not in toast(p)
    assert days(p) == [] and stored(p, KEY + '.u.3') is None
    assert sorted(map(int, stored(p, KEY)['daysDone'])) == [1, 2], '訪客原始副本完整保留'
    assert not any(u['u'] == '3' for u in uploads(p))
    p.evaluate("()=>{window.__SBK.fail=[]}")
    p.click('[data-act="adoptYes"]')                 # 重試
    p.wait_for_timeout(400)
    assert days(p) == [1, 2] and stored(p, KEY) is None
    assert any(u['u'] == '3' and u['d'] == [1, 2] for u in uploads(p))
    assert '已把這台裝置的紀錄存到這個帳號' in toast(p)


def test_guest_adopt_never_overwrites_cloud_written_meanwhile_by_other_device(opn):
    p = opn({'user': None})
    mark(p, [1])
    login(p, C)
    p.wait_for_selector('#adoptBox:not([hidden])')
    other = {'v': 1, 'savedAt': 9e12, 'daysDone': {'1': True, '2': True, '3': True, '4': True}}
    p.evaluate("o=>{window.__SBK.cloud=window.__SBK.cloud||{};window.__SBK.cloud['3']=o}", other)   # 另一台裝置在詢問後、按下前先存入
    p.click('[data-act="adoptYes"]')
    p.wait_for_timeout(500)
    assert p.evaluate("()=>window.__SBK.cloud['3'].daysDone") == other['daysDone'], '雲端紀錄沒有被覆蓋'
    assert not any(u['u'] == '3' for u in uploads(p))
    assert sorted(map(int, stored(p, KEY)['daysDone'])) == [1], '訪客紀錄保留'
    assert '已經有雲端進度' in toast(p)


def test_first_upload_race_reloads_cloud_instead_of_overwriting(opn):
    """帳號本機已有紀錄、讀取時雲端還沒有；上傳前另一台裝置先存入：只新增被拒，改為重新比對，不覆蓋。"""
    p = opn({'user': None})
    mark(p, [1])
    blob = p.evaluate("()=>JSON.parse(localStorage.getItem('%s'))" % KEY)
    blob['owner'] = '3'
    blob['savedAt'] = 1000
    p.evaluate("b=>{localStorage.setItem('%s.u.3',JSON.stringify(b))}" % KEY, blob)
    race = {'v': 1, 'savedAt': 9e12, 'daysDone': {'1': True, '2': True, '3': True}}
    p.evaluate("r=>{window.__SBK.raceCloud=r}", race)
    login(p, C)
    p.wait_for_timeout(600)
    assert p.evaluate("()=>window.__raced") == 1
    assert p.evaluate("()=>window.__SBK.cloud['3'].daysDone") == race['daysDone']
    assert not any(u['u'] == '3' for u in uploads(p))


def test_insert_only_is_used_for_first_writes_in_source():
    """首次寫入只用 insert（資料庫主鍵擋重複），不先查再 upsert。"""
    adopt = PAGE[PAGE.index('async function adoptGuest('):PAGE.index('/* 換帳號或登出')]
    assert 'insertProgress(' in adopt and 'upsert' not in adopt and 'pushNow' not in adopt
    assert "from('progress').insert(" in PAGE
