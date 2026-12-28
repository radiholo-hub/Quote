"""第一階段上架（12/26 Lo 核准）：Score Rescue 多益救分計畫 toeic_90，NT$499／90 天，一次付款、不自動扣款。

商品資料模擬套用 20261226053453_launch_b_90d 後的測試專案（RLS 只回傳上架商品＝只有 toeic_90）。
另驗：起始狀態預設 period（SALE_START）時，商品讀不到或還在載入，不得退回永久方案、不得建單；既有永久會員權益與說明保留；線上金流開關維持關閉。
"""
import pytest

from conftest import TEST_PAGE
from test_ecpay_checkout import ON_PAGE, _page, _in_days, _all_sales_text, _assert_no_permanent, open_buy

LB_PLANS = [{'code': 'toeic_90', 'kind': 'period', 'title': 'Score Rescue 多益救分計畫', 'price': 499, 'days': 90, 'sort': 10}]
LB_ITEMS = ['30 天個人化學習路線，前 14 天集中修復弱點', '完整閱讀練習與中文詳解', '3 回多益閱讀模擬試題', '詞性小課完整 7 課', '錯題複習與學習進度追蹤', 'Day 14、Day 30 階段性重測']   # 12/26 核准第二版


@pytest.fixture
def pages(browser):
    made = []

    def _open(*a, **k):
        app = _page(browser, *a, **k)
        made.append(app)
        return app
    yield _open
    for a in made:
        a.ctx.close()
    if ON_PAGE.exists():
        ON_PAGE.unlink()


def _ready(app):
    app.page.wait_for_function("document.querySelector('#pricing [data-price]').textContent==='NT$499'")


def test_online_payment_switch_stays_off_and_start_is_period():
    src = TEST_PAGE.read_text(encoding='utf-8')
    assert src.count('const ECPAY_ON=false;') == 1
    assert "var SALE_START=window.__SALE_START__||'period';" in src


@pytest.mark.parametrize('on', [False, True])
def test_single_plan_card_shows_approved_copy(pages, on):
    app = pages(on, sb={'products': LB_PLANS})
    _ready(app)
    assert app.page.inner_text('#paidPlanTitle') == 'Score Rescue 多益救分計畫'
    assert app.page.inner_text('#promoDesc') == 'NT$499｜90 天完整使用權。根據你的弱點，安排每天的練習內容，循序補強多益閱讀能力。'
    assert app.page.inner_text('#planTerms') == '一次付款，使用 90 天。到期自行續購，不自動扣款。'
    assert app.page.locator('#paidPlanList li').all_inner_texts() == LB_ITEMS + ['一次付款，使用 90 天。到期自行續購，不自動扣款。']
    assert '起' not in app.page.inner_text('#pricing [data-price]')
    _assert_no_permanent(_all_sales_text(app))


def test_buy_modal_single_plan_sends_toeic_90(pages):
    app = pages(True, sb={'products': LB_PLANS})
    _ready(app)
    open_buy(app)
    mp = app.page.inner_text('#mPlan')
    assert 'Score Rescue 多益救分計畫' in mp and 'NT$499｜90 天完整使用權' in mp and '不自動扣款' in mp
    labels = app.page.locator('#payPlans .pay-plan').all_inner_texts()
    assert len(labels) == 1 and 'Score Rescue 多益救分計畫' in labels[0] and 'NT$499' in labels[0] and '90 天' in labels[0]
    assert app.page.is_checked('#payPlans input[value="toeic_90"]')
    # 12/28 Lo 核准 A：開放線上付款時轉帳預設收合；先確認收合、點「改用轉帳付款」展開，再做原斷言
    assert app.page.evaluate("()=>document.querySelector('#payAlt').open") is False and app.page.is_hidden('#copyAcct')
    app.page.click('#payAltSum')
    assert app.page.evaluate("()=>document.querySelector('#payAlt').open") is True
    assert 'Score Rescue 多益救分計畫 90 天' in app.page.inner_text('#lineFine')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_selector('#ecpay')
    b = app.calls[0]['body']
    assert b['product'] == 'toeic_90' and b['upgrade'] is False and 'amount' not in b


def test_result_and_unlock_price_and_terms(pages):
    app = pages(False, sb={'products': LB_PLANS})
    _ready(app)
    app.page.evaluate("""()=>{const d=document.createElement('div');d.id='probe';
      d.innerHTML='<button>了解完整方案<span data-price-paren></span></button><span class=pb data-price></span><span class=pt data-terms></span>';
      document.body.appendChild(d);window.__t.refreshPrices()}""")
    assert app.page.inner_text('#probe button') == '了解完整方案（NT$499）'
    assert app.page.inner_text('#probe .pb') == 'NT$499'
    assert app.page.inner_text('#probe .pt') == '90 天完整使用權・一次付款・不自動扣款'
    _assert_no_permanent(app.page.inner_text('#probe'))


def test_default_start_products_fail_never_falls_back_to_permanent(pages):
    """預設起始狀態（不覆寫 SALE_START）讀不到商品：不顯示價格、不寫永久，也不能建單"""
    app = pages(True, sb={'fail': ['products']})
    app.page.wait_for_function("document.querySelector('#promoDesc').textContent.includes('讀不到')")
    assert app.page.inner_text('#pricing [data-price]') == '完整方案'
    _assert_no_permanent(_all_sales_text(app))
    app.page.click('#planBuyBtn')
    app.page.wait_for_selector('#modal:not([hidden])')
    assert app.page.is_disabled('#payOnlineBtn')
    app.page.evaluate("document.querySelector('#payOnlineBtn').disabled=false")
    app.page.check('#payAgree')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_timeout(300)
    assert app.calls == [] and app.posted == []


def test_default_start_while_loading_no_permanent_no_wrong_price(pages):
    app = pages(True, sb={'products': LB_PLANS, 'productsDelay': 2500})
    assert '載入中' in app.page.inner_text('#promoDesc')
    assert 'NT$' not in app.page.inner_text('#pricing [data-price]')
    _assert_no_permanent(_all_sales_text(app))
    app.page.click('#planBuyBtn')
    app.page.wait_for_selector('#modal:not([hidden])')
    assert app.page.is_disabled('#payOnlineBtn')
    app.page.wait_for_function("document.querySelector('[data-price]').textContent==='NT$499'", timeout=8000)


def test_default_start_no_supabase_never_shows_permanent_or_price(pages):
    """連 Supabase 都載入不到（sb 為空）：同樣不顯示價格、不寫永久"""
    app = pages(False, sb={'fail': ['products', 'paid_users']})
    app.page.wait_for_timeout(500)
    assert 'NT$' not in app.page.inner_text('#pricing [data-price]')
    _assert_no_permanent(app.page.inner_text('#pricing'))


def test_period_member_sees_plan_name_days_left_no_permanent(pages):
    app = pages(True, sb={'paid': True, 'products': LB_PLANS, 'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _in_days(5)}})
    app.page.wait_for_selector('#entBanner:not([hidden])')
    note = app.page.inner_text('#entNote')
    assert 'Score Rescue 多益救分計畫' in note and '剩 5 天' in note and '不會自動扣款' in note and '永久' not in note
    assert 'Score Rescue 多益救分計畫' in app.page.inner_text('#entBanner')
    assert app.page.is_hidden('#permNote')
    app.page.click('#entBanner button[data-modal="renew"]')
    app.page.wait_for_selector('#modal:not([hidden])')
    assert app.page.is_checked('#payPlans input[value="toeic_90"]:not([data-upgrade="1"])')
    assert app.page.locator('#payPlans input[data-upgrade="1"]').count() == 0          # 只有一個方案：沒有升級選項
    app.page.check('#payAgree')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_selector('#ecpay')
    assert app.calls[0]['body']['product'] == 'toeic_90' and app.calls[0]['body']['upgrade'] is False


def test_permanent_member_keeps_rights_and_note(pages):
    app = pages(True, sb={'paid': True, 'products': LB_PLANS, 'paidRow': {'email': 'a@b.c', 'permanent': True, 'ends_at': None}})
    app.page.click('#tabbar [data-tab="mine"]')                                     # 12/28 Lo 核准二-4：權益說明移到「我的」
    app.page.wait_for_selector('#permNote:not([hidden])')
    assert '永久會員' in app.page.inner_text('#permNote') and '不受方案調整影響' in app.page.inner_text('#permNote')
    assert app.page.is_hidden('#entNote') and app.page.is_hidden('#entBanner')
    assert app.page.evaluate('window.__t.S.paid') is True
    open_buy(app)
    assert '永久會員，不需要購買' in app.page.inner_text('#mPlan')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_timeout(300)
    assert app.calls == []


def test_expired_member_is_free_member_and_can_buy_again(pages):
    """到期（伺服器不再回傳付費資格）：恢復免費會員，看到 499／90 天方案，可再購買"""
    app = pages(True, sb={'paid': False, 'products': LB_PLANS})
    _ready(app)
    assert app.page.evaluate('window.__t.S.paid') is False
    assert app.page.is_hidden('#entNote') and app.page.is_hidden('#permNote')
    open_buy(app)
    assert 'NT$499｜90 天完整使用權' in app.page.inner_text('#mPlan')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_selector('#ecpay')
    assert app.calls[0]['body']['product'] == 'toeic_90'
