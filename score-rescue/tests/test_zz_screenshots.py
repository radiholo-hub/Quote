"""驗收截圖（只在手動執行的 CI 產生，一般測試一律略過）：設定環境變數 SR_SHOTS＝輸出資料夾才會執行。

修改前：取 commit 3a515c1（指令 3、4 之前）的 index.html 與 pos/index.html，商品＝正式環境現況（只有永久方案）。
修改後：目前的檔案，商品＝測試專案套用第一階段上架後（只有 toeic_90：NT$499／90 天）。
Supabase 一律用假伺服器（conftest.STUB），不連任何真實資料庫、不送出事件。
"""
import json
import os
import pathlib
import urllib.request
from datetime import datetime, timedelta, timezone

import pytest

from conftest import ROOT, STUB, TEST_PAGE, fake_pay_info

OUT = os.environ.get('SR_SHOTS')
pytestmark = pytest.mark.skipif(not OUT, reason='只在手動執行的 CI 產生驗收截圖（SR_SHOTS）')

BEFORE_SHA = '3a515c15ae041c042ac888fa4eeb703cf11584fc'
RAW = 'https://raw.githubusercontent.com/radiholo-hub/Quote/%s/score-rescue/' % BEFORE_SHA
LB_PLANS = [{'code': 'toeic_90', 'kind': 'period', 'title': 'Score Rescue 多益救分計畫', 'price': 499, 'days': 90, 'sort': 10}]
SIZES = {'mobile': (390, 844), 'desktop': (1280, 900)}


def _in_days(n):
    return (datetime.now(timezone.utc) + timedelta(days=n)).isoformat()


def _before(rel, name):
    p = ROOT / rel.replace('index.html', name)
    p.write_text(fake_pay_info(urllib.request.urlopen(RAW + rel, timeout=30).read().decode('utf-8')), encoding='utf-8')   # 截圖一律用虛構帳號
    return p


def _main(browser, page_file, size, sb):
    ctx = browser.new_context(viewport={'width': size[0], 'height': size[1]})
    ctx.add_init_script('window.__EV_TEST=false;')   # 截圖不送事件
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript',
                                                       body='window.__SBK=%s;' % json.dumps(sb) + STUB))
    page = ctx.new_page()
    page.goto(page_file.as_uri())
    page.wait_for_timeout(1200)
    return ctx, page


def _shot(page, sel, name):
    pathlib.Path(OUT).mkdir(parents=True, exist_ok=True)
    loc = page.locator(sel)
    loc.scroll_into_view_if_needed()
    page.wait_for_timeout(200)
    loc.screenshot(path=str(pathlib.Path(OUT) / (name + '.png')))


@pytest.mark.parametrize('dev', list(SIZES))
def test_shots_main_pricing_before_after(browser, dev):
    before = _before('index.html', '.shot-before-index.html')
    try:
        ctx, p = _main(browser, before, SIZES[dev], {})
        _shot(p, '#pricing', '3-before-pricing-' + dev)
        ctx.close()
    finally:
        before.unlink()
    ctx, p = _main(browser, TEST_PAGE, SIZES[dev], {'products': LB_PLANS})
    p.wait_for_function("document.querySelector('#pricing [data-price]').textContent==='NT$499'")
    _shot(p, '#pricing', '3-after-pricing-' + dev)
    p.click('#planBuyBtn')
    p.wait_for_selector('#modal:not([hidden])')
    p.wait_for_timeout(300)
    _shot(p, '#modal .modal-box', '3-after-buy-modal-' + dev)
    ctx.close()


def test_shots_main_load_fail_and_identities(browser):
    size = SIZES['mobile']
    cases = [
        ('3-after-products-fail', {'fail': ['products']}),
        ('5types-1-guest', {'user': None, 'products': LB_PLANS}),
        ('5types-2-free-member', {'paid': False, 'products': LB_PLANS}),
        ('5types-3-90day-member', {'paid': True, 'products': LB_PLANS, 'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _in_days(60)}}),
        ('5types-3b-90day-member-5days-left', {'paid': True, 'products': LB_PLANS, 'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _in_days(5)}}),
        ('5types-4-permanent-member', {'paid': True, 'products': LB_PLANS, 'paidRow': {'email': 'a@b.c', 'permanent': True, 'ends_at': None}}),
        ('5types-5-expired-member', {'paid': False, 'products': LB_PLANS}),
    ]
    for name, sb in cases:
        ctx, p = _main(browser, TEST_PAGE, size, sb)
        _shot(p, '#pricing', name)
        if name == '3-after-products-fail':   # A1：讀不到商品時的購買視窗（不顯示帳號）
            p.click('#planBuyBtn')
            p.wait_for_selector('#modal:not([hidden])')
            p.wait_for_timeout(300)
            _shot(p, '#modal .modal-box', 'A1-buy-modal-products-fail')
        if p.is_visible('#entBanner'):
            _shot(p, '#entBanner', name + '-banner')
        ctx.close()


def _pos(browser, page_file, size, products):
    ctx = browser.new_context(viewport={'width': size[0], 'height': size[1]})
    ctx.add_init_script('window.__EV_TEST=false;')
    res = json.dumps({'data': products, 'error': None})
    stub = ("window.supabase={createClient:function(){return {from:function(t){return {"
            "insert:function(){return Promise.resolve({error:null})},"
            "select:function(){return {eq:function(){return Promise.resolve(%s)}}}}}}}};" % res)
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=stub))
    page = ctx.new_page()
    page.goto(page_file.as_uri())
    page.wait_for_function('window.__pos')
    page.click('#go')
    for i, a in enumerate(page.evaluate('__pos.PRE.map(q=>q.a)')):
        page.click('.opt[data-k="%d"]' % ((a + 1) % 4 if i in (0, 1, 4) else a))
        page.evaluate('window.__pi=__pos.st.pre.i')
        page.click('[data-conf="sure"]')
        page.wait_for_function('__pos.st.pre.i!==window.__pi||!!document.getElementById("trial")')
    page.wait_for_timeout(800)
    return ctx, page


@pytest.mark.parametrize('dev', list(SIZES))
def test_shots_pos_result_before_after(browser, dev):
    pathlib.Path(OUT).mkdir(parents=True, exist_ok=True)
    before = _before('pos/index.html', '.shot-before-pos.html')
    try:
        ctx, p = _pos(browser, before, SIZES[dev], LB_PLANS)
        p.screenshot(path=str(pathlib.Path(OUT) / ('4-before-pos-result-' + dev + '.png')), full_page=True)
        ctx.close()
    finally:
        before.unlink()
    ctx, p = _pos(browser, ROOT / 'pos' / 'index.html', SIZES[dev], LB_PLANS)
    p.wait_for_selector('#planPrice:not([hidden])')
    p.screenshot(path=str(pathlib.Path(OUT) / ('4-after-pos-result-' + dev + '.png')), full_page=True)
    _shot(p, '#planCard', '4-after-pos-plan-card-' + dev)
    ctx.close()
    ctx, p = _pos(browser, ROOT / 'pos' / 'index.html', SIZES[dev], [])
    p.wait_for_function("document.getElementById('planPriceNote').textContent.includes('請見完整方案頁')")
    _shot(p, '#planCard', '4-after-pos-plan-card-no-products-' + dev)
    ctx.close()


# ---------- 第二批：30 天路線付費題目由伺服器保護（題目是測試用假題，不是正式題目） ----------

def _b2_open(browser, size, sbk):
    from test_batch2_plan import plan_day
    ctx = browser.new_context(viewport={'width': size[0], 'height': size[1]})
    ctx.add_init_script('window.__SBK=%s;' % json.dumps(sbk))
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB))
    p = ctx.new_page()
    p.goto(TEST_PAGE.as_uri())
    p.wait_for_function('window.__t&&window.__t.S')
    p.wait_for_timeout(500)
    return ctx, p, plan_day


def _view(p, name):
    pathlib.Path(OUT).mkdir(parents=True, exist_ok=True)
    p.evaluate('()=>window.scrollTo(0,0)')
    p.wait_for_timeout(300)
    p.screenshot(path=str(pathlib.Path(OUT) / (name + '.png')))


@pytest.mark.parametrize('dev', list(SIZES))
def test_shots_batch2_plan(browser, dev):
    from test_batch2_plan import SYN, paid_sbk
    size = SIZES[dev]
    # 1) 付費會員、私有題庫讀不到：Day 14 顯示等待與重試，不改用練習題
    ctx, p, plan_day = _b2_open(browser, size, paid_sbk(files={}))
    p.wait_for_function("__t.paidPlanState()==='fail'")
    plan_day(p)
    p.evaluate('()=>__t.startPlanDay(14,true)')
    p.wait_for_selector('#planWait [data-act="planRetry"]')
    _view(p, 'B2-day14-private-bank-unavailable-' + dev)
    ctx.close()
    # 2) 付費會員、私有題庫載入：Day 14 重測開始（保留題）
    ctx, p, plan_day = _b2_open(browser, size, paid_sbk())
    p.wait_for_function("__t.paidPlanState()==='ok'")
    plan_day(p)
    p.evaluate('()=>__t.startPlanDay(14,true)')
    p.wait_for_function("!!__t.getR()&&__t.getR().mode==='diag'")
    _view(p, 'B2-day14-retest-paid-' + dev)
    ctx.close()
    # 3) 登入未付費：Day 8 起鎖住（伺服器回 403，不合併付費題目）
    ctx, p, plan_day = _b2_open(browser, size, {'paid': False, 'files': {'plan.json': SYN}})
    plan_day(p)
    p.evaluate('()=>{__t.S.daysDone={};__t.startPlanDay(8,true)}')
    p.wait_for_timeout(300)
    _view(p, 'B2-day8-locked-free-member-' + dev)
    ctx.close()
