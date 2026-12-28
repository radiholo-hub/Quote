"""首頁 v3（12/27 Lo 核准完整版）：
- 底部四個分頁：首頁、練習、模考、我的；作答、上課、結果頁不顯示。
- 首頁依真實狀態只放一個主要行動按鈕（.hn-cta / .hero-cta 內的大按鈕）。
- 詞性前測（本機 sr_pos_pre）、閱讀診斷（S.res）、會員資格（伺服器確認）、學習進度（S.daysDone）分別判斷，不互相推定。
- 直接購買但從未完成任何測驗的會員：引導先做 30 題閱讀診斷，不顯示 Day 進度。
- 付費會員可看到下一次階段重測提示，依 30 天路線的重測日與已完成天數計算；不增加主要按鈕。
- 不承諾自動同步；轉帳付款在開放線上付款時收合。"""
import json

from conftest import ROOT, SRC
from test_isolation_member_ui import opn, LB_PLANS, A, _iso  # noqa: F401  （opn 是 fixture）
from test_ecpay_checkout import pages, open_buy  # noqa: F401  （pages 是 fixture）

PAID90 = {'user': A, 'paid': True, 'products': LB_PLANS, 'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _iso(80)}}
POS_PRE = "localStorage.setItem('sr_pos_pre.g',JSON.stringify({owner:'guest',at:Date.now(),total:9,n:15,weak:'形容詞修飾名詞'}));"


def primaries(p):
    """首頁上看得到的主要行動按鈕文字（hero 與今日任務的大按鈕）。"""
    return p.evaluate("""()=>[...document.querySelectorAll('#view-home .hero-cta .btn, #view-home .hn-cta .btn')]
      .filter(b=>b.offsetParent!==null).map(b=>b.textContent.trim())""")


def state(p):
    return p.evaluate("()=>document.querySelector('#homeNext').dataset.state")


def setup_res(p, paid, days=None):
    p.evaluate("""([paid,dd])=>{const t=__t,S=t.S;S.level=2;S.seen={};S.plog=[];S.extra={};S.readSeen={};S.retests={};
      const qs=t.PBANK.filter((q,i)=>i%15===0).slice(0,30);
      S.diag={qs:qs,ans:qs.map(q=>(q.a+1)%4),times:qs.map(()=>20),unsure:[],level:2};
      S.res=t.analyze(S.diag);S.res.at=1;S.planOrder=S.res.ranked.map(x=>x.t);S.first={x:1};S.daysDone=dd||{};t.save();t.go('home')}""",
              [paid, {str(k): 1 for k in (days or [])}])


def test_guest_home_has_one_primary_and_tabbar(opn):
    p = opn({'user': None, 'products': LB_PLANS})
    assert p.is_visible('#heroGuest') and p.is_hidden('#homeNext')
    assert primaries(p) == ['開始免費詞性前測']
    assert p.is_visible('#tabbar')
    assert p.locator('#tabbar button').all_inner_texts() == ['首頁', '練習', '模考', '我的']
    assert p.get_attribute('#tabbar [data-tab="home"]', 'aria-current') == 'page'
    # 其他測驗只是淡色列，不是按鈕樣式
    assert p.locator('#heroGuest .hero-lite .lite-row').count() == 2
    assert p.locator('#heroGuest .hero-lite .btn').count() == 0
    # 上方不再有重複的前測與導覽
    assert p.locator('header.site .nav').count() == 0 and p.locator('#btnContinue').count() == 0
    assert p.locator('#view-home header.site a[href="./pos/"]').count() == 0


def test_tabs_switch_views_and_hide_in_tasks(opn):
    p = opn({'user': None, 'products': LB_PLANS})
    for tab, view in (('practice', '#view-practice'), ('exams', '#view-exams'), ('mine', '#view-mine'), ('home', '#view-home')):
        p.click('#tabbar [data-tab="%s"]' % tab)
        assert p.is_visible(view)
        assert p.get_attribute('#tabbar [data-tab="%s"]' % tab, 'aria-current') == 'page'
    p.click('#heroGuest [data-start]')            # 進入選程度／作答流程時，底部導覽消失
    p.wait_for_selector('#view-level:not([hidden])')
    assert p.is_hidden('#tabbar')
    assert not p.evaluate("()=>document.body.classList.contains('has-tabbar')")


def test_exams_link_opens_exams_tab(opn):
    p = opn({'user': None, 'products': LB_PLANS})
    p.click('#heroExamLink')
    assert p.is_visible('#view-exams') and p.is_visible('#exam1Card')
    assert p.locator('#view-exams .exam-card.locked').count() == 2
    assert p.locator('#examCards a[href="#pricing"]').count() == 0      # 每張鎖定卡不再各放「看方案」
    assert p.is_visible('#examLockLine') and '第 2、3 回' in p.inner_text('#examLockLine')
    p.click('#examLockLine button')
    p.wait_for_selector('#view-home:not([hidden])')
    assert p.is_visible('#pricing .plan.hot')


def test_hash_routes_to_tabs(opn):
    p = opn({'user': None, 'products': LB_PLANS})
    p.evaluate("()=>{location.hash='#mine'}")
    p.wait_for_selector('#view-mine:not([hidden])')
    assert '隱私權說明' in p.inner_text('#mineBody') and '退款規範' in p.inner_text('#mineBody')


def test_pos_done_but_no_diag(opn):
    p = opn({'user': None, 'products': LB_PLANS}, init=POS_PRE)
    assert state(p) == 'posDone' and p.is_hidden('#heroGuest')
    assert primaries(p) == ['開始 30 題閱讀診斷']
    t = p.inner_text('#homeNext')
    assert '9 / 15' in t and '形容詞修飾名詞' in t
    assert '/ 30 天' not in t and p.locator('#homeNext .today-card').count() == 0   # 沒做閱讀診斷，不顯示路線進度


def test_free_with_diag_shows_today_card(opn):
    p = opn({'user': None, 'products': LB_PLANS})
    setup_res(p, False)
    assert state(p) == 'freeMid' and primaries(p) == ['開始 Day 1']
    setup_res(p, False, days=[1, 2])
    assert primaries(p) == ['繼續學習・Day 3']
    assert '已完成 2 / 30 天' in p.inner_text('#homeNext')
    assert '階段重測' not in p.inner_text('#homeNext')     # 重測提示只給付費會員


def test_free_seven_days_done(opn):
    p = opn({'user': None, 'products': LB_PLANS})
    setup_res(p, False, days=range(1, 8))
    assert state(p) == 'freeDone' and primaries(p) == ['解鎖完整方案']
    assert p.is_hidden('#pricing .plan.hot')               # 不再重複一張方案卡


def test_diag_result_does_not_imply_pos_pretest(opn):
    """做過閱讀診斷不代表做過詞性前測：練習分頁仍顯示前測尚未做。"""
    p = opn({'user': None, 'products': LB_PLANS})
    setup_res(p, False)
    p.click('#tabbar [data-tab="practice"]')
    t = p.inner_text('#practiceBody')
    assert '15 題・約 5–8 分鐘' in t and '已完成：答對' not in t


def test_paid_member_who_never_took_any_test(opn):
    """直接購買、從未完成任何測驗的會員：不顯示前測成績或 Day 進度，主要行動是 30 題閱讀診斷。"""
    p = opn(PAID90)
    p.wait_for_function("__t.S.paid===true")
    p.wait_for_timeout(200)
    assert state(p) == 'paidNoDiag'
    assert primaries(p) == ['開始 30 題閱讀診斷']
    t = p.inner_text('#homeNext')
    assert '已完成' not in t and '/ 30' not in t and '答對' not in t
    assert p.is_visible('#memberBar')
    assert p.is_hidden('#heroGuest') and p.is_hidden('#more')
    assert p.is_hidden('#pricing .plan.hot')                # 已付費不再顯示購買卡
    assert p.is_hidden('#btnAccount')                       # 登出改在「我的」
    p.click('#tabbar [data-tab="mine"]')
    assert '使用到' in p.inner_text('#mineBody') and p.is_visible('#mineBody [data-act="account"]')


def test_paid_member_with_progress_and_retest_hint(opn):
    p = opn(PAID90)
    p.wait_for_function("__t.S.paid===true")
    setup_res(p, True, days=range(1, 6))
    assert state(p) == 'paidMid'
    assert primaries(p) == ['繼續學習・Day 6']
    rt = p.evaluate("()=>{const s=document.querySelector('#homeNext .hn-hint');return s?s.textContent:''}")
    assert '下一次階段重測：Day 14（再完成 8 天練習）' in rt
    setup_res(p, True)
    assert state(p) == 'paidStart' and primaries(p) == ['開始 Day 1']


def test_paid_member_retest_day_today(opn):
    p = opn(PAID90)
    p.wait_for_function("__t.S.paid===true")
    setup_res(p, True, days=range(1, 14))
    assert primaries(p) == ['繼續學習・Day 14']
    assert '今天是階段重測' in p.inner_text('#homeNext')


def test_paid_member_finished_30_days(opn):
    p = opn(PAID90)
    p.wait_for_function("__t.S.paid===true")
    setup_res(p, True, days=range(1, 31))
    assert state(p) == 'paidDone' and primaries(p) == ['做模擬試題，檢驗成果']
    p.click('#homeNext .hn-cta .btn')
    assert p.is_visible('#view-exams')


def test_expired_member(opn):
    p = opn({'user': A, 'paid': False, 'products': LB_PLANS,
             'ents': [{'family': 'toeic', 'kind': 'period', 'ends_at': _iso(-3), 'revoked_at': None, 'revoke_reason': None}]})
    p.wait_for_selector('#memberBar:not([hidden])')
    p.wait_for_function("document.querySelector('#homeNext').dataset.state==='expired'")
    assert primaries(p) == ['重新購買']
    assert p.is_hidden('#pricing .plan.hot')


def test_refunded_member(opn):
    p = opn({'user': A, 'paid': False, 'products': LB_PLANS,
             'ents': [{'family': 'toeic', 'kind': 'period', 'ends_at': _iso(80), 'revoked_at': _iso(-1), 'revoke_reason': 'refund:X1'}]})
    p.wait_for_function("document.querySelector('#homeNext').dataset.state==='refunded'")
    assert primaries(p) == ['開始 30 題閱讀診斷']
    assert 'LINE' in p.inner_text('#homeNext')
    setup_res(p, False)
    assert primaries(p) == ['繼續免費練習（Day 1–7）']


def test_draft_takes_priority(opn):
    p = opn({'user': None, 'products': LB_PLANS})
    p.evaluate("""()=>{const t=__t,S=t.S;const qs=t.PBANK.slice(0,30);S.draft={list:qs,i:4,ans:[],times:[],unsure:[]};t.save();t.go('home')}""")
    assert state(p) == 'draft'
    assert primaries(p) == ['繼續診斷（已做 4 / 30 題）']


def test_no_auto_sync_promise():
    s = SRC.read_text(encoding='utf-8')
    assert '自動同步' not in s and '進度會自動儲存' not in s and '進度和解鎖狀態就會回來' not in s


def test_transfer_folded_when_online_pay_on(pages):
    on = pages(True)
    open_buy(on)
    assert on.page.is_visible('#payOnline') and on.page.is_visible('#payAltSum')
    assert on.page.evaluate("()=>document.querySelector('#payAlt').open") is False     # 轉帳收在「改用轉帳付款」
    on.page.click('#payAltSum')
    assert on.page.is_visible('#copyAcct')
    off = pages(False)
    open_buy(off)
    assert off.page.is_hidden('#payAltSum') and off.page.is_visible('#copyAcct')      # 正式程式未開線上付款：轉帳直接展開


def test_pos_result_saves_pretest_and_paid_hides_plan_card():
    s = (ROOT / 'pos' / 'index.html').read_text(encoding='utf-8')
    assert "localStorage.setItem(own?'sr_pos_pre.u.'+own:'sr_pos_pre.g'" in s
    assert "(posPaidHint()?'':planCardHTML(R))" in s


def test_mobile_widths_no_overflow(opn):
    for w in (375, 390, 430):
        p = opn({'user': None, 'products': LB_PLANS}, width=w)
        for tab in ('home', 'practice', 'exams', 'mine'):
            p.click('#tabbar [data-tab="%s"]' % tab)
            assert p.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"), (w, tab)


# ---------- 12/28 Lo 指示二-2：方案卡收起時，「看方案」不導向看不到的內容 ----------
EXPIRED = {'user': A, 'paid': False, 'products': LB_PLANS,
           'ents': [{'family': 'toeic', 'kind': 'period', 'ends_at': _iso(-3), 'revoked_at': None, 'revoke_reason': None}]}
REFUNDED = {'user': A, 'paid': False, 'products': LB_PLANS,
            'ents': [{'family': 'toeic', 'kind': 'period', 'ends_at': _iso(80), 'revoked_at': _iso(-1), 'revoke_reason': 'refund:X1'}]}


def _click_exam_plan_link(p):
    p.click('#tabbar [data-tab="exams"]')
    assert p.is_visible('#examLockLine')
    p.click('#examLockLine button')
    p.wait_for_selector('#modal:not([hidden])', timeout=5000)
    assert p.is_visible('#modal .modal-box') if p.locator('#modal .modal-box').count() else p.is_visible('#modal')


def test_free_done_exam_plan_link_opens_purchase(opn):
    p = opn({'user': None, 'products': LB_PLANS})
    setup_res(p, False, days=range(1, 8))
    assert p.is_hidden('#pricing .plan.hot')
    _click_exam_plan_link(p)


def test_expired_exam_plan_link_opens_purchase(opn):
    p = opn(EXPIRED)
    p.wait_for_function("document.querySelector('#homeNext').dataset.state==='expired'")
    _click_exam_plan_link(p)


def test_refunded_exam_plan_link_opens_purchase(opn):
    p = opn(REFUNDED)
    p.wait_for_function("document.querySelector('#homeNext').dataset.state==='refunded'")
    _click_exam_plan_link(p)


def test_guest_exam_plan_link_scrolls_to_visible_plan(opn):
    p = opn({'user': None, 'products': LB_PLANS})
    p.click('#tabbar [data-tab="exams"]')
    p.click('#examLockLine button')
    p.wait_for_selector('#view-home:not([hidden])')
    assert p.is_visible('#pricing .plan.hot') and p.is_hidden('#modal')
    p.wait_for_timeout(1000)                                   # 平滑捲動
    box = p.locator('#pricing').bounding_box()
    assert box['y'] < 844, '捲到看得到的方案卡'


def test_upsell_link_when_plan_hidden_opens_purchase(opn):
    p = opn({'user': None, 'products': LB_PLANS})
    setup_res(p, False, days=range(1, 8))
    p.evaluate("()=>{const b=document.createElement('button');b.dataset.act='seePlans';b.id='tSee';b.textContent='x';document.querySelector('#view-home main').appendChild(b)}")
    p.click('#tSee')
    p.wait_for_selector('#modal:not([hidden])', timeout=5000)


def test_pricing_hash_from_other_page_when_plan_hidden(browser):
    """從詞性前測結果頁的「看方案」（../?src=pos_result#pricing）進來，而方案卡因狀態收起：直接開購買視窗。"""
    from conftest import TEST_PAGE
    from test_isolation_member_ui import STUB2
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    ctx.add_init_script('window.__SBK=%s;' % json.dumps(EXPIRED))
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB2))
    try:
        p = ctx.new_page()
        p.goto(TEST_PAGE.as_uri() + '?src=pos_result#pricing')
        p.wait_for_function("document.querySelector('#homeNext').dataset.state==='expired'", timeout=8000)
        p.wait_for_selector('#modal:not([hidden])', timeout=5000)
    finally:
        ctx.close()


# ---------- 12/28 Lo 指示二-4：付費首頁不重複到期說明，詳細權益與續購在「我的」 ----------
def test_paid_home_has_no_duplicate_expiry_note(opn):
    p = opn(PAID90)
    p.wait_for_function("__t.S.paid===true")
    p.wait_for_timeout(300)
    assert p.is_visible('#memberBar') and '使用到' in p.inner_text('#memberBar')
    home_txt = p.inner_text('#view-home')
    assert '不會自動扣款' not in home_txt and '天數會接在到期日之後' not in home_txt
    assert p.locator('#view-home #entNote').count() == 0
    p.click('#tabbar [data-tab="mine"]')
    assert p.is_visible('#entNote') and '不會自動扣款' in p.inner_text('#entNote')
    assert p.locator('#mineBody [data-modal="renew"]').count() == 0          # 剩 80 天：不顯示續購


def test_renew_state_same_on_home_and_mine(opn):
    for days, renew in ((5, True), (7, True), (8, False)):
        sbk = dict(PAID90, paidRow={'email': 'a@b.c', 'permanent': False, 'ends_at': _iso(days - 0.01)})
        p = opn(sbk)
        p.wait_for_function("__t.S.paid===true")
        p.wait_for_timeout(300)
        home_btn = p.is_visible('#entBanner [data-modal="renew"]')
        p.click('#tabbar [data-tab="mine"]')
        mine_btn = p.is_visible('#mineBody [data-modal="renew"]')
        assert home_btn == renew and mine_btn == renew, (days, home_btn, mine_btn)
    perm = opn(dict(PAID90, paidRow={'email': 'a@b.c', 'permanent': True, 'ends_at': None}))
    perm.wait_for_function("__t.S.paid===true")
    perm.wait_for_timeout(300)
    assert perm.is_hidden('#entBanner')
    perm.click('#tabbar [data-tab="mine"]')
    assert perm.is_visible('#permNote') and perm.locator('#mineBody [data-modal="renew"]').count() == 0


def test_privacy_text_matches_current_function():
    s = SRC.read_text(encoding='utf-8')
    assert '跨裝置同步' not in s
    p = (ROOT / 'privacy.html').read_text(encoding='utf-8')
    assert '在不同裝置之間同步進度' not in p and '為了同步而上傳' not in p
